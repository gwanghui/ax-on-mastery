# Agentic RAG (Strands)

Workspace 문서를 검색하고 분석하는 RAG agent. OpenSearch 시맨틱 검색과 DuckDuckGo 웹 검색을 지원한다.

## 구조

```
agentic_rag/
├── agent.py           # Strands Agent + AgentCore Runtime entrypoint
├── rag_lite/          # RAG 라이브러리 (OpenSearch 연동)
├── requirements.txt   # 의존성
├── package.sh         # 배포 패키징 스크립트
├── test_local.py      # 로컬 테스트
├── .env.sample        # 환경변수 템플릿
└── .gitignore
```

## 로컬 테스트

```bash
cd book/notebooks/agents/agentic_rag
cp .env.sample .env    # 환경변수 설정 (workspace table, OpenSearch endpoint 등)
pip install strands-agents strands-agents-bedrock boto3 langchain-core opensearch-py python-dotenv
python test_local.py --workspace-id <WORKSPACE_ID> --query "검색할 내용"
```

테스트 모드:
```bash
python test_local.py --workspace-id <ID> --mode retrieval   # LLM 없이 검색만
python test_local.py --workspace-id <ID> --mode standalone  # 검색 + LLM 합성
python test_local.py --workspace-id <ID> --mode both        # 둘 다 (기본)
```

## 환경변수

| 변수 | 설명 | 예시 |
|------|------|------|
| WORKSPACES_TABLE_NAME | DynamoDB 테이블 | AxOnMasteryStack-... |
| WORKSPACES_TABLE_REGION | 테이블 리전 | ap-northeast-2 |
| OPEN_SEARCH_COLLECTION_ENDPOINT | OpenSearch endpoint | https://...aoss.amazonaws.com |
| OPEN_SEARCH_REGION | OpenSearch 리전 | ap-northeast-2 |
| WORKSPACE_ID | 테스트용 workspace ID | (로컬 테스트 전용) |

## 배포

```bash
./package.sh
# 생성된 agentic_rag_YYYYMMDD_HHMMSS.zip을
# AX-ON-MASTERY > Agents > Deploy에서 업로드
# Agent Name: agentic_rag
```

## 모드

- standalone: 검색 + LLM 합성 + 출처 인용 (사용자 직접 호출)
- subagent: 검색 결과만 반환, content 1500자 제한 (supervisor agent에서 호출)

## 기본 모델

`us.anthropic.claude-sonnet-4-5-20250929-v1:0`
