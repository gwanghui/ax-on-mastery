import * as cdk from "aws-cdk-lib";
import * as aps from "aws-cdk-lib/aws-aps";
import { Construct } from "constructs";
import { Shared } from "../../../shared";
import { SystemConfig } from "../../../shared/types";
import { Tags } from "aws-cdk-lib";

export interface ClaudeCodeMetricsStackProps extends cdk.StackProps {
	readonly config: SystemConfig;
	readonly shared: Shared;
}

export class ClaudeCodeMetricsStack extends Construct {
	/** IAM 정책을 위한 AMP (Amazon Managed Prometheus) ARN */
	public readonly ampWorkspaceArn: string;
	/** Collector 설정을 위한 AMP (Amazon Managed Prometheus) Workspace ID */
	public readonly ampWorkspaceId: string;
	/** AMP (Amazon Managed Prometheus) 원격 쓰기 엔드포인트 URL */
	public readonly ampRemoteWriteEndpointUrl: string;
	/** AMP (Amazon Managed Prometheus) 원격 쿼리 엔드포인트 URL */
	public readonly ampRemoteQueryEndpointUrl: string;

	constructor(
		private scope: Construct,
		id: string,
		props: ClaudeCodeMetricsStackProps
	) {
		super(scope, id);

		const ampWorkspace = new aps.CfnWorkspace(this, "ClaudeCodeMetricsWorkspace", {
			alias: "claude-code-metrics-amp-prod",
			tags: Object.entries(props.config.tags || {}).map(([key, value]) => ({ key, value }))
		});
		Tags.of(ampWorkspace).add("Purpose", "Claude Code Telemetry Metrics");

		this.ampWorkspaceArn = ampWorkspace.attrArn;
		this.ampWorkspaceId = ampWorkspace.attrWorkspaceId;
		this.ampRemoteWriteEndpointUrl = `https://aps-workspaces.${cdk.Stack.of(this).region}.amazonaws.com/workspaces/${ampWorkspace.attrWorkspaceId}/api/v1/remote_write`;
		this.ampRemoteQueryEndpointUrl = `https://aps-workspaces.${cdk.Stack.of(this).region}.amazonaws.com/workspaces/${ampWorkspace.attrWorkspaceId}/api/v1/query`;
	}
}