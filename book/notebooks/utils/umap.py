def project_embeddings(embeddings, umap_transform):
    """
    Projects the given embeddings using the provided UMAP transformer.

    Args:
    embeddings (numpy.ndarray): The embeddings to project.
    umap_transform (umap.UMAP): The trained UMAP transformer.

    Returns:
    numpy.ndarray: The projected embeddings.
    """
    projected_embeddings = umap_transform.transform(embeddings)
    return projected_embeddings


def show_embedding_summary(chunks_embeddings, umap_embeddings):
    """간단한 임베딩 요약 정보"""
    print(f"🔸 문서 청크 수: {len(chunks_embeddings)}")
    print(f"🔸 원본 차원: {len(chunks_embeddings[0])}D → UMAP 차원: {umap_embeddings.shape[1]}D")
    print(f"🔸 압축률: {(1 - umap_embeddings.shape[1]/len(chunks_embeddings[0]))*100:.1f}% 축소")

    # 첫 번째 청크 예시
    print(f"\n📋 예시 - 첫 번째 청크:")
    print(f"   원본: [{chunks_embeddings[0][0]:.4f}, {chunks_embeddings[0][1]:.4f}, ..., {chunks_embeddings[0][-1]:.4f}]")
    if umap_embeddings.shape[1] == 2:
        print(f"   UMAP: [{umap_embeddings[0, 0]:.4f}, {umap_embeddings[0, 1]:.4f}]")
    else:
        print(f"   UMAP: [{umap_embeddings[0, 0]:.4f}, {umap_embeddings[0, 1]:.4f}, {umap_embeddings[0, 2]:.4f}]")


def display_embedding_info(chunks_embeddings, umap_all_chunks_embeddings, chunk_texts, sample_size=3):
    """
    임베딩 정보와 샘플 데이터를 간단하게 표시하는 함수
    """
    print("=" * 60)
    print("📊 임베딩 및 UMAP 차원 축소 정보")
    print("-" * 60)

    # 1. 기본 정보
    print(f"📋 총 문서 청크 수: {len(chunks_embeddings)}")
    print(f"📐 원본 임베딩 차원: {len(chunks_embeddings[0])}차원")
    print(f"📉 UMAP 축소 후 차원: {umap_all_chunks_embeddings.shape[1]}차원")
    print()

    # 2. 데이터 타입 및 범위 정보
    import numpy as np
    original_array = np.array(chunks_embeddings)
    print(f"🔢 원본 임베딩 데이터 타입: {original_array.dtype}")
    print(f"📊 원본 임베딩 값 범위: [{original_array.min():.4f} ~ {original_array.max():.4f}]")
    print(f"📈 UMAP 값 범위: [{umap_all_chunks_embeddings.min():.4f} ~ {umap_all_chunks_embeddings.max():.4f}]")
    print()

    # 3. 샘플 데이터 표시
    print(f"🔍 샘플 데이터 (처음 {sample_size}개 청크)")
    print("-" * 60)

    for i in range(min(sample_size, len(chunks_embeddings))):
        print(f"\n📄 청크 {i+1}:")
        print(f"   텍스트: {chunk_texts[i][:100]}...")
        print(f"   원본 임베딩 (처음 10개 값): {chunks_embeddings[i][:10]}")
        if umap_all_chunks_embeddings.shape[1] == 2:
            print(f"   UMAP 2D 좌표: [{umap_all_chunks_embeddings[i, 0]:.4f}, {umap_all_chunks_embeddings[i, 1]:.4f}]")
        elif umap_all_chunks_embeddings.shape[1] == 3:
            print(f"   UMAP 3D 좌표: [{umap_all_chunks_embeddings[i, 0]:.4f}, {umap_all_chunks_embeddings[i, 1]:.4f}, {umap_all_chunks_embeddings[i, 2]:.4f}]")

    print("\n" + "=" * 60)


