import { Construct } from 'constructs';
import * as sagemaker from 'aws-cdk-lib/aws-sagemaker';
import * as iam from 'aws-cdk-lib/aws-iam';
import { NagSuppressions } from "cdk-nag";

export interface SageMakerNotebookProps {
  notebookInstanceName?: string;
  instanceType?: string;
  volumeSizeInGb?: number;
}

export class SageMakerNotebook extends Construct {
  constructor(scope: Construct, id: string, props?: SageMakerNotebookProps) {
    super(scope, id);

    // SageMaker 실행 역할 생성
    const sagemakerRole = new iam.Role(this, "SageMakerExecutionRole", {
      assumedBy: new iam.ServicePrincipal("sagemaker.amazonaws.com"),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName("AmazonSageMakerFullAccess"),
        iam.ManagedPolicy.fromAwsManagedPolicyName("AmazonS3FullAccess"),
      ]
    });

    // SageMaker Notebook Instance 생성
    new sagemaker.CfnNotebookInstance(this, "MyNotebookInstance", {
      instanceType: props?.instanceType || "ml.g5.4xlarge",
      roleArn: sagemakerRole.roleArn,
      notebookInstanceName: props?.notebookInstanceName || 'fine-tuning-notebook-instance',
      volumeSizeInGb: props?.volumeSizeInGb || 200,
      directInternetAccess: "Enabled",
      rootAccess: "Enabled",
    });

    NagSuppressions.addResourceSuppressions(sagemakerRole, [
      {
        id: "AwsSolutions-IAM4",
        reason: "AWS Managed policies required for service functionality",
      },
    ]);
  }
}
