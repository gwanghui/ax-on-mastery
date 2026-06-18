import genai_core.embeddings
import genai_core.cross_encoder
from typing import List
from .client import get_open_search_client
from aws_lambda_powertools import Logger
from genai_core.types import CommonError, Task

logger = Logger(__name__)

def apply_rrf(records: List[dict], weight: float = 1.0, k: int = 60):
    rrf_scores = {}
    for rank, rec in enumerate(records, start=1):
        chunk_id = rec["chunk_id"]
        score = weight * (1 / (k + rank))
        rrf_scores[chunk_id] = score
    return rrf_scores

def _log_records(records: List[dict], source: str):
    for record in records:
        logger.info(
            f"{source} - workspace_id: {record['workspace_id']}, "
            f"document_id: {record['document_id']}, "
            f"title: {record['title']}, "
            f"sources: {record['sources']}, "
            f"chunk_id: {record['chunk_id']}, "
            f"score: {record.get('score')}, "
            f"vector_search_score: {record.get('vector_search_score')}, "
            f"keyword_search_score: {record.get('keyword_search_score')}"
        )

def query_workspace_open_search(
    workspace_id: str,
    workspace: dict,
    query: str,
    limit: int,
    full_response: bool,
    threshold: float = 0.0,
    use_semantic_search: bool = True
):
    index_name = workspace_id.replace("-", "")

    embeddings_model_provider = workspace["embeddings_model_provider"]
    embeddings_model_name = workspace["embeddings_model_name"]
    cross_encoder_model_provider = workspace["cross_encoder_model_provider"]
    cross_encoder_model_name = workspace["cross_encoder_model_name"]
    hybrid_search = workspace["hybrid_search"]
    languages = workspace["languages"]
    hierarchical_search = workspace.get("chunking_strategy", "") == "hierarchical"
    vector_search_limit = 25
    keyword_search_limit = 25

    vector_search_records = []
    keyword_search_records = []
    items = []

    client = get_open_search_client()

    # content_complement 사용 여부 확인
    use_metadata = workspace.get("extract_metadata", False)
    logger.info(f"Workspace [{workspace_id}]: Metadata extraction and search configured as [{use_metadata}]")
    if use_semantic_search:
        selected_model = genai_core.embeddings.get_embeddings_model(
            embeddings_model_provider, embeddings_model_name
        )

        logger.info(f"Using embeddings model: Provider={embeddings_model_provider}, Name={embeddings_model_name}")
        if selected_model is None:
            raise CommonError("Embeddings model not found")
        
        query_embeddings = genai_core.embeddings.generate_embeddings(
            selected_model, [query], Task.RETRIEVE
        )[0]
        
        # Log the first 5 dimensions of the embedding for brevity.
        logger.info(f"Generated query embeddings (first 5 dimensions): {query_embeddings[:5]} ...")

        # RAG-X 파싱 전략인 경우 분리 검색 수행
        parsing_strategy = workspace.get("parsing_strategy", "default")

        if parsing_strategy == "ragx":
            logger.info(f"RAG-X parsing strategy detected. Performing split search (text + multimodal)")

            # 텍스트 청크 검색
            text_records = vector_query_by_content_type(
                client,
                index_name,
                query_embeddings,
                size=limit,  # Top-K만큼만
                content_types=["text"],
                hierarchical_search=hierarchical_search,
                use_metadata=use_metadata
            )
            logger.info(f"Found {len(text_records)} text chunks")

            # 멀티모달 청크 검색 (이미지 + 테이블)
            multimodal_records = vector_query_by_content_type(
                client,
                index_name,
                query_embeddings,
                size=limit,  # Top-K만큼만
                content_types=["image", "table"],
                hierarchical_search=hierarchical_search,
                use_metadata=use_metadata
            )
            logger.info(f"Found {len(multimodal_records)} multimodal chunks (images + tables)")

            # 두 결과를 합쳐서 반환 (총 최대 2 * limit 개)
            vector_search_records = _convert_records("vector_search", text_records)
            vector_search_records += _convert_records("vector_search_multimodal", multimodal_records)

            logger.info(f"Total RAG-X search results: {len(vector_search_records)} chunks (text + multimodal)")
        else:
            # 기존 통합 검색 로직
            vector_search_records = vector_query(
                client,
                index_name,
                query_embeddings,
                vector_search_limit,
                hierarchical_search,
                use_metadata,
            )
            vector_search_records = _convert_records("vector_search", vector_search_records)
    else:
        # (2025-05-23) KSH: 의미론적 검색 미사용 로깅
        logger.info(f"Semantic search is explicitly turned off by user. Skipping vector search for query: {query}")

    # (2025-03-29) 하이브리드 검색 로직 고도화 (RRF 적용) (Day 4)
    if hybrid_search:
        logger.info("Applying hybrid search using RRF")
        keyword_search_records = keyword_query(
            client,
            index_name,
            query,
            keyword_search_limit,
            languages,
            hierarchical_search,
            use_metadata
        )
        keyword_search_records = _convert_records(
            "keyword_search", keyword_search_records
        )

        # vector_search_records와 keyword_search_records의 workspace_id, documents_id, title,  sources, chunk_id, score (None일 수 있음)을 로깅
        _log_records(vector_search_records, "Vector Search Records")
        _log_records(keyword_search_records, "Keyword Search Records")

        vector_rrf = apply_rrf(vector_search_records, weight=0.6)
        keyword_rrf = apply_rrf(keyword_search_records, weight=0.4)

        all_records_map = {}
        for rec in vector_search_records + keyword_search_records:
            cid = rec["chunk_id"]
            if cid not in all_records_map:
                all_records_map[cid] = rec.copy()
                all_records_map[cid]["score"] = 0.0
            # 각 RRF 점수를 더한다.
            if cid in vector_rrf:
                all_records_map[cid]["score"] += vector_rrf[cid]
            if cid in keyword_rrf:
                all_records_map[cid]["score"] += keyword_rrf[cid]

            existing_sources = set(all_records_map[cid]["sources"])
            existing_sources.update(rec["sources"])
            all_records_map[cid]["sources"] = sorted(list(existing_sources))

            # Vector/Keyword 스코어 보존.
            if rec["vector_search_score"] is not None:
                all_records_map[cid]["vector_search_score"] = rec["vector_search_score"]
            if rec["keyword_search_score"] is not None:
                all_records_map[cid]["keyword_search_score"] = rec["keyword_search_score"]
        items = list(all_records_map.values())
        items = sorted(items, key=lambda x: x["score"], reverse=True)
    else:
        # items = vector_search_records
        # vector-only 검색 시 중복 제거 수행
        all_records_map = {}
        for rec in vector_search_records:
            cid = rec["chunk_id"]
            if cid not in all_records_map:
                all_records_map[cid] = rec.copy()
                all_records_map[cid]["score"] = 0.0
            else:
                existing_sources = set(all_records_map[cid]["sources"])
                existing_sources.update(rec["sources"])
                all_records_map[cid]["sources"] = sorted(list(existing_sources))
                if rec["vector_search_score"] is not None:
                    all_records_map[cid]["vector_search_score"] = rec["vector_search_score"]
            # RRF 없으므로 vector score를 기본 score로 설정
            all_records_map[cid]["score"] = rec.get("vector_search_score", 0.0)

        items = list(all_records_map.values())
        items = sorted(items, key=lambda x: x["score"], reverse=True)

    if cross_encoder_model_name is not None:
        cross_encoder_model = genai_core.cross_encoder.get_cross_encoder_model(
            cross_encoder_model_provider, cross_encoder_model_name
        )

        if cross_encoder_model is None:
            raise genai_core.types.CommonError("Cross encoder model not found")

        # (KSH) 심화 과제 1: Cross-encoder를 사용한 reranking
        # 여기부터 구현해 주세요!
        # 변수 "source_dict" Dictionary 타입으로 선언
        score_dict = dict({})

        if len(items) > 0:
            # items의 원소 갯수가 0보다 크면 items의 각 항목의 "content" 요소에서 passages 리스트를 생성
            passages = [record["content"] for record in items]
            # 1. Cross-encoder 모델을 호출하고 호출되어 반환되는 스코어 리스트를 passage_scores 리스트에 할당
            # 힌트: genai_core.cross_encoder.rank_passages() 함수를 적절한 파라미터와 함께 호출하세요.
            passage_scores = genai_core.cross_encoder.rank_passages(
                cross_encoder_model, query, passages
            )

            # items를 순회하면서 위에서 얻은 passage_scores를 각 항목에 score로 추가
            # 또한 크로스인코더가 계산한 스코어를 다른 검색 결과들에도 일관되게 적용하기 위한 참조 사전에도 저장
            for i in range(len(items)):
                score = passage_scores[i]
                items[i]["score"] = score
                score_dict[items[i]["chunk_id"]] = score
        # 2. items를 score를 기준으로 내림차순 정렬
        # 힌트: 파이썬의 내장 함수 sorted(iterable, *, key=None, reverse=False)를 사용하세요.
        items = sorted(items, key=lambda x: x["score"], reverse=True)
        # 여기까지 구현해 주세요!

        # 아래 로그를 CloudWatch Log에 남겨서 정상 동작을 확인
        logger.info(f"[5일차 심화과제 1 실행 증적] items 전체 개수: {len(items)}")

        # items의 각 항목에 대해 "chunk_id", "score"를 로그로 남김
        if len(items) > 0:
            for record in items:
                logger.info(
                    f"[5일차 심화과제 1 실행 증적] 전역 아이템 스코어 - Chunk ID: {record['chunk_id']}, Score: {record['score']}"
                )
        else:
            logger.info("[5일차 심화과제 1 실행 증적] items가 비어있습니다.")
        # score_dict의 각 항목에 대해 "chunk_id", "score"를 로그로 남김
        logger.info(f"[5일차 심화과제 1 실행 증적] score_dict 전체 개수: {len(score_dict)}")
        if len(score_dict) > 0:
            for record in score_dict:
                logger.info(
                    f"[5일차 심화과제 1 실행 증적] 검색 결과별 스코어 전파 사전 - Chunk ID: {record}, Score: {score_dict[record]}"
                )
        else:
            logger.info("[5일차 심화과제 1 실행 증적] score_dict가 비어있습니다.")

        for record in vector_search_records:
            record["score"] = score_dict[record["chunk_id"]]
        for record in keyword_search_records:
            record["score"] = score_dict[record["chunk_id"]]

    if full_response:
        items = items[:limit]
        ret_value = {
            "engine": "opensearch",
            "supported_languages": languages,
            "items": items,
            "vector_search_metric": "l2",
            "vector_search_items": vector_search_records,
            "keyword_search_items": keyword_search_records,
        }
    else:
        ###################################################################################
        # 검색 결과의 품질과 다양성을 모두 고려한 정교한 결과 처리 로직 구현
        # 1. 품질 관리: threshold를 통한 품질 필터링
        # 2. 중복 제거: chunk_id 기반 중복 제거
        # 3. 부족한 결과 보충: vector_search_score 기준으로 추가 항목 보충
        # 4. 품질 보장: vector_search_score > 0.5인 항목만 추가
        ###################################################################################
        # 1. Cross Encoder 모델이 있는 경우
        if cross_encoder_model_name is not None:
            # threshold보다 높은 점수의 항목만 필터링
            ret_items = list(
                filter(lambda val: val["score"] > threshold, items)
            )[:limit]
        else:
            # Cross Encoder가 없으면 단순히 limit만큼 잘라서 반환
            ret_items = items[:limit]

        # 2. 결과가 부족한 경우 추가 처리
        if len(ret_items) < limit and len(items) > len(ret_items):
            # 이미 선택된 chunk_id를 제외한 나머지 항목들 필터링
            items = list(
                filter(
                    lambda record: record["chunk_id"]
                                   not in [r["chunk_id"] for r in ret_items],
                    items,
                )
            )
            # vector_search_score 기준으로 정렬
            items = sorted(
                items, key=lambda x: x["vector_search_score"] or -1, reverse=True
            )
            # (중요) vector_search_score가 0.5보다 높은 항목들만 추가
            ret_items = ret_items + (
                list(
                    filter(
                        lambda val: (val["vector_search_score"] or -1) > 0.5,
                        items,
                    )
                )[: (limit - len(ret_items))]
            )

        ret_value = {
            "engine": "opensearch",
            "supported_languages": languages,
            "items": ret_items,
        }

    logger.debug(ret_value)

    return ret_value


