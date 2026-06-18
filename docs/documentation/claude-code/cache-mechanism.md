# Claude Code Cache 작동 원리

Claude Code의 Cache는 **Claude API의 Prompt Caching** 기능을 활용합니다. 이를 통해 반복적으로 사용되는 프롬프트의 처리 비용과 지연시간을 크게 줄일 수 있습니다.

---

## 1. Prompt Caching 기본 원리

### 캐시 생성 과정

```
첫 번째 요청:
User: "이 파일을 분석해줘"
System Context: [긴 프로젝트 컨텍스트, CLAUDE.md, 파일 내용 등]
       ↓
Claude API가 System Context를 캐시에 저장 (cache_creation_tokens)
       ↓
응답 생성 (일반 비용)

두 번째 이후 요청:
User: "다른 질문"
System Context: [동일한 컨텍스트] ← 캐시에서 읽기 (cache_read_tokens)
       ↓
응답 생성 (캐시 비용 - 90% 할인)
```

### 캐시 가능한 컨텐츠

Claude API는 다음과 같은 항목을 캐시합니다:
- **시스템 프롬프트** (CLAUDE.md, 프로젝트 가이드 등)
- **읽은 파일 내용** (Read 도구 사용 시)
- **긴 컨텍스트** (대화 히스토리, 도구 결과 등)

---

## 2. 토큰 유형별 분류

| 토큰 유형 | 필드명 | 설명 | 비용 |
|---------|--------|------|------|
| **입력 토큰** | `input_tokens` | 새로 처리되는 입력 | 기본 요금 (예: $3/MTok) |
| **캐시 생성** | `cache_creation_tokens` | 캐시에 새로 저장되는 토큰 | 기본 요금 + 25% |
| **캐시 읽기** | `cache_read_tokens` | 캐시에서 재사용되는 토큰 | **90% 할인** (예: $0.30/MTok) |
| **출력 토큰** | `output_tokens` | 생성된 응답 | 출력 요금 (예: $15/MTok) |

---

## 3. 캐시 효율성 계산

프로젝트의 텔레메트리 시스템에서는 두 가지 지표로 캐시 효율성을 측정합니다:

### Cache Hit Ratio (캐시 적중률)

```sql
cache_hit_ratio = cache_read_tokens / (input_tokens + cache_read_tokens) × 100

-- 예시: 전체 입력 중 캐시에서 읽은 비율
-- 60% 이상이면 매우 효율적
```