def draw_graph(query,
               opensearch_response_all,
               *opensearch_chunks_responses,
               embeddings,
               child_chunks_response_level=None,
               parent_chunks_response_level=None,
               graph_title="문서 청크 시각화 그래프",
               graph_dimension=3,
               graph_width=1200,
               graph_height=1000,
               show_summary=False):
    # 3D - 검색된 청크 임베딩 추가
    import re
    from typing import Optional

    import numpy as np
    import plotly.graph_objects as go
    import umap
    from numpy.typing import NDArray

    # "graph_dimension" 파라미터가 2 또는 3이 아닌 경우 예외 처리
    if graph_dimension not in [2, 3]:
        raise ValueError("유효하지 않은 graph_dimension입니다. 2 또는 3을 지정하세요.")

    # 자식 청크와 부모 청크의 응답 레벨이 None이 아니라면 다음 조건에 맞는지 검사
    #   - child_chunks_response_level >= 0
    #   - child_chunks_response_level < parent_chunks_response_level
    #   - parent_chunks_response_level < len(opensearch_chunks_responses)
    should_draw_child_parent_lines = False
    if child_chunks_response_level is not None and parent_chunks_response_level is not None:
        if not (child_chunks_response_level >= 0 and
                child_chunks_response_level < parent_chunks_response_level and
                parent_chunks_response_level < len(opensearch_chunks_responses)):
            raise ValueError("자식 및 부모 청크 연관을 위한 응답 레벨이 유효하지 않습니다.")
        should_draw_child_parent_lines = True
    print(f"should_draw_child_parent_lines: {should_draw_child_parent_lines}")

    # 문서 청크들의 텍스트 정보 준비 (OpenSearch 응답에서 가져온 문서 정보 사용)
    chunk_texts = []
    chunk_titles = []

    # OpenSearch 응답에서 텍스트 정보 추출
    all_chunks_embeddings = []
    for idx, hit in enumerate(opensearch_response_all["hits"]["hits"]):
        title = hit['_source'].get('title', 'N/A')
        content = hit['_source'].get('content', 'N/A')
        all_chunks_embeddings.append(hit['_source'].get('content_embeddings', []))
        # 텍스트가 너무 길면 첫 200자만 표시
        short_content = content[:200] + "..." if len(content) > 200 else content
        # 개행 문자를 공백으로 변경
        short_content = short_content.replace('\n\n', ' ')
        # 60자마다 강제 줄바꿈 (정규식 사용)
        short_content = re.sub(r'(.{60})', r'\1<br>', short_content)
        short_content = f"[{idx+1}]: {short_content}"
        chunk_texts.append(short_content)
        chunk_titles.append(title)

    # 차원 축소를 위한 UMAP 모델 로드
    umap_transform = umap.UMAP(
        n_components=graph_dimension,
        random_state=1,
        transform_seed=1,
        n_jobs=1
    ).fit(all_chunks_embeddings)

    fig = go.Figure()

    ### 모든 문서 청크를 표시
    # 모든 문서 청크를 UMAP으로 Projection
    umap_all_chunks_embeddings = project_embeddings(all_chunks_embeddings, umap_transform)
    if show_summary:
        # 📊 임베딩 정보 표시 추가
        # show_embedding_summary(all_chunks_embeddings, umap_all_chunks_embeddings)
        print("📊 모든 청크 요약 📊")
        display_embedding_info(all_chunks_embeddings, umap_all_chunks_embeddings, chunk_texts);

    # 기본 파라미터 설정
    base_hovertemplate = (
        '<b style="text-align: left;">%{text}</b><br>' +
        'X축 성분: %{x}<br>' +
        'Y축 성분: %{y}<br>'
    )

    scatter_params = dict(
        mode='markers',
        marker=dict(
            size=8 if graph_dimension == 2 else 5,  # 3D의 경우 크기를 작게
            color='gray',
            opacity=0.7
        ),
        name='모든 문서 청크',
        text=chunk_texts,
        x=umap_all_chunks_embeddings[:, 0],
        y=umap_all_chunks_embeddings[:, 1],
        hovertemplate=base_hovertemplate + '<extra></extra>',
        showlegend=True
    )

    # 3차원일 경우 추가 파라미터
    if graph_dimension == 3:
        scatter_params.update(
            z=umap_all_chunks_embeddings[:, 2],
            hovertemplate=base_hovertemplate + 'Z축 성분: %{z}<br>' + '<extra></extra>'
        )

    # Scatter 객체 생성
    scatter_class = go.Scatter3d if graph_dimension == 3 else go.Scatter
    scatter_all_chunks = scatter_class(**scatter_params)

    # 모든 문서 청크들을 그래프에 추가
    fig.add_trace(scatter_all_chunks)

    ### 모든 문서 청크 표시 끝

    if query is not None:
        ### 사용자 질의 표시
        # 사용자 질의로부터 임베딩 계산
        query_embeddings = [embeddings.embed_query(query)]

        # 사용자 질의 임베딩을 UMAP 차원 축소
        umap_query_embeddings = project_embeddings(query_embeddings, umap_transform)

        if show_summary:
            print("📊 사용자 질의 요약 📊")
            display_embedding_info(query_embeddings, umap_query_embeddings, [query], sample_size=1)

        # 2D/3D 공통 파라미터 설정
        base_hovertemplate = (
            '<b style="text-align: left;">사용자 질의</b><br>' +
            f'질의: {query}<br>' +
            'X축 성분: %{x}<br>' +
            'Y축 성분: %{y}<br>'
        )

        scatter_params = dict(
            mode='markers',
            marker=dict(size=8, color='red', symbol='cross'),
            name='사용자 질의',
            x=[umap_query_embeddings[0, 0]],
            y=[umap_query_embeddings[0, 1]],
            hovertemplate=base_hovertemplate + '<extra></extra>'
        )

        # 3차원일 경우 추가 파라미터
        if graph_dimension == 3:
            scatter_params.update(
                z=[umap_query_embeddings[0, 2]],
                hovertemplate=base_hovertemplate + 'Z축 성분: %{z}<br>' + '<extra></extra>'
            )

        # Scatter 객체 생성
        scatter_class = go.Scatter3d if graph_dimension == 3 else go.Scatter
        scatter_queries = scatter_class(**scatter_params)

        # 사용자 질의
        fig.add_trace(scatter_queries)

        ### 사용자 질의 표시 끝

    # 가변 개수의 검색 응답 처리
    colors = ['blue', 'magenta', 'green', 'pink', 'purple']  # 레벨별 색상
    symbols = ['square', 'diamond', 'diamond-open', 'circle', 'square-open']  # 레벨별 심볼

    # 가변 갯수의 검색 응답 처리
    # 자식 청크 ID와 부모 청크 ID 매핑을 위한 딕셔너리 생성
    child_chunk_id_to_index = {}
    parent_chunk_id_to_index = {}
    umap_child_chunks_embeddings: Optional[NDArray[np.float64]] = None
    umap_parent_chunks_embeddings: Optional[NDArray[np.float64]] = None
    umap_final_chunks_embeddings: Optional[NDArray[np.float64]] = None
    # 전체 청크에서 chunk_id → 인덱스 매핑 생성
    all_chunk_id_to_index = {}
    for idx, hit in enumerate(opensearch_response_all["hits"]["hits"]):
        chunk_id = hit['_source'].get('chunk_id', 'N/A')
        all_chunk_id_to_index[chunk_id] = idx

    for level_idx, opensearch_chunks_response in enumerate(opensearch_chunks_responses):
        if opensearch_chunks_response is None:
            continue

        # # 검색된 문서 청크들의 임베딩과 텍스트 정보 준비
        # retrieved_chunks_embeddings = []
        # retrieved_chunks_texts = []
        # 검색된 청크의 원본 인덱스 전체 청크 내에서의 인덱스와 텍스트
        retrieved_indices = []
        retrieved_chunks_texts = []
        for idx, hit in enumerate(opensearch_chunks_response["hits"]["hits"]):
            chunk_id = hit['_source'].get('chunk_id', 'N/A')

            # 전체 청크에서 해당 chunk_id의 원본 인덱스 찾기
            if chunk_id in all_chunk_id_to_index:
                original_idx = all_chunk_id_to_index[chunk_id]
                retrieved_indices.append(original_idx)

            content = hit['_source'].get('content', 'N/A')
            short_content = content[:200] + "..." if len(content) > 200 else content
            # 개행 문자를 공백으로 변경
            short_content = short_content.replace('\n\n', ' ')
            # 60자마다 강제 줄바꿈 (정규식 사용)
            short_content = re.sub(r'(.{60})', r'\1<br>', short_content)
            short_content = f"({idx+1}): {short_content}"
            retrieved_chunks_texts.append(f"쿼리 검색 결과: {short_content}")
            # retrieved_chunks_embeddings.append(hit['_source'].get('content_embeddings', []))
            # 자식-부모 연결선을 위한 인덱스 설정
            if should_draw_child_parent_lines and level_idx == child_chunks_response_level:
                child_chunk_id = hit['_source'].get('chunk_id', 'N/A')
                child_chunk_id_to_index[child_chunk_id] = idx
            if should_draw_child_parent_lines and level_idx == parent_chunks_response_level:
                parent_chunk_id = hit['_source'].get('chunk_id', 'N/A')
                parent_chunk_id_to_index[parent_chunk_id] = idx

        ### 청크 표시
        # UMAP으로 차원 축소
        # umap_retrieved_chunks_embeddings = project_embeddings(retrieved_chunks_embeddings, umap_transform)

        ### 청크 표시
        # 수정: 기존에는 검색된 청크를 UMAP 프로젝션 시켰으나, 전체 청크 표시와 어긋남
        # -> 원본 UMAP 좌표 직접 사용하도록 변경
        if retrieved_indices:
            umap_retrieved_chunks_embeddings = umap_all_chunks_embeddings[retrieved_indices]
        else:
            # 📝 fallback: 원본 인덱스를 찾지 못한 경우 기존 방식 사용
            retrieved_chunks_embeddings = []
            for hit in opensearch_chunks_response["hits"]["hits"]:
                retrieved_chunks_embeddings.append(hit['_source'].get('content_embeddings', []))
            umap_retrieved_chunks_embeddings = project_embeddings(retrieved_chunks_embeddings, umap_transform)

        if level_idx == child_chunks_response_level:
            umap_child_chunks_embeddings = umap_retrieved_chunks_embeddings.copy()
        if level_idx == parent_chunks_response_level:
            umap_parent_chunks_embeddings = umap_retrieved_chunks_embeddings.copy()

        # 최종 컨텍스트 청크 -> 사용자 질의로의 연결선 표시를 위한 설정
        #   - 부모 청크가 설정되었을 경우에는 이를 사용
        #   - 그렇지 않을 경우 최종 인덱스의 청크 사용
        if umap_parent_chunks_embeddings is not None:
            umap_final_chunks_embeddings = umap_parent_chunks_embeddings.copy()
        elif level_idx == len(opensearch_chunks_responses) - 1:
            umap_final_chunks_embeddings = umap_retrieved_chunks_embeddings.copy()

        if show_summary:
            if umap_final_chunks_embeddings is not None:
                # 📊 임베딩 정보 표시 추가
                # show_embedding_summary(all_chunks_embeddings, umap_all_chunks_embeddings)
                print("📊 최종 검색 결과 청크 요약 📊")
                display_embedding_info(all_chunks_embeddings, umap_final_chunks_embeddings, retrieved_chunks_texts);

        # 2D/3D 공통 파라미터 설정
        base_hovertemplate = (
            '<b style="text-align: left;">%{text}</b><br>' +
            'X축 성분: %{x}<br>' +
            'Y축 성분: %{y}<br>'
        )

        scatter_params = dict(
            mode='markers',
            marker=dict(
                size=8,
                color=colors[level_idx % len(colors)],
                symbol=symbols[level_idx % len(symbols)],
                opacity=0.7
            ),
            name=f'검색된 문서 청크: 레벨 {level_idx + 1}',
            text=retrieved_chunks_texts,
            x=umap_retrieved_chunks_embeddings[:, 0],
            y=umap_retrieved_chunks_embeddings[:, 1],
            hovertemplate=base_hovertemplate + '<extra></extra>'
        )

        # 3차원일 경우 추가 파라미터
        if graph_dimension == 3:
            scatter_params.update(
                z=umap_retrieved_chunks_embeddings[:, 2],
                hovertemplate=base_hovertemplate + 'Z축 성분: %{z}<br>' + '<extra></extra>'
            )

        # Scatter 객체 생성
        scatter_class = go.Scatter3d if graph_dimension == 3 else go.Scatter
        scatter_retrieved_chunks = scatter_class(**scatter_params)

        # 검색된 자식 문서 청크들
        fig.add_trace(scatter_retrieved_chunks)
        ### 청크 표시 끝

    ### 자식 -> 부모 청크 연관선 그리기
    # child_chunks_response_level이 유효한지 먼저 확인
    if child_chunks_response_level is not None and child_chunks_response_level < len(opensearch_chunks_responses):
        child_chunks_response = opensearch_chunks_responses[child_chunks_response_level]
    else:
        child_chunks_response = None

    if should_draw_child_parent_lines and child_chunks_response is not None:
        print(f"자식 청크 레벨 {child_chunks_response_level}로부터 부모 청크 레벨 {parent_chunks_response_level}로의 연결선을 그립니다.")
        for child_idx, hit in enumerate(child_chunks_response["hits"]["hits"]):
            child_chunk_id = hit['_source'].get('chunk_id', 'N/A')
            parent_chunk_id = hit['_source'].get('parent_chunk_id', 'N/A')
            # print(f"자식 청크 ID: {child_chunk_id}, 부모 청크 ID: {parent_chunk_id}")
            # print(f"parent_chunk_id_to_index: {parent_chunk_id_to_index}")
            # 해당 부모 청크가 검색된 부모 청크 목록에 있는지 확인
            if parent_chunk_id in parent_chunk_id_to_index:
                parent_idx = parent_chunk_id_to_index[parent_chunk_id]
                print(f"자식 청크 ID: {child_chunk_id} => 부모 청크 ID: {parent_chunk_id}")
                # 자식 청크에서 부모 청크로 화살표 그리기
                if (umap_child_chunks_embeddings is not None and isinstance(umap_child_chunks_embeddings, np.ndarray)) and \
                    (umap_parent_chunks_embeddings is not None and isinstance(umap_parent_chunks_embeddings, np.ndarray)):
                    # 기본 파라미터 설정
                    scatter_params = dict(
                        x=[umap_child_chunks_embeddings[child_idx, 0],
                        umap_parent_chunks_embeddings[parent_idx, 0]],
                        y=[umap_child_chunks_embeddings[child_idx, 1],
                        umap_parent_chunks_embeddings[parent_idx, 1]],
                        mode='lines',
                        line=dict(
                            color=colors[child_chunks_response_level if child_chunks_response_level is not None else 0 % len(colors)],
                            width=2,
                            dash='solid'
                        ),
                        showlegend=False,  # 범례에서 화살표 항목 숨기기
                        hoverinfo='skip'  # hover 정보 숨기기
                    )

                    # 3차원일 경우 추가 파라미터
                    if graph_dimension == 3:
                        scatter_params['z'] = [umap_child_chunks_embeddings[child_idx, 2],
                                            umap_parent_chunks_embeddings[parent_idx, 2]]

                    # Scatter 객체 생성 및 추가
                    scatter_class = go.Scatter3d if graph_dimension == 3 else go.Scatter
                    fig.add_trace(scatter_class(**scatter_params))

    ### 자식 -> 부모 청크 연관선 그리기 끝

    ### 최종 컨텍스트 청크 (부모 청크 혹은 마지막 인덱스의 청크) -> 사용자 질의 화살표 그리기 끝
    if umap_final_chunks_embeddings is not None and isinstance(umap_final_chunks_embeddings, np.ndarray):
        for i in range(len(umap_final_chunks_embeddings)):
            # 기본 파라미터 설정
            scatter_params = dict(
                x=[umap_final_chunks_embeddings[i, 0], umap_query_embeddings[0, 0]],
                y=[umap_final_chunks_embeddings[i, 1], umap_query_embeddings[0, 1]],
                mode='lines+markers',
                line=dict(
                    color=colors[parent_chunks_response_level if parent_chunks_response_level is not None else 0 % len(colors)],
                    width=2,
                    dash='solid'
                ),
                marker=dict(
                    # symbol=['circle', 'diamond'],  # 시작점은 원, 끝점은 다이아몬드
                    size=[6, 0],  # 시작점 마커는 숨기고, 끝점 마커만 표시
                    # color='rgba(0,0,255,0.3)'
                ),
                showlegend=False,  # 범례에서 화살표 항목 숨기기
                hoverinfo='skip'  # hover 정보 숨기기
            )

            # 3차원일 경우 추가 파라미터
            if graph_dimension == 3:
                scatter_params['z'] = [umap_final_chunks_embeddings[i, 2],
                                    umap_query_embeddings[0, 2]]

            # Scatter 객체 생성 및 추가
            scatter_class = go.Scatter3d if graph_dimension == 3 else go.Scatter
            fig.add_trace(scatter_class(**scatter_params))

    ### 최종 컨텍스트 청크 (부모 청크 혹은 마지막 인덱스의 청크) -> 사용자 질의 화살표 그리기 끝

    ### 레이아웃 업데이트
    # 공통 축 스타일 정의
    axis_style = dict(
        linecolor='black',
        linewidth=3,
        gridcolor='gray',
        gridwidth=1,
        showbackground=True
    )

    # 기본 레이아웃 파라미터
    layout_params = dict(
        title=graph_title,
        width=graph_width,
        height=graph_height
    )

    if graph_dimension == 3:
        # 3D 레이아웃
        layout_params.update(
            scene=dict(
                xaxis_title='X축',
                yaxis_title='Y축',
                zaxis_title='Z축',
                xaxis=axis_style,
                yaxis=axis_style,
                zaxis=axis_style,
                bgcolor='rgba(240,240,240,0.5)'
            ) # type: ignore
        )
    else:
        # 2D 레이아웃
        layout_params.update(
            scene=dict(
                xaxis_title='X축',
                yaxis_title='Y축',
                xaxis=axis_style,
                yaxis=axis_style,
                bgcolor='rgba(240,240,240,0.5)'
            ) # type: ignore
        )

    # 레이아웃 업데이트 적용
    fig.update_layout(**layout_params) # type: ignore
    ### 레이아웃 업데이트 끝

    fig.show()
