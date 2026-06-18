# RAG 고도화 (Advanced RAG)

## 목차
- 문제 - RAG 최적화의 어려움
- RAG 고도화의 구성 요소들
- 결론

> ✅ 본 문서는 RAG 관련 arXiv 논문과 AutoML 기반의 RAG 평가 및 자동화 도구인 AutoRAG에 관한 내용을 발췌하여 정리한 것입니다. 참고 문헌은 다음과 같습니다:
> - Retrieval-Augmented Generation for Large Language Models: A Survey - https://arxiv.org/abs/2312.10997
> - AutoRAG - https://github.com/Marker-Inc-Korea/AutoRAG
> - RAG 시스템을 효율적으로 최적화하는 방법 (feat. AutoRAG) - https://rimo.tistory.com/44

RAG(Retrieval-Augmented Generation)는 대규모 언어 모델(LLM)과 정보 검색 기술을 통합하여 질의응답 시스템을 구현하는 기술입니다. 기본적인 RAG 시스템의 구현은 비교적 용이하나, 실제 프로덕션 환경에서 요구되는 성능을 달성하기 위해서는 상당한 복잡성과 자원이 요구됩니다. 본 문서에서는 이러한 RAG 시스템의 효율적인 구현과 최적화를 지원하는 `Advanced RAG`에 대해 상세히 설명하고자 합니다.

---

## 문제 : RAG 최적화의 어려움

기본적인 RAG 시스템(Naive RAG)의 구축은 비교적 단순하나, 프로덕션 환경에서 요구되는 성능 수준을 달성하기 위해서는 다양한 고도화 요소들이 필요합니다. 검색 결과의 품질 향상을 위한 리랭커(reranker) 도입, 고도화된 프롬프팅(prompting) 전략 적용, 벡터 검색 방식의 최적화 등 다양한 고급 기능의 통합이 요구됩니다. 이러한 고도화된 시스템을 `Advanced RAG`라고 명명합니다.

주요 과제는 이러한 다양한 기능들의 최적 조합을 도출하는 것입니다. 문서의 특성, 사용자 쿼리의 성격, 서비스의 목적 등 다양한 변수에 따라 최적의 구성이 달라질 수 있습니다. 모든 가능한 조합을 실험하고 품질을 평가하는 것은 상당한 시간과 비용이 소요되는 작업입니다.

![Never ending RAG optimization](./images/advanced-rag/never-ending-rag-optimization.png)

## Advanced RAG의 구성 요소들

![Naive and Advanced RAG](./images/advanced-rag/naive-and-advanced-rag-boxed.png)<br>
(이미지 출처: [[Gao et al. 2024]](https://arxiv.org/abs/2401.00112))

Advanced RAG은 RAG의 핵심 영역을 고도화하고, 각 영역별 필요한 실험을 진행하면서 도입하게 됩니다. 전체 프로세스는 `Pre Retrieve`, `Retrieve`, `Post Retrieve`의 3단계로 구분됩니다. 각 영역에서 어떤 기능들을 사용하여 고도화할 수 있는지 알아보겠습니다.

### 1. `Pre-Retrieval` - Query Expansion 적용 예정

사용자 질의를 규칙기반이나 다른 LLM을 통해 보다 구체적이고 정교하게 가다듬는 확장하는 프로세스입니다. `Query Decomposition`, `HyDE`, `Multi Query Expansion` 등의 방식이 적용되며, 각 방식은 LLM을 활용하여 질의의 정확도를 향상시킵니다. 해당 프로세스의 효과성은 후속 Retrieval 단계의 성능 지표를 통해 평가됩니다.

우리는 `Query Expansion`을 적용해 볼 예정입니다.

### 2. `Retrieval`

입력된 질의를 기반으로 관련 문서 단락을 식별하는 단계입니다. 키워드 기반의 BM25와 의미론적 검색이 가능한 VectorDB 방식을 모두 지원하며, 두 방식을 결합한 Hybrid 검색 방식도 구현 가능합니다. 특히 한국어 문서 처리에 있어서는 Hybrid 방식이 우수한 성능을 보이는 것으로 확인됩니다. 성능 평가는 `F1-score`, `Precision`, `Recall`, `NDCG`, `MRR`, `MAP` 등의 정량적 지표를 활용합니다.

### 3. `Post-Retrieval` - ReRanker 적용 예정

검색된 단락의 문맥을 확장하거나 성능을 높이기 위해 순서 재조정하는 단계로, 해당 단락의 전후 맥락을 포함시켜 정보의 풍부성을 확보합니다. 이를 통해 LLM이 보다 포괄적인 컨텍스트를 기반으로 응답을 생성할 수 있게 됩니다.

우리는 `Hybrid` 검색과 `ReRanker` 방식을 적용해 볼 예정입니다.

* `하이브리드 검색 (RRF; Reciprocal Rank Fusion)`: ![Reciprocal Rank Fusion](./images/advanced-rag/reciprocal-rank-fusion.png) <br> (출처: [[Gao et al. 2024]](https://arxiv.org/abs/2401.00112))
* `RaRanker`: ![RaRanker](./images/advanced-rag/rankers.png) <br> (출처: https://www.kaggle.com/discussions/general/509903)

우리는 `ReRanker`를 적용해 볼 예정입니다.
