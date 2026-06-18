import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import { SystemConfig } from "../../shared/types";
import { Shared } from "../../shared";
import { RagDynamoDBTables } from "../rag-dynamodb-tables";
import { OpenSearchVector } from "../opensearch-vector";
import * as batch from "aws-cdk-lib/aws-batch";
import * as ecs from "aws-cdk-lib/aws-ecs";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as s3 from "aws-cdk-lib/aws-s3";
import * as aws_ecr_assets from "aws-cdk-lib/aws-ecr-assets";
import * as iam from "aws-cdk-lib/aws-iam";
import * as rds from "aws-cdk-lib/aws-rds";
import * as sagemaker from "aws-cdk-lib/aws-sagemaker";
import { NagSuppressions } from "cdk-nag";
import { AURORA_DB_USERS } from "../aurora-pgvector";

export interface FileImportBatchJobProps {
  readonly config: SystemConfig;
  readonly shared: Shared;
  readonly uploadBucket: s3.Bucket;
  readonly processingBucket: s3.Bucket;
  readonly ragDynamoDBTables: RagDynamoDBTables;
  readonly auroraDatabase?: rds.DatabaseCluster;
  readonly sageMakerRagModelsEndpoint?: sagemaker.CfnEndpoint;
  readonly openSearchVector?: OpenSearchVector;
}

export class FileImportBatchJob extends Construct {
  public readonly fargateJobQueue: batch.JobQueue;
  public readonly gpuJobQueue: batch.JobQueue;
  public readonly fargateFileImportJob: batch.EcsJobDefinition;
  public readonly ragxGpuFileImportJob: batch.EcsJobDefinition;
  public readonly ragxCpuFileImportJob: batch.EcsJobDefinition;
  public readonly fileImportJobRole: iam.Role;

