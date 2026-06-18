import csv
import json

import numpy as np
from federpy.federpy import FederPy
import pandas as pd
from towhee import AutoPipes, AutoConfig
import hnswlib

# (기록) PyTorch 설치
# pip install torch==2.6.0 torchvision==0.21.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu
# pip install renumics-spotlight towhee datasets
# curl -o test_vectors_voc_17k.csv https://assets.zilliz.com/voc_vectors_e8ec5a5eae.csv
# (혹시 설치가 안 되어 있으면) sudo yum install -y mesa-libGL
def test_hnsw_index():
    with open("test_vectors_voc_17k.csv") as f:
        _data = csv.DictReader(f)
        data = [row for row in _data]
        vectors = [np.array(json.loads(d['vector']), dtype='float32')
                   for d in data]
        num_elements = len(vectors)
        dim = len(vectors[0])
        print(f"PASCAL VOC 데이터셋 크기: {num_elements}, 벅테 임베딩 차원: {dim}")

        index = hnswlib.Index(space='l2', dim=dim)

        # index.init_index(max_elements=num_elements + 20000, ef_construction=32, M=8)
        index.init_index(max_elements=num_elements + 20000, ef_construction=100, M=8)

        index.set_ef(10)

        index.set_num_threads(4)

        index.add_items(vectors)

        index_path = 'test_hnswlib_hnsw_voc_17k_local.index'

        index.save_index(index_path)

        labels, distances = index.knn_query(vectors[0], 5)
        print(labels)
        print(distances)


        # 아래는 기존 인덱스 적재 흐름
        # 1. 인덱스 적재
        # import hnswlib
        # index = hnswlib.Index(space='l2', dim=128) # Replace with your index's space and dimension
        # index.load_index("your_index.bin") # Load your saved index file

        # 2. 인덱스 속성
        # print(f"Number of elements: {index.get_current_count()}")
        # print(f"Space type: {index.space}")
        # print(f"Dimensionality: {index.dim}")

        # 3. 검색
        # query_vector = ... # Your query vector
        # labels, distances = index.knn_query(query_vector, k=5)
        # print(f"Nearest neighbors: {labels}")
        # print(f"Distances: {distances}")


def main():
    # test_hnsw_index()
    test_hnsw_index()

    # index file built by hnswlib or faiss.
    hnsw_source = 'hnswlib'
    hnsw_index_file = 'https://assets.zilliz.com/hnswlib_hnsw_voc_17k_1f1dfd63a9.index'

    # 기존 벡터 임데딩으로 "HNSW" 인덱스 구축 테스트

    # this csv includes 17,000+ items，each only includes its filename.
    names_file = "https://assets.zilliz.com/voc_names_4cee9440b1.csv"

    names_csv = pd.read_csv(names_file)
    image_urls = ["https://assets.zilliz.com/voc2012/JPEGImages/%s" % row['name'] for index, row in names_csv.iterrows()]

    # FederPy 초기화`````
    hnsw_view_params = {
        "width": 1200,
        "height": 800,
        "mediaType": "image",
        "mediaUrls": image_urls,
        "canvasScale": 5
    }
    federpy_hnsw = FederPy(hnsw_index_file, hnsw_source, **hnsw_view_params)

    # federpy_hnsw.overview()
    # federpy_hnsw.setSearchParams({"k": 6, "ef": 8}).searchById(15621)

    # Get the HTML content and save to file
    # federpy_hnsw.overview()
    # overview_html = federpy_hnsw.overview(isDisplay=False)
    federpy_hnsw.setSearchParams({"k": 6, "ef": 8}).searchById(15621)
    search_html = federpy_hnsw.setSearchParams({"k": 6, "ef": 8}).searchById(15621, isDisplay=False)

    # # Save to HTML files
    # with open('hnsw_overview.html', 'w') as f:
    #     f.write(overview_html.data)
    #
    search_result_file_name = 'test_hnsw_search.html'
    with open(search_result_file_name, 'w') as f:
        f.write(search_html)

    print(f"Search result HTML file saved: {search_result_file_name}")

    # 지정된 이미지와 유사한 이미지를 HNSW 인덱스에서 검색해 보기
    # CPU 사용을 명시적으로 설정
    config = AutoConfig.load_config('text_image_embedding')
    config.device = -1  # CPU 사용

    # TODO: 여기에 보안 에러 발생!
    image_embedding = AutoPipes.pipeline('text_image_embedding', config=config)
    embedding = image_embedding('../../../book/notebooks/images/airplane.jpg').get()
    # print("Image embedding shape:", embedding.shape)
    print("Image embedding: ", embedding)

    federpy_hnsw.searchByVec(embedding)
    test_image_search_html = federpy_hnsw.searchByVec(embedding, isDisplay=False)
    test_image_search_result_file_name = 'test_image_search.html'
    with open(test_image_search_result_file_name, "w") as f:
        f.write(test_image_search_html)


if __name__ == "__main__":
    main()
