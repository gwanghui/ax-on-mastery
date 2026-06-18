import { Construct } from 'constructs';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as ssm from 'aws-cdk-lib/aws-ssm';
import { NagSuppressions } from "cdk-nag";

export interface Neo4jProps {
  allowedIp: string;
}

export class Neo4j extends Construct {
  public readonly instance: ec2.Instance;

  constructor(scope: Construct, id: string, props?: Neo4jProps) {
    super(scope, id);

    const instanceType = "t3.xlarge";

    const amiId = ssm.StringParameter.valueForTypedStringParameterV2(
      this,
      "/aws/service/canonical/ubuntu/server/22.04/stable/current/amd64/hvm/ebs-gp2/ami-id"
    );

    const vpc = new ec2.Vpc(this, "Neo4jVPC", {
      cidr: "10.0.0.0/16",
      maxAzs: 1,
      subnetConfiguration: [
        {
          cidrMask: 24,
          name: "Neo4jSubnet",
          subnetType: ec2.SubnetType.PUBLIC,
        },
      ],
    });

    const subnet = vpc.publicSubnets[0];

    // VPC Flow Log 설정 추가
    new ec2.FlowLog(this, "Neo4jVpcFlowLog", {
      resourceType: ec2.FlowLogResourceType.fromVpc(vpc),
      destination: ec2.FlowLogDestination.toCloudWatchLogs(),
    });

    // Security Group
    const securityGroup = new ec2.SecurityGroup(this, "Neo4jSecurityGroup", {
      vpc,
      description: "Security Group for EC2 Instance",
      allowAllOutbound: true,
    });
    securityGroup.addIngressRule(
      ec2.Peer.anyIpv4(),
      ec2.Port.tcp(7474),
      "Allow Neo4j Web UI access from any IP"
    );
    securityGroup.addIngressRule(
      ec2.Peer.anyIpv4(),
      ec2.Port.tcp(7687),
      "Allow Neo4j Bolt protocol access from any IP"
    );

    // IAM Role
    const role = new iam.Role(this, "Neo4jSSMInstanceRole", {
      assumedBy: new iam.ServicePrincipal("ec2.amazonaws.com"),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName(
          "AmazonSSMManagedInstanceCore"
        ),
      ],
    });

    const instanceProfile = new iam.CfnInstanceProfile(
      this,
      "Neo4jInstanceProfile",
      {
        roles: [role.roleName],
      }
    );

    // User Data
    const userData = ec2.UserData.forLinux();
    userData.addCommands(
      "#!/bin/bash -e",
      "exec > >(tee /var/log/user-data.log|logger -t user-data -s 2>/dev/console) 2>&1",
      "apt-get update -y",
      "apt-get install -y openjdk-11-jdk wget curl unzip gnupg",
      "curl -fsSL https://debian.neo4j.com/neotechnology.gpg.key | gpg --dearmor -o /usr/share/keyrings/neo4j.gpg",
      'echo "deb [signed-by=/usr/share/keyrings/neo4j.gpg] https://debian.neo4j.com stable 5" | tee -a /etc/apt/sources.list.d/neo4j.list',
      "apt-get update -y",
      "apt-get install -y neo4j",
      'sed -i "s/#* *server.default_listen_address=0.0.0.0/server.default_listen_address=0.0.0.0/" /etc/neo4j/neo4j.conf',
      'echo "dbms.security.procedures.unrestricted=apoc.*, dbs.*" >> /etc/neo4j/neo4j.conf',
      'echo "dbms.unmanaged_extension_classes=n10s.endpoint=/rdf" >> /etc/neo4j/neo4j.conf',
      "wget https://github.com/neo4j/apoc/releases/download/5.26.3/apoc-5.26.3-core.jar",
      "wget https://github.com/neo4j-labs/neosemantics/releases/download/5.20.0/neosemantics-5.20.0.jar",
      "mv apoc-5.26.3-core.jar neosemantics-5.20.0.jar /var/lib/neo4j/plugins/",
      'wget "https://graphdatascience.ninja/neo4j-graph-data-science-2.15.0.zip"',
      "unzip neo4j-graph-data-science-2.15.0.zip",
      "cp neo4j-graph-data-science-2.15.0.jar /var/lib/neo4j/plugins/",
      "chown -R neo4j:neo4j /var/lib/neo4j/plugins/",
      "systemctl enable neo4j",
      "systemctl start neo4j",
      'TOKEN=`curl -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 21600"`',
      'PUBLIC_IP=$(curl -H "X-aws-ec2-metadata-token: $TOKEN" -s http://169.254.169.254/latest/meta-data/public-ipv4)',
      'echo "$PUBLIC_IP myneo4j" >> /etc/hosts'
    );

    // EC2 Instance
    this.instance = new ec2.Instance(this, "Neo4jInstance", {
      instanceType: new ec2.InstanceType(instanceType),
      machineImage: ec2.MachineImage.genericLinux({ "ap-northeast-2": amiId }),
      vpc,
      role,
      securityGroup,
      vpcSubnets: { subnets: [subnet] },
      userData,
      blockDevices: [
        {
          deviceName: "/dev/sda1",
          volume: ec2.BlockDeviceVolume.ebs(100),
        },
      ],
      detailedMonitoring: true, // 상세 모니터링 활성화
    });

    this.instance.instance.addPropertyOverride(
      "IamInstanceProfile",
      instanceProfile.ref
    );

    NagSuppressions.addResourceSuppressions(role, [
      {
        id: "AwsSolutions-IAM4",
        reason: "AWS Managed policies required for service functionality",
      },
    ]);
  }
}