  constructor(scope: Construct, id: string, props: FileImportBatchJobProps) {
    super(scope, id);

    const fargateComputeEnvironment = new batch.FargateComputeEnvironment(
      this,
      "FargateComputeEnvironment",
      {
        vpc: props.shared.vpc,
        replaceComputeEnvironment: true,
        updateTimeout: cdk.Duration.minutes(30),
        updateToLatestImageVersion: true,
      }
    );

    // GPU 지원을 위한 EC2 컴퓨팅 환경 설정
    // 참고: 자원 가용성 확인
    // aws ec2 describe-instance-type-offerings --location-type availability-zone --filters Name=instance-type,Values="g5.2xlarge" --region "ap-northeast-2" --output table

    // GPU 컴퓨팅 환경용 Launch Template (루트 볼륨 크기 증가)
    // MinerU 실행 시 HuggingFace Hub에서 모델(~713MB)을 다운로드하므로 충분한 디스크 공간 필요
    const gpuLaunchTemplate = new ec2.LaunchTemplate(this, "BatchGpuLaunchTemplate", {
      blockDevices: [
        {
          deviceName: "/dev/xvda",  // ECS 최적화 AMI의 루트 디바이스
          volume: ec2.BlockDeviceVolume.ebs(100, {  // 30GB(기본값) → 100GB로 증가
            volumeType: ec2.EbsDeviceVolumeType.GP3,
            deleteOnTermination: true,
            encrypted: true,
          }),
        },
      ],
    });

    const gpuComputeEnvironment = new batch.ManagedEc2EcsComputeEnvironment(
      this,
      "GpuComputeEnvironment",
      {
        vpc: props.shared.vpc,
        instanceTypes: [ec2.InstanceType.of(ec2.InstanceClass.G5, ec2.InstanceSize.XLARGE2)],
        minvCpus: 0,  // 최소 vCPU 개수 (기본값: 0)
        maxvCpus: 256,  // 최대 vCPU 개수 (선택사항)
        replaceComputeEnvironment: true,
        updateTimeout: cdk.Duration.minutes(30),
        updateToLatestImageVersion: true,
        launchTemplate: gpuLaunchTemplate,
        images: [
          {
            // (2025-12-25) NVIDIA GPU 지원을 위한 ECS 최적화된 AMI 사용
            // TODO: 현재 ECS_AL2023_NVIDIA 이미지 타입이 CDK에서 지원 변경 중이므로, 향후 CDK 업데이트 시 변경 필요
            // 관련 CDK 이슈 트래커: https://github.com/aws/aws-cdk/pull/36161
            // Refer to: https://aws.amazon.com/ko/about-aws/whats-new/2025/03/amazon-ecs-gpu-optimized-ami-linux-2023/?nc1=h_ls
            imageType: batch.EcsMachineImageType.ECS_AL2_NVIDIA,
          },
        ],
      }
    );

    const fargateJobQueue = new batch.JobQueue(this, "FargateJobQueue", {
      computeEnvironments: [
        {
          computeEnvironment: fargateComputeEnvironment,
          order: 1,
        },
      ],
      priority: 1,
      jobQueueName: `${cdk.Stack.of(this).stackName}-FileImport-Fargate-JobQueue`,
    });
    // Fargate Job Queue의 Tags에 Environment=Fargate, Purpose=FileImport 추가
    cdk.Tags.of(fargateJobQueue).add("Environment", "Fargate");
    cdk.Tags.of(fargateJobQueue).add("Purpose", "FileImport");

    const gpuJobQueue = new batch.JobQueue(this, "GpuJobQueue", {
      computeEnvironments: [
        {
          computeEnvironment: gpuComputeEnvironment,
          order: 1,
        },
      ],
      priority: 1,
      jobQueueName: `${cdk.Stack.of(this).stackName}-FileImport-GPU-JobQueue`,
    });
    // GPU Job Queue의 Tags에 Environment=GPU, Purpose=FileImport 추가
    cdk.Tags.of(gpuJobQueue).add("Environment", "GPU");
    cdk.Tags.of(gpuJobQueue).add("Purpose", "FileImport");

    const fileImportJobRole = new iam.Role(this, "FileImportJobRole", {
      assumedBy: new iam.CompositePrincipal(
        new iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
        new iam.AccountPrincipal(cdk.Stack.of(this).account)
      ),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName(
          "service-role/AmazonECSTaskExecutionRolePolicy"
        ),
      ],
    });
    // (TODO) (2026-02-12) Workshop 환경에서 RAG-X 처리 시 Marketplace 에러 발생 원인 파악 (ap-northeast-2 -> us-west-2) -> 전체 권한 부여해서 테스트
    // (2026-02-12) "AdministratorAccess" 권한 부여 시 정상 동작 확인됨. 추후 최소 권한 정책으로 수정 필요.
    fileImportJobRole.addManagedPolicy(
      iam.ManagedPolicy.fromAwsManagedPolicyName(
        "AdministratorAccess"
      )
    );

    //// 여기까지 배치 작업 공통 요소 정의 끝.

    const fargateFileImportContainer = new batch.EcsFargateContainerDefinition(
      this,
      "FargateFileImportContainer",
      {
        // Possible values
        // https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_definition_parameters.html
        // (2025-02-25) Upsized to 8 vCPUs and 30 GiB of memory.
        // cpu: 2,
        // memory: cdk.Size.mebibytes(4096),
        cpu: 8,
        memory: cdk.Size.gibibytes(32),
        ephemeralStorageSize: cdk.Size.gibibytes(40),
        image: ecs.ContainerImage.fromAsset("lib/shared", {
          platform: aws_ecr_assets.Platform.LINUX_AMD64,
          file: "file-import-basic-parser-dockerfile",
        }),
        jobRole: fileImportJobRole,
        environment: {
          AWS_DEFAULT_REGION: cdk.Stack.of(this).region,
          CONFIG_PARAMETER_NAME: props.shared.configParameter.parameterName,
          API_KEYS_SECRETS_ARN: props.shared.apiKeysSecret.secretArn,
          AURORA_DB_USER: AURORA_DB_USERS.WRITE,
          AURORA_DB_HOST: props.auroraDatabase?.clusterEndpoint?.hostname ?? "",
          AURORA_DB_PORT: props.auroraDatabase?.clusterEndpoint?.port + "",
          PROCESSING_BUCKET_NAME: props.processingBucket.bucketName,
          WORKSPACES_TABLE_NAME:
            props.ragDynamoDBTables.workspacesTable.tableName,
          WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME:
            props.ragDynamoDBTables.workspacesByObjectTypeIndexName,
          DOCUMENTS_TABLE_NAME:
            props.ragDynamoDBTables.documentsTable.tableName ?? "",
          DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME:
            props.ragDynamoDBTables.documentsByCompoundKeyIndexName ?? "",
          SAGEMAKER_RAG_MODELS_ENDPOINT:
            props.sageMakerRagModelsEndpoint?.attrEndpointName ?? "",
          OPEN_SEARCH_COLLECTION_ENDPOINT:
            props.openSearchVector?.openSearchCollectionEndpoint ?? "",
          // (2025-05-25) KSH: 커스텀 로더 사용 시 청크 증강 여부 설정 (기본값: false)
          AUGMENT_CHUNKS: "false",
          // Metadata extraction batch processing configuration
          METADATA_EXTRACTION_ENABLE_BATCH: process.env.METADATA_EXTRACTION_ENABLE_BATCH ?? "true",
          METADATA_EXTRACTION_BATCH_LENGTH: process.env.METADATA_EXTRACTION_BATCH_LENGTH ?? "10",
          METADATA_EXTRACTION_MAX_WORKERS: process.env.METADATA_EXTRACTION_MAX_WORKERS ?? "10",
        },
      }
    );

