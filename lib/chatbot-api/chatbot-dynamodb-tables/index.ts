import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as kms from "aws-cdk-lib/aws-kms";
import * as iam from "aws-cdk-lib/aws-iam";

export interface ChatBotDynamoDBTablesProps {
  readonly retainOnDelete?: boolean;
  readonly kmsKey?: kms.Key;
}

export class ChatBotDynamoDBTables extends Construct {
  public readonly sessionsTable: dynamodb.Table;
  public readonly corporationTable: dynamodb.Table;
  public readonly byUserIdIndex: string = "byUserId";
  public readonly byCorpNameIndex: string = "byCorpName";
  public readonly byStockCodeIndex: string = "byStockCode";

  constructor(scope: Construct, id: string, props: ChatBotDynamoDBTablesProps) {
    super(scope, id);

    const sessionsTable = new dynamodb.Table(this, "SessionsTable", {
      partitionKey: {
        name: "SessionId",
        type: dynamodb.AttributeType.STRING,
      },
      sortKey: {
        name: "UserId",
        type: dynamodb.AttributeType.STRING,
      },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: props.kmsKey
        ? dynamodb.TableEncryption.CUSTOMER_MANAGED
        : dynamodb.TableEncryption.AWS_MANAGED,
      encryptionKey: props.kmsKey,
      removalPolicy:
        props.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      // pointInTimeRecovery: true,
      pointInTimeRecoverySpecification: {
        pointInTimeRecoveryEnabled: true
      }
    });
    new cdk.CfnOutput(this, "SessionsTableName", {
      key: "SessionsTableName",
      value: sessionsTable.tableName,
    });

    sessionsTable.addGlobalSecondaryIndex({
      indexName: this.byUserIdIndex,
      partitionKey: { name: "UserId", type: dynamodb.AttributeType.STRING },
    });
    this.sessionsTable = sessionsTable;

    // DART 기업 정보 테이블
    const corporationTable = new dynamodb.Table(this, "CorporationCodesTable", {
      tableName: "corporation",
      partitionKey: {
        name: "corp_code", // DART 고유 코드를 파티션 키로 변경
        type: dynamodb.AttributeType.STRING,
      },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: props.kmsKey
        ? dynamodb.TableEncryption.CUSTOMER_MANAGED
        : dynamodb.TableEncryption.AWS_MANAGED,
      encryptionKey: props.kmsKey,
      removalPolicy:
        props.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      // pointInTimeRecovery: true,
      pointInTimeRecoverySpecification: {
        pointInTimeRecoveryEnabled: true
      }
    });

    // 회사명으로 조회하기 위한 GSI
    corporationTable.addGlobalSecondaryIndex({
      indexName: this.byCorpNameIndex,
      partitionKey: {
        name: "corp_name",
        type: dynamodb.AttributeType.STRING,
      },
    });

    // 주식 코드로 조회하기 위한 GSI (옵션)
    corporationTable.addGlobalSecondaryIndex({
      indexName: this.byStockCodeIndex,
      partitionKey: {
        name: "stock_code",
        type: dynamodb.AttributeType.STRING,
      },
    });

    // (2025-12-07) KSH: Does not support anymore -> Role이나 User에 직접 권한 부여 필요
    // Langchain Lambda에서 접근할 수 있도록 권한 부여
    // corporationTable.grantReadWriteData(
    //   new iam.ServicePrincipal("lambda.amazonaws.com")
    // );

    this.corporationTable = corporationTable;
  }
}
