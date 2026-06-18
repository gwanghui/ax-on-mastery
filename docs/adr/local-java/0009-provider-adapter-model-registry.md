# ADR 0009: 모델 registry와 provider adapter 분리

## Status

Accepted

## Context

기존 시스템은 Bedrock, SageMaker, OpenAI, Bifrost Gateway, Idefics 등 여러 모델 인터페이스를 지원한다. 로컬 Java 애플리케이션은 특정 provider에 직접 결합되면 로컬 실행성과 확장성이 떨어진다.

로컬 환경에서는 OpenAI-compatible endpoint, Ollama, vLLM, mock provider 중 하나만으로도 기능 검증이 가능해야 한다.

## Decision

모델 정보는 Model Registry에 저장하고, 실제 호출은 provider adapter로 분리한다.

주요 포트:

- `LlmClientPort`
- `EmbeddingClientPort`
- `RerankClientPort`

기본 provider 유형:

- OpenAI-compatible
- Ollama
- vLLM
- mock
- Bedrock optional

model registry는 provider, model name, modality, streaming 지원 여부, context window, 기본 parameter를 저장한다.

## Consequences

장점:

- 로컬에서는 mock/Ollama/vLLM로 검증하고, 운영에서는 Bedrock/OpenAI로 확장할 수 있다.
- application과 workspace는 provider 구현이 아니라 model id를 참조한다.
- secret 노출을 중앙에서 통제할 수 있다.

단점:

- provider별 streaming protocol 차이를 표준 이벤트로 변환해야 한다.
- multimodal, image, video 모델은 provider별 feature matrix가 달라진다.
- token usage와 error shape 표준화가 필요하다.

## Alternatives Considered

1. OpenAI API만 직접 지원
   - 단순하지만 기존 AX-on-Mastery의 multi-provider 성격을 잃는다.
2. LangChain4j 중심 추상화
   - 빠르게 시작할 수 있으나 전체 provider feature를 숨기거나 제한할 수 있다.
3. provider별 service를 도메인에서 직접 호출
   - 초기 구현은 쉬우나 유지보수성이 떨어진다.

## Related Requirements

- FR-MODEL-001
- FR-MODEL-002
- FR-MODEL-003
- FR-MODEL-004
- FR-CHAT-002
- NFR-LOCAL-004
- NFR-MAINT-001
