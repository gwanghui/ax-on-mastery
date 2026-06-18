import * as cdk from "aws-cdk-lib";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as opensearch from "aws-cdk-lib/aws-opensearchservice";
import * as secretsmanager from "aws-cdk-lib/aws-secretsmanager";
import * as iam from "aws-cdk-lib/aws-iam";
import { Construct } from "constructs";
import { Stack, NestedStack, NestedStackProps } from "aws-cdk-lib";
import { Shared } from "../../shared";
import { SystemConfig } from "../../shared/types";
import { Utils } from "../../shared/utils";
import { NagSuppressions } from "cdk-nag";

export interface OpenSearchServerProps extends NestedStackProps {
  readonly config: SystemConfig;
  readonly shared: Shared;
}

export class OpenSearchServer extends NestedStack {
  public readonly openSearchDomain: opensearch.Domain;
  public readonly openSearchDomainEndpoint: string;
  public readonly masterUserSecret: secretsmanager.Secret;

  constructor(scope: Construct, id: string, props: OpenSearchServerProps) {
    super(scope, id, props);

    const domainName = Utils.getName(
      props.config,
      "genaichatbot-server-domain",
      28
    );

    const allowFromPublic =
      props.config.rag.engines.opensearch.allowFromPublic ?? false;

    const encryptionAtRestOptions = props.shared.kmsKey
      ? {
          enabled: true,
          kmsKey: props.shared.kmsKey,
        }
      : {
          enabled: true,
        };

    const secret = new secretsmanager.Secret(
      this,
      "OpenSearchMasterUserSecret",
      {
        generateSecretString: {
          secretStringTemplate: JSON.stringify({ username: "master" }),
          generateStringKey: "password",
          excludeCharacters: '"@/\\',
        },
      }
    );

    NagSuppressions.addResourceSuppressions(
      secret,
      [
        {
          id: "AwsSolutions-SMG4",
          reason:
            "The secret is used to store the master user password for OpenSearch domain.",
        },
      ],
      true
    );

    let domain: opensearch.Domain;

    if (allowFromPublic) {
      domain = new opensearch.Domain(this, "PublicOpenSearchDomain", {
        domainName: domainName,
        version: opensearch.EngineVersion.OPENSEARCH_2_17,
        enforceHttps: true,
        // (2025-04-29) KSH (TODO): 프로덕션 환경에서는 데이터 노드를 2개 이상으로 설정하고 zoneAwareness를 활성화해야 함
        zoneAwareness: {
          enabled: false,
          availabilityZoneCount: 2,
        },
        fineGrainedAccessControl: {
          masterUserName: "master",
          masterUserPassword: secret.secretValueFromJson("password"),
        },
        nodeToNodeEncryption: true,
        encryptionAtRest: encryptionAtRestOptions,
        removalPolicy: props.config.retainOnDelete
          ? cdk.RemovalPolicy.RETAIN
          : cdk.RemovalPolicy.DESTROY,
        capacity: {
          dataNodes: 1,
          // masterNodes: 1,
        },
        ebs: {
          enabled: true,
          volumeSize: 100,
          volumeType: ec2.EbsDeviceVolumeType.GP3,
        },
        accessPolicies: [
          new iam.PolicyStatement({
            actions: ["es:*"],
            effect: iam.Effect.ALLOW,
            principals: [new iam.AnyPrincipal()],
            resources: [
              `arn:aws:es:${Stack.of(this).region}:${Stack.of(this).account}:domain/${domainName}/*`,
            ],
            conditions: {
              IpAddress: {
                "aws:SourceIp": ["0.0.0.0/0"],
              },
            },
          }),
        ],
      });

      NagSuppressions.addResourceSuppressions(
        domain,
        [
          {
            id: "AwsSolutions-OS1",
            reason: "The OpenSearch domain is meant to bepublicly accessible.",
          },
          {
            id: "AwsSolutions-OS3",
            reason:
              "The OpenSearch domain grants access via for public allowed IPs.",
          },
          {
            id: "AwsSolutions-OS4",
            reason:
              "The OpenSearch Service domain does not need to use dedicated master nodes for testing purpose.",
          },
          {
            id: "AwsSolutions-OS5",
            reason:
              "The OpenSearch Service domain does not only grant access via allowlisted IP addresses.",
          },
          {
            id: "AwsSolutions-OS7",
            reason:
              "The OpenSearch Service domain does not need to have Zone Awareness enabled for testing purpose.",
          },
          {
            id: "AwsSolutions-OS9",
            reason:
              "The OpenSearch Service domain does not need to minimally publish SEARCH_SLOW_LOGS and INDEX_SLOW_LOGS to CloudWatch Logs.",
          },
        ],
        true
      );
    } else {
      const sg = new ec2.SecurityGroup(this, "OpenSearchSecurityGroup", {
        vpc: props.shared.vpc,
        description: "Security Group for OpenSearch domain",
        allowAllOutbound: true,
      });

      sg.addIngressRule(
        ec2.Peer.ipv4(props.shared.vpc.vpcCidrBlock),
        ec2.Port.tcp(443)
      );

      domain = new opensearch.Domain(this, "PrivateOpenSearchDomain", {
        domainName: domainName,
        version: opensearch.EngineVersion.OPENSEARCH_2_17,
        vpc: props.shared.vpc,
        vpcSubnets: [{ subnetType: ec2.SubnetType.PRIVATE_ISOLATED }],
        securityGroups: [sg],
        enforceHttps: true,
        fineGrainedAccessControl: {
          masterUserName: "master",
          masterUserPassword: secret.secretValueFromJson("password"),
        },
        nodeToNodeEncryption: true,
        encryptionAtRest: encryptionAtRestOptions,
        removalPolicy: props.config.retainOnDelete
          ? cdk.RemovalPolicy.RETAIN
          : cdk.RemovalPolicy.DESTROY,
        capacity: {
          dataNodes: 1,
          masterNodes: 1,
        },
        ebs: {
          enabled: true,
          volumeSize: 100,
          volumeType: ec2.EbsDeviceVolumeType.GP3,
        },
        accessPolicies: [
          new iam.PolicyStatement({
            actions: ["es:*"],
            principals: [new iam.AccountRootPrincipal()],
            resources: [
              `arn:aws:es:${Stack.of(this).region}:${Stack.of(this).account}:domain/${domainName}/*`,
            ],
          }),
        ],
      });

      new ec2.InterfaceVpcEndpoint(this, "OpenSearchVpcEndpoint", {
        vpc: props.shared.vpc,
        service: new ec2.InterfaceVpcEndpointService(
          `com.amazonaws.${cdk.Stack.of(this).region}.es`,
          443
        ),
        privateDnsEnabled: true,
        securityGroups: [sg],
        subnets: {
          subnetType: ec2.SubnetType.PRIVATE_ISOLATED,
        },
      });
    }

    new cdk.CfnOutput(this, "OpenSearchDomainEndpoint", {
      key: "OpenSearchDomainEndpoint",
      value: domain.domainEndpoint,
    });

    new cdk.CfnOutput(this, "OpenSearchMasterUsername", {
      key: "OpenSearchMasterUsername",
      value: "master",
    });

    new cdk.CfnOutput(this, "OpenSearchMasterPasswordSecretArn", {
      key: "OpenSearchMasterPasswordSecretArn",
      value: secret.secretArn,
    });

    this.openSearchDomain = domain;
    this.openSearchDomainEndpoint = domain.domainEndpoint;
    this.masterUserSecret = secret;

    NagSuppressions.addStackSuppressions(this, [
      {
        id: "AwsSolutions-IAM4",
        reason:
          "Default Lambda roles are using AWS managed policies for basic permissions.",
      },
      {
        id: "AwsSolutions-IAM5",
        reason:
          "Wildcard actions for KMS are acceptable for OpenSearch domain encryption management.",
      },
      {
        id: "AwsSolutions-L1",
        reason:
          "AWS-managed Lambda resources may not use the latest runtime; acceptable in this case.",
      },
    ]);
  }
}
