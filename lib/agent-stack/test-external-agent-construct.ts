import * as cdk from "aws-cdk-lib";
import * as apigateway from "aws-cdk-lib/aws-apigateway";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as logs from "aws-cdk-lib/aws-logs";
import { NagSuppressions } from "cdk-nag";
import { Construct } from "constructs";
import * as path from "path";
import { Shared } from "../shared";
import { SystemConfig } from "../shared/types";

/**
 * TestExternalAgentConstructProps
 *
 * AX-ON-MASTERY의 JWT 구독 토큰 시스템(AgentTokenConstruct)을 E2E로 검증하기 위한
 * "외부 agent" 시뮬레이터. 실제 운영 agent가 아니라 회귀 테스트용.
 *
 * 노출 형태:
 *   - REST API Gateway (AuthType=NONE) — 조직 SCP가 Lambda Function URL public을
 *     차단하기 때문에 API Gateway로 우회. 기존 AgentTokenConstruct와 동일한 패턴.
 *   - GET  /health   → 200 (api-handler._check_agent_health 대응)
 *   - POST /invoke   → Authorization: Bearer JWT 검증 후 echo
 *
 * 접근 제어:
 *   API Gateway 자체는 무인증(AuthType=NONE)이지만, /invoke는 Lambda 내부에서
 *   JWT 서명(ES256) + iss 검증을 강제함. JWT 없거나 유효하지 않으면 401.
 */
export interface TestExternalAgentConstructProps {
  readonly shared: Shared;
  readonly config: SystemConfig;
  /** JWT iss 클레임 검증용 issuer URL (AgentTokenConstruct.issuerUrl) */
  readonly issuerUrl: string;
  /** JWKS 엔드포인트 URL (AgentTokenConstruct.jwksUri) */
  readonly jwksUri: string;
}

export class TestExternalAgentConstruct extends Construct {
  /** 외부 agent 호출용 공개 HTTPS URL (말미 슬래시 없음) */
  public readonly agentUrl: string;
  public readonly lambdaFunction: lambda.Function;

  constructor(scope: Construct, id: string, props: TestExternalAgentConstructProps) {
    super(scope, id);

    const retainOnDelete = props.config.retainOnDelete === true;

    // ========================================================================
    // Lambda — JWT 검증 echo
    // ========================================================================
    const fn = new lambda.Function(this, "Function", {
      runtime: props.shared.pythonRuntime,
      handler: "index.handler",
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/test-external-agent")
      ),
      architecture: props.shared.lambdaArchitecture,
      timeout: cdk.Duration.seconds(10),
      memorySize: 256,
      logGroup: new logs.LogGroup(this, "LogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy: retainOnDelete
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      }),
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        EXPECTED_ISSUER: props.issuerUrl,
        JWKS_URI: props.jwksUri,
      },
    });
    this.lambdaFunction = fn;

    // ========================================================================
    // REST API Gateway — public endpoint
    // ========================================================================
    const api = new apigateway.RestApi(this, "Api", {
      restApiName: "TestExternalAgentApi",
      description: "Test external agent simulator for JWT subscription E2E verification",
      deployOptions: {
        stageName: "v1",
        throttlingRateLimit: 10,
        throttlingBurstLimit: 20,
        loggingLevel: apigateway.MethodLoggingLevel.INFO,
        dataTraceEnabled: false, // JWT 본문 로깅 방지
        metricsEnabled: true,
      },
      defaultCorsPreflightOptions: {
        allowOrigins: apigateway.Cors.ALL_ORIGINS,
        allowMethods: ["GET", "POST", "OPTIONS"],
        allowHeaders: ["Content-Type", "Authorization"],
      },
      cloudWatchRole: true,
    });

    // Lambda proxy integration — Function URL과 동일한 event shape 자동 생성되지 않음.
    // API Gateway는 REST event를 쏘므로 Lambda handler가 양쪽 포맷을 호환해야 함.
    const integration = new apigateway.LambdaIntegration(fn, { proxy: true });

    const health = api.root.addResource("health");
    health.addMethod("GET", integration, {
      authorizationType: apigateway.AuthorizationType.NONE,
    });

    const invoke = api.root.addResource("invoke");
    invoke.addMethod("POST", integration, {
      authorizationType: apigateway.AuthorizationType.NONE,
    });

    this.agentUrl = api.url.replace(/\/$/, ""); // stage URL, 말미 '/' 제거

    // ========================================================================
    // cdk-nag 예외 — 테스트 시뮬레이터
    // ========================================================================
    NagSuppressions.addResourceSuppressions(
      api,
      [
        {
          id: "AwsSolutions-APIG1",
          reason: "Access logging은 stage metrics + Lambda structured log로 대체 (JWT 본문 차단)",
        },
        {
          id: "AwsSolutions-APIG2",
          reason: "Request validation은 Lambda 핸들러에서 수행 (JWT 구조 검증 포함)",
        },
        {
          id: "AwsSolutions-APIG3",
          reason: "테스트 시뮬레이터 — WAF는 과한 오버헤드",
        },
        {
          id: "AwsSolutions-APIG4",
          reason: "외부 agent는 JWT로 자체 접근 제어 수행 (Bearer Token)",
        },
        {
          id: "AwsSolutions-APIG6",
          reason: "method-level 로깅은 stage에서 일괄 설정",
        },
        {
          id: "AwsSolutions-COG4",
          reason: "외부 agent endpoint는 Cognito authorizer 대상이 아님 (production agent도 동일)",
        },
        {
          id: "AwsSolutions-IAM4",
          reason: "API Gateway의 CloudWatchRole은 AWS managed policy 요구 (AWS 기본 동작)",
          appliesTo: [
            "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AmazonAPIGatewayPushToCloudWatchLogs",
          ],
        },
      ],
      true
    );

    NagSuppressions.addResourceSuppressions(
      fn,
      [
        { id: "AwsSolutions-IAM4", reason: "Lambda basic execution role은 CloudWatch Logs에 필요" },
        { id: "AwsSolutions-L1", reason: "공용 Python 런타임 일관성 유지 (Shared construct)" },
      ],
      true
    );
  }
}
