# 추론 스크립트

Sagemaker에서 호스팅되는 다중 모델 엔드포인트를 사용하며, 요청을 처리하고 응답을 반환하기 위한 추론 스크립트를 제공합니다.

추론 스크립트는 현재 지원되는 모델들과 함께 하드코딩되어 있습니다 (src/models/aws-sagemaker/model/inference.py)

```py
embeddings_models = [
    "intfloat/multilingual-e5-large",
    "sentence-transformers/all-MiniLM-L6-v2",
]
cross_encoder_models = ["cross-encoder/ms-marco-MiniLM-L12-v2"]

cross_encoder_models = [
    "cross-encoder/ms-marco-MiniLM-L12-v2",
    "Dongjin-kr/ko-reranker",
    "BAAI/bge-reranker-v2-m3"
]
```

API는 JSON 본문 기반입니다:

```json
{
  "type": "embeddings",
  "model": "intfloat/multilingual-e5-large",
  "input": "나는 베를린을 사랑해"
}
```

```json
{
  "type": "cross-encoder",
  "model": "cross-encoder/ms-marco-MiniLM-L12-v2",
  "input": "나는 베를린을 사랑해",
  "passages": ["나는 파리를 사랑해", "나는 런던을 사랑해"]
}
```
