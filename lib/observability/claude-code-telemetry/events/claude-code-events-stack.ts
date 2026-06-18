import * as cdk from "aws-cdk-lib";
import * as s3 from "aws-cdk-lib/aws-s3"; 
import * as glue from "aws-cdk-lib/aws-glue";
import * as iam from "aws-cdk-lib/aws-iam";
import * as logs from "aws-cdk-lib/aws-logs";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as firehose from "aws-cdk-lib/aws-kinesisfirehose";
import * as events from "aws-cdk-lib/aws-events";
import * as targets from "aws-cdk-lib/aws-events-targets";
import * as path from "path";
import { Construct } from "constructs";
import { Shared } from "../../../shared";
import { SystemConfig } from "../../../shared/types";


export interface ClaudeCodeEventsStackProps extends cdk.StackProps {
	readonly config: SystemConfig;
	readonly shared: Shared;
}

export class ClaudeCodeEventsStack extends Construct {
	/** 이벤트 저장소 S3 버킷 ARN */
	public readonly eventsBucketArn: string;
	/** 이벤트 저장소 S3 버킷 이름 */
	public readonly eventsBucketName: string;
	/** Firehose Delivery 스트림 ARN */
	public readonly firehoseStreamArn: string;
	/** Firehose Delivery 스트림 이름  */
	public readonly firehoseStreamName: string;
	/** Athena 쿼리를 위한 Glue 데이터베이스 이름 */
	public readonly glueDatabaseName: string;
	/** Athena 쿼리를 위한 Glue 테이블 이름 */
	public readonly glueTableName: string;
	/** 텔리메트리 이벤트를 위한 CloudWatch 로그 그룹 이름 */
	public readonly logGroupName: string;
	/** 텔리메트리 이벤트를 위한 CloudWatch 로그 그룹 ARN */
	public readonly logGroupArn: string;