def _convert_records(source: str, records: List[dict]):
    converted_records = []

    for record in records:
        current = record["_source"]
        current_score = record["_score"]
        metadata = current.get("metadata", {})
        content_type = metadata.get("content_type", "text") if metadata else "text"

        converted = {
            "chunk_id": current.get("chunk_id"),
            "workspace_id": current.get("workspace_id"),
            "document_id": current.get("document_id"),
            "document_sub_id": current.get("document_sub_id"),
            "document_type": current.get("document_type"),
            "document_sub_type": current.get("document_sub_type"),
            "path": current.get("path"),
            "language": current.get("language"),
            "title": current.get("title"),
            "content": current.get("content"),
            "content_complement": current.get("content_complement"),
            "metadata": metadata,
            "content_type": content_type,
            "sources": [source],
            "score": None,
        }

        # Extract page information from metadata to top level for frontend access
        if metadata:
            if "page_start" in metadata:
                converted["page_start"] = metadata["page_start"]
            if "page_end" in metadata:
                converted["page_end"] = metadata["page_end"]
            if "page_idx" in metadata:
                converted["page_idx"] = metadata["page_idx"]
            if "section_text" in metadata:
                converted["section_text"] = metadata["section_text"]
            if "section_item_idx" in metadata:
                converted["section_item_idx"] = metadata["section_item_idx"]
            if "source_item_idxs" in metadata:
                converted["source_item_idxs"] = metadata["source_item_idxs"]

        # 멀티모달 데이터 추가 (RAG-X)
        multimodal_data = None
        if content_type == "image":
            multimodal_data = {
                "type": "image",
                "image_base64": metadata.get("image_base64"),
                "img_path": metadata.get("img_path"),
                "img_s3_uri": metadata.get("img_s3_uri"),
                "summary": metadata.get("summary"),  # Short summary
                "original_size": metadata.get("original_image_size"),
                "resized_size": metadata.get("resized_image_size")
            }
        elif content_type == "table":
            multimodal_data = {
                "type": "table",
                "table_body": metadata.get("table_body"),
                "summary": metadata.get("summary")  # Short summary
            }

        converted["multimodal_data"] = multimodal_data

        if source == "vector_search" or source == "vector_search_multimodal":
            converted["vector_search_score"] = current_score
            converted["keyword_search_score"] = None
        elif source == "keyword_search":
            converted["keyword_search_score"] = current_score
            converted["vector_search_score"] = None
        else:
            raise CommonError("Unknown source")

        converted_records.append(converted)

    return converted_records


