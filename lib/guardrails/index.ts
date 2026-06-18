import * as cdk from "aws-cdk-lib";
import * as iam from "aws-cdk-lib/aws-iam";
import * as ecr from "aws-cdk-lib/aws-ecr";
import * as ecr_assets from "aws-cdk-lib/aws-ecr-assets";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as logs from "aws-cdk-lib/aws-logs";
import { Construct } from "constructs";
import * as path from "path";
import * as fs from "fs";
import { Shared } from "../shared";
import { SystemConfig } from "../shared/types";
import { RemovalPolicy } from "aws-cdk-lib";
import { NagSuppressions } from "cdk-nag";
import * as packageJson from "../../package.json";

export interface GuardrailsProps {
  readonly config: SystemConfig;
  readonly shared: Shared;
}

export class Guardrails extends Construct {
  readonly guardrailsLambdaFunction: lambda.Function;
  readonly guardrailsLambdaFunctionAlias: lambda.Alias;

  constructor(scope: Construct, id: string, props: GuardrailsProps) {
    super(scope, id);

    if (props.config.internalGuardrails?.enabled) {
      // 임시 빌드 디렉토리 생성
      const buildDir = path.join(__dirname, "./.build");

      // 빌드 디렉토리 정리 및 생성
      if (fs.existsSync(buildDir)) {
        fs.rmSync(buildDir, { recursive: true, force: true });
      }
      fs.mkdirSync(buildDir, { recursive: true });

      // genai_core 모듈 복사
      const genaiCorePath = path.join(__dirname, "../shared/layers/python-sdk/python/genai_core");
      const destGenaiCorePath = path.join(buildDir, "genai_core")
      fs.cpSync(genaiCorePath, destGenaiCorePath, { recursive: true });

      // "functions" 디렉토리 내용 복사
      const functionsPath = path.join(__dirname, "./functions");
      const destFunctionsPath = path.join(buildDir, "functions");
      fs.cpSync(functionsPath, destFunctionsPath, { recursive: true });

      // Docker image asset 생성
      const guardrailsImage = new ecr_assets.DockerImageAsset(this, "GuardrailsImage", {
        directory: buildDir,
        file: "functions/Dockerfile.guardrails",
        // buildArgs: {
        //   GUARDRAILS_AI_TOKEN: "RESERVED"
        // },
        platform: ecr_assets.Platform.LINUX_AMD64
      });

      // Container 이미지 기반 Lambda 함수 생성
      const guardrailsFunction = new lambda.DockerImageFunction(
        this,
        "GuardrailsFunction",
        {
          vpc: props.shared.vpc,
          code: lambda.DockerImageCode.fromEcr(guardrailsImage.repository, {
            tagOrDigest: guardrailsImage.assetHash
          }),
          description: "Guardrails Lambda Function (Container)",
          // runtime: props.shared.pythonRuntime,
          architecture: props.shared.lambdaArchitecture,
          // handler: "index.lambda_handler",
          timeout: cdk.Duration.minutes(5),
          memorySize: 2048,
          logGroup: new logs.LogGroup(
            this,
            "GuardrailsFunctionLogGroup",
            {
              retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
              removalPolicy:
                props.config.retainOnDelete === true
                  ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
                  : cdk.RemovalPolicy.DESTROY
            }
          ),
          loggingFormat: lambda.LoggingFormat.JSON,
          environment: {
            ...props.shared.defaultEnvironmentVariables,
            GUARDRAILS_TABLE_NAME: "GUARDRAILS_TABLE_RESERVED",
            CONFIG_PARAMETER_NAME: props.shared.configParameter.parameterName,
            API_KEY_SECRET_NAME: props.shared.apiKeysSecret.secretName,
            API_KEYS_SECRETS_ARN: props.shared.apiKeysSecret.secretArn,
            // LANGSMITH_TRACING: "false",
            LANGSMITH_ENDPOINT: "https://api.smith.langchain.com",
            LANGSMITH_API_KEY_IN_SECRETS_MANAGER:
              "<Should be set in the AWS Secrets Manager>",
            // package.json의 name 속성을 사용
            LANGSMITH_PROJECT: packageJson.name,
            VERSION_ID: Date.now().toString(),
          },
        }
      );

      // Provisioned Concurrency 설정
      // 몇몇 가드레일은 NLP 모델을 호출하므로 콜드 스타트가 발생하면 지연이 클 수 있음
      // 이에 대응하기 위하여 Provisioned Concurrency 설정
      const guardrailsFunctionVersion = new lambda.Version(
        this,
        `GuardrailsFunctionVersion-${Date.now()}`,
        {
          lambda: guardrailsFunction,
          removalPolicy: cdk.RemovalPolicy.DESTROY,
          description: "Guardrails Function Version with Provisioned Concurrency",
        }
      );

      NagSuppressions.addResourceSuppressions(
        guardrailsFunction,
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "AWS managed policies required for Lambda execution and VPC access"
          },
          {
            id: "AwsSolutions-IAM5",
            reason: "Bedrock models require wildcard permissions as model ARNs are dynamic",
            appliesTo: ["Resource::*"]
          },
        ],
        true
      );