	constructor(
		private scope: Construct,
		id: string,
		props: ClaudeCodeEventsStackProps
	) {
		super(scope, id);

		//----------------------------------------------
		// S3 액세스 로그 버킷
		//-----------------------------------------------
		const accessLogsBucket = new s3.Bucket(this, "ClaudeCodeEventsAccessLogsBucket", {
			blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
			encryption: s3.BucketEncryption.S3_MANAGED,
			enforceSSL: true,
			lifecycleRules: [
				{
					id: "ExpireAccessLogs",
					expiration: cdk.Duration.days(90),
				},
			],
			removalPolicy: cdk.RemovalPolicy.DESTROY,
			autoDeleteObjects: true,
		});

		//-----------------------------------------------
		// 티어별 라이프사이클을 가진 S3 버킷 (../docs/data-schema.md 파일 참조)
		//-----------------------------------------------
		const eventsBucket = new s3.Bucket(this, "ClaudeCodeEventsBucket", {
			blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
			encryption: s3.BucketEncryption.S3_MANAGED,
			enforceSSL: true,
			versioned: false,
			eventBridgeEnabled: true,
			serverAccessLogsBucket: accessLogsBucket,
			serverAccessLogsPrefix: "events-bucket-access-logs/",
			lifecycleRules: [
				{
					id: "TransitionToInfrequentAccess",
					prefix: "year=",
					transitions: [
						{
							storageClass: s3.StorageClass.INFREQUENT_ACCESS,
							transitionAfter: cdk.Duration.days(30),
						},
						{
							storageClass: s3.StorageClass.GLACIER_INSTANT_RETRIEVAL,
							transitionAfter: cdk.Duration.days(365),
						},
					],
					expiration: cdk.Duration.days(730),
				},
				{
					id: "DeleteErrors",
					prefix: "errors/",
					expiration: cdk.Duration.days(30),
				}
			],
			removalPolicy: cdk.RemovalPolicy.DESTROY,
			autoDeleteObjects: true,
		});

		this.eventsBucketArn = eventsBucket.bucketArn;
		this.eventsBucketName = eventsBucket.bucketName;

		//-----------------------------------------------
		// Glue 데이터베이스
		//-----------------------------------------------
		const glueDatabaseName = "claude_code_telemetry";

		const database = new glue.CfnDatabase(this, "ClaudeCodeEventsGlueDatabase", {
			catalogId: cdk.Aws.ACCOUNT_ID,
			databaseInput: {
				name: glueDatabaseName,
				description: "Glue database for Claude Code telemetry events",
			},
		});
		this.glueDatabaseName = glueDatabaseName;

		//-----------------------------------------------
		// Glue 테이블 (스키마는 ../docs/data-schema.md 파일 참조)
		//-----------------------------------------------
		const table = new glue.CfnTable(this, "EventsTable", {
			catalogId: cdk.Aws.ACCOUNT_ID,
			databaseName: glueDatabaseName,
			tableInput: {
				name: "events",
				description: "Table for storing Claude Code telemetry events",
				tableType: "EXTERNAL_TABLE",
				parameters: {
					"classification": "parquet",
          "parquet.compression": "SNAPPY",
          "has_encrypted_data": "false",
					// 파티션 프로젝션 비활성화 - 파티션은 S3 이벤트 기반 Lambda를 통해 등록
          "projection.enabled": "false",
				},
				storageDescriptor: {
					location: `s3://${eventsBucket.bucketName}/`,
					inputFormat: "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat",
					outputFormat: "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat",
					serdeInfo: {
						serializationLibrary: "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe",
					},
					columns: [
						// Common fields
						{ name: 'event_name', type: 'string', comment: 'Event type identifier' },
						{ name: 'session_id', type: 'string', comment: 'Session unique identifier' },
						{ name: 'timestamp', type: 'timestamp', comment: 'Event timestamp (UTC)' },
						{ name: 'organization_id', type: 'string', comment: 'Organization identifier' },
						{ name: 'user_id', type: 'string', comment: 'User identifier (hashed)' },
						{ name: 'user_name', type: 'string', comment: 'User name from resource attributes' },
						{ name: 'terminal_type', type: 'string', comment: 'Terminal type' },
						// Resource attributes
						{ name: 'service_name', type: 'string', comment: 'Service name' },
						{ name: 'service_version', type: 'string', comment: 'Service version' },
						{ name: 'os_type', type: 'string', comment: 'Operating system type' },
						{ name: 'os_version', type: 'string', comment: 'Operating system version' },
						{ name: 'host_arch', type: 'string', comment: 'Host architecture' },
						// Custom resource attributes
						{ name: 'department', type: 'string', comment: 'Department name' },
						{ name: 'team_id', type: 'string', comment: 'Team identifier' },
						{ name: 'cost_center', type: 'string', comment: 'Cost center code' },
						// Event-specific fields
						{ name: 'prompt_length', type: 'int', comment: 'Prompt character length (user_prompt)' },
						{ name: 'prompt_id', type: 'string', comment: 'Prompt unique identifier' },
						{ name: 'tool_name', type: 'string', comment: 'Tool name (tool_result, tool_decision)' },
						{ name: 'success', type: 'boolean', comment: 'Tool execution success (tool_result)' },
						{ name: 'duration_ms', type: 'double', comment: 'Execution duration ms (tool_result, api_request, api_error)' },
						{ name: 'error', type: 'string', comment: 'Error message (tool_result, api_error)' },
						{ name: 'decision', type: 'string', comment: 'Tool decision accept/reject (tool_result, tool_decision)' },
						{ name: 'source', type: 'string', comment: 'Decision source (tool_result, tool_decision)' },
						{ name: 'tool_parameters', type: 'string', comment: 'Tool parameters JSON string (tool_result)' },
						{ name: 'tool_result_size_bytes', type: 'int', comment: 'Tool result size in bytes (tool_result)' },
						{ name: 'model', type: 'string', comment: 'Model name (api_request, api_error)' },
						{ name: 'speed', type: 'string', comment: 'API response speed mode (api_request)' },
						{ name: 'cost_usd', type: 'double', comment: 'API call cost USD (api_request)' },
						{ name: 'input_tokens', type: 'bigint', comment: 'Input tokens (api_request)' },
						{ name: 'output_tokens', type: 'bigint', comment: 'Output tokens (api_request)' },
						{ name: 'cache_read_tokens', type: 'bigint', comment: 'Cache read tokens (api_request)' },
						{ name: 'cache_creation_tokens', type: 'bigint', comment: 'Cache creation tokens (api_request)' },
						{ name: 'status_code', type: 'int', comment: 'HTTP status code (api_error)' },
						{ name: 'attempt', type: 'int', comment: 'Retry attempt number (api_error)' },
					]
				},
				partitionKeys: [
					{ name: 'year', type: 'string', comment: 'Year (YYYY)' },
					{ name: 'month', type: 'string', comment: 'Month (MM)' },
					{ name: 'day', type: 'string', comment: 'Day (DD)' },
					{ name: 'hour', type: 'string', comment: 'Hour (HH, UTC)' },
				],
			},
		});
		table.addDependency(database);
		this.glueTableName = "events";

		//-----------------------------------------------
		// Firehose를 위한 IAM 역할
		//-----------------------------------------------
		const firehoseRole = new iam.Role(this, "FirehoseRole", {
			roleName: "ClaudeCodeEventsFirehoseRole",
			assumedBy: new iam.ServicePrincipal("firehose.amazonaws.com"),
		});
		eventsBucket.grantReadWrite(firehoseRole);
		firehoseRole.addToPolicy(
			new iam.PolicyStatement({
				actions: [
					"glue:GetTable",
					"glue:GetTableVersion",
					"glue:GetTableVersions"
				],
				resources: [
					`arn:aws:glue:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:catalog`,
					`arn:aws:glue:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:database/${glueDatabaseName}`,
					`arn:aws:glue:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:table/${glueDatabaseName}/${this.glueTableName}`
				],
			}),
		);

		// Firehose 에러 로그를 위한 CloudWatch 로그 그룹
		const firehoseLogGroup = new logs.LogGroup(this, "FirehoseLogGroup", {
			logGroupName: "/aws/kinesisfirehose/claude-code-events-stream",
			retention: logs.RetentionDays.TWO_WEEKS,
			removalPolicy: cdk.RemovalPolicy.DESTROY,
		});

		firehoseRole.addToPolicy(
			new iam.PolicyStatement({
				actions: [
					"logs:PutLogEvents",
					"logs:CreateLogStream",
				],
				resources: [firehoseLogGroup.logGroupArn],
			}),
		);

		//-----------------------------------------------
		// 변환을 위한 Lambda 함수: CloudWatch Logs Envelope 포맷 -> Parquet를 위한 Flat JSON 포맷
		//-----------------------------------------------
		// CloudWatch Logs 구독 필터가 gzip+base64 envelope 포맷으로 데이터를 전송하면,
		// 이 Lambda 함수는 envelope를 디코딩하여 ADOT로부터 OTLP 로그 레코드를 추출하고,
		// Parquet 변환을 위해 Glue 스키마에 맞는 평면 JSON 형태로 변환합니다.
		const transformerFunction = new lambda.Function(this, "ClaudeCodeEventsFirehoseTransformerFunction", {
			functionName: "ClaudeCodeEventsFirehoseTransformer",
			runtime: lambda.Runtime.PYTHON_3_12,
			handler: "index.handler",
			code: lambda.Code.fromAsset(path.join(__dirname, "../../functions/claude-code-telemetry/events-firehose-transformer")),
			timeout: cdk.Duration.minutes(5),
			memorySize: 512,
		});
		// Grant Firehose permission to invoke the Lambda function.
		transformerFunction.grantInvoke(firehoseRole);

		//-----------------------------------------------
		// Firehose Delivery 스트림: Parquet 변환 + 시간별 파티셔닝된 S3 버킷으로 전달
		//-----------------------------------------------
		const firehoseStream = new firehose.CfnDeliveryStream(this, "ClaudeCodeEventsFirehoseStream", {
			deliveryStreamName: "claude-code-events-stream",
			deliveryStreamType: "DirectPut",
			extendedS3DestinationConfiguration: {
				bucketArn: eventsBucket.bucketArn,
				roleArn: firehoseRole.roleArn,
				prefix: 'year=!{timestamp:yyyy}/month=!{timestamp:MM}/day=!{timestamp:dd}/hour=!{timestamp:HH}/',
				errorOutputPrefix: 'errors/!{firehose:error-output-type}/year=!{timestamp:yyyy}/month=!{timestamp:MM}/day=!{timestamp:dd}/hour=!{timestamp:HH}/',
				bufferingHints: {
					intervalInSeconds: 300,
					sizeInMBs: 128,
				},
				compressionFormat: "UNCOMPRESSED", // 아래에서 Parquet의 자체 SerDe으로 압축/변환하기 때문에 Firehose에서는 압축하지 않음
				cloudWatchLoggingOptions: {
					enabled: true,
					logGroupName: firehoseLogGroup.logGroupName,
					logStreamName: "ClaudeCodeEventsFirehoseDeliveryLogs",
				},
				processingConfiguration: {
					enabled: true,
					processors: [
						{
							type: "Lambda",
							parameters: [
								{
									parameterName: "LambdaArn",
									parameterValue: transformerFunction.functionArn,
								},
								{
									parameterName: "BufferSizeInMBs",
									parameterValue: "3", // Lambda가 최대 3MB까지 처리하도록 설정 (최대 6MB까지 가능하지만, Lambda 타임아웃과 메모리 설정에 따라 적절히 조정)
								},
								{
									parameterName: "BufferIntervalInSeconds",
									parameterValue: "60",
								},
							],
						},
					],
				},
				dynamicPartitioningConfiguration: {
					enabled: false, // 파티션은 Lambda에서 S3 이벤트 기반으로 직접 등록하기 때문에 Firehose의 동적 파티셔닝 기능은 사용하지 않음
				},
				dataFormatConversionConfiguration: {
					enabled: true, // Lambda에서 JSON으로 평면화하고, Firehose에서 Parquet으로 변환
					inputFormatConfiguration: {
						deserializer: {
							openXJsonSerDe: {},
						},
					},
					outputFormatConfiguration: {
						serializer: {
							parquetSerDe: {
								compression: "SNAPPY",
							},
						},
					},
					schemaConfiguration: {
						catalogId: cdk.Aws.ACCOUNT_ID,
						databaseName: this.glueDatabaseName,
						tableName: this.glueTableName,
						region: cdk.Aws.REGION,
						roleArn: firehoseRole.roleArn,
						versionId: "LATEST",
					},
				},
			},
		});

		// Firehose는 Glue 테이블 스키마를 참조하여 Parquet 변환을 수행하기 때문에, Glue 테이블이 먼저 생성된 후에 Firehose 스트림이 생성되도록 의존성을 추가합니다.
		firehoseStream.addDependency(table);

		// IAM 정책이 Firehose 생성 이전에 완전히 Propagation 되도록 의존성 추가
		const defaultPolicy = firehoseRole.node.findChild("DefaultPolicy").node.defaultChild as cdk.CfnResource;
		if (defaultPolicy) {
			firehoseStream.addDependency(defaultPolicy);
		}

		this.firehoseStreamArn = firehoseStream.attrArn;
		this.firehoseStreamName = firehoseStream.deliveryStreamName || "claude-code-events-stream";

		//-----------------------------------------------
		// 텔리메트리 이벤트를 위한 CloudWatch 로그 그룹 (ADOT -> CloudWatch 로그 그룹 -> Firehose)
		//-----------------------------------------------
		const claudeCodeEventsLogGroup = new logs.LogGroup(this, "ClaudeCodeEventsLogGroup", {
			logGroupName: "/claude-code/telemetry-events",
			retention: logs.RetentionDays.ONE_WEEK,
			removalPolicy: cdk.RemovalPolicy.DESTROY,
		});
		this.logGroupName = claudeCodeEventsLogGroup.logGroupName;
		this.logGroupArn = claudeCodeEventsLogGroup.logGroupArn;

		//-----------------------------------------------
		// CloudWatch Logs의 Firehose용 구독 필터를 위한 IAM 역할
		//-----------------------------------------------
		const firehoseSubscriptionFilterRole = new iam.Role(this, "ClaudeCodeEventsCloudWatchFirehoseSubscriptionFilterRole", {
			roleName: "ClaudeCodeEventsCloudWatchFirehoseSubscriptionFilterRole",
			assumedBy: new iam.ServicePrincipal(`logs.${cdk.Aws.REGION}.amazonaws.com`),
		});
		firehoseSubscriptionFilterRole.addToPolicy(
			new iam.PolicyStatement({
				actions: ["firehose:PutRecord", "firehose:PutRecordBatch"],
				resources: [firehoseStream.attrArn],
			}),
		);

		//-----------------------------------------------
		// 구독 필터: CloudWatch 로그 그룹 -> Firehose Delivery 스트림
		//-----------------------------------------------
		const firehoseSubscriptionFilter = new logs.CfnSubscriptionFilter(this, "ClaudeCodeEventsFirehoseSubscriptionFilter", {
			logGroupName: claudeCodeEventsLogGroup.logGroupName,
			filterPattern: "", // 모든 로그 이벤트를 필터링 (필요에 따라 특정 패턴으로 필터링 가능)
			destinationArn: firehoseStream.attrArn,
			roleArn: firehoseSubscriptionFilterRole.roleArn,
		});

		// IAM 정책이 구독 필터 생성 이전에 완전히 Propagation 되도록 의존성 추가
		const firehoseSubscriptionFilterPolicy = firehoseSubscriptionFilterRole.node.findChild("DefaultPolicy").node.defaultChild as cdk.CfnResource;
		if (firehoseSubscriptionFilterPolicy) {
			firehoseSubscriptionFilter.addDependency(firehoseSubscriptionFilterPolicy);
		}

		//------------------------------------------------
		// S3 버킷에 새 객체가 생성될 때마다 Glue 파티션을 등록하는 Lambda 함수
		// S3 이벤트 -> 이벤트 브릿지 -> Lambda 함수 -> Glue BatchCreatePartition API 호출
		//------------------------------------------------
		const claudeCodeEventsPartitionRegisterFunction = new lambda.Function(this, "ClaudeCodeEventsPartitionRegisterFunction", {
			functionName: "ClaudeCodeEventsPartitionRegisterFunction",
			runtime: lambda.Runtime.PYTHON_3_12,
			handler: "index.handler",
			code: lambda.Code.fromInline(`
import boto3, os, re, json

glue = boto3.client('glue')

DB = os.environ['GLUE_DATABASE']
TABLE = os.environ['GLUE_TABLE']
BUCKET = os.environ['EVENTS_BUCKET']

PARTITION_RE = re.compile(
    r'year=(?P<year>\\d{4})/month=(?P<month>\\d{2})/day=(?P<day>\\d{2})/hour=(?P<hour>\\d{2})/'
)

def handler(event, context):
    key = event['detail']['object']['key']

    m = PARTITION_RE.search(key)
    if not m:
        print(f'Skipping key with no partition pattern: {key}')
        return {'status': 'skipped', 'key': key}

    year, month, day, hour = m.group('year'), m.group('month'), m.group('day'), m.group('hour')
    location = f's3://{BUCKET}/year={year}/month={month}/day={day}/hour={hour}/'

    # Get table StorageDescriptor so partition inherits the same Serde/format
    table_resp = glue.get_table(DatabaseName=DB, Name=TABLE)
    sd = table_resp['Table']['StorageDescriptor']

    partition_input = {
        'Values': [year, month, day, hour],
        'StorageDescriptor': {
            'Columns': sd['Columns'],
            'Location': location,
            'InputFormat': sd['InputFormat'],
            'OutputFormat': sd['OutputFormat'],
            'SerdeInfo': sd['SerdeInfo'],
            'Compressed': sd.get('Compressed', False),
            'StoredAsSubDirectories': sd.get('StoredAsSubDirectories', False),
        },
    }

    try:
        glue.batch_create_partition(
            DatabaseName=DB,
            TableName=TABLE,
            PartitionInputList=[partition_input],
        )
        print(f'Registered partition: year={year}/month={month}/day={day}/hour={hour}')
        return {'status': 'created', 'partition': [year, month, day, hour]}
    except glue.exceptions.AlreadyExistsException:
        print(f'Partition already exists: year={year}/month={month}/day={day}/hour={hour}')
        return {'status': 'exists', 'partition': [year, month, day, hour]}
`),
			timeout: cdk.Duration.minutes(3),
			memorySize: 256,
			environment: {
				GLUE_DATABASE: this.glueDatabaseName,
				GLUE_TABLE: this.glueTableName,
				EVENTS_BUCKET: eventsBucket.bucketName,
			},
		});

		claudeCodeEventsPartitionRegisterFunction.role!.addToPrincipalPolicy(
			new iam.PolicyStatement({
				actions: [
					"glue:BatchCreatePartition",
					"glue:GetTable",
				],
				resources: [
					`arn:aws:glue:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:catalog`,
					`arn:aws:glue:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:database/${this.glueDatabaseName}`,
					`arn:aws:glue:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:table/${this.glueDatabaseName}/${this.glueTableName}`,
				],
			}),
		);

		// 이벤트 브릿지 규칙: S3 객체 생성 이벤트 -> 객체 Matching 규칙 -> Lambda 함수 트리거
		new events.Rule(this, "ClaudeCodeEventsPartitionRegisterRule", {
			ruleName: "ClaudeCodeEventsPartitionRegisterRule",
			eventPattern: {
				source: ["aws.s3"],
				detailType: ["Object Created"],
				detail: {
					bucket: {
						name: [eventsBucket.bucketName],
					},
					object: {
						key: [
							{prefix: "year="}, // S3 객체 키가 'year='로 시작하는 경우에만 트리거 (즉, Firehose가 새 Parquet 파일을 생성할 때)
						],
					},
				},
			},
			targets: [new targets.LambdaFunction(claudeCodeEventsPartitionRegisterFunction)],
		});
	}
}