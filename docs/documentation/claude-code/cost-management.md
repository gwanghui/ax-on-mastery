# Claude Code + Amazon Bedrock 비용 관리 가이드

## 1. 모델 호출 방식: Inference Profile

### Claude Opus 4.6은 Inference Profile을 통해서만 호출 가능

`anthropic.claude-opus-4-6-v1` 모델은 base model ID로 직접 호출이 **불가**하며, 반드시 **Inference Profile ID**를 사용해야 합니다.

#### System-Defined Inference Profile

| Inference Profile ID | 라우팅 범위 |
|---|---|
| `global.anthropic.claude-opus-4-6-v1:0` | 전 세계 가용 리전으로 라우팅 |
| `us.anthropic.claude-opus-4-6-v1:0` | US 리전 내에서만 라우팅 |
| `eu.anthropic.claude-opus-4-6-v1:0` | EU 리전 내에서만 라우팅 |

서울 리전(ap-northeast-2)에는 해당 모델이 직접 배포되어 있지 않으므로, `global.` 또는 가용한 지역 prefix 프로필을 사용해야 합니다.

> **데이터 레지던시 주의**: `global.` prefix 사용 시 요청이 미국, 유럽 등 어느 리전에서든 처리될 수 있습니다. 데이터 주권/컴플라이언스 요구사항이 있는 고객에게 반드시 안내해야 합니다.

#### Application Inference Profile (고객 정의)

고객이 직접 생성하는 Application Inference Profile도 Claude Code에서 **사용 가능**합니다.

```bash
export CLAUDE_CODE_USE_BEDROCK=1
export ANTHROPIC_MODEL="arn:aws:bedrock:<region>:<account-id>:application-inference-profile/<profile-id>"
```

Application Inference Profile의 장점:

| 기능 | 설명 |
|------|------|
| **Cost Allocation Tag** | 프로필에 태그를 붙여 팀/사용자별 비용을 AWS Cost Explorer에서 분리 추적 가능 |
| **CloudWatch 메트릭 분리** | 프로필별로 `InvocationCount`, `InputTokenCount` 등을 개별 모니터링 가능 |
| **모델 고정** | 프로필이 특정 Claude 모델을 가리키므로 기능 불일치 문제 없음 |

---

## 2. 사용량 초과 시 모델 자동 전환

Amazon Bedrock에서 사용량 초과 시 모델을 자동으로 전환하는 기능은 **기본 제공되지 않습니다.** 아래 방법으로 구현이 가능합니다.

### 방법 1: IAM + CloudWatch + Lambda

IAM User 또는 IAM Identity Center(SSO) 연동 후, CloudWatch에서 사용량 임계값 초과를 감지하면 Lambda를 통해 해당 사용자의 Opus 접근 권한을 차단합니다.

```
CloudWatch Alarm (토큰 사용량 임계값 초과)
  → Lambda 트리거
    → IAM 정책 변경: Opus 프로필에 대한 bedrock:InvokeModel Deny 추가
    → 사용자는 Haiku 프로필로 수동 전환
```

**주의사항:**

- CloudWatch의 **비용(Cost) 메트릭은 최대 24시간 지연**이 있어 실시간 차단에 부적합합니다. 대신 Bedrock의 토큰 메트릭(`InputTokenCount`, `OutputTokenCount`)을 사용하는 것이 현실적입니다.
- **AWS Budgets Actions**를 활용하면 예산 초과 시 자동으로 IAM 정책이나 SCP를 적용할 수 있으나, 비용 데이터 지연 이슈는 동일합니다.

### 방법 2: LiteLLM Gateway (자동 전환)

LiteLLM Gateway를 중간에 구성하면 보다 유연한 모델 전환이 가능합니다.

- 사용자별 가상 API Key 발급
- 월별 토큰 예산(budget) 설정
- 임계값 초과 시 자동으로 Opus → Haiku로 Fallback 라우팅
- 개발자는 동일한 API Key를 사용하며 LiteLLM이 내부적으로 모델 전환

**주의사항:** LiteLLM Gateway 인프라 설치/운영 비용, VPC/보안그룹 구성 및 가용성 관리가 필요합니다.

### 방법 3: SSM Parameter Store + Wrapper Script (자동 전환, AWS-native)

