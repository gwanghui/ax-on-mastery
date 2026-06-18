import * as cdk from "aws-cdk-lib";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as oss from "aws-cdk-lib/aws-opensearchserverless";
import * as sfn from "aws-cdk-lib/aws-stepfunctions";
import { Construct } from "constructs";
import { Shared } from "../../shared";
import { SystemConfig } from "../../shared/types";
import { Utils } from "../../shared/utils";
import { RagDynamoDBTables } from "../rag-dynamodb-tables";
import { CreateOpenSearchWorkspace } from "./create-opensearch-workspace";
import { Stack } from "aws-cdk-lib";

export interface OpenSearchVectorProps {
  readonly config: SystemConfig;
  readonly shared: Shared;
  readonly ragDynamoDBTables: RagDynamoDBTables;
}

export class OpenSearchVector extends Construct {
  public readonly openSearchCollectionName: string;
  public readonly openSearchCollectionEndpoint: string;
  public readonly openSearchCollection: oss.CfnCollection;
  public readonly createOpenSearchWorkspaceWorkflow: sfn.StateMachine;
  public addToAccessPolicy: (
    name: string,
    principal: (string | undefined)[],
    permission: string[]
  ) => void;

  constructor(scope: Construct, id: string, props: OpenSearchVectorProps) {
    super(scope, id);

    const collectionName = Utils.getName(
      props.config,
      (props.shared.kmsKey ? "cmk-" : "") + "genaichatbot-workspaces"
    );

    const sg = new ec2.SecurityGroup(this, "SecurityGroup", {
      vpc: props.shared.vpc,
    });

    sg.addIngressRule(
      ec2.Peer.ipv4(props.shared.vpc.vpcCidrBlock),
      ec2.Port.tcp(443)
    );

    const cfnVpcEndpoint = new oss.CfnVpcEndpoint(this, "VpcEndpoint", {
      name: Utils.getName(props.config, "genaichatbot-vpce"),
      // Make sure the subnets are not in the same availability zone.
      subnetIds: props.shared.vpc.selectSubnets({
        onePerAz: true,
        subnetType: ec2.SubnetType.PRIVATE_ISOLATED,
      }).subnetIds,
      vpcId: props.shared.vpc.vpcId,
      securityGroupIds: [sg.securityGroupId],
    });

    const cfnNetworkSecurityPolicy = new oss.CfnSecurityPolicy(
      this,
      "NetworkSecurityPolicy",
      {
        name: Utils.getName(props.config, "genaichatbot-network-policy"),
        type: "network",
        policy: JSON.stringify([
          {
            Rules: [
              {
                ResourceType: "collection",
                Resource: [`collection/${collectionName}`],
              },
            ],
            AllowFromPublic:
              props.config.rag.engines.opensearch.allowFromPublic ?? false,
            ...(props.config.rag.engines.opensearch.allowFromPublic
              ? {}
              : { SourceVPCEs: [cfnVpcEndpoint.attrId] }),
          },
          {
            Rules: [
              {
                ResourceType: "dashboard",
                Resource: [`collection/${collectionName}`],
              },
            ],
            AllowFromPublic:
              props.config.rag.engines.opensearch.allowFromPublic ?? false,
            ...(props.config.rag.engines.opensearch.allowFromPublic
              ? {}
              : { SourceVPCEs: [cfnVpcEndpoint.attrId] }),
          },
        ]).replace(/(\r\n|\n|\r)/gm, ""),
      }
    );

    cfnNetworkSecurityPolicy.node.addDependency(cfnVpcEndpoint);

    const cfnEncryptionSecurityPolicy = new oss.CfnSecurityPolicy(
      this,
      "EncryptionSecurityPolicy",
      {
        name: Utils.getName(props.config, "genaichatbot-encryption-policy", 32),
        type: "encryption",
        policy: JSON.stringify({
          Rules: [
            {
              ResourceType: "collection",
              Resource: [`collection/${collectionName}`],
            },
          ],
          AWSOwnedKey: props.shared.kmsKey === undefined,
          KmsARN: props.shared.kmsKey?.keyArn,
        }).replace(/(\r\n|\n|\r)/gm, ""),
      }
    );

    cfnEncryptionSecurityPolicy.node.addDependency(cfnNetworkSecurityPolicy);

    const cfnDataAccessPolicy = new oss.CfnAccessPolicy(
      this,
      "DataAccessPolicy",
      {
        name: Utils.getName(props.config, "genaichatbot-data-policy", 32),
        type: "data",
        policy: JSON.stringify([
          {
            Rules: [
              {
                ResourceType: "index",
                Resource: [`index/${collectionName}/*`],
                Permission: ["aoss:*"],
              },
              {
                ResourceType: "collection",
                Resource: [`collection/${collectionName}`],
                Permission: ["aoss:*"],
              },
            ],
            Principal: [`arn:aws:iam::${Stack.of(this).account}:root`],
          },
        ]).replace(/(\r\n|\n|\r)/gm, ""),
      }
    );

    cfnDataAccessPolicy.node.addDependency(cfnEncryptionSecurityPolicy);

    // Force recreation if a key is set because
    // the encryption policy needs to be set before creation
    const cfnCollection = new oss.CfnCollection(
      this,
      "OpenSearchCollection" + (props.shared.kmsKey ? "-CMK" : ""),
      {
        name: collectionName,
        type: "VECTORSEARCH",
        ...(props.config.rag.engines.opensearch.enableStandbyReplicas !== undefined && {
          standbyReplicas: props.config.rag.engines.opensearch.enableStandbyReplicas ? "ENABLED" : "DISABLED",
        }),
      }
    );
    new cdk.CfnOutput(this, "OpenSearchCollectionEndpoint", {
      key: "OpenSearchCollectionEndpoint",
      value: cfnCollection.attrCollectionEndpoint,
    });

    if (props.config.retainOnDelete) {
      cfnCollection.applyRemovalPolicy(
        cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
      );
    }

    const createWorkflow = new CreateOpenSearchWorkspace(
      this,
      "CreateOpenSearchWorkspace",
      {
        config: props.config,
        shared: props.shared,
        ragDynamoDBTables: props.ragDynamoDBTables,
        openSearchCollectionName: collectionName,
        openSearchCollection: cfnCollection,
        collectionEndpoint: cfnCollection.attrCollectionEndpoint,
      }
    );

    cfnCollection.node.addDependency(cfnNetworkSecurityPolicy);
    cfnCollection.node.addDependency(cfnEncryptionSecurityPolicy);

    this.addToAccessPolicyIntl(
      props.config,
      collectionName,
      "create-workflow",
      [createWorkflow.createWorkspaceRole?.roleArn],
      [
        "aoss:CreateIndex",
        "aoss:DeleteIndex",
        "aoss:UpdateIndex",
        "aoss:DescribeIndex",
      ]
    );

    this.addToAccessPolicy = (
      name: string,
      principal: (string | undefined)[],
      permission: string[]
    ) => {
      this.addToAccessPolicyIntl(
        props.config,
        collectionName,
        name,
        principal,
        permission
      );
    };

    this.createOpenSearchWorkspaceWorkflow = createWorkflow.stateMachine;
    this.openSearchCollectionEndpoint = cfnCollection.attrCollectionEndpoint;
    this.openSearchCollection = cfnCollection;
  }

  private addToAccessPolicyIntl(
    config: SystemConfig,
    collectionName: string,
    name: string,
    principal: (string | undefined)[],
    permission: string[]
  ) {
    new oss.CfnAccessPolicy(this, `AccessPolicy-${name}`, {
      name: Utils.getName(config, `${name}-access-policy`, 32),
      type: "data",
      policy: JSON.stringify([
        {
          Rules: [
            {
              ResourceType: "index",
              Resource: [`index/${collectionName}/*`],
              Permission: permission,
            },
          ],
          Principal: principal,
        },
      ]).replace(/(\r\n|\n|\r)/gm, ""),
    });
  }
}
