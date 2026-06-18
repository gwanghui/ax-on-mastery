# OpenDART 에이전트 빠른 시작 가이드

5분 이내에 Amazon Bedrock AgentCore에 배포하는 방법입니다.

---

## ⚡ 5분 배포

### 1️⃣ 사전 준비 확인

```bash
# Python 3.10+ 확인
python3 --version

# AWS 자격 증명 확인
aws sts get-caller-identity

# 필수 AWS 리소스 확인
aws dynamodb describe-table --table-name corporation --region ap-northeast-2
aws secretsmanager describe-secret --secret-id SharedApiKeysSecret9EA666ED-572OnP2nyPDs/OPENDART_API_KEY --region ap-northeast-2
```

### 2️⃣ 디렉토리 이동

```bash
cd tests/agentcore/OpenDART
```

### 3️⃣ 배포 스크립트 실행

```bash
./deploy.sh --install-cli
```

이 명령어가 자동으로 수행하는 작업:
- ✅ AgentCore CLI 설치
- ✅ Python 의존성 설치
- ✅ AWS 자격 증명 확인
- ✅ AgentCore에 배포
- ✅ IAM 역할 자동 생성
- ✅ CloudWatch 로깅 설정

### 4️⃣ 에이전트 호출

```bash
agentcore invoke '{"prompt": "우리은행의 2024년 재무 정보를 알려줘", "user_groups": ["admin"]}'
```

---

## 🎯 수동 배포 (단계별)

자동 배포 스크립트를 사용하지 않는 경우:

```bash
# 1. CLI 설치
pip install bedrock-agentcore-starter-toolkit

# 2. 의존성 설치
pip install -r requirements.txt

# 3. 배포
agentcore deploy

# 4. 테스트
agentcore invoke '{"prompt": "우리은행의 2024년 재무 정보", "user_groups": ["admin"]}'
```

---

## 🧪 로컬 테스트

배포 전 로컬에서 테스트:

```bash
# 모킹 모드 (AWS 리소스 불필요)
python test_agent.py --mock

# 실제 AWS 모드
python test_agent.py
```

---

## 🔧 문제 발생 시

### Bedrock 모델 액세스 오류
```bash
# Bedrock 콘솔에서 Claude 3.5 Sonnet 활성화 필요
# https://console.aws.amazon.com/bedrock/
# 리전: us-west-2
```

### DynamoDB 테이블 없음
```bash
# 테이블 생성 필요 (README.md 참조)
aws dynamodb describe-table --table-name corporation --region us-west-2
```

### Secrets Manager 시크릿 없음
```bash
# 시크릿 생성
aws secretsmanager create-secret \
  --name SharedApiKeysSecret9EA666ED-572OnP2nyPDs \
  --secret-string '{"OPENDART_API_KEY":"your-key"}' \
  --region ap-northeast-2
```

---

## 📖 더 알아보기

상세 가이드는 [README.md](README.md)를 참조하세요.

---

## 🚀 다음 단계

배포 성공 후:
1. 다양한 쿼리 테스트
2. CloudWatch 로그 확인
3. 권한 설정 조정
4. 추가 기능 개발

---

**배포 완료!** 🎉

문의사항은 README.md의 "문제 해결" 섹션을 참조하세요.