    const fargateFileImportJob = new batch.EcsJobDefinition(this, "FargateFileImportJob", {
      container: fargateFileImportContainer,
      // (2025-02-25) Enlarged timeout to 600 minutes.
      // timeout: cdk.Duration.minutes(30),
      // jobDefinitionName: "FargateFileImportJobDefinition",
      timeout: cdk.Duration.minutes(600),
      retryAttempts: 3,
      retryStrategies: [
        batch.RetryStrategy.of(
          batch.Action.EXIT,
          batch.Reason.CANNOT_PULL_CONTAINER
        ),
        batch.RetryStrategy.of(
          batch.Action.EXIT,
          batch.Reason.custom({
            onExitCode: "137",
          })
        ),
      ],
    });

    ////
    // RAG-X + GPU 배치 작업 정의 시작
    ////
    const ragxGpuFileImportContainer = new batch.EcsEc2ContainerDefinition(
      this,
      "RagXGpuFileImportContainer",
      {
        cpu: 4,
        memory: cdk.Size.mebibytes(16384),
        gpu: 1,
        image: ecs.ContainerImage.fromAsset("lib/shared", {
          platform: aws_ecr_assets.Platform.LINUX_AMD64,
          file: "file-import-ragx-parser-dockerfile",
        }),
        jobRole: fileImportJobRole,
        environment: {
          AWS_DEFAULT_REGION: cdk.Stack.of(this).region,
          CONFIG_PARAMETER_NAME: props.shared.configParameter.parameterName,
          API_KEYS_SECRETS_ARN: props.shared.apiKeysSecret.secretArn,
          AURORA_DB_USER: AURORA_DB_USERS.WRITE,
          AURORA_DB_HOST: props.auroraDatabase?.clusterEndpoint?.hostname ?? "",
          AURORA_DB_PORT: props.auroraDatabase?.clusterEndpoint?.port + "",
          PROCESSING_BUCKET_NAME: props.processingBucket.bucketName,
          WORKSPACES_TABLE_NAME:
            props.ragDynamoDBTables.workspacesTable.tableName,
          WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME:
            props.ragDynamoDBTables.workspacesByObjectTypeIndexName,
          DOCUMENTS_TABLE_NAME:
            props.ragDynamoDBTables.documentsTable.tableName ?? "",
          DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME:
            props.ragDynamoDBTables.documentsByCompoundKeyIndexName ?? "",
          SAGEMAKER_RAG_MODELS_ENDPOINT:
            props.sageMakerRagModelsEndpoint?.attrEndpointName ?? "",
          OPEN_SEARCH_COLLECTION_ENDPOINT:
            props.openSearchVector?.openSearchCollectionEndpoint ?? "",
          AUGMENT_CHUNKS: "false",
          USE_GPU: "true",
          MINERU_DEVICE_MODE: "cuda",
          // Metadata extraction batch processing configuration
          METADATA_EXTRACTION_ENABLE_BATCH: process.env.METADATA_EXTRACTION_ENABLE_BATCH ?? "true",
          METADATA_EXTRACTION_BATCH_LENGTH: process.env.METADATA_EXTRACTION_BATCH_LENGTH ?? "10",
          METADATA_EXTRACTION_MAX_WORKERS: process.env.METADATA_EXTRACTION_MAX_WORKERS ?? "10",
        },
      }
    );

