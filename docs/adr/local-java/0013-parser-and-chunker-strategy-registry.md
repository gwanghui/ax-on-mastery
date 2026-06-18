# ADR 0013: parser/chunker strategy registry 채택

## Status

Accepted

## Context

기존 Python SDK는 parsing strategy와 chunking strategy를 registry 기반으로 선택한다. workspace 설정의 `parsing_strategy`, `chunking_strategy`가 runtime 구현체를 결정한다.

로컬 Java 애플리케이션에서도 recursive, semantic, hierarchical, ragx 등 전략을 확장 가능하게 유지해야 한다.

## Decision

parser와 chunker는 strategy registry로 구현하도록 아키텍처를 정의한다.

기본 인터페이스:

- `ParserPort`
- `ParsingStrategy`
- `ChunkingStrategy`

기본 strategy:

- parsing: `plain_text`, `markdown`, `html`, `pdf_text`
- chunking: `recursive`

확장 strategy:

- `semantic`
- `hierarchical`
- `ragx`

workspace는 strategy name과 strategy parameters를 저장한다.

## Consequences

장점:

- 기존 AX-on-Mastery의 pluggable RAG 설계를 보존한다.
- UI가 strategy catalog를 조회해 동적 설정을 구성할 수 있다.
- RAG-X 같은 고급 기능을 core ingest 흐름을 깨지 않고 추가할 수 있다.

단점:

- strategy parameter validation이 필요하다.
- strategy 이름과 DB 저장값 불일치 시 runtime 오류가 발생할 수 있다.
- Java에서 RAG-X Python parser를 재현하려면 외부 process adapter가 필요할 수 있다.

## Alternatives Considered

1. recursive chunking만 고정
   - MVP는 단순하지만 기존 확장성을 잃는다.
2. parser를 파일 확장자별 if/else로 처리
   - 초기 구현은 쉽지만 유지보수성이 낮다.
3. Python parser service 유지
   - 고급 parser 재사용은 가능하지만 Java 단일 백엔드 원칙이 약해진다.

## Related Requirements

- FR-WS-001
- FR-ING-002
- FR-ING-003
- FR-RET-004
- NFR-MAINT-003
