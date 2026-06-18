/**
 * Claude Code Telemetry Stack
 *
 * This stack sets up the necessary AWS resources for collecting and processing telemetry data from Claude Code.
 * It includes resources such as S3 buckets, Lambda functions, AMP (Amazon Managed Prometheus) to ensure that telemetry data is securely stored and efficiently processed.
 *
 * The stack is designed to be modular and scalable, allowing for easy integration with other components of the observability infrastructure.
 */

import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import { Shared } from "../../shared";
import { SystemConfig } from "../../shared/types";
import { ClaudeCodeMetricsStack } from './metrics/claude-code-metrics-stack';
import { ClaudeCodeEventsStack } from './events/claude-code-events-stack';
import { ClaudeCodeTelemetryCollectorStack } from './collector/claude-code-telemetry-collector-stack';
import { ClaudeCodeTelemetryDashboardStack } from './dashboard/claucde-code-telemetry-dashboard-stack';

export interface ClaudeCodeTelemetryStackProps extends cdk.StackProps {
	readonly config: SystemConfig;
	readonly shared: Shared;
}

export class ClaudeCodeTelemetryStack extends Construct {
	private readonly collectorStack: ClaudeCodeTelemetryCollectorStack;
	private readonly dashboardStack: ClaudeCodeTelemetryDashboardStack;
	private readonly metricsStack: ClaudeCodeMetricsStack;

	constructor(
		private scope: Construct,
		id: string,
		props: ClaudeCodeTelemetryStackProps
	) {
		super(scope, id);

		// 메트릭 스택
		const metricsNestedStack = new cdk.NestedStack(
			this,
			"ClaudeCodeMetricsNestedStack"
		);
		this.metricsStack = new ClaudeCodeMetricsStack(
			metricsNestedStack,
			"ClaudeCodeMetricsStack",
			{
				config: props.config,
				shared: props.shared,
			}
		);

		// 이벤트 스택
		const eventsNestedStack = new cdk.NestedStack(
			this,
			"ClaudeCodeEventsNestedStack"
		);
		const eventsStack = new ClaudeCodeEventsStack(
			eventsNestedStack,
			"ClaudeCodeEventsStack",
			{
				config: props.config,
				shared: props.shared,
			}
		);

		// Collector 스택
		// (🚨 중요) 부모 스택의 VPC를 사용하고, CloudFormation은 할아버지 스택 <-> 손자 스택간 리소스 참조를 허용하지 않으므로 현재 스택에서 직접 생성.
		// (📌 참고) 만약 위에서 생성된 메트릭 및 이벤트 스택도 Shared VPC 참조가 필요하다면 같은 조치를 취할 것.
		this.collectorStack = new ClaudeCodeTelemetryCollectorStack(
			this,
			"ClaudeCodeTelemetryCollectorStack",
			{
				config: props.config,
				shared: props.shared,
				ampWorkspaceArn: this.metricsStack.ampWorkspaceArn,
				ampRemoteWriteEndpointUrl: this.metricsStack.ampRemoteWriteEndpointUrl,
				logGroupArn: eventsStack.logGroupArn,
				logGroupName: eventsStack.logGroupName
			}
		);

		// 대시보드 스택
		const dashboardNestedStack = new cdk.NestedStack(
			this,
			"ClaudeCodeTelemetryDashboardNestedStack"
		);
		this.dashboardStack = new ClaudeCodeTelemetryDashboardStack(
			dashboardNestedStack,
			"ClaudeCodeTelemetryDashboardStack",
			{
				config: props.config,
				shared: props.shared,
				ampWorkspaceArn: this.metricsStack.ampWorkspaceArn,
				ampWorkspaceId: this.metricsStack.ampWorkspaceId,
				glueDatabaseName: eventsStack.glueDatabaseName,
				eventsBucketArn: eventsStack.eventsBucketArn
			}
		);

		//-----------------------------------------------
		// 스택 출력
		//-----------------------------------------------
		new cdk.CfnOutput(this, "ClaudeCodeTelemetryGrpcCollectorEndpoint", {
			key: "ClaudeCodeTelemetryGrpcCollectorEndpoint",
			value: `${this.collectorStack.nlbDnsName}:4317`,
			description: "Claude Code Telemetry gRPC Collector Endpoint"
		});
		new cdk.CfnOutput(this, "ClaudeCodeTelemetryHttpCollectorEndpoint", {
			key: "ClaudeCodeTelemetryHttpCollectorEndpoint",
			value: `${this.collectorStack.nlbDnsName}:4318`,
			description: "Claude Code Telemetry HTTP Collector Endpoint"
		});
		new cdk.CfnOutput(this, "ClaudeCodeTelemetryGrafanaEndpoint", {
			key: "ClaudeCodeTelemetryGrafanaEndpoint",
			value: `https://${this.dashboardStack.grafanaEndpoint}`,
			description: "Grafana Workspace URL"
		});
		new cdk.CfnOutput(this, "ClaudeCodeTelemetryAmpRemoteWriteEndpoint", {
			key: "ClaudeCodeTelemetryAmpRemoteWriteEndpoint",
			value: this.metricsStack.ampRemoteWriteEndpointUrl,
			description: "Amazon Managed Prometheus (AMP) Remote Write Endpoint URL"
		});
		new cdk.CfnOutput(this, "ClaudeCodeTelemetryAmpRemoteQueryEndpoint", {
			key: "ClaudeCodeTelemetryAmpRemoteQueryEndpoint",
			value: this.metricsStack.ampRemoteQueryEndpointUrl,
			description: "Amazon Managed Prometheus (AMP) Remote Query Endpoint URL"
		});
	}

	// Public getters for parent stack to access outputs
	public get grpcCollectorEndpoint(): string {
		return `${this.collectorStack.nlbDnsName}:4317`;
	}

	public get httpCollectorEndpoint(): string {
		return `${this.collectorStack.nlbDnsName}:4318`;
	}

	public get grafanaEndpoint(): string {
		return `https://${this.dashboardStack.grafanaEndpoint}`;
	}

	public get ampRemoteWriteEndpointUrl(): string {
		return this.metricsStack.ampRemoteWriteEndpointUrl;
	}

	public get ampRemoteQueryEndpointUrl(): string {
		return this.metricsStack.ampRemoteQueryEndpointUrl;
	}
}