# AX on Mastery 노트북 및 PDF 교안 기반 전체 정리

이 문서는 `book/notebooks`의 Jupyter Notebook, 보조 Markdown 실습 자료, `book/slides`의 PDF 교안 본문을 기준으로 `AX on Mastery` 교육의 전체 흐름을 정리한 것이다. PDF 본문은 `pdftotext -layout`으로 추출했으며, 추출본은 `book/slides/extracted-text`에 저장했다.

## 1. 교육의 큰 흐름

`AX on Mastery`는 단순 LLM 호출에서 시작해 엔터프라이즈 RAG, 문서 파싱, 검색 최적화, 평가, 파인튜닝, 보안, 관측성, 에이전트, MCP, Agentic RAG, Multi-Agent, Harness Engineering까지 이어지는 생성형 AI 애플리케이션 아키텍처 교육이다.

핵심 학습 흐름은 다음과 같다.

| 구간 | 중심 질문 | 주요 산출물 |
|---|---|---|
| Day 1 | LLM 애플리케이션과 RAG는 어떻게 동작하는가 | 기본 챗봇, 프롬프트 템플릿, 대화 메모리, FAISS/OpenSearch 기반 의미 검색 |
| Day 2 | 문서를 어떻게 검색 가능한 자산으로 바꾸는가 | PDF 텍스트 추출, 레이아웃 분석, OCR/VLM 파싱, 멀티모달 청크와 임베딩 |
| Day 3 | 검색 품질은 어디에서 흔들리는가 | 파싱 전략, 문서 적재 배치, 한국어/다국어 검색, 시맨틱/키워드 검색 |
| Day 4 | RAG 품질을 어떻게 고도화하고 측정하는가 | 하이브리드 검색, RRF, RAGAS 평가, 리랭커, 쿼리 확장 |
| Day 5 | 모델을 바꾸고 애플리케이션을 안전하게 운영하려면 무엇이 필요한가 | LoRA/QLoRA 파인튜닝, vLLM 서빙, Guardrails, 위협 모델링, 결정적 권한 제어 |
| Day 6 | 에이전트 워크플로우와 도구 사용을 어떻게 관측하고 연결하는가 | Phoenix 관측성, LangChain/LangGraph 워크플로우, ReAct/ReWOO, MCP 서버/클라이언트 |
| Day 7 | 운영 가능한 Agentic AI 시스템은 어떻게 설계하는가 | Strands Agent, AgentCore Memory/Runtime, Agentic RAG, Multi-Agent 패턴, Harness Engineering |

교육의 최종 목표는 "문서를 넣으면 답하는 챗봇"을 넘어서, 데이터 수집부터 검색 품질, 권한, 평가, 관측성, 비용, 배포, 에이전트 실행 통제까지 포함하는 엔터프라이즈 생성형 AI 플랫폼 설계 역량을 갖추는 것이다.

## 2. 강의 교안과 실습 매핑

| 교안 주제 | 관련 슬라이드 | 관련 노트북/자료 |
|---|---|---|
| 교육 준비 및 GenAI 프로젝트 개요 | `D1-T1-교육 과정 준비.pdf`, `D1-T2-GenAI Project.pdf` | `day1_lab34_simple_bank_chatbot.ipynb` |
| 임베딩 및 벡터 스토어 | `D1-T5-임베딩 및 벡터 스토어.pdf` | `day1_lab67_chunk_vector_search.ipynb`, `day1_lab78_hnsw_visualization.ipynb` |
| 문서 전처리 | `D2-T1-문서 전처리.pdf` | `day2_lab23_preprocess_pdf_text.ipynb` |
| OCR 이론 및 멀티모달 파싱 | `D2-T4-OCR 이론.pdf` | `day2_lab5678_ocr_vlm_parsing.ipynb` |
| OpenSearch와 생성형 검색 | `D3-T3-OpenSearch 소개.pdf`, `D3-T678-생성형검색.pdf` | `day3_lab4_*`, `day3_lab5_*`, `day3_lab678_semantic_and_keyword_search.ipynb` |
| RAG 평가 | `D4-T2-RAGAS 프레임워크.pdf` | `day4_lab34_RAGAS_framework_and_RAG_evaluation.ipynb` |
| Fine-Tuning | `D5-T1-Fine-Tuning.pdf` | `day5_lab234_fine_tuning.ipynb`, `day5_lab234_fine_tuning_qwen3_qlora_*.ipynb` |
| 생성형 AI 보안 | `D5-T5-생성형 AI 보안.pdf` | `day5_lab5_(optional)_guardrails.md`, `day5_lab67_genai_app_threat_architecture.ipynb`, `day5_lab78_enforce_deterministic_authorization.ipynb` |
| 에이전트 개요와 관측성 | `D6-T1-에이전트 개요.pdf`, `D6-T2-LLM Observability.pdf` | `day6_lab2_llm_observability.ipynb`, `day6_lab3_*`, `day6_lab4_*`, `day6_lab5_*` |
| MCP | `D6-T6-Model Context Protocol (MCP).pdf` | `day6_lab678_mcp.ipynb` |
| Agentic AI, Agentic RAG, Multi-Agent, Harness | `D7-T1-AgenticAI.pdf`, `D7-T2-AgenticRag.pdf`, `D7-T3-MultiAgent.pdf`, `D7-T4-HarnessEngineering.pdf` | `day7_lab1_agentic_ai.ipynb`, `day7_lab2_agentic_rag.ipynb`, `day7_lab3_multi_agent.ipynb`, `day7_lab4_harness_engineering.ipynb` |

## 3. PDF 교안 본문 기반 총정리

### 3.1 PDF 원문 추출 범위

PDF 교안 18개를 텍스트로 추출했다. 추출본은 슬라이드 원문 확인과 검색을 위해 별도 보관했다.

