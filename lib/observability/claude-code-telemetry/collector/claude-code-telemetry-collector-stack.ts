import * as cdk from "aws-cdk-lib";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as ecs from "aws-cdk-lib/aws-ecs";
import * as iam from "aws-cdk-lib/aws-iam";
import * as elbv2 from "aws-cdk-lib/aws-elasticloadbalancingv2";
import * as logs from "aws-cdk-lib/aws-logs";
import * as fs from "fs";
import * as path from "path";
import { Construct } from "constructs";
import { Shared } from "../../../shared";
import { SystemConfig } from "../../../shared/types";

export interface ClaudeCodeTelemetryCollectorStackProps extends cdk.StackProps {
	readonly config: SystemConfig;
	readonly shared: Shared;
	/** AMP 워크스페이스 ARN (메트릭 스택으로부터) */
	readonly ampWorkspaceArn: string;
	/** AMP 원격 쓰기 URL (메트릭 스택으로부터) */
	readonly ampRemoteWriteEndpointUrl: string;
	/** CloudWatch 로그 그룹 ARN (이벤트 스택으로부터) */
	readonly logGroupArn: string;
	/** CloudWatch 로그 그룹 (이벤트 스택으로부터) */
	readonly logGroupName: string;
	/** ACM 인증서 ARN (옵션, TLS 터미네이션용) */
	readonly certificateArn?: string;
}

export class ClaudeCodeTelemetryCollectorStack extends Construct {
	/** NLB DNS 이름 (Claude Code -> OTLP 엔드포인트로 사용) */
	readonly nlbDnsName: string;