def vector_query_by_content_type(
    client,
    index_name: str,
    vector: List[float],
    size: int,
    content_types: List[str],
    hierarchical_search: bool = False,
    use_metadata: bool = False
):
    """
    벡터 검색을 content_type으로 필터링하여 수행.

    Args:
        client: OpenSearch client
        index_name: Index name
        vector: Query embedding vector
        size: Number of results to return
        content_types: List of content types to filter (e.g., ["text"] or ["image", "table"])
        hierarchical_search: Whether to use hierarchical search
        use_metadata: Whether to search content_complement_embeddings

    Returns:
        List of search hits
    """
    def build_knn_query_with_filter():
        """KNN 쿼리 + content_type 필터 구성"""
        if use_metadata:
            # content_embeddings와 content_complement_embeddings 모두 검색
            knn_query = {
                "bool": {
                    "must": [
                        {
                            "bool": {
                                "should": [
                                    {
                                        "knn": {
                                            "content_embeddings": {
                                                "vector": vector,
                                                "k": size
                                            }
                                        }
                                    },
                                    {
                                        "knn": {
                                            "content_complement_embeddings": {
                                                "vector": vector,
                                                "k": size,
                                                "boost": 0.7
                                            }
                                        }
                                    }
                                ]
                            }
                        },
                        {
                            "terms": {
                                "metadata.content_type": content_types
                            }
                        }
                    ]
                }
            }
        else:
            # content_embeddings만 검색
            knn_query = {
                "bool": {
                    "must": [
                        {
                            "knn": {
                                "content_embeddings": {
                                    "vector": vector,
                                    "k": size
                                }
                            }
                        },
                        {
                            "terms": {
                                "metadata.content_type": content_types
                            }
                        }
                    ]
                }
            }

        logger.info(f"Vector Query with content_type filter: types={content_types}, use_metadata={use_metadata}")
        logger.debug(f"Filtered KNN Query: {knn_query}")
        return knn_query

    # Hierarchical search 처리
    if hierarchical_search:
        child_query = {
            "query": {
                "bool": {
                    "must": [
                        build_knn_query_with_filter(),
                        {
                            "exists": {
                                "field": "parent_chunk_id"
                            }
                        }
                    ]
                }
            }
        }

        child_response = client.search(index=index_name, body=child_query, size=size)
        child_hits = child_response["hits"]["hits"]

        if not child_hits:
            query = {"query": build_knn_query_with_filter()}
            response = client.search(index=index_name, body=query, size=size)
            return response["hits"]["hits"] if response["hits"]["hits"] is not None else []

        parent_chunk_ids = list(set(hit["_source"]["parent_chunk_id"] for hit in child_hits))

        if parent_chunk_ids:
            parent_query = {
                "query": {
                    "terms": {
                        "chunk_id": parent_chunk_ids
                    }
                }
            }
            parent_response = client.search(index=index_name, body=parent_query, size=min(len(parent_chunk_ids), size))
            ret_value = parent_response["hits"]["hits"]

            if not ret_value:
                ret_value = child_hits
        else:
            ret_value = child_hits

    else:
        query = {"query": build_knn_query_with_filter()}
        response = client.search(index=index_name, body=query, size=size)
        ret_value = response["hits"]["hits"]

    return ret_value if ret_value is not None else []