| PDF 교안 | 페이지 | 추출본 |
|---|---:|---|
| `D1-T1-교육 과정 준비.pdf` | 70 | `book/slides/extracted-text/D1-T1-교육 과정 준비.txt` |
| `D1-T2-GenAI Project.pdf` | 65 | `book/slides/extracted-text/D1-T2-GenAI Project.txt` |
| `D1-T5-임베딩 및 벡터 스토어.pdf` | 57 | `book/slides/extracted-text/D1-T5-임베딩 및 벡터 스토어.txt` |
| `D2-T1-문서 전처리.pdf` | 38 | `book/slides/extracted-text/D2-T1-문서 전처리.txt` |
| `D2-T4-OCR 이론.pdf` | 63 | `book/slides/extracted-text/D2-T4-OCR 이론.txt` |
| `D3-T3-OpenSearch 소개.pdf` | 43 | `book/slides/extracted-text/D3-T3-OpenSearch 소개.txt` |
| `D3-T678-생성형검색.pdf` | 41 | `book/slides/extracted-text/D3-T678-생성형검색.txt` |
| `D4-T2-RAGAS 프레임워크.pdf` | 30 | `book/slides/extracted-text/D4-T2-RAGAS 프레임워크.txt` |
| `D5-T1-Fine-Tuning.pdf` | 71 | `book/slides/extracted-text/D5-T1-Fine-Tuning.txt` |
| `D5-T5-생성형 AI 보안.pdf` | 72 | `book/slides/extracted-text/D5-T5-생성형 AI 보안.txt` |
| `D6-T1-에이전트 개요.pdf` | 39 | `book/slides/extracted-text/D6-T1-에이전트 개요.txt` |
| `D6-T2-LLM Observability.pdf` | 23 | `book/slides/extracted-text/D6-T2-LLM Observability.txt` |
| `D6-T6-Model Context Protocol (MCP).pdf` | 60 | `book/slides/extracted-text/D6-T6-Model Context Protocol (MCP).txt` |
| `D7-T1-AgenticAI.pdf` | 26 | `book/slides/extracted-text/D7-T1-AgenticAI.txt` |
| `D7-T2-AgenticRag.pdf` | 12 | `book/slides/extracted-text/D7-T2-AgenticRag.txt` |
| `D7-T3-MultiAgent.pdf` | 15 | `book/slides/extracted-text/D7-T3-MultiAgent.txt` |
| `D7-T4-HarnessEngineering.pdf` | 17 | `book/slides/extracted-text/D7-T4-HarnessEngineering.txt` |
| `D7-T8-(Optional)-프로젝트 수행 경험 공유.pdf` | 39 | `book/slides/extracted-text/D7-T8-(Optional)-프로젝트 수행 경험 공유.txt` |

### 3.2 교안에서 보강된 전체 메시지

PDF 교안은 노트북보다 교육의 문제의식과 설계 기준을 더 분명히 제시한다. 전체 과정은 다음 네 문장으로 요약할 수 있다.

- LLM은 공개 지식을 잘 다루지만 회사 내부 데이터, 최신 데이터, 권한이 걸린 업무 시스템은 알지 못하므로 Retrieval과 Tool이 필요하다.
- RAG 품질은 모델 호출 이전의 데이터 수집, 문서 파싱, 토큰화, 청킹, 인덱싱, 검색 평가에서 크게 결정된다.
- 생성형 AI 애플리케이션은 비결정적 시스템이므로 정량 평가, 관측성, 보안 통제, 운영 핸드오버 체계를 초기에 설계해야 한다.
- Agentic AI는 "자율성"을 주는 만큼 비용, 지연, 실패, 권한, 감사, 사람 승인, Harness Engineering이 함께 필요하다.

### 3.3 교안 기준 핵심 개념 맵

| 영역 | 교안 본문 핵심 | 실습 연결 |
|---|---|---|
| GenAI 프로젝트 | 생성형 AI의 비즈니스 가치는 경험, 생산성, 인사이트, 창의성에 있으나 환각, 설명 가능성, 데이터 최신성, IP 리스크가 있다 | 기본 챗봇, RAG, 평가, 보안 |
| 플랫폼 요구사항 | Data 관리, 문서 전처리, 검색 기능, 모델 관리, 평가/성능 개선, 에이전트 기능, 공통 애플리케이션 요소가 필요하다 | 워크스페이스, 문서 적재, 검색기, AgentCore |
| 임베딩/벡터 | 키워드 검색은 어휘 일치, 시맨틱 검색은 의미 벡터 기반이다. 유사도는 코사인, 유클리드, dot product 등으로 계산된다 | 청킹/임베딩 시각화, HNSW |
| 문서 처리 | 토큰화, 형태소, 불용어, PDF/Word/Excel/PPT 구조 이해가 RAG 품질에 영향을 준다 | PDF 전처리, 문서 로더 |
| OCR/VLM | OCR은 이미지 획득, 전처리, 텍스트 검출, 텍스트 인식, 후처리 단계로 진행된다. VLM은 이미지와 텍스트 맥락을 함께 해석한다 | OCR/VLM 파싱, 멀티모달 청크 |
| OpenSearch | 인덱스, 문서, 필드, 매핑, Analyzer, Nori, k-NN 벡터 검색을 이해해야 운영 디버깅이 가능하다 | DevTools, Nori 테스트, semantic/keyword search |
| 생성형 검색 | 키워드 검색은 특정 용어에 강하고 의미 유사성에 약하다. 시맨틱 검색은 의미 유사성에 강하고 특정 용어 보장에 약하다. 현실적 해법은 하이브리드다 | BM25, k-NN, RRF, hybrid search |
| RAG 평가 | 정확도만으로는 불균형 데이터에서 오류를 숨길 수 있다. 좋은 Retriever는 미탐과 오탐을 함께 줄여야 한다 | RAGAS, NDCG, 커스텀 메트릭 |
| Fine-Tuning | 프롬프트, RAG, 파인튜닝, 사전학습은 비용과 역량 요구 수준이 다르다. PEFT/LoRA/QLoRA는 효율적 커스터마이징 수단이다 | SDXL LoRA, Qwen3 QLoRA, vLLM |
| 보안 | 생성형 AI 보안은 모델 보안, 보안을 위한 AI, AI 기반 위협 대응의 세 관점으로 봐야 한다. Guardrails와 결정적 권한 통제는 역할이 다르다 | Guardrails, OWASP, deterministic authorization |
| 관측성 | Trace, Evaluation, Dataset, Guardrails, Prompt Playground가 LLM 앱 품질 개선 루프를 만든다 | Phoenix, tool selection eval |
| Agent | Agent는 Brain, Tools, Memory, Planning의 조합이며 ReAct loop로 목표 달성까지 반복한다 | Strands, LangChain, LangGraph |
| MCP | MCP는 AI 애플리케이션이 도구와 데이터를 연결하는 표준 프로토콜이다. Tools 중심으로 설계하되 Prompts, Resources, Roots, Sampling, Elicitation도 이해해야 한다 | MCP Inspector, VS Code, CLI, n8n |
| Agentic RAG | 단일 검색으로 끝나는 Traditional RAG와 달리 Query Routing, Query Decomposition, Self-Reflection이 결합된다 | Workspace 검색 + Web 검색 Agent |
| Multi-Agent | Workflow, Agents-as-Tools, Swarm은 제어 주체와 예측 가능성이 다르다. Agent가 많을수록 좋다는 접근은 안티패턴이다 | Supervisor, Workflow, Swarm 비교 |
| Harness | 엄밀함은 프롬프트에서 컨텍스트로, 다시 모델 바깥의 Harness로 이동한다. 기계적으로 강제할 수 있으면 프롬프트로 부탁하지 않는다 | Hook, CircuitBreaker, HITL, Generator/Verifier |