Application Inference Profile 두 개를 미리 생성하고, Lambda가 참조 대상을 전환하는 방식입니다.

> **참고**: Application Inference Profile 자체의 대상 모델을 변경하는 `UpdateInferenceProfile` API는 존재하지 않습니다. 따라서 프로필을 동적으로 수정하는 것이 아니라, 두 개의 프로필 간 전환하는 구조로 설계해야 합니다.

```
사전 준비:
  Profile A (Opus)  → arn:aws:bedrock:...:application-inference-profile/opus-profile
  Profile B (Haiku) → arn:aws:bedrock:...:application-inference-profile/haiku-profile

자동 전환 흐름:
  CloudWatch Alarm (토큰 임계값 초과)
    → Lambda 트리거
      → SSM Parameter Store의 "현재 프로필 ARN" 값을 Profile B로 업데이트
```

사용자 측 wrapper script:

```bash
#!/bin/bash
export CLAUDE_CODE_USE_BEDROCK=1
export ANTHROPIC_MODEL=$(aws ssm get-parameter \
  --name "/claude-code/my-team/model-profile" \
  --query "Parameter.Value" --output text)
claude "$@"
```

Lambda가 임계값 초과 시 SSM 파라미터 값을 Opus → Haiku 프로필 ARN으로 변경하면, **다음 Claude Code 실행부터 자동으로 Haiku로 전환**됩니다.

### 방법 비교

| 방식 | 자동 전환 | 복잡도 | 사용자 개입 | 비고 |
|------|----------|--------|------------|------|
| IAM Deny로 Opus 차단 | 반자동 | 낮음 | 사용자가 모델 변경 필요 | AWS-native |
| LiteLLM Gateway | 자동 (실시간) | 높음 | 없음 (즉시 적용) | 추가 인프라 필요 |
| SSM + Wrapper Script | 자동 | 중간 | 없음 (다음 세션부터 적용) | AWS-native, 권장 |

---

## 3. Bedrock Intelligent Prompt Router와 Claude Code

### Claude Code에서 사용이 적합하지 않음

Bedrock Intelligent Prompt Router는 프롬프트 복잡도에 따라 자동으로 모델을 라우팅하는 기능이지만, Claude Code와는 **호환성 문제**가 있습니다.

| 문제 | 설명 |
|------|------|
| **기능 불일치** | Claude Code는 tool use, extended thinking 등 특정 모델 기능에 의존합니다. Router가 Haiku로 라우팅하면 Opus 전용 기능이 동작하지 않을 수 있습니다 |
| **비결정적 동작** | 같은 작업이 어떤 때는 Opus, 어떤 때는 Haiku로 처리되어 코딩 품질이 불안정합니다 |
| **프롬프트 복잡도 판단 부적합** | Claude Code의 프롬프트는 시스템 프롬프트 + 도구 정의 + 대화 히스토리가 합쳐져 항상 "복잡"하게 보일 가능성이 높습니다 |

> Intelligent Prompt Router는 일반 애플리케이션 API 호출에는 유용하지만, Claude Code와 같은 에이전트형 도구에는 적합하지 않습니다.

---

## 4. 간편한 비용 최적화: 수동 모델 전환

자동화 구성 없이도 Claude Code에서 용도별 모델을 분리하여 비용을 절감할 수 있습니다.

```bash
# alias로 용도별 분리
alias cc-opus="claude --model global.anthropic.claude-opus-4-6-v1:0"
alias cc-haiku="claude --model global.anthropic.claude-haiku-4-5-20251001-v1:0"
```

- 복잡한 아키텍처 설계, 대규모 리팩토링 → Opus
- 간단한 코드 수정, 질의 응답 → Haiku

---

## 권장 구성

비용 관리 요구사항에 따른 권장 구성:

1. **비용 추적만 필요** → Application Inference Profile + Cost Allocation Tag
2. **임계값 초과 시 알림** → Application Inference Profile + CloudWatch Alarm + SNS
3. **임계값 초과 시 자동 전환** → Application Inference Profile 2개 + CloudWatch + Lambda + SSM Parameter Store + Wrapper Script
4. **실시간 자동 전환 + 세밀한 제어** → LiteLLM Gateway
