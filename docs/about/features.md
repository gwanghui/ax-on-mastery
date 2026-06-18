# 기능

## 모듈화되고, 포괄적이며, 즉시 사용 가능

이 솔루션은 자체 AWS 계정에서 **다양한 대규모 언어 모델 및 멀티모달 언어 모델, 설정, 프롬프트를 실험**할 수 있도록 즉시 사용 가능한 코드를 제공합니다.

지원되는 모델 제공자:

- [Amazon Bedrock](https://aws.amazon.com/bedrock/)
- [Amazon SageMaker](https://aws.amazon.com/sagemaker/)의 Foundation, Jumpstart 및 HuggingFace의 자체 호스팅 모델
- Anthropic, Cohere, AI21 Labs, OpenAI 등의 API를 통한 제3자 제공자. 전체 목록은 [사용 가능한 langchain 통합](https://python.langchain.com/docs/integrations/llms/)을 참조하세요.

## 멀티모달 모델 실험

[Amazon SageMaker](https://aws.amazon.com/sagemaker/)에서 [IDEFICS](https://huggingface.co/blog/idefics) 모델을 배포하고 챗봇이 이미지에 대한 질문에 답하고, 시각적 콘텐츠를 설명하며, 여러 이미지를 기반으로 텍스트를 생성하는 것을 확인하세요.

![sample](./assets/multimodal-sample.gif "AWS의 생성형 AI 챗봇")

현재 다음의 멀티모달 모델이 지원됩니다:

- [IDEFICS 9b Instruct](https://huggingface.co/HuggingFaceM4/idefics-9b)
  - `ml.g5.12xlarge` 인스턴스 필요
- [IDEFICS 80b Instruct](https://huggingface.co/HuggingFaceM4/idefics-80b-instruct)
  - `ml.g5.48xlarge` 인스턴스 필요

적절한 인스턴스 유형과 요청 방법에 대해서는 [Amazon SageMaker 요구사항](../documentation/model-requirements#amazon-sagemaker-requirements-for-self-hosted-models-only)을 참조하세요.

> 참고: [IDEFICS 모델 라이선스 섹션](https://huggingface.co/HuggingFaceM4/idefics-80b-instruct#license)을 반드시 검토하세요.

멀티모달 모델을 배포하려면 [배포 지침](../guide/deploy)을 따르고
magic-config CLI 단계에서 지원되는 모델 중 하나를 선택하세요(선택/해제하려면 스페이스바를 누르세요).

> ⚠️ 주의 ⚠️ Amazon SageMaker는 시간당 요금이 부과됩니다. 불필요한 비용을 피하기 위해 사용하지 않는 모델을 실행 상태로 두지 마세요.

## 멀티 세션 채팅: 여러 모델을 동시에 평가

동일한 쿼리를 2-4개의 별도 모델에 동시에 전송하여 각 모델이 자체 학습된 기록, 컨텍스트 및 동일한 강력한 문서 검색기에 대한 접근을 기반으로 어떻게 응답하는지 확인하세요. 모든 요청은 동일한 최신 지식을 활용할 수 있습니다.

![sample](./assets/multichat-sample.gif "AWS의 생성형 AI 챗봇")

## 워크스페이스를 통한 다양한 RAG 옵션 실험

워크스페이스는 파일을 업로드하여 벡터 데이터베이스 중 하나에 인덱싱하고 저장할 수 있는 논리적 네임스페이스입니다. 원하는 임베딩 모델과 텍스트 분할 구성을 선택할 수 있습니다.

![sample](./assets/create-workspace-sample.gif "AWS의 생성형 AI 챗봇")

## 워크스페이스 디버깅 도구로 RAG 잠재력 활용

이 솔루션은 RAG 시나리오를 디버그하는 데 도움이 되는 여러 디버깅 도구를 제공합니다:

- 챗봇 없이 RAG 쿼리를 실행하고 결과, 점수 등을 분석
- UI에서 직접 다른 임베딩 모델 테스트
- 크로스 인코더를 테스트하고 문장 간 다양한 함수의 거리 분석

![sample](./assets/workspace-debug-sample.gif "AWS의 생성형 AI 챗봇")

## 완전한 기능을 갖춘 사용자 인터페이스

이 저장소는 배포된 LLM/MLM과 챗봇으로 상호작용하기 위해 [React](https://react.dev/)로 구축된 **완전한 기능을 갖춘 UI**를 배포하는 CDK 구성을 포함합니다. [Amazon S3](https://aws.amazon.com/s3/)에 호스팅되고 [Amazon CloudFront](https://aws.amazon.com/cloudfront/)로 배포됩니다.

[Amazon Cognito 인증](https://aws.amazon.com/cognito/)으로 보호되어 여러 LLM/MLM, 다양한 RAG 엔진, 대화 기록 지원 및 문서 업로드/진행 상황과 상호작용하고 실험할 수 있도록 도와줍니다.

UI와 백엔드 사이의 인터페이스 계층은 관리 요청을 위한 [AppSync](https://docs.aws.amazon.com/appsync/latest/devguide/what-is-appsync.html)와 GraphQL 구독을 사용한 챗봇과의 실시간 상호작용(메시지 및 응답)을 위해 구축되었습니다.

디자인 시스템은 [AWS Cloudscape Design System](https://cloudscape.design/)에서 제공됩니다.