### 3.4 프로젝트 수행 관점의 결론

`D7-T8` 교안은 기술 실습을 프로젝트 운영 관점으로 재정리한다. 생성형 AI 프로젝트의 known unknown은 비결정성, 정량 평가 기준, 고객 기대치 관리, 빠른 기술 변화다. unknown unknown을 줄이려면 초기에 working demo를 보여주고, RAGAS 같은 지표로 베이스라인을 만들고, 고객 참여를 유도해야 한다.

운영 전환에서 중요한 것은 완벽한 운영 절차서를 한 번에 만드는 것이 아니라, 변경이 잦은 영역과 안정적인 영역을 구분하고 운영 역량 자체를 키우는 것이다. 모델, 프롬프트, 검색 파라미터, 파서, 보안 정책, Agent tool schema는 계속 바뀔 수 있으므로 재평가와 회귀 테스트가 가능한 구조가 필요하다.

프로젝트 조직은 일반 IT 역할에 더해 데이터 거버넌스, MLOps/LLMOps, 보안, 플랫폼, 비즈니스 KPI 담당이 함께 움직여야 한다. 교안의 표현처럼 기반 모델은 빙하의 일부이고, 실제 운영 가치는 정형/비정형 데이터와 벡터 데이터의 포괄적 관리, 데이터 통합, 엔드투엔드 거버넌스, 책임 있는 AI, 사용자 상호작용 통제에서 나온다.

## 4. 일자별 상세 요약

### Day 1 - LLM 애플리케이션과 벡터 검색의 기초

PDF 교안은 생성형 AI의 출발점을 파운데이션 모델, Transformer, Attention, next-token prediction으로 설명한다. 동시에 생성형 AI의 현재 한계로 설명 가능성, 환각과 편향, 데이터 최신성, IP 리스크를 제시한다. 이 한계 때문에 회사 내부 데이터와 최신 정보가 필요한 업무에서는 프롬프트만이 아니라 Retrieval, Tool, Agent, Fine-tuning, Governance가 필요하다는 문제의식이 잡힌다.

첫 실습은 `AX on Mastery` 애플리케이션과 LLM 동작을 둘러보며 기본 챗봇, 프롬프트 템플릿, 대화 맥락, 외부 데이터 기반 답변의 차이를 체감한다. 우리은행 PDF와 신한은행 FAQ 데이터를 사용해 문서를 로딩하고 청킹한 뒤 FAISS 또는 OpenSearch 기반 의미 검색으로 전환한다.

후반부는 청킹과 임베딩을 벡터 검색 관점에서 이해한다. 재귀적 분할, 계층적 분할, 의미 기반 분할이 검색 결과에 주는 영향을 비교하고, UMAP으로 임베딩 공간을 시각화한다. HNSW 실습에서는 `M`, `ef_construction`, `ef_search` 같은 벡터 인덱스 파라미터가 탐색 품질과 비용에 미치는 영향을 시각적으로 확인한다.

교안의 임베딩 파트는 키워드 검색과 시맨틱 검색의 차이를 이론적으로 정리한다. 키워드 검색은 어휘 일치에 강하지만 의미적으로 유사한 표현을 놓칠 수 있고, 시맨틱 검색은 표현이 달라도 의미가 가까운 문서를 찾지만 특정 코드명/상품명 같은 정확한 어휘 보장이 약할 수 있다. 벡터 유사도는 유클리드 거리, 코사인 유사도, dot product를 사용하며, 텍스트 임베딩에서는 벡터 크기보다 방향이 중요한 경우가 많아 코사인 유사도가 자주 쓰인다.

아키텍처 관점의 핵심은 다음과 같다.

- 챗봇은 LLM만으로 완성되지 않고, 프롬프트, 대화 이력, 외부 컨텍스트, 검색기, 임베딩 모델이 결합된 파이프라인이다.
- 청킹 전략은 단순 전처리가 아니라 검색 품질, 컨텍스트 길이, 비용, 근거 추적성에 직접 영향을 주는 설계 결정이다.
- 벡터 스토어를 선택할 때는 검색 품질뿐 아니라 인덱스 파라미터, 운영 비용, 디버깅 가능성, 메타데이터 필터링 요구사항을 함께 봐야 한다.
- 생성형 AI 플랫폼 요구사항은 데이터 수집/저장/가공/활용, 문서 업로드와 적재, 청킹, 인덱싱, 벡터화, 검색, 모델 관리, 평가, 공통 사용자 관리까지 포함한다.

### Day 2 - 문서 전처리, OCR, VLM 기반 멀티모달 파싱

Day 2는 "문서를 검색 가능한 자산으로 바꾸는 과정"에 집중한다. PDF 교안은 먼저 단어와 토큰의 차이, 공백 기반 토큰화, Byte Pair Encoding, 서브워드 토큰화, 형태소 기반 토큰화, 품사 태그, 불용어를 다룬다. 특히 한국어에서는 한 글자 단위 분해가 의미를 깨뜨릴 수 있고, MeCab/Nori 같은 형태소 분석기가 검색 품질에 직접 영향을 준다는 점을 강조한다.

노트북은 PDF 구조, `pdfplumber`를 활용한 문자/단어/좌표 기반 추출, 복잡한 레이아웃, 머리글/바닥글, 표, 이미지가 포함된 문서에서 발생하는 문제를 다룬다. 이후 레이아웃 기반 텍스트 추출, 문서 타입 감지, 박스 정렬, 시각화, 메타데이터 확장까지 이어진다.

교안은 PDF뿐 아니라 Word, Excel, PowerPoint 파일 내부 구조도 다룬다. Word는 `word/document.xml`, Excel은 workbook/worksheet, PowerPoint는 slide/master 구조를 가지므로 파일 포맷별 파서와 메타데이터 전략이 달라진다. 이는 운영 파이프라인에서 단일 "문서 로더"가 아니라 파일 유형별 파싱 전략을 둬야 하는 이유다.

OCR/VLM 파싱 실습에서는 OCR과 Vision Language Model을 사용해 표와 이미지를 요약하고, 본문 텍스트와 멀티모달 요소의 관계를 유지하면서 청킹한다. 텍스트 청크와 이미지/표 요약 청크를 통합한 뒤 임베딩을 생성하고 OpenSearch에 저장해 멀티모달 문서 검색을 수행한다.

