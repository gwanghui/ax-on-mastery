import * as path from "path";
import * as cdk from "aws-cdk-lib";
import * as codebuild from "aws-cdk-lib/aws-codebuild";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as iam from "aws-cdk-lib/aws-iam";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as s3 from "aws-cdk-lib/aws-s3";
import * as s3deploy from "aws-cdk-lib/aws-s3-deployment";
import * as sagemaker from "aws-cdk-lib/aws-sagemaker";
import * as cr from "aws-cdk-lib/custom-resources";
import * as kms from "aws-cdk-lib/aws-kms";
import * as logs from "aws-cdk-lib/aws-logs";
import { Construct } from "constructs";
import { NagSuppressions } from "cdk-nag";
import * as applicationautoscaling from 'aws-cdk-lib/aws-applicationautoscaling';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as events from 'aws-cdk-lib/aws-events';
import * as targets from 'aws-cdk-lib/aws-events-targets';

import { ContainerImages } from "../container-images";
import { ImageRepositoryMapping } from "../image-repository-mapping";

export interface HuggingFaceCustomScriptModelProps {
  vpc: ec2.Vpc;
  region: string;
  instanceType: string;
  modelId: string | string[];
  container?: string;
  codeFolder?: string;
  codeBuildComputeType?: codebuild.ComputeType;
  env?: { [key: string]: string };
  architecture?: lambda.Architecture;
  runtime?: lambda.Runtime;
  kmsKey?: kms.Key;
  retainOnDelete?: boolean;
  logRetention?: number;
  enableEndpointKMSEncryption: boolean;
  useInferenceComponent?: boolean;
  inferenceComponentName?: string;
}

export class HuggingFaceCustomScriptModel extends Construct {
  public readonly model: sagemaker.CfnModel;
  public readonly endpoint: sagemaker.CfnEndpoint;

