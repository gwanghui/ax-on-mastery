# SageMaker 모델 구성

이 프로젝트는 Amazon SageMaker에 모델을 배포하는 것을 돕기 위한 여러 CDK 구성을 제공합니다:
- [SageMaker Jumpstart](https://github.com/awslabs/generative-ai-cdk-constructs/blob/main/src/patterns/gen-ai/aws-model-deployment-sagemaker/README_jumpstart.md): Amazon SageMaker JumpStart에서 Amazon SageMaker 엔드포인트로 기초 모델을 배포합니다.
- [Hugging Face](https://github.com/awslabs/generative-ai-cdk-constructs/blob/main/src/patterns/gen-ai/aws-model-deployment-sagemaker/README_hugging_face.md): Hugging Face에서 Amazon SageMaker 엔드포인트로 기초 모델을 배포합니다 ([HuggingFace LLM Inference 컨테이너](https://huggingface.co/blog/sagemaker-huggingface-llm)가 지원하는 모델).
- [사용자 정의 모델](https://github.com/awslabs/generative-ai-cdk-constructs/blob/main/src/patterns/gen-ai/aws-model-deployment-sagemaker/README_custom_sagemaker_endpoint.md): S3 위치에서 Amazon SageMaker 엔드포인트로 기초 모델을 배포합니다.

이러한 구성들은 [Generative AI CDK Constructs](https://github.com/awslabs/generative-ai-cdk-constructs) 라이브러리를 통해 별도로 사용할 수 있습니다.

[lib/models/index.ts](https://github.com/AXonMastery/ax-on-mastery/blob/main/lib/models/index.ts) 파일에서 Llama2 13B 채팅, Mistral 8x7B 또는 IDEFICS와 같은 여러 모델을 배포하는 방법을 보여주는 예시를 볼 수 있습니다.

이러한 구성을 사용하여 모델을 배포하는 방법을 보여주는 추가 샘플은 관련 [샘플 저장소](https://github.com/AXonMastery/generative-ai-cdk-constructs-samples)를 참조할 수 있습니다.

### 사용자 정의 추론 코드

위의 옵션들이 선호되지만, 더 넓은 호환성을 위해 이 샘플은 사용자 정의 추론 코드를 사용하여 HuggingFace LLM Inference 컨테이너가 지원하지 않는 Hugging Face의 다른 모든 모델의 배포도 보여줍니다. 이 프로세스는 AWS CodeBuild에 의해 구동됩니다.

이러한 종류의 배포를 위해서는 PyTorch/Transformers 버전, Python 버전 등에 기반하여 [AWS Deep Learning Containers 목록](https://github.com/aws/deep-learning-containers/blob/master/available_images.md)에서 모델에 적합한 컨테이너를 선택해야 합니다. 이 구성을 사용하는 방법에 대한 예시는 [여기](https://github.com/AXonMastery/ax-on-mastery/tree/main/lib/rag-engines/sagemaker-rag-models)에서 확인할 수 있습니다.

### 어댑터

이 샘플은 여러 모델을 위한 [어댑터](https://github.com/AXonMastery/ax-on-mastery/tree/main/lib/model-interfaces/langchain/functions/request-handler/adapters)를 기본적으로 제공합니다. 배포하려는 모델에 사용 가능한 기존 어댑터가 없을 수 있으므로, 직접 개발해야 할 수 있습니다. [이 문서](https://github.com/AXonMastery/ax-on-mastery/tree/main/lib/model-interfaces/langchain)는 자체 어댑터를 만드는 단계를 제공합니다.

### 주의사항

***비용***: 특히 시간당 청구되는 SageMaker 모델의 경우 AWS 리소스와 관련된 비용에 주의하세요. 서버풀 리소스를 장시간 실행하거나 많은 수의 LLM을 배포하면 비용이 빠르게 증가할 수 있습니다.

***라이선스***: 이러한 구성을 통해 제3자 공급자의 모델과 상호작용할 수 있습니다. 제3자 생성형 AI(GAI) 모델의 사용은 라이선스를 취득할 때 제3자 GAI 모델 공급자가 제공한 조건(예: 서비스 약관, 라이선스 계약, 허용되는 사용 정책 및 개인정보 보호 정책)에 의해 규제됩니다.

귀하는 제3자 GAI 모델 사용이 이를 규제하는 조건과 귀하에게 적용되는 모든 법률, 규칙, 규정, 정책 또는 표준을 준수하도록 보장할 책임이 있습니다.

또한 배포 구성에 따라 제3자 GAI 모델 공급자에게 전송될 수 있는 데이터의 사용 방식을 포함하여, 사용하는 제3자 GAI 모델과 그 출력에 대한 독립적인 평가를 수행할 책임이 있습니다. AWS는 AWS와의 계약에 따른 "제3자 콘텐츠"인 제3자 GAI 모델에 대해 어떠한 진술, 보증 또는 보장도 하지 않습니다. 이 구성은 AWS와의 계약에 따른 "AWS 콘텐츠"로 제공됩니다.
