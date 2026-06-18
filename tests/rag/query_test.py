import pytest
from genai_core.opensearch.query import apply_rrf  # 실제 모듈 경로로 변경하세요

def test_apply_rrf_weighted_scores():
    mock_records = [
        {"chunk_id": "a"}, {"chunk_id": "b"}, {"chunk_id": "c"}
    ]
    weight = 0.5
    k = 60
    scores = apply_rrf(mock_records, weight=weight, k=k)

    # 점수 수치 확인
    assert abs(scores["a"] - (weight * (1 / (k + 0)))) < 1e-5
    assert abs(scores["b"] - (weight * (1 / (k + 1)))) < 1e-5
    assert abs(scores["c"] - (weight * (1 / (k + 2)))) < 1e-5

    # 정렬 순서 보장 안하므로 chunk_id 기준 확인
    assert set(scores.keys()) == {"a", "b", "c"}
