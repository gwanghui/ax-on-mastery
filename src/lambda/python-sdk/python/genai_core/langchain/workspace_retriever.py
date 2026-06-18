import logging
import os
from aws_lambda_powertools import Logger
import genai_core.semantic_search
from genai_core.langchain.query_transformation import QueryExpander
from typing import List, Optional, Dict, Set, Tuple
from langchain.callbacks.manager import CallbackManagerForRetrieverRun
from langchain_core.callbacks.base import BaseCallbackHandler
from langchain.schema import BaseRetriever, Document
from genai_core.opensearch.client import get_open_search_client

logger = Logger(__name__)
log_level = os.getenv('LOG_LEVEL', os.getenv('POWERTOOLS_LOG_LEVEL', 'INFO'))
logger.setLevel(log_level)

DEFAULT_EXPANDED_CHUNK_MAX_CHARS = 8000

def flatten_and_dedup_docs(documents: list[list], callback_handler: Optional[BaseCallbackHandler] = None):
    # 중첩 리스트를 평탄화
    flattened_docs = [doc for sublist in documents for doc in sublist]
    print(f"\nFLATTENED DOCS: {len(flattened_docs)}")

    # 상태 메시지: 평탄화 완료
    if callback_handler and hasattr(callback_handler, 'send_status_message'):
        callback_handler.send_status_message(
            f"📋 총 {len(flattened_docs)}개의 문서를 평탄화했습니다.",
            append_new_line=True
        )

    # chunk_id를 키로 사용하여 딕셔너리 생성 (자동으로 중복 제거)
    deduped_dict = {
        doc.metadata.get('chunk_id'): doc
        for doc in flattened_docs
        if doc.metadata.get('chunk_id')
    }
    print(f"\nDEDUPED DOCS: {len(deduped_dict.values())}")

    # 상태 메시지: 중복 제거 완료
    if callback_handler and hasattr(callback_handler, 'send_status_message'):
        callback_handler.send_status_message(
            f"🔧 중복 제거 후 {len(deduped_dict.values())}개의 고유 문서가 남았습니다.",
            append_new_line=True
        )

    # 딕셔너리의 값들을 리스트로 변환
    return list(deduped_dict.values())


