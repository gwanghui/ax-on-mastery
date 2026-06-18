import * as cdk from "aws-cdk-lib";
import * as apigateway from "aws-cdk-lib/aws-apigateway";
import * as cognito from "aws-cdk-lib/aws-cognito";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as iam from "aws-cdk-lib/aws-iam";
import * as kms from "aws-cdk-lib/aws-kms";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as logs from "aws-cdk-lib/aws-logs";
import { NagSuppressions } from "cdk-nag";
import { Construct } from "constructs";
import * as path from "path";
import { Shared } from "../shared";
import { SystemConfig } from "../shared/types";

/**
 * AgentTokenConstruct Props
 *
 * Agent 구독자에게 JWT 액세스 토큰을 발급/해지하고,
 * 외부 agent가 로컬 JWKS 검증으로 사용할 수 있도록 공개키를 공표한다.
 */
export interface AgentTokenConstructProps {
  readonly shared: Shared;
  readonly config: SystemConfig;
  /** Cognito User Pool — /oauth/token, /oauth/revoke authorizer */
  readonly userPool: cognito.IUserPool;
  /** 기존 AgentSubscriptionsTable — 발급 시 ACTIVE 구독 확인 + activeJtis 업데이트 */
  readonly subscriptionsTable: dynamodb.ITable;
  /** Token 수명(초) — 기본 900s(15분). MVP는 refresh 없음. */
  readonly tokenTtlSeconds?: number;
}

/**
 * Agent Subscription Token Construct
 *
 * 리소스 요약:
 * - KMS asymmetric key (ECC_NIST_P256) — ES256 JWT 서명
 * - DynamoDB AgentTokenDenylistTable (jti PK, TTL=exp)
 * - Lambda ×3: token-issuer, token-revoke, token-jwks
 * - REST API Gateway:
 *     POST /oauth/token     (Cognito authorizer)
 *     POST /oauth/revoke    (Cognito authorizer)
 *     GET  /.well-known/jwks.json  (무인증, 캐싱)
 *
 * 참고 표준: RFC 6749, 6750, 7009, 7517, 7519, 8725
 */
export class AgentTokenConstruct extends Construct {
  public readonly denylistTable: dynamodb.Table;
  public readonly signingKey: kms.Key;
  public readonly tokenApi: apigateway.RestApi;
  public readonly issuerUrl: string;
  public readonly tokenEndpoint: string;
  public readonly revocationEndpoint: string;
  public readonly jwksUri: string;
  public readonly tokenIssuerFunction: lambda.Function;
  public readonly tokenRevokeFunction: lambda.Function;
  public readonly tokenJwksFunction: lambda.Function;