OCR 교안은 OCR을 이미지 획득, 전처리, 텍스트 검출, 텍스트 인식, 후처리의 단계로 설명한다. 전처리에는 그레이스케일 변환, 노이즈 제거, CLAHE, 임계값 처리, 경계선 탐지, 팽창/침식 같은 이미지 처리 기법이 포함된다. Tesseract는 LSTM 기반 인식 엔진과 레이아웃 분석을 제공하고, EasyOCR은 CRAFT 기반 검출과 CRNN 기반 인식을 활용한다. VLM은 OCR처럼 텍스트만 뽑는 것이 아니라 이미지와 텍스트를 함께 해석해 맥락을 이해한다.

아키텍처 관점의 핵심은 다음과 같다.

- 문서 파싱은 RAG 시스템의 품질 상한을 결정한다. 검색/생성 단계에서 복구할 수 없는 정보 손실이 파싱 단계에서 발생할 수 있다.
- PDF, 스캔 문서, 표, 이미지가 섞인 기업 문서에서는 단일 로더보다 문서 유형별 파싱 전략이 필요하다.
- 멀티모달 데이터는 원본 이미지/표와 LLM 요약 텍스트를 함께 보존해야 한다. 요약 텍스트만 저장하면 출처 검증과 재처리가 어려워진다.
- 대량 문서 처리에는 배치 처리, 실패 재시도, 파싱 결과 캐싱, 비용 제어, GPU/CPU 경로 분리, 관측 지표가 필요하다.

### Day 3 - 문서 적재, 한국어 검색, 시맨틱/키워드 검색

Day 3는 파싱 솔루션, 문서 적재 배치 서비스, 검색 엔진 동작을 실제 코드와 연결한다. Upstage Document Parse 같은 상용 파싱 솔루션의 출력 형식, 메타데이터, 차트/수식 인식 기능을 살펴보고, `S3FileLoader`, 커스텀 로더, RAG-X 방식의 장단점을 비교한다. 기업 환경에서는 공개 API 사용 제약, VPC 통신, SageMaker Endpoint 배포, 인스턴스 관리와 모니터링까지 고려한다.

문서 적재 실습은 기본 파싱 전략과 커스텀 PDF 파싱 전략을 사용하는 워크스페이스를 생성하고, 파일 업로드부터 배치 서비스 실행, 청킹 설정, 파싱 전략별 결과 비교까지 확인한다.

검색 파트는 한국어/다국어 검색의 난점을 중심으로 진행된다. OpenSearch 교안은 인덱스, 문서, 필드, 동적 매핑, Analyzer, Standard Analyzer, Nori Analyzer, k-NN 검색의 개념을 RDBMS와 비교하며 설명한다. 데이터 입력 시 필드 타입을 OpenSearch가 추론하는 동적 매핑은 편하지만, 운영 검색 품질을 안정화하려면 명시적 매핑과 분석기 설계가 필요하다.

노트북은 토큰화, OpenSearch 분석기, Nori, 사용자 사전, 복합명사 분해, 동의어 설정을 다루며, 형태소 분석기를 적용했는데 오히려 검색 성능이 떨어지는 역설적 사례를 재현한다. 마지막으로 시맨틱 검색과 키워드 검색을 운영 코드로 실행하고 BM25, 필드 부스팅, 스코어 분석, 세션/채팅 이력과 RAG 파이프라인을 연결한다.

생성형 검색 교안은 TF-IDF와 BM25가 문서 색인 시 역색인을 만들고, 검색 시 질의 토큰과 문서 토큰을 비교해 랭킹한다는 흐름을 설명한다. 키워드 검색은 특정 단어가 반드시 들어가야 하는 검색에 강하고, 시맨틱 검색은 의미적으로 가까운 문서 검색에 강하다. 하이브리드 검색은 이 두 한계를 보완하기 위한 현실적 조합이다.

아키텍처 관점의 핵심은 다음과 같다.

- 검색 품질은 "임베딩 모델이 좋으면 해결"되는 문제가 아니다. 언어별 토큰화, 키워드 매칭, 메타데이터, 필드 설계가 함께 작동한다.
- 한국어 검색에서는 형태소 분석기가 항상 정답이 아니다. 도메인 용어, 상품명, 축약어, 복합명사, 사용자 질의 패턴을 실제 데이터로 검증해야 한다.
- 워크스페이스는 검색 실험의 단위이자 운영 격리 단위다. 파싱 전략, 청킹 전략, 임베딩 모델, 검색 엔진, 권한 범위를 워크스페이스 메타데이터로 관리하는 구조가 중요하다.
- 문서 적재 파이프라인은 전략 레지스트리 구조가 적합하다. 이 저장소도 `parsing_strategies`와 `chunking_strategies`를 동적으로 등록하는 방식으로 확장 지점을 둔다.

### Day 4 - RAG 고도화와 평가

Day 4는 Advanced RAG의 핵심 기법을 순차적으로 적용한다. 하이브리드 검색에서는 시맨틱 검색과 키워드 검색을 결합하고 RRF(Reciprocal Rank Fusion), 앙상블 리트리버, 가중치 조정으로 최적 검색 결과를 찾는다.

평가 교안은 먼저 이진 분류의 TP/FP/FN/TN, 정확도, 높은 정확도 역설을 통해 "평가 지표를 잘못 고르면 시스템 품질을 오해한다"는 점을 잡는다. Retriever도 같은 관점으로 봐야 한다. 관련 문서를 못 찾는 미탐과 관련 없는 문서를 넣는 오탐이 모두 RAG 품질을 떨어뜨린다.

평가 실습은 RAGAS를 통해 컨텍스트 정밀도, 컨텍스트 재현율, 충실도, 응답 연관도, 응답 정확성 같은 지표를 다룬다. 컨텍스트 정밀도는 검색된 청크 중 질문과 관련 있는 비율, 컨텍스트 재현율은 필요한 정보를 얼마나 놓치지 않았는지, 충실도는 답변이 주어진 컨텍스트에 근거하는지, 응답 연관도는 질문 의도와 답변의 맞물림, 응답 정확성은 사실 일치 여부를 본다. LLM-as-a-Judge 패러다임, 자동 QA 데이터 생성, 문서별 평가 실행, 커스텀 메트릭, 루브릭 기반 평가까지 확장한다. 보조 자료에는 인간 평가 지표와 NDCG 계산 예시가 포함된다.

