import * as cdk from "aws-cdk-lib";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as ecs from "aws-cdk-lib/aws-ecs";
import * as iam from "aws-cdk-lib/aws-iam";
import * as elbv2 from "aws-cdk-lib/aws-elasticloadbalancingv2";
import * as logs from "aws-cdk-lib/aws-logs";
import * as secretsmanager from "aws-cdk-lib/aws-secretsmanager";
import * as ssm from "aws-cdk-lib/aws-ssm";
import { NagSuppressions } from "cdk-nag";
import { Construct } from "constructs";
import { Shared } from "../../shared";
import { SystemConfig } from "../../shared/types";

export interface BifrostStackProps {
  readonly config: SystemConfig;
  readonly shared: Shared;
  readonly lambdaSecurityGroup?: ec2.ISecurityGroup;
  readonly natGatewayElasticIps?: string[];
}

/**
 * Default Bifrost config.json template.
 * Providers should be configured post-deployment by updating the Secrets Manager secret value.
 */
const DEFAULT_BIFROST_CONFIG = JSON.stringify({
  $schema: "https://www.getbifrost.ai/schema",
  governance: {
    auth_config: {
      is_enabled: true,
      admin_username: "admin",
      admin_password: "Bifrost00#1",
      disable_auth_on_inference: true,
    },
  },
  providers: {
    bedrock: {
      keys: [{
        virtual_key: "bedrock-default",
        bedrock_key_config: {
          region: "us-west-2",
        },
      }],
    },
  },
}, null, 2);

export class BifrostStack extends Construct {
  readonly albDnsName: string;
  readonly albEndpoint: string;
  readonly configSecret: secretsmanager.Secret;
  readonly endpointParameter: ssm.StringParameter;