  constructor(scope: Construct, id: string, props: AgentTokenConstructProps) {
    super(scope, id);

    const tokenTtl = props.tokenTtlSeconds ?? 900;
    const retainOnDelete = props.config.retainOnDelete === true;

    // ========================================================================
    // KMS asymmetric key — ES256 서명 전용
    // ========================================================================
    // ECC_NIST_P256: ES256 JWT 표준에 대응. 서명 크기 64B로 RSA_2048(256B) 대비 작음.
    const signingKey = new kms.Key(this, "SigningKey", {
      description: "Agent subscription JWT signing key (ES256, RFC 7519)",
      keySpec: kms.KeySpec.ECC_NIST_P256,
      keyUsage: kms.KeyUsage.SIGN_VERIFY,
      enableKeyRotation: false, // asymmetric 키는 자동 rotation 미지원
      removalPolicy: retainOnDelete
        ? cdk.RemovalPolicy.RETAIN
        : cdk.RemovalPolicy.DESTROY,
    });
    this.signingKey = signingKey;

    // kid는 KMS KeyId + 버전 suffix로 구성 — rotation 확장성 확보
    // 런타임에 KMS_KEY_ID env로 실제 값을 참조하므로 여기선 placeholder만 사용
    const kidSuffix = "-v1";

    // ========================================================================
    // DynamoDB Denylist Table — jti PK, TTL=expiresAt
    // ========================================================================
    const denylistTable = new dynamodb.Table(this, "DenylistTable", {
      partitionKey: { name: "jti", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      timeToLiveAttribute: "expiresAt",
      removalPolicy: retainOnDelete
        ? cdk.RemovalPolicy.RETAIN
        : cdk.RemovalPolicy.DESTROY,
    });
    this.denylistTable = denylistTable;

    // ========================================================================
    // Lambda: token-issuer
    // ========================================================================
    // issuer URL은 Lambda가 event.requestContext에서 재구성 (circular dependency 회피).
    // CfnOutput/SSM Parameter에는 CDK가 계산한 URL을 그대로 기록해도 문제 없음.
    const tokenIssuerFn = new lambda.Function(this, "TokenIssuerFunction", {
      runtime: props.shared.pythonRuntime,
      handler: "index.handler",
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/token-issuer")
      ),
      architecture: props.shared.lambdaArchitecture,
      timeout: cdk.Duration.seconds(10),
      memorySize: 256,
      logGroup: new logs.LogGroup(this, "TokenIssuerLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy: retainOnDelete
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      }),
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        KMS_KEY_ID: signingKey.keyId,
        KMS_KEY_KID: `${signingKey.keyId}${kidSuffix}`,
        SUBSCRIPTIONS_TABLE_NAME: props.subscriptionsTable.tableName,
        TOKEN_TTL_SECONDS: tokenTtl.toString(),
        // ISSUER env는 의도적으로 주입하지 않음 — circular dependency 회피.
        // Lambda는 event.requestContext.domainName + stage로 런타임에 재구성.
      },
    });
    this.tokenIssuerFunction = tokenIssuerFn;

    // 권한: 서명용 KMS Sign + 구독 테이블 Read/Update
    signingKey.grant(tokenIssuerFn, "kms:Sign");
    props.subscriptionsTable.grantReadData(tokenIssuerFn);
    // activeJtis append & lastTokenIssuedAt 갱신을 위해 write도 필요
    props.subscriptionsTable.grantWriteData(tokenIssuerFn);

    // ========================================================================
    // Lambda: token-revoke
    // ========================================================================
    const tokenRevokeFn = new lambda.Function(this, "TokenRevokeFunction", {
      runtime: props.shared.pythonRuntime,
      handler: "index.handler",
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/token-revoke")
      ),
      architecture: props.shared.lambdaArchitecture,
      timeout: cdk.Duration.seconds(10),
      memorySize: 256,
      logGroup: new logs.LogGroup(this, "TokenRevokeLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy: retainOnDelete
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      }),
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        DENYLIST_TABLE_NAME: denylistTable.tableName,
      },
    });
    this.tokenRevokeFunction = tokenRevokeFn;
    denylistTable.grantWriteData(tokenRevokeFn);

    // ========================================================================
    // Lambda: token-jwks (공개 엔드포인트)
    // ========================================================================
    const tokenJwksFn = new lambda.Function(this, "TokenJwksFunction", {
      runtime: props.shared.pythonRuntime,
      handler: "index.handler",
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/token-jwks")
      ),
      architecture: props.shared.lambdaArchitecture,
      timeout: cdk.Duration.seconds(5),
      memorySize: 256,
      logGroup: new logs.LogGroup(this, "TokenJwksLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy: retainOnDelete
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      }),
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        KMS_KEY_ID: signingKey.keyId,
        KMS_KEY_KID: `${signingKey.keyId}${kidSuffix}`,
      },
    });
    this.tokenJwksFunction = tokenJwksFn;
    signingKey.grant(tokenJwksFn, "kms:GetPublicKey");

    // ========================================================================
    // REST API Gateway — OAuth 2.0 엔드포인트 3종
    // ========================================================================
    const api = new apigateway.RestApi(this, "TokenApi", {
      restApiName: "AgentSubscriptionTokenApi",
      description: "OAuth 2.0 token endpoints for agent subscription (RFC 6749/7009/7517)",
      deployOptions: {
        stageName: "v1",
        throttlingRateLimit: 50,
        throttlingBurstLimit: 100,
        loggingLevel: apigateway.MethodLoggingLevel.INFO,
        dataTraceEnabled: false, // 토큰 본문 로깅 방지
        metricsEnabled: true,
      },
      defaultCorsPreflightOptions: {
        allowOrigins: apigateway.Cors.ALL_ORIGINS,
        allowMethods: ["GET", "POST", "OPTIONS"],
        allowHeaders: ["Content-Type", "Authorization"],
      },
      cloudWatchRole: true,
    });
    this.tokenApi = api;

    // Cognito User Pool Authorizer — /oauth/token, /oauth/revoke
    const authorizer = new apigateway.CognitoUserPoolsAuthorizer(this, "CognitoAuthz", {
      cognitoUserPools: [props.userPool],
      authorizerName: "AgentTokenCognitoAuthz",
    });

    // ---- /oauth/token ----
    const oauth = api.root.addResource("oauth");
    const tokenRes = oauth.addResource("token");
    tokenRes.addMethod(
      "POST",
      new apigateway.LambdaIntegration(tokenIssuerFn, { proxy: true }),
      {
        authorizer,
        authorizationType: apigateway.AuthorizationType.COGNITO,
      }
    );

    // ---- /oauth/revoke ----
    const revokeRes = oauth.addResource("revoke");
    revokeRes.addMethod(
      "POST",
      new apigateway.LambdaIntegration(tokenRevokeFn, { proxy: true }),
      {
        authorizer,
        authorizationType: apigateway.AuthorizationType.COGNITO,
      }
    );

    // ---- /.well-known/jwks.json (무인증, 캐시) ----
    const wellKnown = api.root.addResource(".well-known");
    const jwks = wellKnown.addResource("jwks.json");
    jwks.addMethod(
      "GET",
      new apigateway.LambdaIntegration(tokenJwksFn, { proxy: true }),
      {
        authorizationType: apigateway.AuthorizationType.NONE,
      }
    );

    // URL 확정. Issuer URL은 Lambda 런타임에 event.requestContext.domainName에서
    // 재구성된다 (circular dependency 회피 — CfnOutput과 SSM에는 여전히 기록).
    this.tokenEndpoint = api.urlForPath("/oauth/token");
    this.revocationEndpoint = api.urlForPath("/oauth/revoke");
    this.jwksUri = api.urlForPath("/.well-known/jwks.json");
    // iss 클레임용 issuer URL. api.url은 stage URL. CfnOutput/SSM Parameter 용도로만 사용.
    // → Lambda의 환경변수로는 주입하지 않음 (순환 의존 방지).
    this.issuerUrl = api.url;

    // ========================================================================
    // CDK-nag 예외 — Agent Token 전용 리소스
    // ========================================================================
    NagSuppressions.addResourceSuppressions(
      api,
      [
        {
          id: "AwsSolutions-APIG1",
          reason: "Access logging은 Lambda 핸들러에서 구조화된 JSON으로 CloudWatch에 기록 (토큰 본문 차단 목적)",
        },
        {
          id: "AwsSolutions-APIG2",
          reason: "Request validation은 Lambda 핸들러에서 RFC 6749 표준 준수로 수행",
        },
        {
          id: "AwsSolutions-APIG3",
          reason: "WAF는 공개 엔드포인트(JWKS)와 상충. 필요 시 Phase 2에서 usage plan 강화",
        },
        {
          id: "AwsSolutions-APIG4",
          reason: "/.well-known/jwks.json은 RFC 7517에 따라 공개 무인증 엔드포인트",
        },
        {
          id: "AwsSolutions-APIG6",
          reason: "메서드별 CloudWatch 로그는 stage 레벨에서 설정 (dataTrace는 토큰 본문 유출 방지를 위해 OFF)",
        },
        {
          id: "AwsSolutions-COG4",
          reason: "/.well-known/jwks.json은 인증이 없는 공개 엔드포인트 (RFC 7517)",
        },
        {
          id: "AwsSolutions-IAM4",
          reason: "API Gateway의 CloudWatchRole은 AWS managed policy AmazonAPIGatewayPushToCloudWatchLogs를 요구 (AWS 기본 동작)",
          appliesTo: [
            "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AmazonAPIGatewayPushToCloudWatchLogs",
          ],
        },
      ],
      true
    );

    NagSuppressions.addResourceSuppressions(
      [tokenIssuerFn, tokenRevokeFn, tokenJwksFn],
      [
        {
          id: "AwsSolutions-IAM4",
          reason: "Lambda basic execution role은 CloudWatch Logs에 필요",
        },
        {
          id: "AwsSolutions-IAM5",
          reason: "DynamoDB index path wildcard는 GSI 접근에 필요",
        },
        {
          id: "AwsSolutions-L1",
          reason: "공통 Python 런타임 일관성 유지 (Shared construct)",
        },
      ],
      true
    );
  }
}