리랭커 실습에서는 바이 인코더와 크로스 인코더의 차이를 이해하고, 1차 검색 후 상위 후보를 재순위화하는 2단계 검색 전략을 구성한다. 쿼리 확장 실습에서는 원 질의를 의미가 유사한 여러 질의로 변환하고, 결과를 중복 제거하여 검색 커버리지를 높인다. 추가 자료로 HyDE, Stepback Prompt, Subquery, GraphRAG 등 질의 고도화 기법을 소개한다.

아키텍처 관점의 핵심은 다음과 같다.

- RAG 최적화는 Pre-Retrieval, Retrieval, Post-Retrieval, Generation, Evaluation으로 분해해서 설계해야 한다.
- 하이브리드 검색의 가중치와 리랭커 적용 여부는 데이터셋과 질의 유형별로 달라진다. 정적 설정이 아니라 평가 기반 튜닝 체계가 필요하다.
- 쿼리 확장은 Recall을 높이지만 비용, 지연 시간, 노이즈도 늘린다. 확장 개수, 원 질의 포함 여부, 중복 제거, 최종 Top-K 정책을 함께 설계해야 한다.
- 평가 지표는 운영 지표와 연결되어야 한다. 검색 품질, 응답 충실도, 사용자 피드백, 비용, 지연 시간, 실패율을 같은 관측 체계에서 봐야 한다.

### Day 5 - 파인튜닝과 생성형 AI 보안

Day 5의 전반부는 파인튜닝이다. Fine-Tuning 교안은 LLM 커스터마이징 방법을 프롬프트 엔지니어링, RAG, 파인튜닝, 사전학습으로 비교하고, 각 방식의 비용과 요구 역량이 다르다는 점을 설명한다. 파인튜닝은 제한된 규모의 특정 데이터로 모델을 추가 학습하는 방식이며, 지시 기반 파인튜닝, 선호도 미세조정, RLHF, DPO, PEFT, LoRA, QLoRA로 이어진다.

Stable Diffusion XL을 LoRA로 파인튜닝하며 빌드 인스턴스 구성, 데이터셋 확보, 학습용 컨테이너 이미지 빌드, SageMaker 기반 학습/배포, LoRA 어댑터 가중치 확인, 결과 분석을 수행한다. 보조 자료는 UNet, 듀얼 텍스트 인코더, SNR Gamma, LoRA 적용 대상과 손실 계산을 설명한다.

LLM 파인튜닝 트랙은 Qwen3를 QLoRA로 학습한다. GPU EC2 프로비저닝, VS Code Remote SSH, vLLM 기반 베이스 모델 서빙, OpenAI 호환 클라이언트 테스트, 한국어 의료/금융 데이터셋 준비, LoRA 어댑터 동적 로드, 베이스 모델과 파인튜닝 모델 비교, 멀티 LoRA 서빙을 다룬다.

후반부는 보안이다. 보안 교안은 생성형 AI와 보안을 세 관점으로 나눈다. 첫째는 생성형 AI 자체의 보안, 둘째는 보안을 위한 생성형 AI 활용, 셋째는 AI 기반 위협으로부터의 방어다. 공유 책임 모델, AI 보안 범위 매트릭스, Responsible AI, Foundation Model 라이프사이클, Bedrock Guardrails, PII redaction, OWASP Top 10 for LLM, Bedrock private access, Agent 최소 권한, Lambda/S3/KMS 리소스 정책을 다룬다.

Bedrock Guardrails 적용, OWASP Top 10 for LLM, 프롬프트 주입, 민감 정보 유출을 다룬 보조 자료가 있고, 핵심 실습은 OpenDART 애플리케이션의 권한 우회 시나리오를 통해 위협 모델링을 수행한다. 이후 결정적 권한 제어를 추가하고 정책 저장소, 에이전트 수정, 취약점 조치 후 테스트, CloudTrail 설정을 살펴본다.

아키텍처 관점의 핵심은 다음과 같다.

- 파인튜닝은 RAG의 대체재가 아니라 보완재다. 지식 최신성, 근거 추적, 도메인 스타일, 추론 형식, 비용, 지연 시간 중 무엇을 개선하려는지 먼저 정해야 한다.
- LoRA/QLoRA는 비용 효율적이지만 데이터 품질, 라이선스, 평가셋, 안전성, 서빙 경로, 어댑터 버전 관리가 없으면 운영 위험이 커진다.
- 생성형 AI 보안은 프롬프트에만 맡기면 안 된다. 권한, 정책, 데이터 경계, 도구 호출, 외부 API, 비밀 정보, 감사 로그를 결정적 통제로 분리해야 한다.
- Agent 또는 Tool이 사내 시스템을 호출하는 순간, "모델이 올바르게 판단할 것"이 아니라 "시스템이 허용 여부를 강제할 것"이라는 구조가 필요하다.

### Day 6 - 관측성, 워크플로우, ReAct, MCP

Day 6는 에이전트 실행을 관측하고 제어하는 방법으로 시작한다. Observability 교안은 LLM 앱 개발에서 흔한 문제를 "사용자 질의가 내부에서 어떤 과정을 거치는지 보이지 않음", "평가와 반복 기준 부족", "운영 장애로 이어질 수 있는 작은 변경"으로 정리한다. 핵심 요소는 LLM traces/spans, evaluation, datasets, prompt playground, guardrails, real-time monitor다. Arize Phoenix를 실행해 Agent 트레이싱, Tool 교체, Tool 추가, Tool 선택 정확도 평가, 답변 명확성 평가를 수행한다.

Agent 개요 교안은 Workflow와 Agent를 명확히 분리한다. Workflow는 시스템 동작을 구체적인 흐름으로 정의하고 제어하며, Agent는 LLM이 계획, 도구 사용, 결과 리뷰 사이클을 돌며 자율적으로 처리한다. Prompt chaining, routing, parallelization, orchestrator-workers, evaluator-optimizer는 Workflow 패턴이고, ReAct는 reasoning과 acting을 반복하는 Agent 프롬프트 기법이다.

LangChain 실습은 LCEL의 `RunnableLambda`, `RunnableParallel`, `RunnableBranch`를 통해 체인을 조립하고 휴가 조회/신청 에이전트를 만든다. LangGraph 실습은 State, Node, Edge 개념을 바탕으로 가드레일 노드, 휴가 조회 노드, 휴가 신청 노드를 구성한다. ReAct/CoT 실습은 도구 사용 프롬프트, ReWOO의 Plan, Evidence, Solve 흐름, LangGraph 기반 증거 수집과 최종 합성을 구현한다.

MCP 교안은 MCP를 AI 애플리케이션이 LLM에 컨텍스트를 제공하는 방식을 표준화한 개방형 프로토콜로 설명한다. JSON-RPC 2.0 기반 client-server 구조이며, Host, Client, Server, Transport, Prompts, Resources, Tools, Roots, Sampling, Elicitation을 구성요소로 가진다. 실무에서는 대부분의 클라이언트가 Tools 중심으로 지원하므로, 핵심 기능은 Tool로 설계하는 것이 중요하다.

