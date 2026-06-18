import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import * as path from "path";
import { DeploymentType, SageMakerModel } from "../../sagemaker-model";
import { Shared } from "../../shared";
import { SystemConfig } from "../../shared/types";

export interface SageMakerRagModelsProps {
  readonly config: SystemConfig;
  readonly shared: Shared;
}

export class SageMakerRagModels extends Construct {
  readonly model: SageMakerModel;

  constructor(scope: Construct, id: string, props: SageMakerRagModelsProps) {
    super(scope, id);

    const sageMakerEmbeddingsModelIds = props.config.rag.embeddingsModels
      .filter((c) => c.provider === "sagemaker")
      .map((c) => c.name);

    const sageMakerCrossEncoderModelIds = props.config.rag.crossEncoderModels
      .filter((c) => c.provider === "sagemaker")
      .map((c) => c.name);

    // (2025-06-04) KSH: SageMaker 모델 배포 여부 통합 플래그 추가
    if (
      props.config.rag.deploySagemakerModels &&
      (sageMakerEmbeddingsModelIds?.length > 0 ||
        sageMakerCrossEncoderModelIds?.length > 0)
    ) {
      // 내부적으로 logRetention -> logGroup으로 변경 생성됨.
      const model = new SageMakerModel(this, "Model", {
        vpc: props.shared.vpc,
        region: cdk.Aws.REGION,
        logRetention: props.config.logRetention,
        kmsKey: props.shared.kmsKey,
        // NVMe based instances (like ml.g4dn.xlarge) do not support KMS encryption
        // They instead use an hardware module for encryption
        // https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/data-protection.html#encryption-rest
        enableEndpointKMSEncryption: false,
        retainOnDelete: props.config.retainOnDelete,
        model: {
          type: DeploymentType.CustomInferenceScript,
          modelId: [
            ...sageMakerEmbeddingsModelIds,
            ...sageMakerCrossEncoderModelIds,
          ],
          codeFolder: path.join(__dirname, "./model"),
          // (2025-05-03) 크로스인코더 모델의 인스턴스 타입 조정 - 비용 최적화
          instanceType: "ml.g4dn.xlarge",
          // instanceType: "ml.c5.2xlarge", // Failed!
        },
      });
      new cdk.CfnOutput(this, "SageMakerRagModels", {
        key: "SageMakerRagModelsEndpoint",
        value: model.endpoint.attrEndpointName,
      });

      this.model = model;
    }
  }
}