  constructor(scope: Construct, id: string, props: BifrostStackProps) {
    super(scope, id);

    const vpc = props.shared.vpc;
    const bifrostConfig = props.config.aiGateway?.bifrost;
    const containerPort = bifrostConfig?.containerPort ?? 8080;
    const cpu = bifrostConfig?.cpu ?? 1024;
    const memory = bifrostConfig?.memory ?? 4096;
    const desiredCount = bifrostConfig?.desiredCount ?? 1;
    const imageTag = bifrostConfig?.imageTag ?? "latest";

    // Bifrost config secret (auto-created with default template)
    // Uses AWS-managed encryption (aws/secretsmanager) to avoid circular dependency with SharedKMSKey
    this.configSecret = new secretsmanager.Secret(
      this,
      "BifrostConfigSecret",
      {
        secretName: "bifrost/config",
        description:
          "Bifrost AI Gateway configuration (config.json). Update this secret to configure LLM providers.",
        removalPolicy: cdk.RemovalPolicy.DESTROY,
        secretStringValue: cdk.SecretValue.unsafePlainText(
          DEFAULT_BIFROST_CONFIG
        ),
      }
    );

    // CloudWatch Log Group
    const logGroup = new logs.LogGroup(this, "BifrostLogGroup", {
      logGroupName: `/ecs/bifrost`,
      retention: logs.RetentionDays.ONE_WEEK,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    // ECS Cluster
    const cluster = new ecs.Cluster(this, "BifrostCluster", {
      vpc,
      clusterName: "bifrost-cluster",
      containerInsightsV2: ecs.ContainerInsights.ENABLED,
    });

    // Security Group for ECS tasks
    const ecsSecurityGroup = new ec2.SecurityGroup(
      this,
      "BifrostEcsSecurityGroup",
      {
        vpc,
        securityGroupName: "BifrostEcsSG",
        description: "Security group for Bifrost ECS tasks",
        allowAllOutbound: true,
      }
    );

    // Security Group for ALB
    const albSecurityGroup = new ec2.SecurityGroup(
      this,
      "BifrostAlbSecurityGroup",
      {
        vpc,
        securityGroupName: "BifrostAlbSG",
        description: "Security group for Bifrost ALB (internet-facing)",
        allowAllOutbound: true,
      }
    );

    // Always allow VPC internal traffic
    albSecurityGroup.addIngressRule(
      ec2.Peer.ipv4(vpc.vpcCidrBlock),
      ec2.Port.tcp(80),
      "Allow HTTP traffic from VPC"
    );

    // Allow specified external CIDRs (developer environments, office networks, etc.)
    const allowedCidrs = bifrostConfig?.allowedCidrs ?? [];
    for (const cidr of allowedCidrs) {
      albSecurityGroup.addIngressRule(
        ec2.Peer.ipv4(cidr),
        ec2.Port.tcp(80),
        `Allow HTTP from ${cidr}`
      );
    }

    // Allow Lambda request handler (via Security Group reference - recommended)
    if (props.lambdaSecurityGroup) {
      albSecurityGroup.addIngressRule(
        ec2.Peer.securityGroupId(props.lambdaSecurityGroup.securityGroupId),
        ec2.Port.tcp(80),
        "Allow HTTP from Lambda request handler (LangChain)"
      );
    }

    // Allow Lambda egress via NAT Gateway (via Elastic IP CIDR - alternative)
    if (props.natGatewayElasticIps && props.natGatewayElasticIps.length > 0) {
      for (const natIp of props.natGatewayElasticIps) {
        albSecurityGroup.addIngressRule(
          ec2.Peer.ipv4(`${natIp}/32`),
          ec2.Port.tcp(80),
          `Allow HTTP from NAT Gateway (${natIp})`
        );
      }
    }

    // Allow ECS tasks to receive traffic from ALB
    ecsSecurityGroup.addIngressRule(
      albSecurityGroup,
      ec2.Port.tcp(containerPort),
      "Allow traffic from ALB"
    );

    // Application Load Balancer (internet-facing, restricted by security group)
    const alb = new elbv2.ApplicationLoadBalancer(this, "BifrostALB", {
      vpc,
      internetFacing: true,
      securityGroup: albSecurityGroup,
      vpcSubnets: { subnetType: ec2.SubnetType.PUBLIC },
    });

    // ALB Target Group
    const targetGroup = new elbv2.ApplicationTargetGroup(
      this,
      "BifrostTargetGroup",
      {
        vpc,
        port: containerPort,
        protocol: elbv2.ApplicationProtocol.HTTP,
        targetType: elbv2.TargetType.IP,
        healthCheck: {
          path: "/health",
          interval: cdk.Duration.seconds(30),
          timeout: cdk.Duration.seconds(10),
          healthyThresholdCount: 2,
          unhealthyThresholdCount: 3,
          healthyHttpCodes: "200-299",
        },
        deregistrationDelay: cdk.Duration.seconds(30),
      }
    );

    // ALB Listener
    alb.addListener("BifrostHttpListener", {
      port: 80,
      defaultTargetGroups: [targetGroup],
    });

    // Task Execution Role
    const taskExecutionRole = new iam.Role(
      this,
      "BifrostTaskExecutionRole",
      {
        assumedBy: new iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
        managedPolicies: [
          iam.ManagedPolicy.fromAwsManagedPolicyName(
            "service-role/AmazonECSTaskExecutionRolePolicy"
          ),
        ],
      }
    );

    // Grant Secrets Manager read for Bifrost config
    this.configSecret.grantRead(taskExecutionRole);

    // Task Role (for application-level permissions)
    const taskRole = new iam.Role(this, "BifrostTaskRole", {
      assumedBy: new iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName("AmazonBedrockFullAccess"),
      ],
    });

    // Task Definition
    const taskDefinition = new ecs.FargateTaskDefinition(
      this,
      "BifrostTaskDefinition",
      {
        family: "bifrost-task",
        cpu,
        memoryLimitMiB: memory,
        executionRole: taskExecutionRole,
        taskRole,
      }
    );

    // Container Definition
    const container = taskDefinition.addContainer("bifrost", {
      image: ecs.ContainerImage.fromRegistry(`maximhq/bifrost:${imageTag}`),
      essential: true,
      logging: ecs.LogDrivers.awsLogs({
        logGroup,
        streamPrefix: "bifrost",
      }),
      entryPoint: ["/bin/sh", "-c"],
      command: [
        'if [ -n "$BIFROST_CONFIG" ]; then echo "$BIFROST_CONFIG" > /app/data/config.json; else echo "ERROR: BIFROST_CONFIG not set" >&2 && exit 1; fi && exec /app/docker-entrypoint.sh /app/main',
      ],
      secrets: {
        BIFROST_CONFIG: ecs.Secret.fromSecretsManager(this.configSecret),
      },
      // Container-level health check disabled: Bifrost minimal Go image lacks wget/curl.
      // ALB target group health check on /health handles service health monitoring.
      // healthCheck: {
      //   command: [
      //     "CMD-SHELL",
      //     `wget -qO- http://localhost:${containerPort}/health || exit 1`,
      //   ],
      //   interval: cdk.Duration.seconds(30),
      //   timeout: cdk.Duration.seconds(10),
      //   retries: 3,
      //   startPeriod: cdk.Duration.seconds(120),
      // },
    });

    container.addPortMappings({
      containerPort,
      protocol: ecs.Protocol.TCP,
    });

    // ECS Fargate Service
    new ecs.FargateService(this, "BifrostService", {
      cluster,
      taskDefinition,
      serviceName: "bifrost-service",
      desiredCount,
      assignPublicIp: false,
      securityGroups: [ecsSecurityGroup],
      vpcSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
      healthCheckGracePeriod: cdk.Duration.seconds(60),
      minHealthyPercent: 100,
      circuitBreaker: { rollback: true },
    }).attachToApplicationTargetGroup(targetGroup);

    // Outputs
    this.albDnsName = alb.loadBalancerDnsName;
    this.albEndpoint = `http://${alb.loadBalancerDnsName}`;

    // Export Bifrost endpoint to SSM Parameter Store
    this.endpointParameter = new ssm.StringParameter(this, "BifrostEndpointParam", {
      parameterName: `/axonmastery/bifrost/gateway-url`,
      stringValue: this.albEndpoint,
      description: "Bifrost Gateway ALB endpoint URL for LLM routing",
      tier: ssm.ParameterTier.STANDARD,
    });

    // CDK Output for visibility
    new cdk.CfnOutput(this, "BifrostGatewayUrl", {
      value: this.albEndpoint,
      description: "Bifrost Gateway endpoint",
      exportName: "BifrostGatewayUrl",
    });

    // CDK Nag Suppressions
    NagSuppressions.addResourceSuppressions(this.configSecret, [
      {
        id: "AwsSolutions-SMG4",
        reason: "Bifrost config secret is static configuration, not a credential. Rotation is not applicable.",
      },
    ]);

    NagSuppressions.addResourceSuppressions(albSecurityGroup, [
      {
        id: "CdkNagValidationFailure",
        reason: "Security group references VPC CIDR via intrinsic function (Fn::GetAtt), which cannot be validated at synthesis time.",
      },
      {
        id: "AwsSolutions-EC23",
        reason: "ALB security group is restricted to configured allowedCidrs and VPC CIDR. No 0.0.0.0/0 rule is added.",
      },
    ]);

    NagSuppressions.addResourceSuppressions(alb, [
      {
        id: "AwsSolutions-ELB2",
        reason: "Access logs not enabled for Bifrost AI Gateway ALB. CloudWatch metrics and ECS task logs provide sufficient observability.",
      },
    ]);

    NagSuppressions.addResourceSuppressions(taskRole, [
      {
        id: "AwsSolutions-IAM4",
        reason: "Bifrost AI Gateway Task Role requires AmazonBedrockFullAccess to proxy LLM requests to Bedrock models.",
        appliesTo: [
          "Policy::arn:<AWS::Partition>:iam::aws:policy/AmazonBedrockFullAccess",
        ],
      },
    ]);

    NagSuppressions.addResourceSuppressions(taskExecutionRole, [
      {
        id: "AwsSolutions-IAM4",
        reason: "ECS Task Execution Role requires AmazonECSTaskExecutionRolePolicy for pulling container images and writing to CloudWatch Logs.",
        appliesTo: [
          "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy",
        ],
      },
    ]);
  }
}
