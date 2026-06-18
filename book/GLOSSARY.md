# 생성형 AI와 RAG 관련 주요 용어집 

이 문서는 생성형 AI 및 RAG 관련 교육 자료에서 사용되는 모든 용어를 **알파벳 순으로 정렬**한 버전입니다.

---


## A
### Agent (에이전트)
- **영문 용어:** Agent
- **카테고리:** LLM 동적 실행 구조
- **정의:**
  에이전트는 툴(도구)을 사용해 목적 지향적인 작업을 수행하는 LLM 기반 실행 단위로, 유저 명령에 따라 외부 API, 계산기, 검색 시스템 등을 호출할 수 있습니다.
- **관련 링크:** [https://www.promptingguide.ai/research/llm-agents](https://www.promptingguide.ai/research/llm-agents)

### AutoRAG (자동화된 RAG 최적화 도구)
- **영문 용어:** AutoRAG
- **카테고리:** RAG 최적화 도구
- **정의:**
  고도화된 RAG 시스템을 자동으로 구성하고 평가할 수 있도록 도와주는 오픈소스 도구로, 다양한 조합의 성능을 비교하며 최적 구성을 탐색합니다.
- **관련 링크:** [https://github.com/Marker-Inc-Korea/AutoRAG](https://github.com/Marker-Inc-Korea/AutoRAG)


---

## F
### FAISS (페이스북 AI 유사도 검색)
- **영문 용어:** FAISS (Facebook AI Similarity Search)
- **카테고리:** 벡터 검색 라이브러리
- **정의:**  
  대규모 벡터 데이터에서 고차원 유사도 검색과 클러스터링을 효율적으로 수행할 수 있도록 Facebook AI Research에서 개발한 오픈 소스 라이브러리입니다.

- **관련 링크:** [GitHub - facebookresearch/faiss](https://github.com/facebookresearch/faiss)


### Fine-tuning (파인튜닝)
- **영문 용어:** Fine-tuning
- **카테고리:** LLM 미세 조정
- **정의:**
  사전 학습된 언어 모델을 특정 도메인이나 태스크에 맞게 추가 학습시키는 기법으로, 맞춤형 챗봇이나 Q&A 성능을 개선하는 데 활용됩니다.
- **관련 링크:** [https://ko.wikipedia.org/wiki/%ED%8C%8C%EC%9D%B8_%ED%8A%9C%EB%8B%9D](https://ko.wikipedia.org/wiki/%ED%8C%8C%EC%9D%B8_%ED%8A%9C%EB%8B%9D)


---

## G
### Guardrails (가드레일)
- **영문 용어:** Guardrails
- **카테고리:** 안전성 및 책임감 있는 AI
- **정의:**
  생성형 AI 애플리케이션에서 입력 및 출력을 제어하여 비속어, 민감 정보, 유해 콘텐츠 등을 필터링하고 안전하고 책임감 있는 AI 사용을 보장하는 제어 장치입니다.
- **관련 링크:** [https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html)


---

## H
### HNSW (계층형 탐색 그래프)
- **영문 용어:** HNSW (Hierarchical Navigable Small World)
- **카테고리:** 근사 최근접 이웃 탐색 알고리즘
- **정의:**  
  고차원 공간에서 그래프 기반 계층 구조를 통해 빠르고 정확한 근사 최근접 이웃 검색을 가능하게 하는 탐색 알고리즘입니다.

- **관련 링크:** [Pinecone - HNSW](https://www.pinecone.io/learn/series/faiss/hnsw/)


### Hybrid Search (하이브리드 검색)
- **영문 용어:** Hybrid Search
- **카테고리:** 검색 전략
- **정의:**
  BM25와 벡터 기반 의미 검색을 결합하여 검색 정확도와 커버리지를 동시에 높이는 방식입니다. 두 검색 결과를 점수 기반으로 통합하거나 순위 융합 기법(RRF 등)을 활용해 정렬합니다.
- **관련 링크:** [https://www.pinecone.io/learn/hybrid-search/](https://www.pinecone.io/learn/hybrid-search/)


---

## I
### Ingest Pipeline (데이터 수집 파이프라인)
- **영문 용어:** Ingest Pipeline
- **카테고리:** 데이터 처리 파이프라인
- **정의:**  
  데이터를 수집하고 전처리하여 분석 또는 검색에 활용하기 위해 저장소에 적재하기 전 다양한 처리를 수행하는 파이프라인입니다.

- **관련 링크:** [Elasticsearch Ingest Pipelines](https://www.elastic.co/guide/en/elasticsearch/reference/current/ingest.html)

### IVF (역색인 파일)
- **영문 용어:** IVF (Inverted File Index)
- **카테고리:** 벡터 검색 인덱싱 기법
- **정의:**  
  고차원 벡터를 여러 클러스터로 분할하여 검색 시 일부 클러스터만 탐색함으로써 검색 효율을 높이는 인덱싱 방식입니다.

- **관련 링크:** [Pinecone - Vector Indexes](https://www.pinecone.io/learn/series/faiss/vector-indexes/)



---

## L
### LangChain (LLM 프레임워크)
- **영문 용어:** LangChain
- **카테고리:** 프레임워크
- **정의:**  
  대형 언어 모델(LLM)을 활용한 애플리케이션 개발을 돕는 오픈 소스 프레임워크로, 체인, 에이전트, 툴 구성 요소를 제공합니다.

- **관련 링크:** [LangChain](https://www.langchain.com/)


### LangGraph (워크플로우 기반 LangChain 확장 프레임워크)
- **영문 용어:** LangGraph
- **카테고리:** LLM 기반 워크플로우 프레임워크
- **정의:**
  LangGraph는 LangChain 위에서 상태 기반 워크플로우를 유연하게 구성할 수 있도록 하는 프레임워크로, 각 LLM 호출을 노드로 구성하고, 조건에 따라 흐름을 제어할 수 있는 LangChain 확장 기술입니다.
- **관련 링크:** [https://python.langchain.com/docs/langgraph/](https://python.langchain.com/docs/langgraph/)


---

## M
### Multi-Agent (다중 에이전트 시스템)
- **영문 용어:** Multi-Agent
- **카테고리:** 에이전트 아키텍처
- **정의:**
  서로 다른 역할을 수행하는 여러 LLM 에이전트가 협업하거나 상호작용하며 하나의 작업을 수행하는 구성 방식입니다. 예: 분석가 에이전트 + 계획 수립 에이전트 + 실행 에이전트 구조.
- **관련 링크:** [https://ko.wikipedia.org/wiki/%EB%8B%A4%EC%A4%91_%EC%97%90%EC%9D%B4%EC%A0%84%ED%8A%B8_%EC%8B%9C%EC%8A%A4%ED%85%9C](https://ko.wikipedia.org/wiki/%EB%8B%A4%EC%A4%91_%EC%97%90%EC%9D%B4%EC%A0%84%ED%8A%B8_%EC%8B%9C%EC%8A%A4%ED%85%9C)


---

## N
### Neo4j RAG (그래프 기반 RAG)
- **영문 용어:** Neo4j RAG
- **카테고리:** 지식 그래프 기반 RAG
- **정의:**
  Neo4j와 같은 그래프 DB를 이용하여 구조화된 관계형 지식을 RAG에 통합하는 접근법으로, 복잡한 엔티티/속성 간 질의에 강점을 가집니다.
- **관련 링크:** [https://github.com/neo4j/neo4j-graphrag-python](https://github.com/neo4j/neo4j-graphrag-python)


---

## O
### OWASP Top 10 for LLM (대형 언어 모델을 위한 OWASP Top 10)
- **영문 용어:** OWASP Top 10 for LLM
- **카테고리:** 보안 프레임워크
- **정의:**
  대형 언어 모델(LLM) 기반 애플리케이션의 보안 위협을 식별하고 완화하기 위한 OWASP의 가이드라인으로, 프롬프트 주입, 민감 정보 노출, 플러그인 취약점 등 10가지 핵심 위협 항목을 포함합니다.
- **관련 링크:** [https://owasp.org/www-project-top-10-for-large-language-model-applications/](https://owasp.org/www-project-top-10-for-large-language-model-applications/)


---

## P
### PDF Parsing (PDF 텍스트 추출)
- **영문 용어:** PDF Parsing
- **카테고리:** 문서 전처리 기술
- **정의:**  
  PDF 문서에서 텍스트, 이미지, 테이블 등 다양한 콘텐츠를 추출하여 분석 또는 검색 시스템에서 활용할 수 있도록 변환하는 기술입니다.

- **관련 링크:** [Adobe PDF Extract API](https://developer.adobe.com/document-services/apis/pdf-extract/)

### PQ (제품 양자화)
- **영문 용어:** PQ (Product Quantization)
- **카테고리:** 벡터 압축 기법
- **정의:**  
  고차원 벡터를 여러 서브 벡터로 나눈 뒤 양자화하여 저장 공간을 줄이고 빠른 검색을 가능하게 하는 벡터 압축 기법입니다.

- **관련 링크:** [Pinecone - Product Quantization](https://www.pinecone.io/learn/series/faiss/product-quantization/)


### Prompt Injection (프롬프트 주입)
- **영문 용어:** Prompt Injection
- **카테고리:** LLM 보안 취약점
- **정의:**
  공격자가 조작된 프롬프트를 입력하여 LLM의 동작을 의도적으로 바꾸는 보안 위협으로, 무단 데이터 접근이나 보안 정책 우회를 유도할 수 있습니다.
- **관련 링크:** [https://owasp.org/www-project-top-10-for-large-language-model-applications/#llm01-prompt-injection](https://owasp.org/www-project-top-10-for-large-language-model-applications/#llm01-prompt-injection)


---

## Q
### Query Expansion (질의 확장)
- **영문 용어:** Query Expansion
- **카테고리:** 검색 질문 확장 기법
- **정의:**
  사용자의 입력 질의를 LLM이나 규칙 기반 알고리즘으로 확장하거나 세분화하여 검색의 정밀도와 재현율을 향상시키는 기법입니다.
- **관련 링크:** [https://en.wikipedia.org/wiki/Query_expansion](https://en.wikipedia.org/wiki/Query_expansion)


---

## R
### RAG (검색 증강 생성)
- **영문 용어:** RAG (Retrieval-Augmented Generation)
- **카테고리:** 생성형 AI 아키텍처
- **정의:**  
  생성형 AI에 정보 검색 기능을 결합하여 외부 지식을 활용한 응답을 생성하는 방식으로, 더 신뢰도 높은 결과를 제공합니다.

- **관련 링크:** [https://ko.wikipedia.org/wiki/%EA%B2%80%EC%83%89%EC%A6%9D%EA%B0%95%EC%83%9D%EC%84%B1](https://ko.wikipedia.org/wiki/%EA%B2%80%EC%83%89%EC%A6%9D%EA%B0%95%EC%83%9D%EC%84%B1)


### RAGAS (RAG 평가 지표 프레임워크)
- **영문 용어:** RAGAS
- **카테고리:** RAG 평가 프레임워크
- **정의:**
  Retrieval-Augmented Generation 시스템의 응답 품질을 정량적으로 평가하기 위한 오픈소스 프레임워크로, Faithfulness, Answer Relevancy, Context Recall 등의 다수의 자동화 지표를 제공합니다.
- **관련 링크:** [https://github.com/explodinggradients/ragas](https://github.com/explodinggradients/ragas)

### ReRanker (순위 재조정기)
- **영문 용어:** ReRanker
- **카테고리:** 포스트리트리벌 전략
- **정의:**
  검색된 결과를 LLM 또는 학습 기반 모델로 재정렬하여 문맥상 가장 적절한 문서를 상위에 배치하는 기술입니다.
- **관련 링크:** [https://github.com/aws-samples/aws-ai-ml-workshop-kr/blob/master/genai/aws-gen-ai-kr/20_applications/02_qa_chatbot/02_rag/02_rag_reranker.ipynb](https://github.com/aws-samples/aws-ai-ml-workshop-kr/blob/master/genai/aws-gen-ai-kr/20_applications/02_qa_chatbot/02_rag/02_rag_reranker.ipynb)

### RRF (Reciprocal Rank Fusion)
- **영문 용어:** RRF
- **카테고리:** 검색 순위 융합 기법
- **정의:**
  여러 검색 결과에서의 순위를 융합하여 새로운 최종 순위를 생성하는 알고리즘으로, 하이브리드 검색에서 널리 사용됩니다.
- **관련 링크:** [https://aws.amazon.com/ko/blogs/tech/korean-reranker-rag/](https://aws.amazon.com/ko/blogs/tech/korean-reranker-rag/)


---

## S
### SBERT (문장 단위 BERT 임베딩)
- **영문 용어:** SBERT (Sentence-BERT)
- **카테고리:** 임베딩 모델
- **정의:**  
  문장 간 의미 유사도를 효율적으로 계산할 수 있도록 BERT 모델을 확장한 구조로, 빠른 문장 비교 및 검색에 적합한 임베딩 모델입니다.

- **관련 링크:** [SBERT](https://www.sbert.net/)


### Semantic Search (의미 기반 검색)
- **영문 용어:** Semantic Search
- **카테고리:** 검색 기법
- **정의:**
  단순한 키워드 일치가 아닌 의미적으로 유사한 문서나 문장을 찾는 검색 방식으로, 임베딩 모델을 통해 쿼리와 문서의 벡터 유사도를 비교합니다.
- **관련 링크:** [https://www.pinecone.io/learn/semantic-search/](https://www.pinecone.io/learn/semantic-search/)

### Sensitive Information Disclosure (민감 정보 유출)
- **영문 용어:** Sensitive Information Disclosure
- **카테고리:** 데이터 보안
- **정의:**
  LLM이 잘못된 입력 처리 또는 설정으로 인해 개인정보(PII), 기업 기밀, 인증 정보 등을 외부에 노출하는 상황으로, LLM06 OWASP 항목에 해당합니다.
- **관련 링크:** [https://owasp.org/www-project-top-10-for-large-language-model-applications/#llm06-sensitive-information-disclosure](https://owasp.org/www-project-top-10-for-large-language-model-applications/#llm06-sensitive-information-disclosure)

### State Machine (상태 기계)
- **영문 용어:** State Machine
- **카테고리:** 워크플로우 제어 구조
- **정의:**
  프로세스 흐름을 상태 단위로 분할하고 전이 조건에 따라 다음 상태로 이동하며 전체 시스템을 제어하는 구조입니다. LangGraph와 같은 워크플로우에서 사용됩니다.
- **관련 링크:** [https://en.wikipedia.org/wiki/Finite-state_machine](https://en.wikipedia.org/wiki/Finite-state_machine)

### Synthetic Data (합성 데이터)
- **영문 용어:** Synthetic Data
- **카테고리:** 데이터 생성
- **정의:**
  LLM 등 생성형 모델을 활용해 실제 데이터와 유사한 학습/테스트 데이터를 인위적으로 생성하는 방식으로, 데이터가 부족하거나 민감할 때 효과적입니다.
- **관련 링크:** [https://aws.amazon.com/ko/what-is/synthetic-data/](https://aws.amazon.com/ko/what-is/synthetic-data/)


---

## W
### Word2Vec (단어 임베딩 모델)
- **영문 용어:** Word2Vec
- **카테고리:** 임베딩 알고리즘
- **정의:**  
  단어를 고차원 벡터로 표현하여 단어 간 의미적 관계를 수치화하고, 유사도 계산 및 NLP 모델에서 활용 가능한 형태로 변환하는 알고리즘입니다.

- **관련 링크:** [Word2Vec - Gensim](https://radimrehurek.com/gensim/models/word2vec.html)
