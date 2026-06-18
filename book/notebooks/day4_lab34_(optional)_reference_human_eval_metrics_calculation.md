# 인간 평가 지표 계산 함수 예시

아래는 `인간 평가 지표`를 측정하는 예시 함수들입니다.

1. MRR (Mean Reciprocal Rank):

```python
def calculate_mrr(results, relevant_docs):
    """
    첫 번째 관련 문서가 나타나는 순위의 역수의 평균
    """
    for i, (doc, _) in enumerate(results, 1):
        if doc in relevant_docs:
            return 1.0 / i
    return 0.0

# 예시
query = "당뇨병 증상"
results = [
    ("당뇨병의 주요 증상", 0.95),    # Rank 1
    ("고혈압의 원인", 0.80),         # Rank 2
    ("당뇨병 진단 방법", 0.75)       # Rank 3
]
relevant_docs = ["당뇨병의 주요 증상"]
mrr = calculate_mrr(results, relevant_docs)  # = 1.0 (1/1)

```

2. NDCG (Normalized Discounted Cumulative Gain):

```python
import numpy as np

def calculate_ndcg(results, relevant_docs, k=5):
    """
    검색 결과의 순위를 고려한 관련성 점수
    """
    dcg = 0
    idcg = 0
    
    # DCG 계산
    for i, (doc, score) in enumerate(results[:k], 1):
        rel = 1 if doc in relevant_docs else 0
        dcg += rel / np.log2(i + 1)
    
    # IDCG 계산
    for i in range(min(len(relevant_docs), k)):
        idcg += 1 / np.log2(i + 2)
    
    return dcg / idcg if idcg > 0 else 0.0

# 예시
query = "당뇨병 증상"
results = [
    ("당뇨병의 주요 증상", 0.95),    # 관련 문서 (Rank 1)
    ("고혈압의 원인", 0.80),         # 비관련 문서 (Rank 2)
    ("당뇨병 진단 방법", 0.75),      # 관련 문서 (Rank 3)
    ("당뇨병 식이요법", 0.70),       # 관련 문서 (Rank 4)
    ("감기 증상", 0.65)              # 비관련 문서 (Rank 5)
]
relevant_docs = ["당뇨병의 주요 증상", "당뇨병 진단 방법", "당뇨병 식이요법"]

# NDCG 계산 과정
# 1. DCG 계산:
# Rank 1: 1/log2(2) = 1/1.0 = 1.0
# Rank 2: 0/log2(3) = 0/1.58 = 0
# Rank 3: 1/log2(4) = 1/2.0 = 0.5
# Rank 4: 1/log2(5) = 1/2.32 = 0.43
# Rank 5: 0/log2(6) = 0/2.58 = 0
# DCG = 1.0 + 0 + 0.5 + 0.43 + 0 = 1.93

# 2. IDCG 계산 (이상적인 순서):
# Rank 1: 1/log2(2) = 1/1.0 = 1.0
# Rank 2: 1/log2(3) = 1/1.58 = 0.63
# Rank 3: 1/log2(4) = 1/2.0 = 0.5
# IDCG = 1.0 + 0.63 + 0.5 = 2.13

# 3. NDCG = DCG/IDCG = 1.93/2.13 = 0.906

ndcg = calculate_ndcg(results, relevant_docs)
print(f"NDCG@5: {ndcg:.3f}")  # 약 0.906

# 다른 예시
results2 = [
    ("감기 증상", 0.95),             # 비관련 문서
    ("당뇨병의 주요 증상", 0.90),    # 관련 문서
    ("고혈압의 원인", 0.85),         # 비관련 문서
    ("당뇨병 진단 방법", 0.80),      # 관련 문서
    ("당뇨병 식이요법", 0.75)        # 관련 문서
]

ndcg2 = calculate_ndcg(results2, relevant_docs)
print(f"NDCG@5: {ndcg2:.3f}")  # 더 낮은 점수
```

NDCG의 주요 특징:

- 관련 문서의 순위가 높을수록 더 높은 점수
- log2로 인해 순위가 낮아질수록 페널티 증가
- IDCG로 정규화하여 0~1 사이 값으로 변환
- 여러 관련 문서의 순서도 고려

이 메트릭은 검색 결과의 순위 품질을 평가하는 데 매우 유용합니다.

3. Precision@K:

```python
def precision_at_k(results, relevant_docs, k=5):
    """
    상위 K개 결과 중 관련 문서의 비율
    """
    hits = 0
    for doc, _ in results[:k]:
        if doc in relevant_docs:
            hits += 1
    return hits / k

# 예시
results = [
    ("doc1", 0.9),  # 관련
    ("doc2", 0.8),  # 관련
    ("doc3", 0.7),  # 비관련
    ("doc4", 0.6),  # 관련
    ("doc5", 0.5)   # 비관련
]
relevant_docs = ["doc1", "doc2", "doc4"]
precision = precision_at_k(results, relevant_docs, k=5)  # = 0.6 (3/5)

```

4. Recall@K:

```python
def recall_at_k(results, relevant_docs, k=5):
    """
    전체 관련 문서 중 상위 K개 결과에 포함된 비율
    """
    hits = 0
    for doc, _ in results[:k]:
        if doc in relevant_docs:
            hits += 1
    return hits / len(relevant_docs)

```

5. 종합 평가 함수:

```python
def evaluate_embedding_model(model, test_queries, all_docs, relevant_docs_map):
    metrics = {
        'mrr': [],
        'ndcg': [],
        'precision': [],
        'recall': [],
        'latency': []
    }

    for query in test_queries:
        start_time = time.time()

        # 검색 수행
        results = semantic_search(
            query=query,
            documents=all_docs,
            embedding_model=model
        )

        # 지연 시간 측정
        latency = time.time() - start_time

        # 메트릭 계산
        relevant_docs = relevant_docs_map[query]
        metrics['mrr'].append(calculate_mrr(results, relevant_docs))
        metrics['ndcg'].append(calculate_ndcg(results, relevant_docs))
        metrics['precision'].append(precision_at_k(results, relevant_docs))
        metrics['recall'].append(recall_at_k(results, relevant_docs))
        metrics['latency'].append(latency)

    # 평균 계산
    return {
        k: np.mean(v) for k, v in metrics.items()
    }

```

6. 실제 사용 예시:

```python
# 테스트 데이터 준비
test_data = {
    "query": "당뇨병 증상",
    "relevant_docs": [
        "당뇨병의 주요 증상과 진단",
        "당뇨병 초기 증상 체크리스트",
        "당뇨병 관리 방법"
    ]
}

# 여러 임베딩 모델 비교
models = {
    "e5-small": "intfloat/e5-small",
    "e5-base": "intfloat/e5-base",
    "e5-large": "intfloat/e5-large"
}

results = {}
for model_name, model_path in models.items():
    model = load_embedding_model(model_path)
    metrics = evaluate_embedding_model(
        model=model,
        test_queries=[test_data["query"]],
        all_docs=all_documents,
        relevant_docs_map={
            test_data["query"]: test_data["relevant_docs"]
        }
    )
    results[model_name] = metrics

# 결과 비교
print("Model Comparison:")
for model_name, metrics in results.items():
    print(f"\\n{model_name}:")
    for metric, value in metrics.items():
        print(f"  {metric}: {value:.3f}")

```

이러한 메트릭들을 통해:

1. 모델의 검색 정확도 측정
2. 다른 모델과의 성능 비교
3. 모델 선택의 근거 제공
4. 시스템 개선 방향 설정
5. 품질 모니터링 가능

이를 통해 RAG 시스템에 가장 적합한 임베딩 모델을 선택할 수 있습니다.