MCP 실습은 OpenDART 에이전트와 RAG 워크스페이스 조회 기능을 MCP 서버로 구동하고, MCP Inspector, VS Code, Kiro CLI, Gemini CLI, n8n을 클라이언트로 연결한다. 선택 실습에서는 검색 에이전트, 계산기 에이전트, RAG 에이전트, RDB 에이전트를 LangGraph Supervisor로 조율한다.

아키텍처 관점의 핵심은 다음과 같다.

- 에이전트는 실패 모드가 다양하다. 도구 선택 오류, 반복 호출, 잘못된 관측 해석, 컨텍스트 오염, 비용 폭주를 추적할 수 있어야 한다.
- LangChain은 체인 조립에, LangGraph는 상태 기반 워크플로우와 분기 제어에 적합하다. 복잡한 업무 프로세스는 그래프 구조가 디버깅과 통제에 유리하다.
- MCP는 도구 제공자와 에이전트 클라이언트 사이의 표준 인터페이스로 볼 수 있다. 로컬 CLI, IDE, Low Code 워크플로우, 운영 Agent가 같은 도구 표면을 공유할 수 있다.
- MCP 서버를 운영에 넣을 때는 인증, 권한, rate limit, 감사 로그, tool schema 안정성, 입력 검증, 비밀 정보 노출 경계를 별도 설계해야 한다.

### Day 7 - Agentic AI, Agentic RAG, Multi-Agent, Harness Engineering

Day 7은 Strands와 Bedrock AgentCore 중심의 Agentic AI 구현으로 확장된다. Agentic AI 교안은 AI Agent를 Brain, Tools, Memory, Planning의 조합으로 설명한다. Framework가 ReAct loop를 돌리고, LLM은 도구 호출 JSON을 생성하며, 실제 실행은 Framework가 담당한다. System Prompt와 Tool Description 품질이 프레임워크 선택만큼 중요하고, Short-term/Long-term Memory는 세션 내 맥락과 세션 간 인사이트를 분리해 관리해야 한다.

Math Agent 실습은 Calculator Tool, EquationSolver Tool, System Prompt, ReAct 패턴, LLM 단독과 Agent 비교를 통해 도구 사용의 가치를 확인한다. 이어서 Strands의 대화 기록 구조와 한계, AgentCore Memory의 short-term/long-term memory, AX on Mastery 업로드와 AgentCore Runtime 배포까지 진행한다.

Agentic RAG 교안은 Traditional RAG를 "질문 -> 검색 -> 생성"의 1회 고정 파이프라인으로 보고, Agentic RAG를 "판단 -> 검색 -> 평가 -> 재검색 -> 생성"의 동적 루프로 정의한다. Query Routing, Query Decomposition, Self-Reflection, HyDE, Multi-Query, Step-Back이 결합될 수 있지만, 품질, 지연, 비용 trade-off가 있으므로 단순 질문은 Traditional RAG, 복합 질문은 Agentic RAG로 라우팅하는 하이브리드가 현실적이다.

Agentic RAG 실습은 Naive RAG의 실패 사례인 모호한 질문, 검색 결과 부족, 멀티홉 추론을 다룬다. `WorkspaceRetriever`, `search_workspace`, `search_web` 도구를 정의하고, 5-step system prompt로 Agent를 구성한다. 기본 workspace 검색, query decomposition, workspace와 web 라우팅, 도구 불필요 판단, 대화 맥락 유지, Traditional RAG와 Agentic RAG 비교를 수행한다.

Multi-Agent 교안은 Single Agent의 도구 과부하, 컨텍스트 한계, 전문성 부족을 분업으로 해결할 수 있다고 설명한다. 다만 비용 증가, 조정 복잡성, 예측 불가능성, 디버깅 난도가 커지므로 "Agent가 많을수록 좋다"는 접근은 안티패턴이다. Workflow는 예측 가능성과 감사 추적에 강하고, Agents-as-Tools는 동적 라우팅에 강하며, Swarm은 창의적 반복과 내결함성에 강하다.

Multi-Agent 실습은 math, OpenDART, RAG 계열 Worker Agent를 만들고 Supervisor, Workflow, Swarm, Hybrid 패턴을 비교한다. 이후 AgentCore Runtime 배포, 권한 부여, AX on Mastery 업로드, AgentCore Gateway 확인까지 연결된다.

Harness Engineering 교안은 "엄밀함은 사라지지 않고 이동한다"는 메시지로 마무리된다. Prompt Engineering에서 Context Engineering으로, 다시 Harness Engineering으로 설계의 중심이 이동한다. 2x2 프레임은 Feedforward/Feedback과 Deterministic/Non-deterministic 축으로 나뉘며, 기계적으로 강제할 수 있는 것은 프롬프트로 부탁하지 말고 lint/test/typecheck/tool cancel 같은 결정적 장치로 강제해야 한다. Self-eval은 같은 오류를 반복할 수 있으므로 Generator와 Verifier를 분리한다.

Harness Engineering 실습은 장기 실행 Agent를 운영 가능한 시스템으로 만들기 위한 제어 구조를 다룬다. Lifecycle Hook, TurnTracker, ErrorRecovery, CircuitBreaker, 반복 감지, CostTracker, Security, HITL, AutoFormatter, ObservabilityHook, Sliding Window Conversation Manager, KV-Cache, System Reminder, Generator/Verifier 분리, LLM-as-Judge, Evaluator-Optimizer, `progress.json`, Initializer/Worker, Regression 감지와 자동 복구를 다룬다.

아키텍처 관점의 핵심은 다음과 같다.

- Agentic RAG는 단일 검색 호출이 아니라 질의 분해, 도구 라우팅, 반복 검색, 외부 정보 결합, 최종 합성을 포함한다.
- Multi-Agent 패턴은 질문 성격에 따라 달라진다. Supervisor는 중앙 라우팅, Workflow는 명시적 프로세스, Swarm은 동적 협업에 적합하지만 비용과 예측 가능성은 서로 다르다.
- Memory는 기능이 아니라 데이터 자산이다. 보존 기간, 개인정보, 요약 품질, 삭제 권리, 세션 간 오염, 장기 기억의 평가 기준을 설계해야 한다.
- Harness는 Agent의 실행 환경이다. 턴 제한, 비용 제한, 도구 차단, HITL, 검증 루프, 상태 저장, 회귀 감지 없이는 장기 업무 자동화를 운영하기 어렵다.

