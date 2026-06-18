# 샘플 코드
from tinyhnsw import HNSWIndex, HNSWConfig
from tinyhnsw.visualization import visualize_hnsw_index
import numpy as np

def main():
    vectors = np.random.randn(100, 10)
    # index = HNSWIndex(d=10)

    # hnsw_config = HNSWConfig(
    #     M=32,
    #     M_max=32,
    #     M_max0=64,
    #     m_L=(1.0 / np.log(32)),
    #     ef_construction=32,
    #     ef_search=32,
    # )

    index = HNSWIndex(
        d=10,
        distance="cosine",
        # config=hnsw_config,
    )
    index.add(vectors)
    print(index.ntotal)

    # 시각화: 각 계층(레벨)의 그래프를 그림으로 표현
    visualize_hnsw_index(index)

if __name__ == "__main__":
    main()