class WorkspaceRetriever(BaseRetriever):
    workspace_id: str
    documents_found: List[Document] = []
    context_document_limit: int = 3
    use_semantic_search: bool = True
    expand_context: bool = False
    expand_context_max_chars: Optional[int] = None
    callback_handler: Optional[BaseCallbackHandler] = None

    def _send_status_message(self, message: str, append_new_line: bool = False):
        """상태 메시지를 클라이언트로 전송"""
        if self.callback_handler and hasattr(self.callback_handler, 'send_status_message'):
            self.callback_handler.send_status_message(message, append_new_line=append_new_line)

    def get_last_search_documents(self) -> List[Document]:
        return self.documents_found

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> List[Document]:
        logger.debug("SearchRequest", query=query)
        # 검색 시작 알림
        # query를 메시지에 포함하고 100자로 제한
        truncated_query = query[:100] if len(query) > 100 else query
        self._send_status_message(f"🔍 사용자 입력 [{truncated_query}] 관련 문서를 검색하고 있습니다...", append_new_line=True)
        try:
            result = genai_core.semantic_search.semantic_search(
                self.workspace_id, query, limit=self.context_document_limit, full_response=False, use_semantic_search=self.use_semantic_search
            )

            self.documents_found = [
                self._get_document(item) for item in result.get("items", [])
            ]

            # 컨텍스트 확장: RAG-X 워크스페이스이고 expand_context가 활성화된 경우
            if self.expand_context:
                from genai_core.workspaces import get_workspace
                workspace = get_workspace(self.workspace_id)
                parsing_strategy = workspace.get("parsing_strategy", "default") if workspace else "default"
                logger.info(f"컨텍스트 확장 조건 확인: expand_context={self.expand_context}, parsing_strategy={parsing_strategy}")
                if parsing_strategy == "ragx":
                    self._send_status_message("📖 섹션 기반 컨텍스트를 확장하고 있습니다...", append_new_line=True)
                    max_chars = self.expand_context_max_chars or DEFAULT_EXPANDED_CHUNK_MAX_CHARS
                    self.documents_found = _expand_context_by_section(
                        self.documents_found, self.workspace_id, max_chars=max_chars
                    )
                    self._send_status_message(f"✅ 컨텍스트 확장 완료: {len(self.documents_found)}개 문서", append_new_line=True)

            # 로그레벨이 DEBUG인 경우 검색된 문서 메타데이터 출력
            if logger.level == logging.DEBUG:
                logger.debug(f"📝 Documents found: {len(self.documents_found)}")
                for doc in self.documents_found:
                    # Document의 "page_content"의 길이가 너무 길면 잘라서 출력
                    content_preview = doc.page_content[:100] + "..." if len(doc.page_content) > 100 else doc.page_content
                    logger.debug("♒️ FoundDocument", chunk_id=doc.metadata.get("chunk_id"), score=doc.metadata.get("score"), title=doc.metadata.get("title"), content_preview=content_preview)

            # 검색 완료 알림
            self._send_status_message(f"✅ 사용자 입력 [{truncated_query}]에 대해 {len(self.documents_found)}개의 관련 문서를 찾았습니다.", append_new_line=True)

            return self.documents_found
        except Exception as e:
            logger.error(f"Document search error: {str(e)}", exc_info=True)
            # 검색 실패 알림
            self._send_status_message(f"❌ 사용자 입력 [{truncated_query}] 관련 문서 검색 중 오류가 발생했습니다.", append_new_line=True)
            raise e

    def _get_document(self, item):
        content = item["content"]
        content_complement = item.get("content_complement")
        content_type = item.get("content_type", "text")
        multimodal_data = item.get("multimodal_data")

        page_content = content
        if content_complement:
            # (2025-10-03) KSH:
            # - Workspace에서 "extract_metadata" 옵션이 있을 경우 "content_complement"는 메타데이터를 저장하므로 page_content = content로 설정
            # - 그렇지 않으면 필요에 의해 주입된 것이므로 page_content = content_complement로 설정
            import genai_core.workspaces
            workspace = genai_core.workspaces.get_workspace(self.workspace_id)
            page_content = content if workspace.get("extract_metadata", False) else content_complement

        metadata = {
            "chunk_id": item["chunk_id"],
            "workspace_id": item["workspace_id"],
            "document_id": item["document_id"],
            "document_sub_id": item["document_sub_id"],
            "document_type": item["document_type"],
            "document_sub_type": item["document_sub_type"],
            "content_complement": item.get("content_complement", ""),
            "path": item["path"],
            "title": item["title"],
            "score": item["score"],
            # RAG-X 멀티모달 지원
            "content_type": content_type,
            "multimodal_data": multimodal_data,
            "is_ai_generated": content_type in ["image", "table"]  # 멀티모달 콘텐츠는 AI 생성 요약
        }

        # Add page information if available (RAG-X)
        if "page_start" in item:
            metadata["page_start"] = item["page_start"]
        if "page_end" in item:
            metadata["page_end"] = item["page_end"]
        if "page_idx" in item:
            metadata["page_idx"] = item["page_idx"]

        # 섹션 참조 정보 (RAG-X)
        if "section_text" in item:
            metadata["section_text"] = item["section_text"]
        if "section_item_idx" in item:
            metadata["section_item_idx"] = item["section_item_idx"]
        if "source_item_idxs" in item:
            metadata["source_item_idxs"] = item["source_item_idxs"]

        return Document(page_content=page_content, metadata=metadata)

def _collect_section_ids(documents: List[Document]) -> Dict[Tuple[int, str], List[Document]]:
    """
    검색된 Document 리스트에서 (section_item_idx, document_id) 그룹을 구축.
    각 그룹에 속하는 원본 검색 Document들을 리스트로 매핑.
    text 타입 청크만 대상으로 함.
    """
    section_groups: Dict[Tuple[int, str], List[Document]] = {}

    for doc in documents:
        metadata = doc.metadata
        content_type = metadata.get("content_type", "text")
        if content_type != "text":
            continue

        section_item_idx = metadata.get("section_item_idx")
        document_id = metadata.get("document_id")
        if section_item_idx is None or document_id is None:
            continue

        key = (section_item_idx, document_id)
        if key not in section_groups:
            section_groups[key] = []
        section_groups[key].append(doc)

    return section_groups


