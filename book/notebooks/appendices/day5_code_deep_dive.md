# Day 5 코드 딥다이브 - 파인튜닝 · 에이전트 · 보안

## 목차

1. [들어가며](#1-들어가며)
2. [Stable Diffusion 파인튜닝](#2-stable-diffusion-파인튜닝)
3. [OpenDART 에이전트](#3-opendart-에이전트)
4. [Amazon Verified Permissions 권한 검증](#4-amazon-verified-permissions-권한-검증)

---

## 1. 들어가며

5일차 강의에서는 생성형 AI 모델의 파인튜닝과 에이전트 구현, 보안 강화를 다루었습니다.

### 1.1. 주요 파일 목록

| 파일 | 경로 |
|------|------|
| **SD 학습** | `book/notebooks/fine-tuning/stable-diffusion/code/model_train/sdxl_lora/train.py` |
| **SD 추론** | `book/notebooks/fine-tuning/stable-diffusion/code/inference/sdxl/inference.py` |
| **SD 설정** | `book/notebooks/fine-tuning/stable-diffusion/configs/config.yaml` |
| **에이전트** | `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/opendart_agent.py` |
| **권한 검증** | `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/avp.py` |

---

## 2. Stable Diffusion 파인튜닝

### 2.1. train.py - 학습 스크립트

**역할:** SDXL 모델을 LoRA 기법으로 파인튜닝하여 특정 도메인(예: 한국 패션)에 특화된 이미지 생성 모델 학습

**핵심 구성:**
- **듀얼 텍스트 인코더**: 2개의 CLIP 모델로 프롬프트를 더 정교하게 이해
- **UNet + LoRA**: 노이즈 예측 네트워크의 어텐션 레이어만 효율적으로 학습
- **SNR Gamma**: 학습 안정성을 위한 손실 가중치 조정 (권장값: 5.0)
- **VAE**: 이미지를 잠재 공간으로 압축하여 학습 효율 향상

**학습 과정:**
1. 이미지를 VAE로 잠재 공간 변환
2. 랜덤 노이즈 추가
3. UNet이 노이즈 예측
4. 예측 오차로 LoRA 가중치 업데이트

### 2.2. inference.py - 추론 스크립트

**역할:** 파인튜닝된 LoRA 모델로 이미지 생성

**핵심 기능:**
- **모델 선택**: 베이스 모델 vs LoRA 모델 선택 가능
- **2단계 생성**: Base 모델(70%) → Refiner 모델(30%)로 고품질 이미지 생성
- **파라미터 제어**: 추론 스텝, 가이던스 스케일, LoRA 강도 조절

### 2.3. config.yaml - 설정 파일

**주요 설정:**
- 인스턴스 타입: `ml.g5.4xlarge`
- 해상도: 1024x1024
- LoRA rank: 32
- 학습률: 1e-05
- 최대 스텝: 2000

---

## 3. OpenDART 에이전트

### 3.1. opendart_agent.py - 에이전트 Lambda 함수

**역할:** LangGraph 기반 금융 정보 조회 에이전트. 사용자 질의를 분석하여 OpenDART API로 기업 재무 정보를 조회하고 요약

**워크플로우 (3단계):**

```
사용자 입력 → [process_input] → [get_financial] → [summarize] → 응답
```

1. **process_input**: 
   - LLM으로 회사명/연도 추출
   - DynamoDB에서 회사 코드 조회
   - AVP로 권한 확인

2. **get_financial**: 
   - OpenDART API 호출
   - 재무제표 데이터 수신

3. **summarize**: 
   - LLM으로 재무 데이터 분석 및 요약
   - 사용자 친화적 응답 생성

**주요 기능:**
- 자연어 질의 처리 (예: "삼성에스디에스의 2023년 재무 정보 조회해줘")
- DynamoDB GSI로 회사명 → 회사 코드 변환
- 권한 기반 접근 제어
- 재무 데이터 요약 및 분석

---

## 4. Amazon Verified Permissions 권한 검증

### 4.1. avp.py - 권한 검증 모듈

**역할:** Amazon Verified Permissions (AVP)를 활용한 세밀한 권한 제어. 사용자-역할-리소스 기반으로 동적 권한 검증

**핵심 함수:**

**is_authorized(user_id, role, corporate)**
- AVP API로 권한 검증 쿼리 실행
- Principal: 사용자 (OpenDARTAgent::User)
- Action: ReadCorporateData
- Resource: 기업 (OpenDARTAgent::Corporate)
- 결과: ALLOW 또는 DENY

**build_entities(user_id, role, corporate)**
- 사용자-역할-기업 관계 정의
- User 엔티티: 사용자가 속한 역할 지정
- Corporate 엔티티: 접근 대상 기업

**보안 특징:**
- **Fail-open 전략**: 설정 오류 시에도 서비스 중단 방지
- **감사 로깅**: 모든 권한 검증 결과 기록
- **동적 권한 검증**: 런타임에 실시간 권한 확인
- **중앙 집중식 관리**: AVP에서 정책을 코드 변경 없이 관리

**통합 방식:**
- `opendart_agent.py`의 `process_user_input`에서 호출
- 회사 코드 조회 후, OpenDART API 호출 전에 권한 확인
- 권한 없으면 에러 메시지 반환 후 워크플로우 종료
