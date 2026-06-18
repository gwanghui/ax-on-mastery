import * as cdk from "aws-cdk-lib";
import * as grafana from "aws-cdk-lib/aws-grafana";
import * as iam from "aws-cdk-lib/aws-iam";
import { Construct } from "constructs";
import { Shared } from "../../../shared";
import { SystemConfig } from "../../../shared/types";

export interface ClaudeCodeTelemetryDashboardStackProps extends cdk.StackProps {
	readonly config: SystemConfig;
	readonly shared: Shared;
	/** AMP 워크스페이스 ARN (메트릭 스택으로부터) */
	readonly ampWorkspaceArn: string;
	/** AMP 워크스페이스 ID (메트릭 스택으로부터) */
	readonly ampWorkspaceId: string;
	/** Glue 데이터베이스 이름 (이벤트 스택으로부터) */
	readonly glueDatabaseName: string;
	/** S3 이벤트 버킷 ARN (이벤트 스택으로부터) */
	readonly eventsBucketArn: string;
}

export class ClaudeCodeTelemetryDashboardStack extends Construct {
	/** Grafana 워크스페이스 URL 엔드포인트 */
	public readonly grafanaEndpoint: string;
	
	constructor(
		private scope: Construct,
		id: string,
		props: ClaudeCodeTelemetryDashboardStackProps
	) {
		super(scope, id);

		//----------------------------------------------
		// Grafana 워크스페이스를 위한 IAM 역할 생성
		//----------------------------------------------
		const grafanaRole = new iam.Role(this, "ClaudeCodeTelemetryDashboardGrafanaRole", {
			roleName: "ClaudeCodeTelemetryDashboardGrafanaRole",
			assumedBy: new iam.ServicePrincipal("grafana.amazonaws.com"),
		});

		// AMP (Amazon Managed Prometheus) 읽기 권한
		grafanaRole.addToPolicy(new iam.PolicyStatement({
			effect: iam.Effect.ALLOW,
			actions: [
				"aps:QueryMetrics",
				"aps:GetSeries",
				"aps:GetLabels",
				"aps:GetMetricMetadata"
			],
			resources: [props.ampWorkspaceArn]
		}));

		// Athena 쿼리 권한
		grafanaRole.addToPolicy(new iam.PolicyStatement({
			effect: iam.Effect.ALLOW,
			actions: [
				"athena:GetQueryExecution",
				"athena:GetQueryResults",
				"athena:StartQueryExecution",
				"athena:StopQueryExecution",
				"athena:GetWorkGroup",
			],
			resources: [`arn:aws:athena:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:workgroup/*`],
		}));

		// Athena 카탈로그 List 권한 (리소스 레벨 권한 미지원)
		grafanaRole.addToPolicy(new iam.PolicyStatement({
			effect: iam.Effect.ALLOW,
			actions: [
				"athena:ListDataCatalogs",
				"athena:ListDatabases",
				"athena:ListWorkGroups",
			],
			resources: ["*"],
		}));

		// Athena 카탈로그 Get 권한 (리소스 레벨 권한 지원)
		grafanaRole.addToPolicy(new iam.PolicyStatement({
			effect: iam.Effect.ALLOW,
			actions: [
				"athena:GetDatabase",
				"athena:GetDataCatalog",
				"athena:GetTableMetadata",
				"athena:ListTableMetadata",
			],
			resources: [`arn:aws:athena:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:datacatalog/*`],
		}));

		// Glue 카탈로그 읽기 권한
		grafanaRole.addToPolicy(new iam.PolicyStatement({
			effect: iam.Effect.ALLOW,
			actions: [
				"glue:GetDatabase",
				"glue:GetDatabases",
				"glue:GetTable",
				"glue:GetTables",
				"glue:GetPartitions",
			],
			resources: [
				`arn:aws:glue:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:catalog`,
				`arn:aws:glue:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:database/${props.glueDatabaseName}`,
				`arn:aws:glue:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:table/${props.glueDatabaseName}/*`,				
			],
		}));

		// Athena 소스 데이터 조회 및 쿼리 결과 저장을 위한 S3 읽기, 쓰기 권한
		grafanaRole.addToPolicy(new iam.PolicyStatement({
			effect: iam.Effect.ALLOW,
			actions: [
				"s3:GetObject",
				"s3:ListBucket",
				"s3:GetBucketLocation",
				"s3:PutObject",
			],
			resources: [
				props.eventsBucketArn,
				`${props.eventsBucketArn}/*`,
				// Athena 쿼리 결과 버킷 (기본 위치)
				`arn:aws:s3:::aws-athena-query-results-${cdk.Stack.of(this).account}-${cdk.Stack.of(this).region}`,
				`arn:aws:s3:::aws-athena-query-results-${cdk.Stack.of(this).account}-${cdk.Stack.of(this).region}/*`,
				// Athena 워크그룹 출력 위치는 위와 동일한 위치 사용
			],
		}));

		//----------------------------------------------
		const grafanaWorkspace = new grafana.CfnWorkspace(this, "ClaudeCodeTelemetryDashboardGrafanaWorkspace", {
			name: "ClaudeCodeTelemetryDashboardGrafanaWorkspace",
			description: "Claude Code Telemetry Observablity Dashboard",
			accountAccessType: "CURRENT_ACCOUNT",
			authenticationProviders: ["AWS_SSO"],
			permissionType: "SERVICE_MANAGED",
			roleArn: grafanaRole.roleArn,
			dataSources: ["PROMETHEUS", "ATHENA"],
			grafanaVersion: "10.4",
			pluginAdminEnabled: true,  // Enable plugin management in Grafana UI
		});

		this.grafanaEndpoint = grafanaWorkspace.attrEndpoint;
	}
}