def _query_section_chunks(
    workspace_id: str,
    section_ids: Set[Tuple[int, str]]
) -> Dict[Tuple[int, str], list]:
    """
    OpenSearch에 추가 쿼리를 수행하여 각 (section_item_idx, document_id)에 속하는
    모든 청크를 item_idx 오름차순으로 가져옴.
    """
    if not section_ids:
        return {}

    index_name = workspace_id.replace("-", "")
    client = get_open_search_client()
    result: Dict[Tuple[int, str], list] = {}

    doc_sections: Dict[str, list] = {}
    for section_item_idx, document_id in section_ids:
        if document_id not in doc_sections:
            doc_sections[document_id] = []
        doc_sections[document_id].append(section_item_idx)

    for document_id, section_idxs in doc_sections.items():
        query = {
            "query": {
                "bool": {
                    "must": [
                        {"terms": {"metadata.section_item_idx": section_idxs}},
                        {"term": {"document_id": document_id}}
                    ]
                }
            },
            # item_idx는 청크에 merge된 마지막 블록의 원본 인덱스 (엄밀한 1:1 매핑은 source_item_idxs 배열에 존재).
            # 같은 섹션 내 청크는 순차 생성되므로 마지막 블록의 item_idx도 증가 순서를 보장하여 정렬 용도로 유효함.
            "sort": [{"metadata.item_idx": {"order": "asc"}}],
            "size": 500
        }

        try:
            response = client.search(index=index_name, body=query)
            hits = response.get("hits", {}).get("hits", [])

            for hit in hits:
                source = hit["_source"]
                metadata = source.get("metadata", {})
                s_idx = metadata.get("section_item_idx")
                if s_idx is not None:
                    key = (s_idx, document_id)
                    if key not in result:
                        result[key] = []
                    result[key].append(hit)
        except Exception as e:
            logger.error(f"섹션 청크 쿼리 실패: document_id={document_id}, error={str(e)}")

    return result


def _build_expanded_chunk(
    section_hits: list,
    original_docs: List[Document],
    max_chars: int = DEFAULT_EXPANDED_CHUNK_MAX_CHARS
) -> Document:
    """
    원본 검색 청크를 중심으로 양방향 확장하여 확장 청크를 생성.

    1. 섹션 내 모든 청크를 item_idx 순으로 정렬
    2. 원본 검색 청크들의 위치를 찾아 범위(min_idx ~ max_idx) 설정
    3. 범위 내 청크들을 먼저 포함
    4. 양 끝에서 바깥으로 교대 확장 (max_chars 초과 시 중단)
    """
    sorted_hits = sorted(section_hits, key=lambda h: h["_source"].get("metadata", {}).get("item_idx", 0))

    original_chunk_ids = {doc.metadata.get("chunk_id") for doc in original_docs}

    representative_doc = max(original_docs, key=lambda d: d.metadata.get("score", 0))

    original_positions = []
    for i, hit in enumerate(sorted_hits):
        chunk_id = hit["_source"].get("chunk_id")
        if chunk_id in original_chunk_ids:
            original_positions.append(i)

    if not original_positions:
        return representative_doc

    min_pos = min(original_positions)
    max_pos = max(original_positions)

    included_indices = set(range(min_pos, max_pos + 1))
    total_text = ""
    for i in range(min_pos, max_pos + 1):
        content = sorted_hits[i]["_source"].get("content", "")
        total_text += content + "\n"

    if len(total_text) < max_chars:
        left = min_pos - 1
        right = max_pos + 1
        expand_left = True

        while left >= 0 or right < len(sorted_hits):
            if expand_left and left >= 0:
                candidate_content = sorted_hits[left]["_source"].get("content", "")
                if len(total_text) + len(candidate_content) + 1 > max_chars:
                    break
                included_indices.add(left)
                total_text = candidate_content + "\n" + total_text
                left -= 1
            elif not expand_left and right < len(sorted_hits):
                candidate_content = sorted_hits[right]["_source"].get("content", "")
                if len(total_text) + len(candidate_content) + 1 > max_chars:
                    break
                included_indices.add(right)
                total_text = total_text + candidate_content + "\n"
                right += 1
            elif expand_left and left < 0:
                expand_left = False
                continue
            elif not expand_left and right >= len(sorted_hits):
                expand_left = True
                continue
            else:
                break

            expand_left = not expand_left

    final_indices = sorted(included_indices)
    final_text_parts = []
    for i in final_indices:
        content = sorted_hits[i]["_source"].get("content", "")
        final_text_parts.append(content)
    final_text = "\n".join(final_text_parts)

    all_pages = []
    for i in final_indices:
        hit_meta = sorted_hits[i]["_source"].get("metadata", {})
        page_start = hit_meta.get("page_start")
        page_end = hit_meta.get("page_end")
        page_idx = hit_meta.get("page_idx")
        if page_start is not None:
            all_pages.append(page_start)
        if page_end is not None:
            all_pages.append(page_end)
        if page_idx is not None:
            all_pages.append(page_idx)

    # 확장 청크에 포함된 모든 청크의 source_item_idxs를 합산 (중복 제거, 정렬)
    expanded_source_item_idxs = []
    for i in final_indices:
        hit_meta = sorted_hits[i]["_source"].get("metadata", {})
        idxs = hit_meta.get("source_item_idxs", [])
        if isinstance(idxs, list):
            expanded_source_item_idxs.extend(idxs)
    expanded_source_item_idxs = sorted(set(expanded_source_item_idxs))

    expanded_metadata = dict(representative_doc.metadata)
    expanded_metadata["expanded"] = True
    expanded_metadata["content_type"] = "text"
    expanded_metadata["expanded_source_item_idxs"] = expanded_source_item_idxs
    if all_pages:
        expanded_metadata["page_start"] = min(all_pages)
        expanded_metadata["page_end"] = max(all_pages)

    return Document(page_content=final_text, metadata=expanded_metadata)


