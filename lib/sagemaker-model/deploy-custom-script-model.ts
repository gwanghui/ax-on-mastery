import { Construct } from "constructs";

import { HuggingFaceCustomScriptModel } from "./hf-custom-script-model";
import { SageMakerModelProps, ModelCustomScriptConfig } from "./types";
import { createHash } from "crypto";

export function deployCustomScriptModel(
  scope: Construct,
  props: SageMakerModelProps,
  modelConfig: ModelCustomScriptConfig
) {
  const {
    vpc,
    region,
    logRetention,
    kmsKey,
    retainOnDelete,
    enableEndpointKMSEncryption,
  } = props;
  const { modelId, instanceType, codeFolder, container, env } = modelConfig;

  const endpointName = (
    Array.isArray(modelId)
      ? `Multi${createHash("md5") // NOSONAR Not sensitive (naming)
          .update(modelId.join(","))
          .digest("hex")
          .toUpperCase()
          .slice(-5)}`
      : modelId
  )
    .replace(/[^a-zA-Z0-9]/g, "")
    .slice(-10);
  const llmModel = new HuggingFaceCustomScriptModel(scope, endpointName, {
    vpc,
    region,
    modelId,
    instanceType,
    codeFolder,
    container,
    env,
    kmsKey,
    retainOnDelete,
    logRetention,
    enableEndpointKMSEncryption,
    // (2025-05-03) KSH: 아래는 "Scale to Zero" 기능을 사용하기 위한 설정입니다 (Inferece Component 활용).
    // 주석 처리하면 최소 인스턴스 1인 기존의 SageMaker Endpoint로 배포됩니다.
    // (2025-05-04) KSH: 테스트 결과 AWS 콘솔이나 CloudWatch 로그 그룹 지원이 안 되는 등 아직 실험적임 -> 추후 안정화되면 적용할 것!
    // inferenceComponentName: endpointName,
  });

  return { model: llmModel.model, endpoint: llmModel.endpoint };
}