def vector_query(client, index_name: str, vector: List[float], size: int = 25, hierarchical_search: bool = False, use_metadata: bool = False):
    def build_knn_query():
        """KNN 쿼리 구성 헬퍼 함수"""
        if use_metadata:
            ret_query = {
                "bool": {
                    "should": [
                        {
                            "knn": {
                                "content_embeddings": {
                                    "vector": vector,
                                    "k": size
                                }
                            }
                        },
                        {
                            "knn": {
                                "content_complement_embeddings": {
                                    "vector": vector,
                                    "k": size,
                                    # TODO: 실험을 통한 최적값 찾기
                                    "boost": 0.7
                                }
                            }
                        }
                    ]
                }
            }
        else:
            ret_query = {
                "knn": {
                    "content_embeddings": {
                        "vector": vector,
                        "k": size
                    }
                }
            }

        logger.info(f"Vector Query constructed: use_metadata={use_metadata}. "
                    f"You can adjust the boost value for content_complement_embeddings if needed, and detailed KNN query is suppressed for logger info level.")
        logger.debug(f"KNN Query constructed: {ret_query}")
        return ret_query


    # 1단계: child chunks 검색 (hierarchical_search가 True인 경우)
    if hierarchical_search:
        child_query = {
            "query": {
                "bool": {
                    "must": [
                        build_knn_query(),
                        {
                            "exists": {
                                "field": "parent_chunk_id"
                            }
                        }
                    ]
                }
            }
        }

        child_response = client.search(index=index_name, body=child_query, size=size)
        child_hits = child_response["hits"]["hits"]

        if not child_hits:
            query = {
                "query": build_knn_query()
            }
            response = client.search(index=index_name, body=query, size=size)
            return response["hits"]["hits"] if response["hits"]["hits"] is not None else []

        parent_chunk_ids = list(set(hit["_source"]["parent_chunk_id"] for hit in child_hits))

        if parent_chunk_ids:
            parent_query = {
                "query": {
                    "terms": {
                        "chunk_id": parent_chunk_ids
                    }
                }
            }

            parent_response = client.search(index=index_name, body=parent_query, size=min(len(parent_chunk_ids), size))
            ret_value = parent_response["hits"]["hits"]

            # Bogus Case 1: Parent chunk가 자식 청크에 지정되어 있음에도 검색이 안되는 케이스
            # 즉, parent_chunk_id가 있는 child chunk에 대응하는 parent chunk가 없는 경우
            if not ret_value:
                ret_value = child_hits
        else:
            # Bogus Case 2: 자식 청크로부터 parent_chunk_id를 추출할 수 없는 케이스
            # 이미 인제스천 단계에서 parent_chunk_id가 없는 경우는 없으므로, 이 경우는 발생하지 않거나 청킹 과정에서 무언가 잘못되었음.
            ret_value = child_hits

    else:
        query = {
            "query": build_knn_query()
        }

        response = client.search(index=index_name, body=query, size=size)
        ret_value = response["hits"]["hits"]

    return ret_value if ret_value is not None else []

