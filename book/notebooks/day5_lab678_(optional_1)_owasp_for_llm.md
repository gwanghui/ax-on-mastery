# Day 6 (Lab 7): OWASP Top 10 for LLM 소개

![OWASP Top 10 for LLM](./images/day6-lab7-OWASP-Top-10-for-LLM.png)

## 🎯 학습 목표
1. `OWASP Top 10 for LLM`의 개요를 이해합니다.
2. 대표적인 취약점인 `LLM01 (프롬프트 주입)`과 `LLM06 (민감한 정보 노출)`을 어떻게 방지할 수 있는지 이해합니다.
3. 현재의 아키텍처에 어떤 위협이 있는지 이해합니다.

## 📝 강의 구성
1. `OWASP Top 10 for LLM` 소개
2. `프롬프트 주입` 및 `민감 정보 유출` 취약점 이해
3. 현재 아키텍처에 대한 위협 모델링

---

`OWASP Top 10 for Large Language Model (LLM)`은 웹 애플리케이션 보안에 대한 OWASP의 일반적인 가이드라인을 LLM 애플리케이션에 적용한 것입니다. 이는 LLM 애플리케이션의 보안 위협을 식별하고 이를 방지하는 데 도움이 되는 10가지 주요 위협을 나열합니다.

해당 프로젝트의 공식 정보는 아래에서 볼 수 있습니다.

* [OWASP Top 10 for LLM 프로젝트](https://owasp.org/www-project-top-10-for-large-language-model-applications)
* [OWASP Top 10 for LLM 슬라이드 (영문)](https://owasp.org/www-project-top-10-for-large-language-model-applications/assets/PDF/OWASP-Top-10-for-LLMs-2023-slides-v1_1.pdf)

**LLM01: 프롬프트 주입 (Prompt Injection)** - 조작된 입력을 통해 LLM을 조작하면 무단 접근, 데이터 유출, 그리고 손상된 의사결정이 발생할 수 있습니다.

**LLM02: 안전하지 않은 출력 처리 (Insecure Output Handling)** - LLM 출력을 검증하지 않으면 보안 취약점을 포함한 다운스트림 보안 위협이 발생할 수 있습니다.

**LLM03: 학습 데이터 오염 (Training Data Poisoning)** - 조작된 훈련 데이터는 LLM 모델을 손상시켜 보안, 정확성, 또는 윤리적 행동을 손상시킬 수 있는 응답을 유발할 수 있습니다.

**LLM04: 모델 서비스 거부 (Model Denial of Service)** - 자원이 많이 필요한 작업으로 LLM을 과부하시키면 서비스 중단과 비용 증가를 초래할 수 있습니다.

**LLM05: 공급망 취약점 (Supply Chain Vulnerabilities)** - 손상된 컴포넌트, 서비스, 또는 데이터셋에 의존하는 것은 시스템 무결성을 약화시키고, 데이터 유출과 시스템 실패를 초래할 수 있습니다.

**LLM06: 민감 정보 유출 (Sensitive Information Disclosure)** - LLM 출력에서 민감한 정보의 공개를 방지하지 못하면 법적 결과 또는 경쟁 우위의 손실을 초래할 수 있습니다.

**LLM07: 안전하지 않은 플러그인 설계 (Insecure Plugin Design)** - 신뢰할 수 없는 입력을 처리하고 충분한 접근 제어가 없는 LLM 플러그인은 원격 코드 실행과 같은 심각한 취약점을 초래할 수 있습니다.

**LLM08: 과도한 대리인 (Excessive Agency)** - LLM에게 무제한의 자율성을 부여하면 예상치 못한 결과를 초래할 수 있습니다.

**LLM09: 과도한 의존 (Overreliance)** - LLM 결과를 비판적으로 평가하지 못하면 의사 결정이 손상되며, 보안 취약성 및 법적 책임으로 이어질 수 있습니다.

**LLM10: 모델 탈취 (Model Theft)** - 독점 (Proprietary) 대규모 언어 모델에 무단으로 액세스하면 도난, 경쟁 우위, 민감한 정보 유포의 위험이 있습니다.

이 워크숍을 통해 참가자는 널리 사용되는 생성형 AI 구현 패턴을 토대로 LLM01 (프롬프트 주입; Prompt Injection), LLM02 (안전하지 않은 출력 처리: Insecure Output Handling) 및 LLM06 (민감 정보 유출; Sensitive Information Disclosuer) 위협을 살펴보도록 하겠습니다.