	constructor(
		scope: Construct,
		id: string,
		props: ClaudeCodeTelemetryCollectorStackProps
	) {
		super(scope, id);

		// 공통 리소스의 VPC 사용
		const vpc = props.shared.vpc;

		//----------------------------------------------
		// VPC에 ECS 클러스터를 위한 보안 그룹 생성
		//----------------------------------------------
		const ecsSecurityGroup = new ec2.SecurityGroup(
			this,
			"ClaudeCodeTelemetryCollectorEcsSecurityGroup",
			{
				vpc,
				securityGroupName: "ClaudeCodeTelemetryCollectorEcsSG",
				description: "Security group for Claude Code Telemetry Collector ECS tasks",
				allowAllOutbound: true,
			}
		);

		// NLB에서 ECS로 트래픽을 전송하므로 VPC의 CIDR 범위에서 인바운드 트래픽 허용
		ecsSecurityGroup.addIngressRule(
			ec2.Peer.ipv4(vpc.vpcCidrBlock),
			ec2.Port.tcp(4317),		// OpenTelemetry Collector의 기본 수신 포트 (gRPC)
			"Allow inbound traffic from VPC via NLB (OTLP gRPC)"
		);

		ecsSecurityGroup.addIngressRule(
			ec2.Peer.ipv4(vpc.vpcCidrBlock),
			ec2.Port.tcp(4318),		// OpenTelemetry Collector의 기본 수신 포트 (HTTP)
			"Allow inbound traffic from VPC via NLB (OTLP HTTP)"
		);

		ecsSecurityGroup.addIngressRule(
			ec2.Peer.ipv4(vpc.vpcCidrBlock),
			ec2.Port.tcp(13133),	// OpenTelemetry Collector의 Health Check 포트
			"Allow inbound traffic from VPC via NLB (Health Check)"
		);

		//----------------------------------------------
		// ADOT (AWS Distro for OpenTelemetry) Collector 설정 파일 로드.
		// 아래에서 "AOT_CONFIG_CONTENT" 환경 변수로 ECS 태스크에 전달됨.
		//----------------------------------------------
		const adotConfigFilePath = path.join(__dirname, "config", "adot-collector-config.yaml");
		const adotConfigContent = fs.readFileSync(adotConfigFilePath, "utf-8");

		//----------------------------------------------
		// ECS 클러스터 생성
		//----------------------------------------------
		const ecsCluster = new ecs.Cluster(this, "ClaudeCodeTelemetryCollectorCluster", {
			clusterName: "ClaudeCodeTelemetryCollectorCluster",
			vpc: vpc,
			containerInsightsV2: ecs.ContainerInsights.ENABLED
		});

		//----------------------------------------------
		// 태스크 실행 역할 (이미지 풀 권한과 CloudWatch Logs 쓰기 권한 포함)
		//----------------------------------------------
		const taskExecutionRole = new iam.Role(this, "ClaudeCodeTelemetryCollectorTaskExecutionRole", {
			roleName: "ClaudeCodeTelemetryCollectorTaskExecutionRole",
			assumedBy: new iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
			managedPolicies: [
				iam.ManagedPolicy.fromAwsManagedPolicyName("service-role/AmazonECSTaskExecutionRolePolicy")
			]
		});

		//----------------------------------------------
		// ECS 태스크 역할
		//----------------------------------------------
		const taskRole = new iam.Role(this, "ClaudeCodeTelemetryCollectorTaskRole", {
			roleName: "ClaudeCodeTelemetryCollectorTaskRole",
			assumedBy: new iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
		});

		// AMP (Amazon Managed Service for Prometheus)에 메트릭을 전송하기 위한 원격 쓰기 권한 추가
		taskRole.addToPolicy(new iam.PolicyStatement({
			actions: [
				"aps:RemoteWrite",
				"aps:GetSeries",
				"aps:GetLabels",
				"aps:GetMetricMetadata"
			],
			resources: [props.ampWorkspaceArn],
		}));

		// "awscloudwatchlogs" 익스포터가 CloudWatch Logs에 로그를 전송하기 위한 권한 추가
		taskRole.addToPolicy(
			new iam.PolicyStatement({
				actions: [
					"logs:CreateLogStream",
					"logs:PutLogEvents",
					"logs:DescribeLogGroups",
					"logs:DescribeLogStreams",
				],
				resources: [
					props.logGroupArn,
					`${props.logGroupArn}:*`	// 로그 그룹 내의 모든 로그 스트림에 대한 권한
				],
			}),
		);

		//----------------------------------------------
		// ECS 태스크 정의
		//----------------------------------------------
		const collectorTaskDefinition = new ecs.FargateTaskDefinition(this, "ClaudeCodeTelemetryCollectorTaskDefinition", {
			family: "ClaudeCodeTelemetryCollectorTaskFamily",
			cpu: 1024,	// 1 vCPU
			memoryLimitMiB: 2048,	// 2 GB
			executionRole: taskExecutionRole,
			taskRole: taskRole,
		});

		const collectorLogGroup = new logs.LogGroup(this, "ClaudeCodeTelemetryCollectorLogGroup", {
			logGroupName: `/ecs/claude-code-telemetry-collector`,
			retention: logs.RetentionDays.TWO_WEEKS,
			removalPolicy: cdk.RemovalPolicy.DESTROY,
		});

		//----------------------------------------------
		// ADOT 컬렉터 설정은 AOT_CONFIG_CONTENT 환경 변수를 통하여 주입됩니다.
		// ADOT는 기본적으로 AOT_CONFIG_CONTENT 환경 변수를 읽어서 런타임에 설정을 구성합니다. (--config 플래그 불필요).
		// 아래 환경 변수는 ADOT 컬렉터가 시작될 때 참조되며, 태스크 정의에서 환경 변수로 설정 내용을 전달하면 됩니다.
		// ${AWS_REGION}								-> 
		// ${AMP_REMOTE_WRITE_ENDPOINT}	->
		// ${CW_LOG_GROUP_NAME}					->
		//----------------------------------------------
		collectorTaskDefinition.addContainer("ClaudeCodeTelemetryCollectorContainer", {
			containerName: "ClaudeCodeTelemetryCollectorContainer",
			// https://gallery.ecr.aws/aws-observability/aws-otel-collector
			image: ecs.ContainerImage.fromRegistry("public.ecr.aws/aws-observability/aws-otel-collector:v0.47.0"),
			portMappings: [
				{ containerPort: 4317, protocol: ecs.Protocol.TCP },	// OTLP gRPC
				{ containerPort: 4318, protocol: ecs.Protocol.TCP },	// OTLP HTTP
				{ containerPort: 13133, protocol: ecs.Protocol.TCP },	// Health Check
			],
			logging: ecs.LogDrivers.awsLogs({
				logGroup: collectorLogGroup,
				streamPrefix: "adot",
			}),
			environment: {
				AOT_CONFIG_CONTENT: adotConfigContent,
				AWS_REGION: cdk.Stack.of(this).region,
				AMP_REMOTE_WRITE_ENDPOINT: props.ampRemoteWriteEndpointUrl,
				CW_LOG_GROUP_NAME: props.logGroupName,
			},
			// ECS 컨테이너 차원의 헬스 체크 미사용.
			// ADOT 컬렉터는 Scratch 기반 이미지를 사용하며 쉘 (sh/bash), wget, 혹은 curl과 같은 명령이 없습니다.
			// 따라서 "health_check" 익스텐션 기반의 NLB 타겟 그룹의 HTTP 헬스 체크를 사용하여 헬스 모니터링을 수행합니다.
		});

		//----------------------------------------------
		// Fargate 서비스
		//----------------------------------------------
		const collectorService = new ecs.FargateService(this, "ClaudeCodeTelemetryCollectorService", {
			serviceName: "ClaudeCodeTelemetryCollectorService",
			cluster: ecsCluster,
			taskDefinition: collectorTaskDefinition,
			desiredCount: 1,
			minHealthyPercent: 100,
			maxHealthyPercent: 200,
			securityGroups: [ecsSecurityGroup],
			vpcSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
			assignPublicIp: false,
			circuitBreaker: { rollback: true },
		});

		// 오토스케일링: 최소 1, 최대 5, CPU 타겟 70%로 설정
		const scaling = collectorService.autoScaleTaskCount({
			minCapacity: 1,
			maxCapacity: 5
		});
		scaling.scaleOnCpuUtilization("CpuScaling", {
			targetUtilizationPercent: 70,
			scaleInCooldown: cdk.Duration.seconds(300),
			scaleOutCooldown: cdk.Duration.seconds(60),
		});

		//----------------------------------------------
		// NLB (Network Load Balancer) 생성
		// (🚨 중요) 개발용으로 Internet-facing 설정을 true로 설정
		//----------------------------------------------
		const nlb = new elbv2.NetworkLoadBalancer(this, "ClaudeCodeTelemetryCollectorNLB", {
			loadBalancerName: "ClaudeCodeTelemetryCollectorNLB",
			vpc,
			internetFacing: true,
			crossZoneEnabled: true,
		});

		//----------------------------------------------
		// 헬스 체크가 활성화된 gRPC 타겟 그룹 (포트 4317)
		//----------------------------------------------
		const grpcTargetGroup = new elbv2.NetworkTargetGroup(this, "ClaudeCodeTelemetryCollectorGrpcTargetGroup", {
			targetGroupName: "CollectorGrpcTargetGroup",
			port: 4317,
			protocol: elbv2.Protocol.TCP,
			targetType: elbv2.TargetType.IP,
			vpc,
			deregistrationDelay: cdk.Duration.seconds(30),	// 태스크 종료 시 NLB에서 IP 제거까지의 지연 시간 (기본 300초 -> 30초로 단축)
			healthCheck: {
				protocol: elbv2.Protocol.HTTP,
				port: String(13133),	// ADOT 컬렉터의 헬스 체크 포트
				path: '/',
				healthyThresholdCount: 2,
				unhealthyThresholdCount: 3,
				interval: cdk.Duration.seconds(30),
				timeout: cdk.Duration.seconds(5),
			},
		});

		//----------------------------------------------
		// 헬스 체크가 활성화된 HTTP 타겟 그룹 (포트 4318)
		//----------------------------------------------
		const httpTargetGroup = new elbv2.NetworkTargetGroup(this, "ClaudeCodeTelemetryCollectorHttpTargetGroup", {
			targetGroupName: "CollectorHttpTargetGroup",
			port: 4318,
			protocol: elbv2.Protocol.TCP,
			targetType: elbv2.TargetType.IP,
			vpc,
			deregistrationDelay: cdk.Duration.seconds(30),	// 태스크 종료 시 NLB에서 IP 제거까지의 지연 시간 (기본 300초 -> 30초로 단축)
			healthCheck: {
				protocol: elbv2.Protocol.HTTP,
				port: String(13133),	// ADOT 컬렉터의 헬스 체크 포트
				path: '/',
				healthyThresholdCount: 2,
				unhealthyThresholdCount: 3,
				interval: cdk.Duration.seconds(30),
				timeout: cdk.Duration.seconds(5),
			},
		});

		//----------------------------------------------
		// NLB TLS 리스너
		// * ACM 인증서가 주어지면 TLS 터미네이션 사용
		// * 그렇지 않으면 일반 TCP 리스너 사용 (dev/test 환경 가정)
		//----------------------------------------------
		if (props.certificateArn) {
			const listenerCerttificate = elbv2.ListenerCertificate.fromArn(props.certificateArn);

			nlb.addListener("ClaudeCodeTelemetryCollectorGrpcTlsListener", {
				port: 4317,
				protocol: elbv2.Protocol.TLS,
				certificates: [listenerCerttificate],
				sslPolicy: elbv2.SslPolicy.RECOMMENDED_TLS,
				defaultTargetGroups: [grpcTargetGroup],
			});

			nlb.addListener("ClaudeCodeTelemetryCollectorHttpTlsListener", {
				port: 4318,
				protocol: elbv2.Protocol.TLS,
				certificates: [listenerCerttificate],
				sslPolicy: elbv2.SslPolicy.RECOMMENDED_TLS,
				defaultTargetGroups: [httpTargetGroup],
			});
		} else {
			nlb.addListener("ClaudeCodeTelemetryCollectorGrpcTcpListener", {
				port: 4317,
				protocol: elbv2.Protocol.TCP,
				defaultTargetGroups: [grpcTargetGroup],
			});

			nlb.addListener("ClaudeCodeTelemetryCollectorHttpTcpListener", {
				port: 4318,
				protocol: elbv2.Protocol.TCP,
				defaultTargetGroups: [httpTargetGroup],
			});
		}

		// 서비스를 타겟 그룹에 부착
		collectorService.attachToNetworkTargetGroup(grpcTargetGroup);
		collectorService.attachToNetworkTargetGroup(httpTargetGroup);

		this.nlbDnsName = nlb.loadBalancerDnsName;
	}
}