def _expand_context_by_section(
    documents: List[Document],
    workspace_id: str,
    max_chars: int = DEFAULT_EXPANDED_CHUNK_MAX_CHARS
) -> List[Document]:
    """
    검색된 Document 리스트에 대해 섹션 기반 컨텍스트 확장을 수행.

    1. text 청크에서 section_item_idx 그룹 구축 (중복 제거)
    2. OpenSearch 추가 쿼리로 동일 섹션의 모든 청크 조회
    3. 원본 중심 양방향 확장으로 확장 청크 생성
    4. 멀티모달 청크는 원본 그대로 유지
    """
    multimodal_docs = [
        doc for doc in documents
        if doc.metadata.get("content_type", "text") != "text"
    ]

    section_groups = _collect_section_ids(documents)

    if not section_groups:
        logger.info("확장 대상 섹션이 없음 — 원본 결과를 그대로 반환")
        return documents

    logger.info(f"컨텍스트 확장: {len(section_groups)}개 섹션 그룹 발견")

    section_chunks = _query_section_chunks(workspace_id, set(section_groups.keys()))

    expanded_docs = []
    expansion_log_rows = []
    for section_key, original_docs in section_groups.items():
        section_item_idx, document_id = section_key
        original_chunk_infos = [
            {
                "chunk_id": d.metadata.get("chunk_id", ""),
                "source_item_idxs": d.metadata.get("source_item_idxs", [])
            }
            for d in original_docs
        ]

        hits = section_chunks.get(section_key, [])
        if not hits:
            representative = max(original_docs, key=lambda d: d.metadata.get("score", 0))
            expanded_docs.append(representative)
            expansion_log_rows.append({
                "section_item_idx": section_item_idx,
                "original_chunks": original_chunk_infos,
                "section_total": 0,
                "expanded_chars": len(representative.page_content),
                "expanded_source_item_idxs": representative.metadata.get("source_item_idxs", []),
                "note": "추가 쿼리 결과 없음 — 원본 유지"
            })
            continue

        expanded_doc = _build_expanded_chunk(hits, original_docs, max_chars=max_chars)
        expanded_docs.append(expanded_doc)

        expansion_log_rows.append({
            "section_item_idx": section_item_idx,
            "original_chunks": original_chunk_infos,
            "section_total": len(hits),
            "expanded_chars": len(expanded_doc.page_content),
            "expanded_source_item_idxs": expanded_doc.metadata.get("expanded_source_item_idxs", []),
        })

    logger.info("┌─── 컨텍스트 확장 상세 내역 ───")
    for row in expansion_log_rows:
        section_idx = row["section_item_idx"]
        note = row.get("note", "")
        for chunk in row["original_chunks"]:
            orig_idxs = chunk["source_item_idxs"]
            orig_idxs_str = f"[{','.join(str(i) for i in orig_idxs)}]" if orig_idxs else "[]"
            logger.info(f"│ 원본 청크: chunk_id={chunk['chunk_id']}, section_item_idx={section_idx}, source_item_idxs={orig_idxs_str}")
        exp_idxs = row["expanded_source_item_idxs"]
        exp_idxs_str = f"[{','.join(str(i) for i in exp_idxs)}]" if exp_idxs else "[]"
        logger.info(f"│ → 확장 결과: 섹션 내 총 청크={row['section_total']}, 확장 크기={row['expanded_chars']}자, expanded_source_item_idxs={exp_idxs_str} {note}")
        logger.info("│" + "─" * 100)
    logger.info("└" + "─" * 100)

    logger.info(f"컨텍스트 확장 완료: {len(expanded_docs)}개 확장 청크 + {len(multimodal_docs)}개 멀티모달 청크")

    return expanded_docs + multimodal_docs


