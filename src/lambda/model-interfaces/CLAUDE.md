# Model Interfaces

멀티모델 LLM 어댑터 레이어. Adapter Pattern으로 다양한 프로바이더를 통합 인터페이스로 제공.

## Adapters

| 어댑터 | 모델 | 핵심 |
|--------|------|------|
| **Bedrock** | Claude, Llama, Mistral, Cohere, AI21 Jamba, Nova, Titan | ChatBedrockConverse, 스트리밍, 미디어 생성 (Nova Canvas/Reel) |
| **OpenAI** | GPT-4, GPT-5 | ChatOpenAI, gpt-5는 temperature 미지원 |
| **Azure OpenAI** | Azure 호스팅 모델 | AzureGptAdapter |
| **Gateway (Bifrost)** | 크로스 프로바이더 라우팅 | 통합 인터페이스, 스트리밍 지원 |
| **SageMaker** | Llama2/3, Mistral, Mixtral | SagemakerEndpoint, 모델별 프롬프트 템플릿 |
| **Bedrock Agent** | 멀티에이전트 오케스트레이션 | Agent Runtime, heartbeat 스트리밍 |
| **iDefics** | 멀티모달 비전 모델 | SageMaker 커스텀 엔드포인트, Claude/Nova 비전 |
| **OpenDart Agent** | 커스텀 애플리케이션 | 애플리케이션 기반 라우팅 |

## Directory Structure

```
langchain/functions/request-handler/
├── index.py              — SQS 이벤트 핸들러, 어댑터 디스패칭
├── adapters/
│   ├── base/base.py      — ModelAdapter 기본 클래스
│   ├── bedrock/          — Bedrock 어댑터 (base.py, media.py)
│   ├── openai/gpt.py
│   ├── azureopenai/
│   ├── gateway/          — Bifrost Gateway (providers/, gateway_client.py)
│   ├── sagemaker/        — SageMaker (amazon/, meta/, mistralai/)
│   ├── bedrock_agent/
│   ├── opendart_agent/
│   ├── advanced_rag_bedrock/
│   └── shared/           — 공유 프롬프트/모델 정의
bedrock-agent/functions/request-handler/
├── index.py, bedrock_agents_core.py
idefics/functions/request-handler/
├── index.py, adapters/ (base, idefics, claude, nova), content_handler.py
```

## Request Flow

```
SQS Record → SNS Message → record_handler()
  → registry.get_adapter(f"{provider}.{model_id}")
  → adapter.run(prompt, workspace_id, ...)
  → 스트리밍 토큰 → WebSocket (ChatbotAction.LLM_NEW_TOKEN)
  → 최종 응답 → ChatbotAction.FINAL_RESPONSE
```

## Guardrails 이중 레이어

1. **Bedrock Guardrails**: `BEDROCK_GUARDRAILS_ID/VERSION`, 스트리밍 비활성화 필요
2. **Internal Guardrails**: 별도 Lambda 호출, fail-open (에러 시 원본 통과)

## CDK 구성 (lib/model-interfaces/)

- **LangChainInterface**: 2048MB, 15분, VPC, SQS batch=1
- **BedrockAgentsInterface**: 1024MB, 15분
- 프로비저닝된 동시성 지원 (콜드스타트 최적화)

## Gotchas

- **Claude 4.x 샘플링**: `temperature` OR `top_p` 중 하나만 허용 (자동 감지)
- **gpt-5 제한**: temperature 미지원 → 자동 제거, reasoning 객체 필요
- **스트리밍 비활성화 조건**: 가드레일 활성화, 미디어 생성, 일부 구형 모델 (Jamba, Command-R)
- **콜백 바인딩**: `__bind_callbacks()`가 `on_` 접두사 메서드를 동적 매핑
- **Gateway 에러**: "⚠️" 접두사 사용자 친화적 메시지
- **세션 히스토리**: 관리자=전체 메타데이터, 일반 사용자=최소 메타데이터
- **파일 업로드**: S3 경로 `private/{user_id}/{key}`, 이미지/문서/비디오 지원