  constructor(
    scope: Construct,
    id: string,
    props: HuggingFaceCustomScriptModelProps
  ) {
    super(scope, id);

    const {
      region,
      instanceType,
      container,
      codeFolder,
      codeBuildComputeType,
      env,
    } = props;
    const modelId = Array.isArray(props.modelId)
      ? props.modelId.join(",")
      : props.modelId;

    const logsBucket = new s3.Bucket(this, "LogsBucket", {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      removalPolicy:
        props.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      autoDeleteObjects: props.retainOnDelete !== true,
      enforceSSL: true,
      encryption: s3.BucketEncryption.S3_MANAGED,
      versioned: true,
    });

    const buildBucket = new s3.Bucket(this, "Bucket", {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      removalPolicy:
        props.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      enforceSSL: true,
      serverAccessLogsBucket: logsBucket,
      autoDeleteObjects: props.retainOnDelete !== true,
      encryption: props.kmsKey
        ? s3.BucketEncryption.KMS
        : s3.BucketEncryption.S3_MANAGED,
      encryptionKey: props.kmsKey,
      versioned: true,
    });

    // Upload build code to S3
    new s3deploy.BucketDeployment(this, "Script", {
      sources: [s3deploy.Source.asset(path.join(__dirname, "./build-script"))],
      memoryLimit: 1024,
      retainOnDelete: false,
      destinationBucket: buildBucket,
      destinationKeyPrefix: "build-script",
    });

    let deployment;
    // Upload model folder to S3
    if (codeFolder) {
      deployment = new s3deploy.BucketDeployment(this, "ModelCode", {
        sources: [s3deploy.Source.asset(codeFolder)],
        memoryLimit: 1024,
        retainOnDelete: false,
        destinationBucket: buildBucket,
        destinationKeyPrefix: "model-code",
      });
    }

    // CodeBuild role
    const codeBuildRole = new iam.Role(this, "CodeBuildRole", {
      assumedBy: new iam.ServicePrincipal("codebuild.amazonaws.com"),
      inlinePolicies: {
        CodeBuildPolicy: new iam.PolicyDocument({
          statements: [
            new iam.PolicyStatement({
              actions: [
                "logs:CreateLogGroup",
                "logs:CreateLogStream",
                "logs:PutLogEvents",
                "s3:ListBucket",
                "s3:GetObject",
              ],
              resources: ["*"],
            }),
          ],
        }),
      },
    });

    const buildspec = codebuild.BuildSpec.fromObject({
      version: "0.2",
      phases: {
        install: {
          commands: [
            'echo "Updating system packages..."',
            "apt-get update",
            'echo "Installing tar, pigz, awscli, virtualenv, python3-pip, and python3-dev..."',
            "apt-get install -y tar pigz awscli virtualenv python3-pip python3-dev",
            'echo "Updating pip..."',
            "pip3 install --upgrade pip",
          ],
        },
        pre_build: {
          commands: [
            'echo "Downloading build code from S3..."',
            "aws s3 cp s3://$BUILD_BUCKET/build-script ./build --recursive",
            'echo "Downloading model from S3..."',
            "aws s3 cp s3://$BUILD_BUCKET/model-code ./model --recursive",
            "ls -al",
            "ls -al ./build",
            "ls -al ./model",
            "COMMIT_HASH=$(echo $CODEBUILD_RESOLVED_SOURCE_VERSION | cut -c 1-7)",
            "IMAGE_TAG=${COMMIT_HASH:=latest}",
          ],
        },
        build: {
          commands: [
            'echo "Installing Python requirements..."',
            "pip3 install -r build/requirements.txt --upgrade",
            'echo "Running script.py..."',
            "python3 build/script.py",
          ],
        },
      },
    });

    // CodeBuild project
    const codeBuildProject = new codebuild.Project(this, "CodeBuildProject", {
      buildSpec: buildspec,
      role: codeBuildRole,
      environment: {
        buildImage: codebuild.LinuxBuildImage.STANDARD_7_0,
        privileged: true,
        computeType: codeBuildComputeType ?? codebuild.ComputeType.LARGE,
      },
      environmentVariables: {
        MODEL_ID: {
          value: modelId,
        },
        BUILD_BUCKET: {
          value: buildBucket.bucketName,
        },
        HF_HUB_ENABLE_HF_TRANSFER: {
          value: "1",
        },
        HF_HUB_DISABLE_PROGRESS_BARS: {
          value: "1",
        },
        HF_HUB_DISABLE_TELEMETRY: {
          value: "1",
        },
      },
    });

    if (codeFolder && deployment) {
      codeBuildProject.node.addDependency(deployment);
    }

    buildBucket.grantReadWrite(codeBuildProject.grantPrincipal);

    // custom resource lamdba handlers
    const onEventHandler = new lambda.Function(this, "OnEventHandler", {
      description: "Manages HuggingFace model build requests",
      runtime: lambda.Runtime.PYTHON_3_12,
      architecture: lambda.Architecture.ARM_64,
      loggingFormat: lambda.LoggingFormat.JSON,
      logGroup: new logs.LogGroup(
        this,
        "HuggingFaceModelOnEventHandlerLogGroup",
        {
          retention: props.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY
        }
      ),
      code: lambda.Code.fromAsset(path.join(__dirname, "./build-function")),
      handler: "index.on_event",
    });

    // grant the lambda role permissions to start the build
    onEventHandler.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["codebuild:StartBuild"],
        resources: [codeBuildProject.projectArn],
      })
    );

    // custom resource lamdba handlers
    const isCompleteHandler = new lambda.Function(this, "IsCompleteHandler", {
      description: "Checks the completion of an HuggingFace build request",
      runtime: lambda.Runtime.PYTHON_3_12,
      architecture: lambda.Architecture.ARM_64,
      loggingFormat: lambda.LoggingFormat.JSON,
      logGroup: new logs.LogGroup(
        this,
        "HuggingFaceModelIsCompleteHandlerLogGroup",
        {
          retention: props.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY
        }
      ),
      code: lambda.Code.fromAsset(path.join(__dirname, "./build-function")),
      handler: "index.is_complete",
    });

    // grant the lambda role permissions to BatchGetBuilds
    isCompleteHandler.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["codebuild:BatchGetBuilds"],
        resources: [codeBuildProject.projectArn],
      })
    );

    // create a custom resource to start build and wait for it to complete
    const provider = new cr.Provider(this, "Provider", {
      onEventHandler: onEventHandler,
      isCompleteHandler: isCompleteHandler,
      queryInterval: cdk.Duration.seconds(30),
      totalTimeout: cdk.Duration.minutes(120),
    });
    provider.node.addDependency(codeBuildProject);

    // run the custom resource to start the build
    const build = new cdk.CustomResource(this, "Build", {
      removalPolicy: cdk.RemovalPolicy.DESTROY,
      serviceToken: provider.serviceToken,
      properties: {
        ProjectName: codeBuildProject.projectName,
      },
    });

    const executionRole = new iam.Role(this, "SageMakerExecutionRole", {
      assumedBy: new iam.ServicePrincipal("sagemaker.amazonaws.com"),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName("AmazonSageMakerFullAccess"),
      ],
    });

    buildBucket.grantRead(executionRole);

    const containerImage =
      container || ContainerImages.HF_PYTORCH_INFERENCE_LATEST;
    const imageMapping = new ImageRepositoryMapping(
      scope,
      "CustomScriptModelMapping",
      { region }
    );
    const image = `${imageMapping.account}.dkr.ecr.${region}.amazonaws.com/${containerImage}`;

    const model = new sagemaker.CfnModel(this, "Model", {
      executionRoleArn: executionRole.roleArn,
      primaryContainer: {
        image,
        modelDataUrl: `s3://${buildBucket.bucketName}/out/model.tar.gz`,
        mode: "SingleModel",
        environment: {
          SAGEMAKER_CONTAINER_LOG_LEVEL: "20",
          SAGEMAKER_REGION: region,
          ...env,
        },
      },
      /*       vpcConfig: {
        subnets: vpc.selectSubnets({
          subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS,
        }).subnetIds,
        securityGroupIds: [vpc.vpcDefaultSecurityGroup],
      }, */
    });
    model.node.addDependency(build);

    let endpoint: sagemaker.CfnEndpoint;
    if (props.inferenceComponentName) {
      const endpointConfig = new sagemaker.CfnEndpointConfig(this, "EndpointConfig", {
        endpointConfigName: `inference-component-endpoint-config`,
        executionRoleArn: executionRole.roleArn,
        productionVariants: [
          {
            variantName: "AllTraffic",
            // modelName: model.getAtt("ModelName").toString(),
            instanceType: instanceType,
            initialInstanceCount: 1,
            modelDataDownloadTimeoutInSeconds: 3600,
            containerStartupHealthCheckTimeoutInSeconds: 3600,
            managedInstanceScaling: {
              status: "ENABLED",
              minInstanceCount: 0, // Scale to zero 허용
              maxInstanceCount: 1,
            },
            routingConfig: {
              routingStrategy: "LEAST_OUTSTANDING_REQUESTS"
            },
          }
        ]
      });

      endpoint = new sagemaker.CfnEndpoint(this, "InferenceComponentEndpoint", {
        endpointName: "InferenceComponentEndpoint",
        endpointConfigName: endpointConfig.getAtt("EndpointConfigName").toString()
      });

      const inferenceComponent = new sagemaker.CfnInferenceComponent(this, "InferenceComponent", {
        inferenceComponentName: props.inferenceComponentName,
        endpointName: endpoint.attrEndpointName,
        variantName: "AllTraffic",
        specification: {
          modelName: model.getAtt("ModelName").toString(),
          computeResourceRequirements: {
            numberOfAcceleratorDevicesRequired: 1,
            // numberOfCpuCoresRequired: 2,
            minMemoryRequiredInMb: 1024,
          },
        },
        runtimeConfig: {
          copyCount: 1,
          desiredCopyCount: 1,
        },
      });
      inferenceComponent.node.addDependency(endpoint);

      const scalableTarget = new applicationautoscaling.ScalableTarget(this, "ScalableTarget", {
        serviceNamespace: applicationautoscaling.ServiceNamespace.SAGEMAKER,
        resourceId: `inference-component/${props.inferenceComponentName}`,
        scalableDimension: "sagemaker:inference-component:DesiredCopyCount",
        minCapacity: 0, // Scale to zero 허용
        maxCapacity: 1,
      });
      scalableTarget.node.addDependency(inferenceComponent);

      const stepScalingPolicy = new applicationautoscaling.CfnScalingPolicy(this, "StepScalingPolicy", {
        policyName: "step-scaling-policy",
        policyType: "StepScaling",
        serviceNamespace: applicationautoscaling.ServiceNamespace.SAGEMAKER,
        resourceId: `inference-component/${props.inferenceComponentName}`,
        scalableDimension: "sagemaker:inference-component:DesiredCopyCount",
        stepScalingPolicyConfiguration: {
          adjustmentType: "ChangeInCapacity",
          metricAggregationType: "Maximum",
          cooldown: 60,
          stepAdjustments: [{
            metricIntervalLowerBound: 0,
            scalingAdjustment: 1,
          }],
        },
      });
      stepScalingPolicy.node.addDependency(scalableTarget);

      new applicationautoscaling.CfnScalingPolicy(this, "TargetTrackingPolicy", {
        policyName: "target-tracking-policy",
        policyType: "TargetTrackingScaling",
        serviceNamespace: applicationautoscaling.ServiceNamespace.SAGEMAKER,
        resourceId: `inference-component/${props.inferenceComponentName}`,
        scalableDimension: "sagemaker:inference-component:DesiredCopyCount",
        targetTrackingScalingPolicyConfiguration: {
          predefinedMetricSpecification: {
            predefinedMetricType: "SageMakerInferenceComponentInvocationsPerCopy",
          },
          targetValue: 1,
          scaleInCooldown: 300,
          scaleOutCooldown: 300,
        },
      }).node.addDependency(scalableTarget);

      new cloudwatch.CfnAlarm(this, 'StepScalingAlarm', {
        alarmName: 'sagemaker-scale-out-alarm',
        alarmDescription: 'Alarm when inference component invoked that has 0 instances',
        comparisonOperator: 'GreaterThanThreshold',
        evaluationPeriods: 1,
        datapointsToAlarm: 1,
        metricName: 'NoCapacityInvocationFailures',
        namespace: 'AWS/SageMaker',
        dimensions: [{
          name: 'InferenceComponentName',
          value: props.inferenceComponentName
        }],
        statistic: 'Sum',
        period: 60,
        threshold: 1,
        // alarmActions: [stepScalingPolicy.ref]
        alarmActions: [cdk.Fn.ref(stepScalingPolicy.logicalId)],
      }).node.addDependency(stepScalingPolicy);
    } else {
      const endpointConfig = new sagemaker.CfnEndpointConfig(
        this,
        "EndpointConfig",
        {
          kmsKeyId:
            props.kmsKey && props.enableEndpointKMSEncryption
              ? props.kmsKey.keyId
              : undefined,
          productionVariants: [
            {
              instanceType,
              initialVariantWeight: 1,
              initialInstanceCount: 1,
              variantName: "AllTraffic",
              modelName: model.getAtt("ModelName").toString(),
              containerStartupHealthCheckTimeoutInSeconds: 900,
            },
          ],
        }
      );
      endpointConfig.addDependency(model);

      new cdk.CfnOutput(this, "SageMakerRagModelsEndpointConfigOutput", {
        key: "SageMakerRagModelsEndpointConfigName",
        value: endpointConfig.attrEndpointConfigName,
      });

      endpoint = new sagemaker.CfnEndpoint(this, "Endpoint", {
        endpointConfigName: endpointConfig
          .getAtt("EndpointConfigName")
          .toString(),
      });
      endpoint.addDependency(endpointConfig);

      //////////////////////////////// 커스텀 모델 엔드포인트 비용 관리 //////////////////////////////////////
      // Very risky experimental feature! So, just disabled it for now.
      if (false) {
        // Lambda 함수 (Endpoint 삭제용)
        const deleteEndpointFunction = new lambda.Function(this, 'DeleteEndpointFunction', {
          functionName: 'DeleteSageMakerEndpointFunction',
          runtime: lambda.Runtime.PYTHON_3_12,
          handler: 'index.handler',
          code: lambda.Code.fromInline(`
  import boto3
  def handler(event, context):
      client = boto3.client('sagemaker')
      endpoint_name = '${endpoint.attrEndpointName}'
      endpoint_config_name = '${endpointConfig.attrEndpointConfigName}'
      
      try:
          # Endpoint 삭제
          client.delete_endpoint(EndpointName=endpoint_name)
          print(f"Deleted endpoint: {endpoint_name}")
      except Exception as e:
          print(f"Error: {str(e)}")
    `),
          timeout: cdk.Duration.minutes(15),
          memorySize: 1024,
        });

        // Lambda 함수 (Endpoint 생성용)
        const createEndpointFunction = new lambda.Function(this, 'CreateEndpointFunction', {
          functionName: 'CreateSageMakerEndpointFunction',
          runtime: lambda.Runtime.PYTHON_3_12,
          handler: 'index.handler',
          code: lambda.Code.fromInline(`
  import boto3
  def handler(event, context):
      client = boto3.client('sagemaker')
      endpoint_config_name = '${endpointConfig.attrEndpointConfigName}'
      endpoint_name = '${endpoint.attrEndpointName}'
      model_name = '${model.getAtt('ModelName')}'
      
      try:
          # Endpoint 생성
          client.create_endpoint(
              EndpointName=endpoint_name,
              EndpointConfigName=endpoint_config_name
          )
          print(f"Created endpoint: {endpoint_name}")
          
      except Exception as e:
          print(f"Error: {str(e)}")
    `),
          timeout: cdk.Duration.minutes(15),
          memorySize: 1024,
        });

        // Lambda 함수에 필요한 IAM 권한 추가
        deleteEndpointFunction.addToRolePolicy(
          new iam.PolicyStatement({
            actions: [
              'sagemaker:DeleteEndpoint'
            ],
            resources: [
              endpoint.ref,
            ],
          })
        );

        createEndpointFunction.addToRolePolicy(
          new iam.PolicyStatement({
            actions: [
              'sagemaker:CreateEndpoint'
            ],
            resources: [
              "*"
            ],
          })
        );

        // EventBridge 규칙 - 저녁 7시에 엔드포인트 삭제
        // UTC 10:00 = KST 19:00
        new events.Rule(this, 'DeleteEndpointRule', {
          ruleName: 'DeleteSageMakerEndpointRule',
          schedule: events.Schedule.cron({
            hour: '10',
            minute: '0',
          }),
          targets: [new targets.LambdaFunction(deleteEndpointFunction)],
        });

        // EventBridge 규칙 - 오전 8시에 엔드포인트 생성
        // UTC 23:00 (전날) = KST 08:00
        new events.Rule(this, 'CreateEndpointRule', {
          ruleName: 'CreateSageMakerEndpointRule',
          schedule: events.Schedule.cron({
            hour: '23',
            minute: '0',
          }),
          targets: [new targets.LambdaFunction(createEndpointFunction)],
        });
      }
    }

    this.model = model;
    this.endpoint = endpoint;

    /**
     * CDK NAG suppression
     */
    NagSuppressions.addResourceSuppressions(codeBuildRole, [
      {
        id: "AwsSolutions-IAM5",
        reason:
          "Access to all log groups required for CloudWatch log group creation.",
      },
    ]);
    NagSuppressions.addResourceSuppressions(codeBuildProject, [
      {
        id: "AwsSolutions-CB4",
        reason:
          "Build is only ran as part of stack creation and does not contain external data.",
      },
      {
        id: "AwsSolutions-CB3",
        reason:
          "Privileged mode is required as build project is used to build Docker images.",
      },
    ]);
    NagSuppressions.addResourceSuppressions(executionRole, [
      {
        id: "AwsSolutions-IAM4",
        reason:
          "Gives user ability to deploy and delete endpoints from the UI.",
      },
      {
        id: "AwsSolutions-IAM5",
        reason:
          "Gives user ability to deploy and delete endpoints from the UI.",
      },
    ]);
    NagSuppressions.addResourceSuppressions(logsBucket, [
      {
        id: "AwsSolutions-S1",
        reason: "Logging bucket does not require it's own access logs.",
      },
    ]);
  }
}