Grafana 대시보드의 [cost-analysis.json:72-78](lib/observability/claude-code-telemetry/grafana/dashboards/cost-analysis.json#L72-L78):

```json
{
  "id": 50,
  "title": "Cache Efficiency",
  "description": "Cache hit ratio showing what percentage of input tokens were served from cache. Higher is better.",
  "rawSQL": "SELECT ROUND(SUM(COALESCE(cache_read_tokens, 0)) * 100.0 / NULLIF(SUM(input_tokens + COALESCE(cache_read_tokens, 0)), 0), 1) AS cache_hit_pct"
}
```

### Cache Token Reuse Rate (캐시 토큰 재사용률)

```sql
cache_token_reuse_rate = cache_read_tokens / (cache_read_tokens + cache_creation_tokens) × 100

-- 예시: 생성한 캐시 대비 재사용 비율
-- 높을수록 캐시가 효과적으로 재사용되고 있음
```

[data-schema.md:566-593](lib/observability/claude-code-telemetry/docs/data-schema.md#L566-L593)에서 사용:

```sql
-- 일별 캐시 적중률 분석
SELECT
    COUNT(*) AS total_api_calls,
    SUM(CASE WHEN cache_read_tokens > 0 THEN 1 ELSE 0 END) AS cache_hit_calls,
    ROUND(SUM(cache_read_tokens) * 100.0 /
          NULLIF(SUM(cache_read_tokens) + SUM(cache_creation_tokens), 0), 2)
        AS cache_token_reuse_rate_pct
FROM claude_code_telemetry.events
WHERE event_name = 'claude_code.api_request'
```

---

## 4. 실제 비용 절감 예시

### 시나리오: 대규모 프로젝트 분석

```
첫 번째 요청:
- System Context: 50,000 tokens (프로젝트 파일들)
- User Input: 100 tokens
- 비용: 50,100 tokens × $3/MTok = $0.1503

두 번째 요청 (캐시 적중):
- Cache Read: 50,000 tokens × $0.30/MTok = $0.0150 (90% 할인)
- User Input: 100 tokens × $3/MTok = $0.0003
- 비용: $0.0153 (약 90% 절감)

10번 요청 후 총 비용:
- 캐시 없음: $0.1503 × 10 = $1.503
- 캐시 사용: $0.1503 + $0.0153 × 9 = $0.2880
- 절감액: $1.215 (81% 절감)
```

---

## 5. 캐시 수명 주기

- **유효 시간**: 5분 (Claude API 기본값)
- **자동 갱신**: 동일한 컨텍스트를 5분 이내에 재사용하면 캐시 유지
- **만료 후**: 새로운 `cache_creation_tokens` 발생

---

## 6. 모니터링 대시보드

프로젝트의 Grafana 대시보드에서 실시간으로 확인 가능:

### Overview 대시보드
- "Cache Token Usage (Read & Write)" 패널
- 캐시 읽기/쓰기 비율 시계열 그래프

### Cost Analysis 대시보드
- "Cache Efficiency" 게이지 (0-100%)
- 녹색 > 60%, 노란색 30-60%, 빨간색 < 30%

### Athena 쿼리 예시

```sql
-- 사용자별 캐시 효율성 분석
SELECT
    user_id,
    COUNT(*) AS total_calls,
    SUM(cache_read_tokens) AS total_cache_reads,
    ROUND(SUM(cache_read_tokens) * 100.0 /
          NULLIF(SUM(input_tokens + cache_read_tokens), 0), 1) AS cache_hit_pct
FROM claude_code_telemetry.events
WHERE event_name = 'claude_code.api_request'
GROUP BY user_id
ORDER BY cache_hit_pct DESC;
```

---

## 7. 캐시 최적화 팁

1. **긴 컨텍스트 재사용**: 파일을 읽은 후 5분 이내에 후속 질문
2. **일관된 워크플로우**: 같은 프로젝트에서 연속 작업
3. **Auto Memory 활용**: Claude Code의 메모리 기능이 캐시와 시너지
4. **세션 유지**: 빈번한 재시작보다 긴 세션이 캐시 효율성 향상

---

## 요약

Claude Code의 Cache는 **반복되는 프롬프트 컨텍스트를 90% 할인된 가격으로 재사용**할 수 있게 해주며, 이 프로젝트의 텔레메트리 시스템은 `cache_read_tokens`와 `cache_creation_tokens`를 추적하여 실시간으로 비용 절감 효과를 모니터링합니다.

---

## 8. 클라이언트 vs 서버 측 캐싱

### 서버 측 캐싱 (Anthropic의 Claude API 서버)

```
┌─────────────────┐                  ┌──────────────────────┐
│  Claude Code    │                  │  Anthropic Server    │
│  (클라이언트)      │                  │  (Claude API)        │
└─────────────────┘                  └──────────────────────┘
        │                                      │
        │  1. API 요청 (프롬프트 전송)            │
        ├─────────────────────────────────────>│
        │                                      │ 2. 서버가 프롬프트 해싱
        │                                      │    캐시 키 생성
        │                                      │
        │                                      │ 3. 캐시 조회
        │                                      │    - 존재: 캐시 읽기
        │                                      │    - 없음: 새로 처리 후 캐시 저장
        │                                      │
        │  4. 응답 + 캐시 사용량 통계            │
        │<─────────────────────────────────────┤
        │  {                                   │
        │    "usage": {                        │
        │      "input_tokens": 100,            │
        │      "cache_creation_input_tokens": 50000,  ← 서버가 생성
        │      "cache_read_input_tokens": 0,   │
        │      "output_tokens": 500            │
        │    }                                 │
        │  }                                   │
```

---

## 9. 주요 특징

### 1. **클라이언트는 제어하지 않음**
- Claude Code는 단순히 프롬프트를 전송
- 캐싱 여부는 **서버가 자동으로 판단**
- 클라이언트가 "이 부분을 캐시하라"고 명시적으로 지정하지 않음

### 2. **서버의 자동 캐시 감지**
```python
# 클라이언트 코드 (간단함)
response = anthropic.messages.create(
    model="claude-opus-4-6",
    messages=[
        {"role": "system", "content": "긴 시스템 프롬프트..."},  # 서버가 자동 캐싱
        {"role": "user", "content": "질문"}
    ]
)

# 서버가 자동으로:
# - 시스템 프롬프트를 해싱
# - 캐시에 저장 또는 조회
# - 응답에 캐시 사용량 포함
```

### 3. **캐시 키 생성 (서버 측)**
서버가 프롬프트 내용을 기반으로 캐시 키를 생성:
- 동일한 텍스트 → 동일한 캐시 키
- 1글자라도 다르면 → 다른 캐시 키 (캐시 미스)
- 순서가 바뀌어도 → 다른 캐시 키

### 4. **캐시 저장소 위치**
- **Anthropic의 인프라**: 캐시는 Anthropic 서버의 메모리/스토리지에 저장
- **사용자별 격리**: 각 API 키별로 독립적인 캐시 공간
- **5분 TTL**: 서버가 자동으로 만료 관리

---

## 10. 클라이언트(Claude Code)의 역할

클라이언트는 캐싱 자체를 하지 않고, 단지:

### 1. **프롬프트 구성 최적화**
```typescript
// 캐시 효율성을 높이기 위해 동일한 컨텍스트를 재사용
const systemPrompt = buildSystemPrompt(); // 일관된 포맷 유지
const messages = [
  { role: "system", content: systemPrompt },  // 서버가 캐싱
  { role: "user", content: userInput }
];
```

### 2. **캐시 사용량 모니터링**
```typescript
// API 응답에서 캐시 정보 추출
const usage = response.usage;
console.log(`Cache read: ${usage.cache_read_input_tokens}`);
console.log(`Cache creation: ${usage.cache_creation_input_tokens}`);

// 텔레메트리로 전송
telemetry.recordEvent({
  event_name: "claude_code.api_request",
  cache_read_tokens: usage.cache_read_input_tokens,
  cache_creation_tokens: usage.cache_creation_input_tokens
});
```

### 3. **세션 연속성 유지**
- 5분 이내에 연속 요청을 보내 캐시 유효성 유지
- 동일한 프로젝트 컨텍스트를 반복 사용

---

## 11. 비교: 클라이언트 캐시 vs 서버 캐시

| 측면 | 클라이언트 캐시 | 서버 캐시 (Prompt Caching) |
|------|----------------|---------------------------|
| **위치** | Claude Code 프로세스 메모리 | Anthropic API 서버 |
| **용도** | 반복 요청 방지, 응답 재사용 | 모델 추론 비용 절감 |
| **제어** | 개발자가 직접 관리 | 서버가 자동 관리 |
| **비용 절감** | 네트워크 비용 절감 | **API 토큰 비용 90% 절감** |
| **예시** | HTTP 응답 캐싱, 로컬 파일 캐시 | 프롬프트 컨텍스트 재처리 생략 |

---

## 12. 실제 예시

### 첫 번째 요청
```
클라이언트 → 서버: 전체 프롬프트 (51,000 tokens)
서버 처리:
  ├─ 시스템 컨텍스트 50,000 tokens → 처리 + 캐시 저장
  └─ 사용자 입력 1,000 tokens → 처리
응답: cache_creation_input_tokens: 50,000
```

### 두 번째 요청 (30초 후)
```
클라이언트 → 서버: 전체 프롬프트 (51,000 tokens)
서버 처리:
  ├─ 시스템 컨텍스트 50,000 tokens → 캐시에서 읽기 (90% 할인)
  └─ 사용자 입력 1,000 tokens → 처리
응답: cache_read_input_tokens: 50,000
```

---

## 최종 요약

**Claude API의 Prompt Caching은 완전히 서버 측 기능**입니다:
- ✅ Anthropic 서버가 캐시 저장/조회/만료 관리
- ✅ 클라이언트는 프롬프트만 보내고 사용량만 확인
- ✅ 모델 추론 레이어에서 동작하여 실제 토큰 처리 비용 절감
- ❌ 클라이언트 측 메모리나 로컬 캐시 아님

이것이 네트워크 캐싱(예: HTTP 캐시)과 다른 점이며, 실제 AI 모델의 계산 비용을 줄이는 혁신적인 기능입니다.