## 5. 플랫폼 아키텍처 관점의 핵심 구성요소

이 저장소의 플랫폼 구조는 교육 흐름과 잘 맞물려 있다.

| 계층 | 주요 구성 | 관련 학습 |
|---|---|---|
| UI/API | React UI, CloudFront/S3, Cognito, AppSync, REST/WebSocket API | Day 1, Day 3, Day 5 |
| 모델 계층 | Amazon Bedrock, SageMaker, OpenAI 호환 모델, vLLM, 멀티모달 모델 | Day 1, Day 5, Day 7 |
| 워크스페이스 | 문서 업로드, 검색 설정, 모델/청킹/파싱 전략, 권한 격리 | Day 1-4 |
| 문서 처리 | S3, Batch Job, PDF Loader, RAG-X Loader, OCR/VLM, 웹 크롤러 | Day 2-3 |
| 청킹/메타데이터 | Recursive, Hierarchical, Semantic, RAG-X, metadata extraction | Day 1-4 |
| 검색 엔진 | OpenSearch Vector, Aurora PGVector, Kendra, Bedrock KB, Neo4j Graph | Day 1, Day 3-4 |
| 검색 고도화 | BM25, Nori, Hybrid/RRF, Reranker, Query Expansion, Metadata Filter | Day 3-4 |
| 평가/관측 | RAGAS, Phoenix, CloudWatch, 사용자 피드백, LLM-as-Judge | Day 4, Day 6 |
| 보안/거버넌스 | Guardrails, deterministic authorization, CloudTrail, IAM, policy store | Day 5 |
| 에이전트 | LangChain, LangGraph, Strands, AgentCore Runtime, AgentCore Memory, MCP | Day 6-7 |

## 6. 아키텍처적으로 반드시 고민해야 할 포인트

### 6.1 사용 사례와 신뢰 경계

- 사용 사례가 단순 질의응답인지, 업무 시스템 실행인지, 장기 프로젝트 수행인지 먼저 구분한다.
- 모델이 접근할 수 있는 데이터, 도구, 외부 API, 사내 시스템의 경계를 정의한다.
- 사용자 역할별로 볼 수 있는 문서와 실행할 수 있는 도구를 분리한다.
- "답변 생성"과 "권한 결정"을 같은 LLM 판단에 맡기지 않는다.

### 6.2 문서 수집과 파싱 전략

- 원천 문서 유형별로 기본 PDF, 스캔 PDF, 표 중심 문서, 이미지 중심 문서, 웹 문서, Office 문서를 분류한다.
- 파싱 결과에는 본문뿐 아니라 페이지, 섹션, heading, 표/이미지 원본 참조, 파싱 전략, 파서 버전을 남긴다.
- OCR/VLM 요약은 원본 데이터와 분리하지 말고 출처를 되짚을 수 있게 저장한다.
- 대량 처리에는 배치 큐, 멱등성, 재시도, 실패 문서 격리, 파싱 비용/시간 측정이 필요하다.

### 6.3 청킹과 컨텍스트 복원

- 청킹 단위는 문서 구조와 사용자 질문 단위를 기준으로 정한다.
- Recursive chunking은 범용성이 좋고, hierarchical chunking은 parent-child 복원에 유리하며, semantic/RAG-X 계열은 섹션 기반 컨텍스트 보존에 유리하다.
- 청크에는 `document_id`, `chunk_id`, `page`, `section`, `heading`, `source_item_idxs`, `content_type` 같은 필드를 일관되게 넣는다.
- 검색된 작은 청크를 그대로 넣을지, 같은 섹션의 주변 청크를 확장해 넣을지 정책을 둔다.

### 6.4 임베딩 모델과 인덱스 설계

- 임베딩 모델 변경은 인덱스 재생성이 필요한 구조적 변경이다. 모델명, 차원, 버전, 생성 일자를 메타데이터로 관리한다.
- OpenSearch HNSW 파라미터는 검색 품질과 비용을 함께 바꾼다. `M`, `ef_construction`, `ef_search`를 데이터 규모와 SLA에 맞춰 튜닝한다.
- 한국어 검색은 벡터 검색만으로 충분하지 않을 수 있다. BM25, Nori, 사용자 사전, 동의어, 필드 부스팅을 함께 검토한다.
- 멀티테넌트 환경에서는 인덱스 분리, 필터 기반 분리, 권한 필터링 중 어떤 방식을 쓸지 결정해야 한다.

### 6.5 검색 파이프라인

- 기본 파이프라인은 `query -> query transformation -> retrieval -> reranking -> context assembly -> generation -> citation`으로 본다.
- 시맨틱 검색, 키워드 검색, 하이브리드 검색, 리랭킹, 쿼리 확장의 적용 순서와 비용을 명확히 한다.
- Query Expansion은 recall을 높이지만 노이즈와 지연 시간을 증가시킨다. 원 질의 포함, 확장 질의 수, 중복 제거, 최종 Top-K를 정책화한다.
- 리랭커는 precision을 높이지만 모델 호출 비용이 추가된다. 상위 후보 개수와 리랭킹 모델을 평가 기반으로 정한다.

### 6.6 생성 모델과 응답 구성

- 모델 선택은 정확도, 비용, 지연 시간, 컨텍스트 길이, 멀티모달 필요성, 리전, 데이터 정책을 기준으로 한다.
- 프롬프트는 역할 지시, 근거 사용 규칙, 모르는 경우 처리, 출처 표기, 도구 사용 제한을 포함해야 한다.
- 대화 이력은 무조건 길게 넣는 것이 아니라 최근성, 요약, 사용자 프로필, 검색 질의 재작성에 필요한 정보로 나눠 관리한다.
- 스트리밍 응답, 취소, 타임아웃, 부분 실패 처리 같은 UX/운영 요소도 API 설계에 반영한다.

### 6.7 평가 체계

- 오프라인 평가는 RAGAS, 커스텀 루브릭, 인간 평가를 함께 사용한다.
- 최소 지표는 retrieval recall, context precision, faithfulness, answer relevancy, answer correctness, latency, cost, refusal/guardrail rate다.
- 평가 데이터셋은 문서 변경, 모델 변경, 청킹 변경, 검색 파라미터 변경 시 회귀 테스트로 재사용한다.
- LLM-as-a-Judge는 편향과 불안정성이 있으므로 샘플링, 기준 답변, 사람 검토 루프를 둔다.

### 6.8 파인튜닝 의사결정

