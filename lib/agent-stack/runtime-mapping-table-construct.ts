import * as cdk from "aws-cdk-lib";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import { Construct } from "constructs";

export interface RuntimeMappingTableConstructProps {
  readonly retainOnDelete?: boolean;
  readonly logRetention?: cdk.aws_logs.RetentionDays;
}

/**
 * DynamoDB table for mapping agent names to AgentCore Runtime ARNs.
 * 
 * This table is used by the Proxy Lambda to dynamically route Gateway requests
 * to the correct AgentCore Runtime based on the tool name (agent name).
 * 
 * Schema:
 * - agentName (PK): Agent name matching Gateway target name
 * - runtimeArn: AgentCore Runtime ARN for invocation
 * - description: Agent description
 * - createdAt: ISO 8601 timestamp
 */
export class RuntimeMappingTableConstruct extends Construct {
  public readonly table: dynamodb.Table;

  constructor(scope: Construct, id: string, props: RuntimeMappingTableConstructProps) {
    super(scope, id);

    // Create DynamoDB table for runtime mapping
    this.table = new dynamodb.Table(this, "RuntimeMappingTable", {
      partitionKey: { 
        name: "agentName", 
        type: dynamodb.AttributeType.STRING 
      },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      removalPolicy:
        props.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN
          : cdk.RemovalPolicy.DESTROY,
    });

    // Output table name for reference
    new cdk.CfnOutput(this, "RuntimeMappingTableName", {
      value: this.table.tableName,
      description: "DynamoDB table for agent runtime mapping",
    });

    new cdk.CfnOutput(this, "RuntimeMappingTableArn", {
      value: this.table.tableArn,
      description: "ARN of the runtime mapping table",
    });
  }
}
