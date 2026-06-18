import * as cdk from "aws-cdk-lib";
import { SystemConfig } from "../shared/types";
import * as cognito from "aws-cdk-lib/aws-cognito";
import { Construct } from "constructs";
import { NagSuppressions } from "cdk-nag";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as iam from "aws-cdk-lib/aws-iam";
import * as cr from "aws-cdk-lib/custom-resources";
import * as logs from "aws-cdk-lib/aws-logs";

export class Authentication extends Construct {
  public readonly userPool: cognito.UserPool;
  public readonly userPoolClient: cognito.UserPoolClient;
  public readonly cognitoDomain: cognito.UserPoolDomain;
  public readonly updateUserPoolClient: lambda.Function;
  public readonly customOidcProvider: cognito.UserPoolIdentityProviderOidc;
  public readonly customSamlProvider: cognito.UserPoolIdentityProviderSaml;

  constructor(scope: Construct, id: string, config: SystemConfig) {
    super(scope, id);

    // SMS/MFA를 위한 IAM Role 생성 (워크샵 스튜디오 환경을 위한 예약)
    // const smsRole = new iam.Role(this, "CognitoSMSRole", {
    //   assumedBy: new iam.ServicePrincipal("cognito-idp.amazonaws.com"),
    //   inlinePolicies: {
    //     CognitoSNSPolicy: new iam.PolicyDocument({
    //       statements: [
    //         new iam.PolicyStatement({
    //           actions: ["sns:Publish"],
    //           resources: ["*"],
    //         }),
    //       ],
    //     }),
    //   },
    // });

    const userPool = new cognito.UserPool(this, "UserPool", {
      // (2026-02-10) KSH: Disable self sign-up to prevent unauthorized access.
      selfSignUpEnabled: false,
      signInAliases: {
        email: true,
      },
      autoVerify: {
        email: true,
        // (2026-01-11) KSH: "sns:Publish" 권한이 있는 IAM Role 생성 후 "smsRole" 속성에 지정 필요 (현재 구현)
        // (2026-02-10) KSH: SMS 인증은 비활성화
        phone: false,
      },
      standardAttributes: {
        email: {
          required: true,
          mutable: true,
        },
        // 필요한 경우 다른 표준 속성 추가
      },
      // mfa: cognito.Mfa.OPTIONAL,
      mfa: cognito.Mfa.OFF,
      // smsRole: smsRole,
      // smsRoleExternalId: "cognito-sms-external-id",
      accountRecovery: cognito.AccountRecovery.EMAIL_ONLY,
      // (2025-04-12) 입과자 계정은 Cognito Plus Plan이 지원되지 않을 수도 있음
      // advancedSecurityMode: cognito.AdvancedSecurityMode.ENFORCED,
      // advancedSecurityMode: cognito.AdvancedSecurityMode.OFF,
      standardThreatProtectionMode:
        cognito.StandardThreatProtectionMode.NO_ENFORCEMENT,
      removalPolicy:
        config.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
    });
    new cdk.CfnOutput(this, "AuthenticationUserPoolId", {
      key: "AuthenticationUserPoolId",
      value: userPool.userPoolId,
    });

    // 위에서 cognito.AdvancedSecurityMode.ENFORCED -> cognito.AdvancedSecurityMode.OFF로 변경되면서 발생하는 Cfn Nagging 오류를 무시하기 위한 suppression
    NagSuppressions.addResourceSuppressions(userPool, [
      {
        id: "AwsSolutions-COG3",
        reason:
          "Advanced security features are not required for this development environment",
      },
    ]);

    new cognito.CfnUserPoolGroup(this, "AdminGroup", {
      userPoolId: userPool.userPoolId,
      groupName: "admin",
      description: "Administrators group",
    });

    new cognito.CfnUserPoolGroup(this, "WorkspaceManagerGroup", {
      userPoolId: userPool.userPoolId,
      groupName: "workspace_manager",
      description: "Workspace managers group",
    });

    new cognito.CfnUserPoolGroup(this, "DeveloperGroup", {
      userPoolId: userPool.userPoolId,
      groupName: "developer",
      description: "Developers group",
    });

    new cognito.CfnUserPoolGroup(this, "UserGroup", {
      userPoolId: userPool.userPoolId,
      groupName: "user",
      description: "User group",
    });

    const userPoolClient = userPool.addClient("UserPoolClient", {
      generateSecret: false,
      authFlows: {
        adminUserPassword: true,
        userPassword: true,
        userSrp: true,
      },
    });

    if (
      config.cognitoFederation?.enabled &&
      config.cognitoFederation?.cognitoDomain
    ) {
      const userPooldomain = userPool.addDomain("CognitoDomain", {
        cognitoDomain: {
          domainPrefix: config.cognitoFederation.cognitoDomain,
        },
      });
      this.cognitoDomain = userPooldomain;
    }

    if (config.cognitoFederation?.enabled) {
      // Create an IAM Role for the Lambda function
      const lambdaRoleUpdateClient = new iam.Role(
        this,
        "lambdaRoleUpdateClient",
        {
          assumedBy: new iam.ServicePrincipal("lambda.amazonaws.com"),
        }
      );

      // Attach the policy to the role that allows updating Cognito user pool client settings
      lambdaRoleUpdateClient.addToPolicy(
        new iam.PolicyStatement({
          actions: ["cognito-idp:UpdateUserPoolClient"],
          resources: [
            `arn:aws:cognito-idp:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:userpool/${userPool.userPoolId}`,
            `arn:aws:cognito-idp:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:userpool/${userPool.userPoolId}/client/*`,
          ],
        })
      );

      // Attach the policy to the role that allows logging to CloudWatch
      lambdaRoleUpdateClient.addToPolicy(
        new iam.PolicyStatement({
          actions: [
            "logs:CreateLogGroup",
            "logs:CreateLogStream",
            "logs:PutLogEvents",
          ],
          resources: ["*"],
        })
      );

      // Define a Lambda function to update the UserPoolClient
      const updateUserPoolClientLambda = new lambda.Function(
        this,
        "updateUserPoolClientLambda",
        {
          runtime: lambda.Runtime.NODEJS_22_X,
          handler: "index.handler",
          code: lambda.Code.fromAsset(
            "lib/authentication/lambda/updateUserPoolClient"
          ),
          description: "Updates the user pool client",
          role: lambdaRoleUpdateClient,
          // TODO: (2025-09-22) https://github.com/aws/aws-cdk/pull/28783
          // logRetention -> logGroup으로 변경 필요 -> 아래 메시지 표출됨
          // [WARNING] aws - cdk - lib.aws_lambda.FunctionOptions#logRetention is deprecated. use`logGroup` instead
          // This API will be removed in the next major release.
          // 이 부분을...
          // logRetention: config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          // 아래와 같이 변경 필요
          logGroup: new logs.LogGroup(
            this,
            "UpdateUserPoolClientLambdaLogGroup",
            {
              retention: config.logRetention ?? logs.RetentionDays.ONE_WEEK,
              removalPolicy:
                config.retainOnDelete === true
                  ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
                  : cdk.RemovalPolicy.DESTROY,
            }
          ),
          loggingFormat: lambda.LoggingFormat.JSON,
          environment: {
            USER_POOL_ID: userPool.userPoolId,
            USER_POOL_CLIENT_ID: userPoolClient.userPoolClientId,
          },
        }
      );

      if (config.cognitoFederation?.customProviderType == "OIDC") {
        const customProvider = new cognito.UserPoolIdentityProviderOidc(
          this,
          "OIDCProvider",
          {
            clientId: config.cognitoFederation?.customOIDC?.OIDCClient || "",
            clientSecret: "secret",
            issuerUrl:
              config.cognitoFederation?.customOIDC?.OIDCIssuerURL || "",
            userPool: userPool,
            name: config.cognitoFederation?.customProviderName,
            scopes: ["openid", "email", "profile"],
            attributeRequestMethod: cognito.OidcAttributeRequestMethod.GET,
            attributeMapping: {
              custom: {
                "custom:chatbot_role": cognito.ProviderAttribute.other(
                  "custom:chatbot_role"
                ),
                email_verified:
                  cognito.ProviderAttribute.other("email_verified"),
                profile: cognito.ProviderAttribute.other("profile"),
              },
              email: cognito.ProviderAttribute.other("email"),
            },
          }
        );
        this.customOidcProvider = customProvider;

        // Unfortunately the above function does not support SecretValue for Client Secrets so updating with lambda
        // Create an IAM Role for the Lambda function
        const lambdaRoleUpdateOidcSecret = new iam.Role(
          this,
          "lambdaRoleUpdateOidcSecret",
          {
            assumedBy: new iam.ServicePrincipal("lambda.amazonaws.com"),
          }
        );

        // Attach the policy to the role that allows updating Cognito user pool client settings
        lambdaRoleUpdateOidcSecret.addToPolicy(
          new iam.PolicyStatement({
            actions: [
              "cognito-idp:UpdateIdentityProvider",
              "cognito-idp:DescribeIdentityProvider",
            ],
            resources: [
              `arn:aws:cognito-idp:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:userpool/${userPool.userPoolId}`,
            ],
          })
        );

        lambdaRoleUpdateOidcSecret.addToPolicy(
          new iam.PolicyStatement({
            actions: ["secretsmanager:GetSecretValue"],
            resources: [config.cognitoFederation?.customOIDC?.OIDCSecret || ""],
          })
        );

        // Attach the policy to the role that allows logging to CloudWatch
        lambdaRoleUpdateOidcSecret.addToPolicy(
          new iam.PolicyStatement({
            actions: [
              "logs:CreateLogGroup",
              "logs:CreateLogStream",
              "logs:PutLogEvents",
            ],
            resources: ["*"],
          })
        );

        const oidcSecretlambdaFunction = new lambda.Function(
          this,
          "OIDCSecretsHandler",
          {
            runtime: lambda.Runtime.NODEJS_22_X,
            handler: "index.handler",
            code: lambda.Code.fromAsset(
              "lib/authentication/lambda/updateOidcSecret"
            ),
            description: "Updates OIDC secret",
            role: lambdaRoleUpdateOidcSecret,
            logGroup: new logs.LogGroup(
              this,
              "UpdateOIDCSecretLambdaLogGroup",
              {
                retention: config.logRetention ?? logs.RetentionDays.ONE_WEEK,
                removalPolicy:
                  config.retainOnDelete === true
                    ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
                    : cdk.RemovalPolicy.DESTROY,
              }
            ),
            loggingFormat: lambda.LoggingFormat.JSON,
            environment: {
              USER_POOL_ID: userPool.userPoolId,
              USER_POOL_CLIENT_ID: userPoolClient.userPoolClientId,
            },
          }
        );

        new cr.AwsCustomResource(this, "UpdateSecret", {
          onUpdate: {
            service: "Lambda",
            action: "invoke",
            parameters: {
              FunctionName: oidcSecretlambdaFunction.functionName,
              Payload: JSON.stringify({
                UserPoolId: userPool.userPoolId,
                ProviderName: customProvider.providerName,
                SecretId:
                  config.cognitoFederation?.customOIDC?.OIDCSecret || "",
              }),
            },
            physicalResourceId: cr.PhysicalResourceId.of(Date.now().toString()),
          },
          policy: cr.AwsCustomResourcePolicy.fromStatements([
            new iam.PolicyStatement({
              actions: ["lambda:InvokeFunction"],
              resources: [oidcSecretlambdaFunction.functionArn],
            }),
          ]),
        });
      }
      if (config.cognitoFederation?.customProviderType == "SAML") {
        const customProvider = new cognito.UserPoolIdentityProviderSaml(
          this,
          "SAMLProvider",
          {
            metadata: cognito.UserPoolIdentityProviderSamlMetadata.url(
              config.cognitoFederation?.customSAML?.metadataDocumentUrl || ""
            ),
            userPool: userPool,
            name: config.cognitoFederation?.customProviderName,
            attributeMapping: {
              custom: {
                "custom:chatbot_role": cognito.ProviderAttribute.other(
                  "custom:chatbot_role"
                ),
                email_verified:
                  cognito.ProviderAttribute.other("email_verified"),
                profile: cognito.ProviderAttribute.other("profile"),
              },
              email: cognito.ProviderAttribute.other("email"),
            },
          }
        );
        this.customSamlProvider = customProvider;
      }

      this.updateUserPoolClient = updateUserPoolClientLambda;
    }

    if (config.cognitoFederation?.enabled) {
      const lambdaRoleAddUserToGroup = new iam.Role(
        this,
        "lambdaRoleAddUserToGroup",
        {
          assumedBy: new iam.ServicePrincipal("lambda.amazonaws.com"),
        }
      );

      lambdaRoleAddUserToGroup.addToPolicy(
        new iam.PolicyStatement({
          actions: [
            "logs:CreateLogGroup",
            "logs:CreateLogStream",
            "logs:PutLogEvents",
          ],
          resources: ["*"],
        })
      );
      const addFederatedUserToUserGroupLambda = new lambda.Function(
        this,
        "addFederatedUserToUserGroup",
        {
          runtime: lambda.Runtime.PYTHON_3_12,
          handler: "index.handler",
          code: lambda.Code.fromAsset(
            "lib/authentication/lambda/addFederatedUserToUserGroup"
          ),
          description:
            "Add federated user to Cognito user group defined in custom:chatbot_role attribute.",
          role: lambdaRoleAddUserToGroup,
          logGroup: new logs.LogGroup(
            this,
            "AddFederatedUserToUserGroupLogGroup",
            {
              retention: config.logRetention ?? logs.RetentionDays.ONE_WEEK,
              removalPolicy:
                config.retainOnDelete === true
                  ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
                  : cdk.RemovalPolicy.DESTROY,
            }
          ),
          loggingFormat: lambda.LoggingFormat.JSON,
        }
      );

      addFederatedUserToUserGroupLambda.addPermission(
        "CognitoPostAuthTrigger",
        {
          principal: new iam.ServicePrincipal("cognito-idp.amazonaws.com"),
          sourceArn: userPool.userPoolArn,
        }
      );
      userPool.addTrigger(
        cognito.UserPoolOperation.POST_AUTHENTICATION,
        addFederatedUserToUserGroupLambda
      );

      lambdaRoleAddUserToGroup.attachInlinePolicy(
        new iam.Policy(this, "AddUserToGroupPolicy", {
          statements: [
            new iam.PolicyStatement({
              actions: [
                "cognito-idp:AdminAddUserToGroup",
                "cognito-idp:AdminListGroupsForUser",
                "cognito-idp:AdminRemoveUserFromGroup",
              ],
              resources: [userPool.userPoolArn],
            }),
          ],
        })
      );
    }

    this.userPool = userPool;
    this.userPoolClient = userPoolClient;

    new cdk.CfnOutput(this, "UserPoolId", {
      value: userPool.userPoolId,
    });

    new cdk.CfnOutput(this, "UserPoolWebClientId", {
      value: userPoolClient.userPoolClientId,
    });
    // 고정된 조회를 위한 반복.
    new cdk.CfnOutput(this, "AuthenticationUserPoolWebClientId", {
      key: "AuthenticationUserPoolWebClientId",
      value: userPoolClient.userPoolClientId,
    });

    new cdk.CfnOutput(this, "UserPoolLink", {
      value: `https://${
        cdk.Stack.of(this).region
      }.console.aws.amazon.com/cognito/v2/idp/user-pools/${
        userPool.userPoolId
      }/users?region=${cdk.Stack.of(this).region}`,
    });

    /**
     * CDK NAG suppression
     */
    NagSuppressions.addResourceSuppressions(userPool, [
      {
        id: "AwsSolutions-COG1",
        reason:
          "Default password policy requires min length of 8, digits, lowercase characters, symbols and uppercase characters: https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.aws_cognito.PasswordPolicy.html",
      },
      { id: "AwsSolutions-COG2", reason: "MFA not required for user usage." },
    ]);
    if (config.cognitoFederation?.enabled) {
      NagSuppressions.addResourceSuppressionsByPath(
        cdk.Stack.of(this),
        [
          `/${
            cdk.Stack.of(this).stackName
          }/Authentication/lambdaRoleUpdateClient/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "IAM role implicitly created by CDK.",
          },
        ]
      );
      NagSuppressions.addResourceSuppressionsByPath(
        cdk.Stack.of(this),
        [
          `/${
            cdk.Stack.of(this).stackName
          }/Authentication/lambdaRoleAddUserToGroup/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "IAM role implicitly created by CDK.",
          },
        ]
      );
      if (config.cognitoFederation?.customProviderType == "OIDC") {
        NagSuppressions.addResourceSuppressionsByPath(
          cdk.Stack.of(this),
          [
            `/${
              cdk.Stack.of(this).stackName
            }/Authentication/lambdaRoleUpdateOidcSecret/DefaultPolicy/Resource`,
          ],
          [
            {
              id: "AwsSolutions-IAM5",
              reason: "IAM role implicitly created by CDK.",
            },
          ]
        );
      }
    }
  }
}