class SearchResultCollector:
    def __init__(self, retriever):
        self.retriever = retriever
        self.all_documents = []

    def collect_documents(self, query_results):
        """검색 결과를 수집하고 저장"""
        if isinstance(query_results, list):
            self.all_documents.extend(query_results)
        else:
            self.all_documents.append(query_results)
        return query_results

    def get_all_documents(self):
        """수집된 모든 문서 반환"""
        # return list(set(self.all_documents))  # 중복 제거
        return self.all_documents

"""
쿼리 확장 기능을 독자적으로 수행하는 WorkspaceRetriever.
현재는 사용되지 않습니다.
"""
class QueryExpandedWorkspaceRetriever(WorkspaceRetriever):
    # 부모 클래스(WorkspaceRetriever)의 필드들 => Be pydantic!!!
    workspace_id: str
    documents_found: List[Document] = []
    search_limit: int = 3

    # 자식 클래스의 새로운 필드들
    query_expander: QueryExpander
    num_expansions: int = 3
    last_expanded_queries: List[str] = []

    def __init__(self, workspace_id: str, query_expander: QueryExpander, num_expansions: int = 3):
        # super().__init__(workspace_id=workspace_id)
        # self.query_expander = query_expander
        # self.num_expansions = num_expansions
        # self.last_expanded_queries = []
        # Pydantic 모델 초기화를 위한 딕셔너리 생성
        init_data = {
            "workspace_id": workspace_id,
            "query_expander": query_expander,
            "num_expansions": num_expansions,
            "documents_found": [],
            "last_expanded_queries": []
        }
        super().__init__(**init_data)

    def _get_relevant_documents(
            self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> List[Document]:
        # 원본 쿼리를 확장
        expanded_queries = self.query_expander.run(query, number=self.num_expansions)
        self.last_expanded_queries = expanded_queries

        logger.debug("Expanded queries",
                     original_query=query,
                     expanded_queries=expanded_queries)

        # 각 확장된 쿼리에 대해 검색 수행
        all_documents = []
        for expanded_query in expanded_queries:
            result = genai_core.semantic_search.semantic_search(
                self.workspace_id,
                expanded_query,
                limit=self.search_limit,
                full_response=False
            )

            documents = [self._get_document(item) for item in result.get("items", [])]
            all_documents.append(documents)

        # 결과 문서들을 중복 제거하여 병합
        flattened_docs = [doc for sublist in all_documents for doc in sublist]
        unique_docs = []
        seen_chunk_ids = set()

        for doc in flattened_docs:
            chunk_id = doc.metadata["chunk_id"]
            if chunk_id not in seen_chunk_ids:
                seen_chunk_ids.add(chunk_id)
                unique_docs.append(doc)

        self.documents_found = unique_docs
        return self.documents_found

    def get_last_expanded_queries(self) -> List[str]:
        """마지막으로 확장된 쿼리들을 반환합니다."""
        return self.last_expanded_queries