      const guardrailsFunctionAlias = new lambda.Alias(this, "GuardrailsFunctionAlias", {
        aliasName: "prod",
        version: guardrailsFunctionVersion,
        ...(props.config?.lambda?.provisionedConcurrencyGuardrailsLambda != null && props.config.lambda.provisionedConcurrencyGuardrailsLambda >= 1 &&
          {
            provisionedConcurrentExecutions: props.config.lambda.provisionedConcurrencyGuardrailsLambda,
          }
        )
      });

      // CDK 출력 - Lambda 함수 이름, ARN 및 Alias
      new cdk.CfnOutput(this, "GuardrailsLambdaFunctionName", {
        key: "GuardrailsLambdaFunctionName",
        value: guardrailsFunction.functionName,
        description: "Guardrails Lambda Function Name",
      });
      new cdk.CfnOutput(this, "GuardrailsLambdaFunctionArn", {
        key: "GuardrailsLambdaFunctionArn",
        value: guardrailsFunction.functionArn,
        description: "Guardrails Lambda Function ARN",
      });
      new cdk.CfnOutput(this, "GuardrailsLambdaFunctionAliasName", {
        key: "GuardrailsLambdaFunctionAliasName",
        value: guardrailsFunctionAlias.aliasName,
        description: "Guardrails Lambda Function Alias Name",
      });

      // 권한 부여
      // Guardrails AI 관련 권한

      guardrailsFunction.addToRolePolicy(
        new iam.PolicyStatement({
          actions: [
            "bedrock:InvokeModel",
            "bedrock:ApplyGuardrail",
            "bedrock:InvokeModelWithResponseStream",
          ],
          resources: ["*"],
        })
      );
      if (props.config.bedrock?.roleArn) {
        guardrailsFunction.addToRolePolicy(
          new iam.PolicyStatement({
            actions: ["sts:AssumeRole"],
            resources: [props.config.bedrock.roleArn],
          })
        );
      }

      NagSuppressions.addResourceSuppressionsByPath(
        cdk.Stack.of(this),
        [
          `/${
            cdk.Stack.of(this).stackName
          }/Guardrails/GuardrailsFunction/ServiceRole/DefaultPolicy/Resource`
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Bedrock InvokeModel requires wildcard as model ARNs are dynamic"
          },
        ]
      );

      // Config parameter (SSM) 권한
      props.shared.configParameter.grantRead(guardrailsFunction);
      // API Keys Secret 권한
      props.shared.apiKeysSecret.grantRead(guardrailsFunction);

      // ECR Repository에 대한 권한
      guardrailsImage.repository.grantPull(guardrailsFunction);

      this.guardrailsLambdaFunction = guardrailsFunction;
      this.guardrailsLambdaFunctionAlias = guardrailsFunctionAlias;
    }
  }
}
