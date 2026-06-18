# 모델 요구사항

## Amazon SageMaker 요구사항 (자체 호스팅 모델만 해당)

**인스턴스 유형 할당량 증가**

Amazon SageMaker에서 모델을 자체 호스팅하려는 경우, `ml.g5` 인스턴스 유형과 같은 특정 SageMaker 인스턴스 유형에 대한 서비스 할당량 증가를 요청해야 할 가능성이 높습니다. 이를 통해 최신 세대의 GPU/멀티 GPU 인스턴스 유형에 접근할 수 있습니다. [AWS 콘솔에서 이를 수행할 수 있습니다](https://console.aws.amazon.com/servicequotas/home/services/sagemaker/quotas)

## Amazon Bedrock 요구사항

**기본 모델 접근**

Amazon Bedrock의 모델과 상호작용하려면, [Amazon Bedrock이 사용 가능한 리전 중 하나에서 기본 모델에 대한 접근을 요청](https://console.aws.amazon.com/bedrock/home?#/modelaccess)해야 합니다. 모델의 최종 사용자 라이선스 계약 또는 EULA를 읽고 수락해야 합니다.

참고:

- 기본 모델 접근을 요청한 리전과 다른 리전에 솔루션을 배포할 수 있습니다.
- **기본 모델 접근 승인은 즉시 이루어지지만, UI에서 모델 목록에 접근하고 확인하는 데 몇 분이 걸릴 수 있습니다.**

![sample](./assets/enable-models.gif "AWS GenAI 챗봇")

## HuggingFace 인증

HuggingFace에서 호스팅되는 일부 모델은 API 키가 필요합니다. 예를 들어, MistralAI와 Meta 모델은 이제 EULA 수락 후에만 접근할 수 있도록 변경되었습니다.

이러한 모델을 계속 사용하거나 인증이 필요한 HuggingFace의 다른 모델에 접근하려면 이제 설치 프로그램의 일부로 HF 토큰을 제공할 수 있습니다.

설치 프로그램에서 sagemaker 모델을 활성화할 때 HF API 토큰이 포함된 Secrets Manager 시크릿 ARN을 요청합니다.

접근 토큰 설정에 대해 자세히 알아보려면 [HF 웹사이트](https://huggingface.co/docs/hub/en/security-tokens)를 참조하세요. 토큰을 얻은 후에는 모델에 접근하기 위해 토큰을 사용하기 전에 mistral7B와 같은 모델 페이지로 이동하여 해당 약관을 수락해야 할 수 있습니다.

secrets manager에 생성하는 시크릿은 HF 토큰 자체만 포함하는 일반 텍스트 시크릿이어야 합니다.

## 제3자 모델 요구사항

AI21 Labs, Cohere, OpenAI 등과 같은 외부 공급자와 API를 통해 상호작용할 수도 있습니다.

공급자는 [Model Interface](https://github.com/AXonMastery/ax-on-mastery/blob/main/lib/model-interfaces/langchain/functions/request-handler/index.py)에서 지원되어야 하며, 공급자의 포괄적인 목록은 [사용 가능한 langchain 통합](https://python.langchain.com/docs/integrations/llms/)을 참조하세요.

일반적으로 3P 모델과 통합하려면 `API_KEY`가 필요합니다. 이를 위해 [Model Interface](https://github.com/AXonMastery/ax-on-mastery/blob/main/lib/model-interfaces/langchain/index.ts)는 [AWS Secrets Manager](https://aws.amazon.com/secrets-manager/)에 초기에 빈 JSON `{}`인 시크릿을 배포하며, 여기에 하나 이상의 공급자에 대한 API 키를 추가할 수 있습니다.

이러한 키는 런타임에 Lambda 함수 환경 변수에 주입되며, AWS Lambda 콘솔에서는 표시되지 않습니다.

예를 들어, AI21 Labs, OpenAI 및 Cohere 엔드포인트와 상호작용하려면:

- Secrets Manager에서 [Model Interface Keys Secret](https://github.com/AXonMastery/ax-on-mastery/blob/main/lib/model-interfaces/langchain/index.ts#L38)을 엽니다. 스택 출력에서도 시크릿 이름을 찾을 수 있습니다.
- JSON에 키를 추가하여 시크릿을 업데이트합니다

```json
{
  "AI21_API_KEY": "xxxxx",
  "OPENAI_API_KEY": "sk-xxxxxxxxxxxxxxx",
  "COHERE_API_KEY": "xxxxx"
}
```

참고: 키가 필요하지 않은 경우, 시크릿 값은 빈 문자열 `''`이 아닌 빈 JSON `{}`이어야 합니다.

환경 변수가 Langchain과 같이 사용 중인 프레임워크에서 예상하는 것과 일치하는지 확인하세요([사용 가능한 langchain 통합](https://python.langchain.com/docs/integrations/llms/) 참조).

### 제3자 모델로서의 Azure OpenAI 통합

- SecretManager에서 SharedApiKeysSecretxyz를 엽니다
- JSON에 다음 키를 추가하여 시크릿을 업데이트합니다(또는 키/값):

```
{
  "AZURE_OPENAI_MODELS": "Model1,Model2",
  "AZURE_OPENAI_API_TYPE__Model1": "azure",
  "AZURE_OPENAI_API_VERSION__Model1": "2023-05-15",
  "AZURE_OPENAI_API_BASE__Model1": "https://model1.openai.azure.com/",
  "AZURE_OPENAI_API_KEY__Model1": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "AZURE_OPENAI_API_DEPLOYMENT_NAME__Model1": "Model1DeploymentName",
  "AZURE_OPENAI_API_TYPE__Model2": "azure",
  "AZURE_OPENAI_API_VERSION__Model2": "2023-07-01-preview",
  "AZURE_OPENAI_API_BASE__Model2": "https://model2.openai.azure.com/",
  "AZURE_OPENAI_API_KEY__Model2": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "AZURE_OPENAI_API_DEPLOYMENT_NAME__Model2": "Model2DeploymentName"
}
```
여기서는 Model1과 Model2라는 2개의 다른 모델을 통합하고 있습니다.
각각에 대해 Azure OpenAI 테넌트에서 가져올 다음 정보를 정의해야 합니다. ${ModelIdentifier}는 Model1 또는 Model2입니다:
* `AZURE_OPENAI_API_TYPE__${ModelIdentifier}`
* `AZURE_OPENAI_API_VERSION__${ModelIdentifier}`
* `AZURE_OPENAI_API_BASE__${ModelIdentifier}`
* `AZURE_OPENAI_API_KEY__${ModelIdentifier}`
* `AZURE_OPENAI_API_DEPLOYMENT_NAME__${ModelIdentifier}`
