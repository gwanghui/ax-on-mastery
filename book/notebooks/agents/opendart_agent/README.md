# OpenDART Agent (LangGraph)

한국 기업의 재무 정보를 OpenDART API에서 조회하고 분석하는 agent. 복수 기업 비교 분석을 지원한다.

## 구조

```
opendart_agent/
├── agent.py               # AgentCore Runtime entrypoint
├── opendart_workflow.py   # LangGraph workflow (process_input → get_financial → summarize)
├── tools.py               # OpenDART API, DynamoDB 조회 도구
├── requirements.txt       # 의존성
├── package.sh             # 배포 패키징 스크립트 (.env 자동 생성 포함)
├── test_local.py          # 로컬 테스트
├── .env.example           # 환경변수 템플릿
└── .gitignore
```

## 로컬 테스트

```bash
cd book/notebooks/agents/opendart_agent
cp .env.example .env   # 환경변수 설정
pip install boto3 langgraph langchain-core python-dotenv
python test_local.py
```

테스트 모드:
```bash
python test_local.py --mode workflow    # LLM 요약 없이 데이터 조회만
python test_local.py --mode standalone  # 전체 (조회 + LLM 요약 스트리밍)
python test_local.py --mode subagent    # subagent 모드 (raw JSON 반환)
python test_local.py --mode all         # 전부 (기본)

# 커스텀 쿼리
python test_local.py --query "삼성전자와 SK하이닉스 2024년 비교"
```

## 환경변수

| 변수 | 설명 | 예시 |
|------|------|------|
| AWS_REGION | AWS 리전 | us-west-2 |
| BEDROCK_MODEL_ID | Bedrock 모델 | us.anthropic.claude-sonnet-4-5-20250929-v1:0 |
| DYNAMODB_TABLE_NAME | 기업 코드 테이블 | corporation |
| OPENDART_API_KEY_SECRET | Secrets Manager ARN | arn:aws:secretsmanager:... |

## 배포

```bash
./package.sh
# .env가 없으면 .env.example에서 자동 생성
# OPENDART_API_KEY_SECRET은 루트 .env에서 자동 주입
# 생성된 opendart_agent_YYYYMMDD_HHMMSS.zip을
# AX-ON-MASTERY > Agents > Deploy에서 업로드
# Agent Name: opendart_agent
```

## 모드

- standalone: 재무 데이터 조회 + LLM 스트리밍 요약 (사용자 직접 호출)
- subagent: 재무 데이터 JSON 원본 반환, 빈 값 제거 (supervisor agent에서 호출)

## 기본 모델

`us.anthropic.claude-sonnet-4-5-20250929-v1:0`

## 복수 기업 지원

"삼성전자와 SK하이닉스", "삼성전자, LG전자, SK하이닉스" 등 복수 기업 쿼리를 자동 분리하여 각각 OpenDART API를 호출한다.