- 파인튜닝을 선택하기 전에 RAG, 프롬프트, 리랭킹, 쿼리 확장, 데이터 정제가 해결할 수 있는 문제인지 확인한다.
- LoRA/QLoRA는 특정 도메인 표현, 출력 형식, 스타일, 추론 패턴 개선에 적합하지만 지식 최신성 문제에는 RAG가 더 적합하다.
- 학습 데이터의 출처, 라이선스, 개인정보, 편향, train/test 누수, 평가셋 분리를 관리한다.
- vLLM 멀티 LoRA 서빙처럼 어댑터를 동적으로 붙이는 구조는 운영 유연성이 높지만 버전 관리와 권한 통제가 중요하다.

### 6.9 보안과 권한

- Guardrails는 유해/민감 콘텐츠 방어 계층이고, 업무 권한 통제의 대체재가 아니다.
- Prompt Injection, Sensitive Information Disclosure, Excessive Agency, Insecure Plugin Design을 시스템 경계에서 방어한다.
- 도구 호출 전에는 사용자, 리소스, 액션, 컨텍스트를 기준으로 결정적 권한 검사를 수행한다.
- CloudTrail, 애플리케이션 로그, 도구 호출 로그, 모델 입력/출력 로그의 보존 정책을 정한다.

### 6.10 에이전트와 MCP

- Tool schema는 API 계약이다. 입력/출력 타입, 오류 형태, idempotency, 권한 요구사항을 명확히 한다.
- MCP 서버는 여러 클라이언트가 공유하므로 인증, rate limit, secret masking, 로그 정책, 버전 호환성을 설계한다.
- ReAct 계열 Agent는 관측과 행동을 반복하므로 최대 턴 수, 도구별 timeout, 실패 시 중단 조건이 필요하다.
- Agentic RAG에서는 내부 문서 검색과 웹 검색을 언제 라우팅할지 명시적인 tool description과 system prompt가 중요하다.

### 6.11 Multi-Agent와 Harness

- Supervisor, Workflow, Swarm은 서로 다른 운영 특성을 가진다. 예측 가능성이 중요하면 Workflow, 동적 탐색이 중요하면 Swarm, 중앙 통제가 중요하면 Supervisor를 우선 검토한다.
- 장기 실행 Agent에는 progress state, checkpoint, 회귀 감지, 재시작 프로토콜이 필요하다.
- Harness는 비용 제한, 반복 감지, 도구 차단, 보안 필터, HITL 승인, 관측 로그, 검증 루프를 포함해야 한다.
- Generator와 Verifier를 분리하면 자기 검증 편향을 줄일 수 있지만 비용과 지연 시간이 늘어난다.

### 6.12 운영과 비용

- SageMaker, GPU EC2, OpenSearch, Bedrock 호출, 리랭커, VLM 파싱은 비용 구조가 다르므로 기능별 예산을 분리한다.
- 개발/교육 환경에서는 자원 삭제 절차가 교육 흐름에 포함되어야 한다.
- 배포는 CDK로 재현 가능하게 하되, SageMaker 포함 배포와 제외 배포의 차이를 명확히 관리한다.
- CloudWatch와 Phoenix 같은 관측 도구를 운영 로그, 모델 트레이스, 검색 결과, tool call, 평가 결과와 연결한다.

## 7. 추천 학습 순서

처음 학습하는 경우 다음 순서가 가장 자연스럽다.

1. `day1_lab34_simple_bank_chatbot.ipynb`로 기본 LLM/RAG 흐름을 이해한다.
2. `day1_lab67_chunk_vector_search.ipynb`와 `day1_lab78_hnsw_visualization.ipynb`로 청킹, 임베딩, 벡터 검색을 이해한다.
3. `day2_lab23_preprocess_pdf_text.ipynb`와 `day2_lab5678_ocr_vlm_parsing.ipynb`로 문서 전처리와 멀티모달 파싱을 학습한다.
4. `day3_lab2_document_loader.ipynb`, `day3_lab5_korean_language_search_case_study.ipynb`, `day3_lab678_semantic_and_keyword_search.ipynb`로 운영 코드와 검색 문제를 연결한다.
5. `day4_lab1_hybrid_search.ipynb`, `day4_lab34_RAGAS_framework_and_RAG_evaluation.ipynb`, `day4_lab56_reranker.ipynb`, `day4_lab78_query_expansion.ipynb`로 RAG 품질 고도화와 평가를 체계화한다.
6. `day5_lab67_genai_app_threat_architecture.ipynb`와 `day5_lab78_enforce_deterministic_authorization.ipynb`로 생성형 AI 보안을 학습한다.
7. 필요 시 `day5_lab234_*`로 LoRA/QLoRA 파인튜닝과 vLLM 서빙을 학습한다.
8. `day6_lab2_llm_observability.ipynb`, `day6_lab3_*`, `day6_lab4_*`, `day6_lab5_*`, `day6_lab678_mcp.ipynb`로 에이전트 관측성과 도구 통합을 학습한다.
9. `day7_lab1_*`부터 `day7_lab4_*`까지 진행하며 AgentCore, Agentic RAG, Multi-Agent, Harness Engineering으로 확장한다.

## 8. 교육을 통해 얻어야 할 설계 역량

이 교육을 마치면 다음 질문에 답할 수 있어야 한다.

- 어떤 문서 파싱 전략을 선택해야 하며, 실패한 문서를 어떻게 재처리할 것인가?
- 어떤 청킹 전략과 메타데이터가 검색 품질과 출처 추적에 적합한가?
- 시맨틱 검색, 키워드 검색, 하이브리드 검색, 리랭커, 쿼리 확장을 어떤 기준으로 조합할 것인가?
- 한국어/다국어 환경에서 토큰화와 분석기를 어떻게 검증할 것인가?
- RAG 품질을 어떤 지표로 측정하고 회귀 테스트로 어떻게 고정할 것인가?
- 파인튜닝이 필요한 문제와 RAG/프롬프트/검색 최적화로 해결할 문제를 어떻게 구분할 것인가?
- LLM 애플리케이션에서 권한, 보안, 감사, 비밀 정보 관리를 어디에서 강제할 것인가?
- Agent가 도구를 사용할 때 실행 한계, 비용, 실패, 반복, 검증, 사람 승인 절차를 어떻게 설계할 것인가?
- MCP와 AgentCore를 사용해 도구와 Agent Runtime을 표준화할 때 어떤 운영 계약이 필요한가?

## 9. 한 줄 정리

`AX on Mastery`의 핵심은 RAG 실습 모음이 아니라, PDF 교안의 이론 축과 노트북 실습을 통해 문서 이해, 검색, 생성, 평가, 보안, 에이전트 실행 통제를 하나의 엔터프라이즈 생성형 AI 플랫폼 아키텍처로 연결하는 교육 과정이다.
