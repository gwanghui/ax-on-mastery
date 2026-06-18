import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import { SystemConfig } from "../../shared/types";
import { Shared } from "../../shared";
import { FileImportBatchJob } from "./file-import-batch-job";
import { RagDynamoDBTables } from "../rag-dynamodb-tables";
import * as sfn from "aws-cdk-lib/aws-stepfunctions";
import * as iam from "aws-cdk-lib/aws-iam";
import * as tasks from "aws-cdk-lib/aws-stepfunctions-tasks";
import * as logs from "aws-cdk-lib/aws-logs";

export interface FileImportWorkflowProps {
  readonly config: SystemConfig;
  readonly shared: Shared;
  readonly fileImportBatchJob: FileImportBatchJob;
  readonly ragDynamoDBTables: RagDynamoDBTables;
}

export class FileImportWorkflow extends Construct {
  public readonly stateMachine: sfn.StateMachine;

  constructor(scope: Construct, id: string, props: FileImportWorkflowProps) {
    super(scope, id);

    const setProcessing = new tasks.DynamoUpdateItem(this, "SetProcessing", {
      table: props.ragDynamoDBTables.documentsTable,
      key: {
        workspace_id: tasks.DynamoAttributeValue.fromString(
          sfn.JsonPath.stringAt("$.workspace_id")
        ),
        document_id: tasks.DynamoAttributeValue.fromString(
          sfn.JsonPath.stringAt("$.document_id")
        ),
      },
      updateExpression: "set #status=:statusValue",
      expressionAttributeNames: {
        "#status": "status",
      },
      expressionAttributeValues: {
        ":statusValue": tasks.DynamoAttributeValue.fromString("processing"),
      },
      resultPath: sfn.JsonPath.DISCARD,
    });

    const setProcessed = new tasks.DynamoUpdateItem(this, "SetProcessed", {
      table: props.ragDynamoDBTables.documentsTable,
      key: {
        workspace_id: tasks.DynamoAttributeValue.fromString(
          sfn.JsonPath.stringAt("$.workspace_id")
        ),
        document_id: tasks.DynamoAttributeValue.fromString(
          sfn.JsonPath.stringAt("$.document_id")
        ),
      },
      updateExpression: "set #status=:statusValue",
      expressionAttributeNames: {
        "#status": "status",
      },
      expressionAttributeValues: {
        ":statusValue": tasks.DynamoAttributeValue.fromString("processed"),
      },
      resultPath: sfn.JsonPath.DISCARD,
    }).next(new sfn.Succeed(this, "Success"));

    const fargateFileImportJob = new sfn.CustomState(this, "FargateFileImportJob", {
      stateJson: {
        Type: "Task",
        Resource: `arn:${cdk.Aws.PARTITION}:states:::batch:submitJob.sync`,
        Parameters: {
          JobDefinition:
            props.fileImportBatchJob.fargateFileImportJob.jobDefinitionArn,
          "JobName.$":
            "States.Format('FileImport-Fargate-{}-{}', $.workspace_id, $.document_id)",
          JobQueue: props.fileImportBatchJob.fargateJobQueue.jobQueueArn,
          ContainerOverrides: {
            Environment: [
              {
                Name: "WORKSPACE_ID",
                "Value.$": "$.workspace_id",
              },
              {
                Name: "DOCUMENT_ID",
                "Value.$": "$.document_id",
              },
              {
                Name: "INPUT_BUCKET_NAME",
                "Value.$": "$.input_bucket_name",
              },
              {
                Name: "INPUT_OBJECT_KEY",
                "Value.$": "$.input_object_key",
              },
              {
                Name: "PROCESSING_BUCKET_NAME",
                "Value.$": "$.processing_bucket_name",
              },
              {
                Name: "PROCESSING_OBJECT_KEY",
                "Value.$": "$.processing_object_key",
              },
              {
                Name: "COMPLEMENT_CHUNKS_WITH_METADATA",
                "Value.$": "$.complement_chunks_with_metadata",
              },
              {
                Name: "PARSING_STRATEGY",
                "Value.$": "$.parsing_strategy",
              }
            ],
          },
        },
        ResultPath: "$.job",
      },
    });

    // (2025-12-28) RAG-X GPU 기반 파싱 작업 추가
    const ragxGpuFileImportJob = new sfn.CustomState(this, "RagXGpuFileImportJob", {
      stateJson: {
        Type: "Task",
        Resource: `arn:${cdk.Aws.PARTITION}:states:::batch:submitJob.sync`,
        Parameters: {
          JobDefinition:
            props.fileImportBatchJob.ragxGpuFileImportJob.jobDefinitionArn,
          "JobName.$":
            "States.Format('FileImport-RAGX-GPU-{}-{}', $.workspace_id, $.document_id)",
          JobQueue: props.fileImportBatchJob.gpuJobQueue.jobQueueArn, // GPU Job Queue로 전달
          ContainerOverrides: {
            Environment: [
              {
                Name: "WORKSPACE_ID",
                "Value.$": "$.workspace_id",
              },
              {
                Name: "DOCUMENT_ID",
                "Value.$": "$.document_id",
              },
              {
                Name: "INPUT_BUCKET_NAME",
                "Value.$": "$.input_bucket_name",
              },
              {
                Name: "INPUT_OBJECT_KEY",
                "Value.$": "$.input_object_key",
              },
              {
                Name: "PROCESSING_BUCKET_NAME",
                "Value.$": "$.processing_bucket_name",
              },
              {
                Name: "PROCESSING_OBJECT_KEY",
                "Value.$": "$.processing_object_key",
              },
              {
                Name: "COMPLEMENT_CHUNKS_WITH_METADATA",
                "Value.$": "$.complement_chunks_with_metadata",
              },
              {
                Name: "PARSING_STRATEGY",
                "Value.$": "$.parsing_strategy",
              },
              {
                Name: "USE_GPU",
                "Value": "true"
              },
              {
                Name: "MINERU_DEVICE_MODE",
                "Value": "cuda"
              }
            ],
          },
        },
        ResultPath: "$.job",
      },
    });

    // (2026-01-03) RAG-X CPU 기반 파싱 작업 추가 (Fargate 호환 CPU Job Definition 사용)
    const ragxCpuFileImportJob = new sfn.CustomState(this, "RagXCpuFileImportJob", {
      stateJson: {
        Type: "Task",
        Resource: `arn:${cdk.Aws.PARTITION}:states:::batch:submitJob.sync`,
        Parameters: {
          JobDefinition:
            props.fileImportBatchJob.ragxCpuFileImportJob.jobDefinitionArn, // Fargate 호환 CPU Job Definition 사용
          "JobName.$":
            "States.Format('FileImport-RAGX-CPU-{}-{}', $.workspace_id, $.document_id)",
          JobQueue: props.fileImportBatchJob.fargateJobQueue.jobQueueArn, // Fargate Job Queue 사용
          ContainerOverrides: {
            Environment: [
              {
                Name: "WORKSPACE_ID",
                "Value.$": "$.workspace_id",
              },
              {
                Name: "DOCUMENT_ID",
                "Value.$": "$.document_id",
              },
              {
                Name: "INPUT_BUCKET_NAME",
                "Value.$": "$.input_bucket_name",
              },
              {
                Name: "INPUT_OBJECT_KEY",
                "Value.$": "$.input_object_key",
              },
              {
                Name: "PROCESSING_BUCKET_NAME",
                "Value.$": "$.processing_bucket_name",
              },
              {
                Name: "PROCESSING_OBJECT_KEY",
                "Value.$": "$.processing_object_key",
              },
              {
                Name: "COMPLEMENT_CHUNKS_WITH_METADATA",
                "Value.$": "$.complement_chunks_with_metadata",
              },
              {
                Name: "PARSING_STRATEGY",
                "Value.$": "$.parsing_strategy",
              }
            ],
          },
        },
        ResultPath: "$.job",
      },
    });

    // const choiceParsingStrategy = new sfn.Choice(this, "ChoiceParsingStrategy")
    //   .when(
    //     sfn.Condition.stringEquals("$.parsing_strategy", "ragx"),
    //     ragxGpuFileImportJob.next(setProcessed)
    //   )
    //   .otherwise(fargateFileImportJob.next(setProcessed));

    // 분기 로직
    const choiceParsingStrategy = new sfn.Choice(this, "ChoiceParsingStrategy")
      .when(
        sfn.Condition.and(
          sfn.Condition.stringEquals("$.parsing_strategy", "ragx"),
          sfn.Condition.stringEquals("$.ragx_use_gpu", "true")
        ),
        ragxGpuFileImportJob.next(setProcessed)
      )
      .when(
        sfn.Condition.and(
          sfn.Condition.stringEquals("$.parsing_strategy", "ragx"),
          sfn.Condition.stringEquals("$.ragx_use_gpu", "false")
        ),
        ragxCpuFileImportJob.next(setProcessed)
      )
      .otherwise(fargateFileImportJob.next(setProcessed));

    const logGroup = new logs.LogGroup(this, "FileImportSMLogGroup", {
      retention: props.config.logRetention,
      // Log group name should start with `/aws/vendedlogs/` to not exceed Cloudwatch Logs Resource Policy
      // size limit.
      // https://docs.aws.amazon.com/step-functions/latest/dg/bp-cwl.html
      logGroupName: `/aws/vendedlogs/states/FileImportStateMachine-${this.node.addr}`,
      removalPolicy:
        props.config.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY
    });

    const workflow = setProcessing.next(choiceParsingStrategy);
    const stateMachine = new sfn.StateMachine(this, "FileImportStateMachine", {
      definitionBody: sfn.DefinitionBody.fromChainable(workflow),
      timeout: cdk.Duration.hours(12),
      comment: "File import workflow",
      tracingEnabled: true,
      logs: {
        destination: logGroup,
        level: sfn.LogLevel.ALL,
      },
    });

    if (props.shared.kmsKey) {
      props.shared.kmsKey.grantEncryptDecrypt(stateMachine.role);
    }

    stateMachine.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["events:CreateRule", "events:PutRule", "events:PutTargets"],
        resources: ["*"],
      })
    );

    stateMachine.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["batch:SubmitJob"],
        resources: [
          props.fileImportBatchJob.fargateJobQueue.jobQueueArn,
          props.fileImportBatchJob.fargateFileImportJob.jobDefinitionArn,
          props.fileImportBatchJob.gpuJobQueue.jobQueueArn,
          props.fileImportBatchJob.ragxGpuFileImportJob.jobDefinitionArn,
          props.fileImportBatchJob.ragxCpuFileImportJob.jobDefinitionArn,
        ],
      })
    );

    this.stateMachine = stateMachine;
  }
}
