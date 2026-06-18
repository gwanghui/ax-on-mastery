# Math Agent (Strands)

수학 문제를 풀어주는 agent. Calculator와 EquationSolver tool을 사용하여 정확한 계산과 방정식 풀이를 수행한다.

## 구조

```
math_agent/
├── agent.py           # Strands Agent + AgentCore Runtime entrypoint
├── requirements.txt   # 의존성
├── package.sh         # 배포 패키징 스크립트
├── test_local.py      # 로컬 테스트
└── .gitignore
```

## 로컬 테스트

```bash
cd book/notebooks/agents/math_agent
pip install strands-agents strands-agents-bedrock sympy
python test_local.py
```

AWS credentials가 설정되어 있어야 한다 (Bedrock 모델 호출).

## 배포

```bash
./package.sh
# 생성된 math_agent_YYYYMMDD_HHMMSS.zip을
# AX-ON-MASTERY > Agents > Deploy에서 업로드
# Agent Name: math_agent
```

## 모드

- standalone: 풀이 + 검증 + 설명 (사용자 직접 호출)
- subagent: 계산 결과만 반환 (supervisor agent에서 호출)

payload의 `mode` 필드로 제어. Proxy Lambda가 `mode: "subagent"`를 자동 설정.

## 기본 모델

`us.anthropic.claude-sonnet-4-5-20250929-v1:0`

payload의 `modelId`로 동적 변경 가능.