def keyword_query(client, index_name: str, text: str, size: int = 25, languages: List[str] = None, hierarchical_search: bool = False, use_metadata: bool = False):

    def create_query_body(boost: float = None):
        """쿼리 바디 생성 헬퍼 함수"""
        query_body = {
            "query": text
        }

        # languages 배열에 "korean"이 포함된 경우에만 nori 분석기 사용
        if languages and "korean" in languages:
            query_body["analyzer"] = "nori"

        if boost is not None:
            query_body["boost"] = boost

        return query_body

    def build_match_query():
        """Match 쿼리 구성 헬퍼 함수"""
        if use_metadata:
            ret_query = {
                "bool": {
                    "should": [
                        {
                            "match": {
                                "content": create_query_body()
                            }
                        },
                        {
                            "match": {
                                "content_complement": create_query_body(boost=2)
                            }
                        }
                    ]
                }
            }
        else:
            ret_query = {
                "match": {
                    "content": create_query_body()
                }
            }

        logger.info(f"Match Query constructed: {ret_query}")
        return ret_query


    if hierarchical_search:
        # 1단계: child chunks 검색
        child_query = {
            "query": {
                "bool": {
                    "must": [
                        build_match_query(),
                        {
                            "exists": {
                                "field": "parent_chunk_id"
                            }
                        }
                    ]
                }
            }
        }

        child_response = client.search(index=index_name, body=child_query, size=size)
        child_hits = child_response["hits"]["hits"]

        # 검색된 child chunks가 없으면 일반 검색 수행
        if not child_hits:
            query = {
                "query": build_match_query()
            }
            response = client.search(index=index_name, body=query, size=size)
            return response["hits"]["hits"] if response["hits"]["hits"] is not None else []

        # 검색된 child chunks의 parent_chunk_id들 수집
        parent_chunk_ids = list(set(hit["_source"]["parent_chunk_id"] for hit in child_hits))

        if parent_chunk_ids:
            # 2단계: parent chunks 검색
            # TODO: 부모 청크 검색 시 원본 질의를 다시 사용하는 것은 권장되지 않으나, 부모 청크들의 스코어를 부여하는 체계는 정립할 필요가 있음
            # * 관련 기법들 (예상)
            #   1. 자식 청크들의 스코어 집계
            #   2. 자식 청크 개수 기반 가중치
            #   3. 복합 스코어링
            #   4. 시간 순서나 문서 구조 반영
            #   5. MMR (Maximum Marginal Relevancy)
            parent_query = {
                "query": {
                    "terms": {
                        "chunk_id": parent_chunk_ids
                    }
                }
            }

            parent_response = client.search(index=index_name, body=parent_query, size=len(parent_chunk_ids))
            ret_value = parent_response["hits"]["hits"]

            # Bogus Case 1: Parent chunk가 자식 청크에 지정되어 있음에도 검색이 안되는 케이스
            # 즉, parent_chunk_id가 있는 child chunk에 대응하는 parent chunk가 없는 경우
            if not ret_value:
                ret_value = child_hits
        else:
            # Bogus Case 2: 자식 청크로부터 parent_chunk_id를 추출할 수 없는 케이스
            # 이미 인제스천 단계에서 parent_chunk_id가 없는 경우는 없으므로, 이 경우는 발생하지 않거나 청킹 과정에서 무언가 잘못되었음.
            ret_value = child_hits

    else:
        # 기존 일반 검색
        query = {
            "query": build_match_query()
        }

        response = client.search(index=index_name, body=query, size=size)
        ret_value = response["hits"]["hits"]

    return ret_value if ret_value is not None else []