    const ragXGpuFileImportJob = new batch.EcsJobDefinition(
      this,
       "RagXGpuFileImportJob", {
        container: ragxGpuFileImportContainer,
        // jobDefinitionName: "GpuFileImportJobDefinition",
        timeout: cdk.Duration.minutes(600),
        retryAttempts: 3,
        retryStrategies: [
          batch.RetryStrategy.of(
            batch.Action.EXIT,
            batch.Reason.CANNOT_PULL_CONTAINER
          ),
          batch.RetryStrategy.of(
            batch.Action.EXIT,
            batch.Reason.custom({
              onExitCode: "137",
            })
          ),
        ],
      }
    );

    // 태그 추가
    cdk.Tags.of(ragXGpuFileImportJob).add("Purpose", "RAG-X");
    cdk.Tags.of(ragXGpuFileImportJob).add("Environment", "GPU");

    ////
    // RAG-X + CPU 배치 작업 정의 시작 - Fargate 호환 컨테이너로 GPU 이미지 재사용
    // GPU 이미지는 크기가 크지만 CPU 모드로도 실행 가능하므로 동일 이미지 사용
    ////
    const ragxCpuFileImportContainer = new batch.EcsFargateContainerDefinition(
      this,
      "RagXCpuFileImportContainer",
      {
        cpu: 8,
        memory: cdk.Size.gibibytes(32),
        ephemeralStorageSize: cdk.Size.gibibytes(40),
        image: ecs.ContainerImage.fromAsset("lib/shared", {
          platform: aws_ecr_assets.Platform.LINUX_AMD64,
          file: "file-import-ragx-parser-dockerfile",
        }),
        jobRole: fileImportJobRole,
        environment: {
          AWS_DEFAULT_REGION: cdk.Stack.of(this).region,
          CONFIG_PARAMETER_NAME: props.shared.configParameter.parameterName,
          API_KEYS_SECRETS_ARN: props.shared.apiKeysSecret.secretArn,
          AURORA_DB_USER: AURORA_DB_USERS.WRITE,
          AURORA_DB_HOST: props.auroraDatabase?.clusterEndpoint?.hostname ?? "",
          AURORA_DB_PORT: props.auroraDatabase?.clusterEndpoint?.port + "",
          PROCESSING_BUCKET_NAME: props.processingBucket.bucketName,
          WORKSPACES_TABLE_NAME:
            props.ragDynamoDBTables.workspacesTable.tableName,
          WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME:
            props.ragDynamoDBTables.workspacesByObjectTypeIndexName,
          DOCUMENTS_TABLE_NAME:
            props.ragDynamoDBTables.documentsTable.tableName ?? "",
          DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME:
            props.ragDynamoDBTables.documentsByCompoundKeyIndexName ?? "",
          SAGEMAKER_RAG_MODELS_ENDPOINT:
            props.sageMakerRagModelsEndpoint?.attrEndpointName ?? "",
          OPEN_SEARCH_COLLECTION_ENDPOINT:
            props.openSearchVector?.openSearchCollectionEndpoint ?? "",
          AUGMENT_CHUNKS: "false",
          USE_GPU: "false",
          MINERU_DEVICE_MODE: "cpu",
          // Metadata extraction batch processing configuration
          METADATA_EXTRACTION_ENABLE_BATCH: process.env.METADATA_EXTRACTION_ENABLE_BATCH ?? "true",
          METADATA_EXTRACTION_BATCH_LENGTH: process.env.METADATA_EXTRACTION_BATCH_LENGTH ?? "10",
          METADATA_EXTRACTION_MAX_WORKERS: process.env.METADATA_EXTRACTION_MAX_WORKERS ?? "10",
        },
      }
    );

