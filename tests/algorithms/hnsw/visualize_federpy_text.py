from sentence_transformers import SentenceTransformer
from federpy.federpy import FederPy

def main():
    texts = [
        "고양이는 귀엽다.",
        "개의 사진을 보여주세요.",
        "이 문장은 벡터로 변환됩니다.",
        "텍스트 유사도 검색 예제입니다."
    ]

    # 1. 텍스트 임베딩 생성
    # model = SentenceTransformer('jhgan/ko-sroberta-multilingual-v2')
    model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
    vectors_text = model.encode(texts)  # numpy ndarray

    # 2. HNSW 인덱스 구축
    import hnswlib
    dim = vectors_text.shape[1]
    num_elements = len(texts)
    hnsw_index = hnswlib.Index(space='cosine', dim=dim)
    hnsw_index.init_index(max_elements=num_elements, ef_construction=200, M=16)
    hnsw_index.add_items(vectors_text, list(range(num_elements)))
    hnsw_index.save_index("test_hnsw.index")  # 인덱스 저장

    # 3. FederPy로 인덱스 로드 및 시각화
    viewParams = {
        "width": 950,
        "height": 600,
        "mediaType": "text",
        "mediaUrls": texts,  # 텍스트도 가능 (FederPy가 지원하면)
    }
    hnsw_federpy = FederPy("test_hnsw.index", 'hnswlib', **viewParams)
    hnsw_federpy.overview()
    hnsw_federpy.setSearchParams({"k": 2, "ef_search": 10})

    # 4. 검색 및 시각화
    query_vec = model.encode(["고양이와 개는 친하다."])[0]
    # hnsw_federpy.searchByVec(query_vec)  # 검색/시각화
    search_result = hnsw_federpy.searchByVec(query_vec)
    if hasattr(search_result, 'data'):
        print(search_result.data)

    # 결과는 FederPy 시각화 UI에서 확인 가능

if __name__ == "__main__":
    main()