    const ragxCpuFileImportJob = new batch.EcsJobDefinition(
      this,
      "RagXCpuFileImportJob",
      {
        container: ragxCpuFileImportContainer,
        timeout: cdk.Duration.minutes(600),
        retryAttempts: 3,
        retryStrategies: [
          batch.RetryStrategy.of(
            batch.Action.EXIT,
            batch.Reason.CANNOT_PULL_CONTAINER
          ),
          batch.RetryStrategy.of(
            batch.Action.EXIT,
            batch.Reason.custom({
              onExitCode: "137",
            })
          ),
        ],
      }
    );

    cdk.Tags.of(ragxCpuFileImportJob).add("Purpose", "RAG-X");
    cdk.Tags.of(ragxCpuFileImportJob).add("Environment", "CPU");

    props.uploadBucket.grantReadWrite(fileImportJobRole);
    props.processingBucket.grantReadWrite(fileImportJobRole);
    props.shared.configParameter.grantRead(fileImportJobRole);
    props.shared.apiKeysSecret.grantRead(fileImportJobRole);
    props.ragDynamoDBTables.workspacesTable.grantReadWriteData(
      fileImportJobRole
    );
    props.ragDynamoDBTables.documentsTable.grantReadWriteData(
      fileImportJobRole
    );

    if (props.auroraDatabase) {
      props.auroraDatabase.grantConnect(
        fileImportJobRole,
        AURORA_DB_USERS.WRITE
      );
      props.auroraDatabase.connections.allowDefaultPortFrom(fargateComputeEnvironment);
      props.auroraDatabase.connections.allowDefaultPortFrom(gpuComputeEnvironment);
    }

    if (props.openSearchVector) {
      fileImportJobRole.addToPolicy(
        new iam.PolicyStatement({
          actions: ["aoss:APIAccessAll"],
          resources: [props.openSearchVector.openSearchCollection.attrArn],
        })
      );

      props.openSearchVector.addToAccessPolicy(
        "file-import-job",
        [fileImportJobRole.roleArn],
        ["aoss:DescribeIndex", "aoss:ReadDocument", "aoss:WriteDocument"]
      );

      props.openSearchVector.createOpenSearchWorkspaceWorkflow.grantStartExecution(
        fileImportJobRole
      );
    }

    if (props.sageMakerRagModelsEndpoint) {
      fileImportJobRole.addToPolicy(
        new iam.PolicyStatement({
          actions: ["sagemaker:InvokeEndpoint"],
          resources: [props.sageMakerRagModelsEndpoint.ref],
        })
      );
    }

    if (props.config.bedrock?.enabled) {
      fileImportJobRole.addToPolicy(
        new iam.PolicyStatement({
          actions: [
            "bedrock:InvokeModel",
            "bedrock:InvokeModelWithResponseStream",
          ],
          resources: ["arn:aws:bedrock:*"],
        })
      );

      // AWS Marketplace permissions for Bedrock models (e.g., Cohere)
      fileImportJobRole.addToPolicy(
        new iam.PolicyStatement({
          actions: [
            "aws-marketplace:ViewSubscriptions",
            "aws-marketplace:Subscribe",
          ],
          resources: ["*"],
        })
      );

      if (props.config.bedrock?.roleArn) {
        fileImportJobRole.addToPolicy(
          new iam.PolicyStatement({
            actions: ["sts:AssumeRole"],
            resources: [props.config.bedrock.roleArn],
          })
        );
      }
    }

    this.fargateJobQueue = fargateJobQueue;
    this.gpuJobQueue = gpuJobQueue;
    this.fargateFileImportJob = fargateFileImportJob;
    this.ragxGpuFileImportJob = ragXGpuFileImportJob;
    this.ragxCpuFileImportJob = ragxCpuFileImportJob;
    this.fileImportJobRole = fileImportJobRole;

    /**
     * CDK NAG suppression
     */
    NagSuppressions.addResourceSuppressions(fileImportJobRole, [
      {
        id: "AwsSolutions-IAM4",
        reason: "Allow user freedom of model usage in Bedrock.",
      },
      {
        id: "AwsSolutions-IAM5",
        reason:
          "Access to all log groups required for CloudWatch log group creation.",
      },
      {
        id: "AwsSolutions-IAM5",
        reason: "S3 write access required for upload and processing buckets.",
      },
    ]);
  }
}
