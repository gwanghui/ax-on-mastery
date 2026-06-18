# RAG-X 섹션 기반 컨텍스트 확장 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** RAG-X 워크스페이스에서 검색된 청크의 `section_item_idx`를 기반으로 동일 섹션의 청크들을 합쳐 확장 청크를 생성하는 기능 구현

**Architecture:** 프론트엔드 Toggle → 백엔드 kwargs 전달 → WorkspaceRetriever에서 검색 후 후처리로 OpenSearch 추가 쿼리를 수행하여 원본 중심 양방향 확장 청크를 생성

**Tech Stack:** React (Cloudscape Design), TypeScript, Python (LangChain, OpenSearch), AWS CDK

**Design Doc:** `docs/documentation/parsing/ragx/context-expansion-design.md`

---

## File Structure

| # | 파일 | 역할 | 변경 유형 |
|---|------|------|-----------|
| 1 | `src/frontend/react-app/src/components/chatbot/types.ts` | `ChatBotConfiguration` 타입 | Modify |
| 2 | `src/frontend/react-app/src/components/chatbot/config-dialog.tsx` | 싱글챗 설정 다이얼로그 | Modify |
| 3 | `src/frontend/react-app/src/components/chatbot/llm-config-dialog.tsx` | 멀티챗 설정 다이얼로그 | Modify |
| 4 | `src/frontend/react-app/src/i18n/locales/ko/translation.json` | 한국어 번역 | Modify |
| 5 | `src/frontend/react-app/src/i18n/locales/en/translation.json` | 영어 번역 | Modify |
| 6 | `src/frontend/react-app/src/components/chatbot/chat-input-panel.tsx` | 싱글챗 API 호출 | Modify |
| 7 | `src/frontend/react-app/src/components/chatbot/chat.tsx` | 싱글챗 초기값 | Modify |
| 8 | `src/frontend/react-app/src/components/chatbot/multi-chat.tsx` | 멀티챗 초기값 + API 호출 | Modify |
| 9 | `src/lambda/model-interfaces/langchain/functions/request-handler/index.py` | 백엔드 진입점 | Modify |
| 10 | `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py` | 어댑터 | Modify |
| 11 | `src/lambda/python-sdk/python/genai_core/langchain/workspace_retriever.py` | Retriever (핵심 로직) | Modify |

---

## Task 1: 프론트엔드 타입 및 초기값 추가

**Files:**
- Modify: `src/frontend/react-app/src/components/chatbot/types.ts:5-19`
- Modify: `src/frontend/react-app/src/components/chatbot/chat.tsx:37-38`
- Modify: `src/frontend/react-app/src/components/chatbot/multi-chat.tsx:78-79`

- [ ] **Step 1: `ChatBotConfiguration` 인터페이스에 `expandContextIfSupported` 필드 추가**

`src/frontend/react-app/src/components/chatbot/types.ts`에서 `applyGuardrailsIfConfigured` 아래에 추가:

```typescript
export interface ChatBotConfiguration {
  streaming: boolean;
  showMetadata: boolean;
  useSemanticSearch: boolean;
  applyGuardrailsIfConfigured: boolean;
  expandContextIfSupported: boolean;  // 추가
  contextDocumentLimit: number;
  maxTokens: number;
  temperature: number;
  topP: number;
  seed: number;
  images: SessionFile[] | null;
  documents: SessionFile[] | null;
  videos: SessionFile[] | null;
  filesBlob: ChatBotFilesBlob;
}
```

또한 같은 파일의 `ChatInputState` 인터페이스(약 99~107행)의 data 필드에도 추가:

```typescript
    useSemanticSearch?: boolean;
    applyGuardrailsIfConfigured?: boolean;
    expandContextIfSupported?: boolean;  // 추가
    contextDocumentLimit?: number;
```

- [ ] **Step 2: `chat.tsx` 초기값에 `expandContextIfSupported` 추가**

`src/frontend/react-app/src/components/chatbot/chat.tsx`에서 `applyGuardrailsIfConfigured` 행 아래에 추가:

```typescript
      applyGuardrailsIfConfigured: (localStorage.getItem('applyGuardrailsIfConfigured') || 'false') === 'true',
      expandContextIfSupported: (localStorage.getItem('expandContextIfSupported') || 'false') === 'true',
      contextDocumentLimit: parseInt(localStorage.getItem('contextDocumentLimit') || '3', 10),
```

- [ ] **Step 3: `multi-chat.tsx` 초기값에 `expandContextIfSupported` 추가**

`src/frontend/react-app/src/components/chatbot/multi-chat.tsx`에서 `applyGuardrailsIfConfigured` 행 아래에 추가:

```typescript
      applyGuardrailsIfConfigured: (localStorage.getItem('applyGuardrailsIfConfigured') || 'false') === 'true',
      expandContextIfSupported: (localStorage.getItem('expandContextIfSupported') || 'false') === 'true',
      contextDocumentLimit: parseInt(localStorage.getItem('contextDocumentLimit') || '3', 10),
```

- [ ] **Step 4: TypeScript 타입 체크 실행**

Run: `npx tsc --noEmit --project src/frontend/react-app/tsconfig.json`
Expected: 컴파일 에러 발생 (config-dialog 등에서 누락 필드) — 다음 Task에서 해결

- [ ] **Step 5: 커밋**

```bash
git add src/frontend/react-app/src/components/chatbot/types.ts src/frontend/react-app/src/components/chatbot/chat.tsx src/frontend/react-app/src/components/chatbot/multi-chat.tsx
git commit -m "feat: expandContextIfSupported 타입 및 초기값 추가"
```

---

## Task 2: 번역 키 추가 (ko, en)

**Files:**
- Modify: `src/frontend/react-app/src/i18n/locales/ko/translation.json:169-170` (chatbot.chat.config 섹션)
- Modify: `src/frontend/react-app/src/i18n/locales/ko/translation.json:236-237` (chatbot.multichat.config 섹션)
- Modify: `src/frontend/react-app/src/i18n/locales/en/translation.json:166-167` (chatbot.chat.config 섹션)
- Modify: `src/frontend/react-app/src/i18n/locales/en/translation.json:233-234` (chatbot.multichat.config 섹션)

- [ ] **Step 1: 한국어 번역 추가 — chatbot.chat.config 섹션**

`src/frontend/react-app/src/i18n/locales/ko/translation.json`에서 `"apply-guardrails-if-configured"` 행(169행) 바로 아래에 추가:

```json
        "apply-guardrails-if-configured": "가드레일이 구성되어 있을 경우 가드레일로 입/출력을 검증",
        "expand-context-if-supported-label": "컨텍스트 확장",
        "expand-context-if-supported": "워크스페이스가 지원할 경우 섹션 기반 컨텍스트 확장",
        "context-document-limit-label": "컨텍스트에 포함될 최대 문서 (청크) 갯수",
```

- [ ] **Step 2: 한국어 번역 추가 — chatbot.multichat.config 섹션**

같은 파일에서 multichat 섹션의 `"apply-guardrails-if-configured"` 행(236행) 바로 아래에 동일하게 추가:

```json
        "apply-guardrails-if-configured": "가드레일이 구성되어 있을 경우 가드레일로 입/출력을 검증",
        "expand-context-if-supported-label": "컨텍스트 확장",
        "expand-context-if-supported": "워크스페이스가 지원할 경우 섹션 기반 컨텍스트 확장",
        "context-document-limit-label": "컨텍스트에 포함될 최대 문서 (청크) 갯수",
```

- [ ] **Step 3: 영어 번역 추가 — chatbot.chat.config 섹션**

`src/frontend/react-app/src/i18n/locales/en/translation.json`에서 `"apply-guardrails-if-configured"` 행(166행) 바로 아래에 추가:

```json
        "apply-guardrails-if-configured": "When configured, apply guardrails to validate input or output",
        "expand-context-if-supported-label": "Expand context",
        "expand-context-if-supported": "Expand context based on sections if workspace supports it",
        "context-document-limit-label": "Maximum number of documents (chunks) for context",
```

- [ ] **Step 4: 영어 번역 추가 — chatbot.multichat.config 섹션**

같은 파일에서 multichat 섹션의 `"apply-guardrails-if-configured"` 행(233행) 바로 아래에 동일하게 추가:

```json
        "apply-guardrails-if-configured": "When configured, apply guardrails to validate input or output",
        "expand-context-if-supported-label": "Expand context",
        "expand-context-if-supported": "Expand context based on sections if workspace supports it",
        "context-document-limit-label": "Maximum number of documents (chunks) for context",
```

- [ ] **Step 5: 커밋**

```bash
git add src/frontend/react-app/src/i18n/locales/ko/translation.json src/frontend/react-app/src/i18n/locales/en/translation.json
git commit -m "feat: 컨텍스트 확장 번역 키 추가 (ko, en)"
```

---

## Task 3: 설정 다이얼로그 UI 추가

**Files:**
- Modify: `src/frontend/react-app/src/components/chatbot/config-dialog.tsx:26-36` (interface), `44-54` (initialValue), `97-101` (localStorage save), `189-190` (Toggle UI)
- Modify: `src/frontend/react-app/src/components/chatbot/llm-config-dialog.tsx:25-35` (interface), `41-51` (initialValue), `150-151` (Toggle UI)

- [ ] **Step 1: `config-dialog.tsx` — `ChatConfigDialogData` 인터페이스에 필드 추가**

`src/frontend/react-app/src/components/chatbot/config-dialog.tsx`의 `ChatConfigDialogData` 인터페이스(26행)에서 `applyGuardrailsIfConfigured` 아래에 추가:

```typescript
interface ChatConfigDialogData {
  streaming: boolean;
  showMetadata: boolean;
  useSemanticSearch: boolean;
  applyGuardrailsIfConfigured: boolean;
  expandContextIfSupported: boolean;  // 추가
  contextDocumentLimit: number;
  maxTokens: number;
  temperature: number;
  topP: number;
  seed: number;
}
```

- [ ] **Step 2: `config-dialog.tsx` — `initialValue`에 추가**

같은 파일의 `initialValue` 함수(44행 부근)에서 `applyGuardrailsIfConfigured` 아래에 추가:

```typescript
      const retValue = {
        streaming: props.configuration.streaming,
        showMetadata: props.configuration.showMetadata,
        useSemanticSearch: props.configuration.useSemanticSearch,
        applyGuardrailsIfConfigured: props.configuration.applyGuardrailsIfConfigured,
        expandContextIfSupported: props.configuration.expandContextIfSupported,  // 추가
        contextDocumentLimit: props.configuration.contextDocumentLimit,
        maxTokens: props.configuration.maxTokens,
        temperature: props.configuration.temperature,
        topP: props.configuration.topP,
        seed: props.configuration.seed,
      };
```

- [ ] **Step 3: `config-dialog.tsx` — localStorage 저장에 추가**

같은 파일의 `saveConfig` 함수(97~101행 부근)에서 `applyGuardrailsIfConfigured` localStorage 저장 아래에 추가:

```typescript
    localStorage.setItem('applyGuardrailsIfConfigured', data.applyGuardrailsIfConfigured.toString());
    localStorage.setItem('expandContextIfSupported', data.expandContextIfSupported.toString());
    localStorage.setItem('contextDocumentLimit', data.contextDocumentLimit.toString());
```

- [ ] **Step 4: `config-dialog.tsx` — Toggle UI 추가**

같은 파일에서 guardrails Toggle의 `</FormField>` 종료 태그(189행) 바로 아래, `context-document-limit` FormField(190행) 바로 위에 삽입:

```tsx
          <FormField label={t('chatbot.chat.config.expand-context-if-supported-label')} errorText={errors.expandContextIfSupported}>
            <Toggle
              checked={data.expandContextIfSupported}
              onChange={({ detail: { checked } }) =>
                onChange({ expandContextIfSupported: checked })
              }
            >
              {t('chatbot.chat.config.expand-context-if-supported')}
            </Toggle>
          </FormField>
```

- [ ] **Step 5: `llm-config-dialog.tsx` — `LLMConfigDialogData` 인터페이스에 필드 추가**

`src/frontend/react-app/src/components/chatbot/llm-config-dialog.tsx`의 `LLMConfigDialogData` 인터페이스(25행)에서 `applyGuardrailsIfConfigured` 아래에 추가:

```typescript
interface LLMConfigDialogData {
  streaming: boolean;
  showMetadata: boolean;
  useSemanticSearch: boolean;
  applyGuardrailsIfConfigured: boolean;
  expandContextIfSupported: boolean;  // 추가
  contextDocumentLimit: number;
  maxTokens: number;
  temperature: number;
  topP: number;
  seed: number;
}
```

- [ ] **Step 6: `llm-config-dialog.tsx` — `initialValue`에 추가**

같은 파일의 `initialValue` 함수(41행 부근)에서 `applyGuardrailsIfConfigured` 아래에 추가:

```typescript
        expandContextIfSupported: props.session.configuration.expandContextIfSupported,
```

- [ ] **Step 7: `llm-config-dialog.tsx` — Toggle UI 추가**

같은 파일에서 guardrails Toggle의 `</FormField>` 종료 태그(150행) 바로 아래, `context-document-limit` FormField(151행) 바로 위에 삽입:

```tsx
          <FormField label={t('chatbot.multichat.config.expand-context-if-supported-label')} errorText={errors.expandContextIfSupported}>
            <Toggle
              checked={data.expandContextIfSupported}
              onChange={({ detail: { checked } }) =>
                onChange({ expandContextIfSupported: checked })
              }
            >
              {t('chatbot.multichat.config.expand-context-if-supported')}
            </Toggle>
          </FormField>
```

- [ ] **Step 8: TypeScript 타입 체크 실행**

Run: `npx tsc --noEmit --project src/frontend/react-app/tsconfig.json`
Expected: PASS (에러 없음)

- [ ] **Step 9: 커밋**

```bash
git add src/frontend/react-app/src/components/chatbot/config-dialog.tsx src/frontend/react-app/src/components/chatbot/llm-config-dialog.tsx
git commit -m "feat: 컨텍스트 확장 Toggle UI 추가 (싱글챗/멀티챗)"
```

---

## Task 4: API 호출 시 파라미터 전달

**Files:**
- Modify: `src/frontend/react-app/src/components/chatbot/chat-input-panel.tsx:637-638`
- Modify: `src/frontend/react-app/src/components/chatbot/multi-chat.tsx:225-226`

- [ ] **Step 1: `chat-input-panel.tsx` — API 호출 data에 `expandContextIfSupported` 추가**

`src/frontend/react-app/src/components/chatbot/chat-input-panel.tsx`에서 `applyGuardrailsIfConfigured` 행(637행) 아래에 추가:

```typescript
          applyGuardrailsIfConfigured: props.configuration.applyGuardrailsIfConfigured,
          expandContextIfSupported: props.configuration.expandContextIfSupported,
          contextDocumentLimit: props.configuration.contextDocumentLimit,
```

- [ ] **Step 2: `multi-chat.tsx` — API 호출 data에 `expandContextIfSupported` 추가**

`src/frontend/react-app/src/components/chatbot/multi-chat.tsx`에서 `applyGuardrailsIfConfigured` 행(225행) 아래에 추가:

```typescript
          applyGuardrailsIfConfigured: chatSession.configuration.applyGuardrailsIfConfigured,
          expandContextIfSupported: chatSession.configuration.expandContextIfSupported,
          contextDocumentLimit: chatSession.configuration.contextDocumentLimit,
```

- [ ] **Step 3: TypeScript 타입 체크 실행**

Run: `npx tsc --noEmit --project src/frontend/react-app/tsconfig.json`
Expected: PASS

- [ ] **Step 4: 커밋**

```bash
git add src/frontend/react-app/src/components/chatbot/chat-input-panel.tsx src/frontend/react-app/src/components/chatbot/multi-chat.tsx
git commit -m "feat: expandContextIfSupported API 호출 파라미터 전달"
```

---

## Task 5: 백엔드 진입점 및 어댑터 파라미터 전달

**Files:**
- Modify: `src/lambda/model-interfaces/langchain/functions/request-handler/index.py:98-100` (추출), `148-160` (kwargs 전달)
- Modify: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py:488-493` (retriever 생성)

- [ ] **Step 1: `index.py` — 파라미터 추출**

`src/lambda/model-interfaces/langchain/functions/request-handler/index.py`에서 `apply_guardrails_if_configured` 추출 행(98행) 아래에 추가:

```python
    apply_guardrails_if_configured: bool = bool(data.get("applyGuardrailsIfConfigured", False))
    expand_context: bool = bool(data.get("expandContextIfSupported", False))
    logger.info(f"use_semantic_search: {use_semantic_search}, apply_guardrails_if_configured: {apply_guardrails_if_configured}, expand_context: {expand_context}")
```

기존 99행의 `logger.info`는 위의 새 로깅으로 교체한다.

- [ ] **Step 2: `index.py` — `model.run()` kwargs에 `expand_context` 전달**

같은 파일의 `model.run()` 호출(148~160행)에서 `context_document_limit` 아래에 추가:

```python
    response = model.run(
        prompt=prompt,
        workspace_id=workspace_id,
        user_groups=user_groups,
        images=images,
        documents=documents,
        videos=videos,
        system_prompts=system_prompts,
        advanced_rag=advanced_rag,
        use_semantic_search=use_semantic_search,
        context_document_limit=context_document_limit,
        expand_context=expand_context
    )
```

- [ ] **Step 3: `base.py` — `WorkspaceRetriever` 생성 시 `expand_context` 전달**

`src/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py`에서 `WorkspaceRetriever` 생성(488~493행)에 `expand_context` 추가:

```python
        base_retriever = WorkspaceRetriever(
            workspace_id=workspace_id,
            context_document_limit=kwargs.get('context_document_limit', 3),
            use_semantic_search=kwargs.get("use_semantic_search", True),
            expand_context=kwargs.get("expand_context", False),
            callback_handler=self.callback_handler
        )
```

- [ ] **Step 4: 커밋**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/index.py src/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py
git commit -m "feat: expand_context 파라미터 백엔드 전달 경로 구현"
```

---

## Task 6: Retriever 핵심 로직 — 컨텍스트 확장

**Files:**
- Modify: `src/lambda/python-sdk/python/genai_core/langchain/workspace_retriever.py`

이 Task가 기능의 핵심입니다. `WorkspaceRetriever`에 `expand_context` 필드를 추가하고, 검색 후 확장 로직을 수행하는 헬퍼 함수들을 추가합니다.

- [ ] **Step 1: 상수 및 import 추가**

`src/lambda/python-sdk/python/genai_core/langchain/workspace_retriever.py` 상단(1~14행)을 다음과 같이 수정:

```python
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

EXPANDED_CHUNK_MAX_CHARS = 10000
```

- [ ] **Step 2: `WorkspaceRetriever` 클래스에 `expand_context` 필드 추가**

같은 파일의 `WorkspaceRetriever` 클래스(47~53행)에 `expand_context` 필드 추가:

```python
class WorkspaceRetriever(BaseRetriever):
    workspace_id: str
    documents_found: List[Document] = []
    context_document_limit: int = 3
    use_semantic_search: bool = True
    expand_context: bool = False
    callback_handler: Optional[BaseCallbackHandler] = None
```

- [ ] **Step 3: `_get_relevant_documents`에 확장 로직 호출 추가**

같은 파일의 `_get_relevant_documents` 메서드(62~95행)에서, 검색 결과를 반환하기 직전에 확장 로직을 호출합니다. `self.documents_found = [...]` 행(75~77행)과 `return self.documents_found` 행(90행) 사이에 확장 로직을 삽입:

```python
    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> List[Document]:
        logger.debug("SearchRequest", query=query)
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
                import genai_core.workspaces
                workspace = genai_core.workspaces.get_workspace(self.workspace_id)
                parsing_strategy = workspace.get("parsing_strategy", "default") if workspace else "default"
                if parsing_strategy == "ragx":
                    self._send_status_message("📖 섹션 기반 컨텍스트를 확장하고 있습니다...", append_new_line=True)
                    self.documents_found = _expand_context_by_section(
                        self.documents_found, self.workspace_id
                    )
                    self._send_status_message(f"✅ 컨텍스트 확장 완료: {len(self.documents_found)}개 문서", append_new_line=True)

            if logger.level == logging.DEBUG:
                logger.debug(f"📝 Documents found: {len(self.documents_found)}")
                for doc in self.documents_found:
                    content_preview = doc.page_content[:100] + "..." if len(doc.page_content) > 100 else doc.page_content
                    logger.debug("♒️ FoundDocument", chunk_id=doc.metadata.get("chunk_id"), score=doc.metadata.get("score"), title=doc.metadata.get("title"), content_preview=content_preview)

            self._send_status_message(f"✅ 사용자 입력 [{truncated_query}]에 대해 {len(self.documents_found)}개의 관련 문서를 찾았습니다.", append_new_line=True)

            return self.documents_found
        except Exception as e:
            logger.error(f"Document search error: {str(e)}", exc_info=True)
            self._send_status_message(f"❌ 사용자 입력 [{truncated_query}] 관련 문서 검색 중 오류가 발생했습니다.", append_new_line=True)
            raise e
```

- [ ] **Step 4: `_collect_section_ids` 헬퍼 함수 추가**

같은 파일에서 `SearchResultCollector` 클래스 정의(139행) 바로 위에 다음 함수들을 추가합니다:

```python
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
```

- [ ] **Step 5: `_query_section_chunks` 헬퍼 함수 추가**

`_collect_section_ids` 바로 아래에 추가:

```python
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

    # document_id별로 그룹핑하여 쿼리 수 최소화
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
```

- [ ] **Step 6: `_build_expanded_chunk` 헬퍼 함수 추가**

`_query_section_chunks` 바로 아래에 추가:

```python
def _build_expanded_chunk(
    section_hits: list,
    original_docs: List[Document],
    max_chars: int = EXPANDED_CHUNK_MAX_CHARS
) -> Document:
    """
    원본 검색 청크를 중심으로 양방향 확장하여 확장 청크를 생성.

    1. 섹션 내 모든 청크를 item_idx 순으로 정렬
    2. 원본 검색 청크들의 위치를 찾아 범위(min_idx ~ max_idx) 설정
    3. 범위 내 청크들을 먼저 포함
    4. 양 끝에서 바깥으로 교대 확장 (max_chars 초과 시 중단)
    """
    # 섹션 내 모든 청크를 item_idx 순으로 정렬
    sorted_hits = sorted(section_hits, key=lambda h: h["_source"].get("metadata", {}).get("item_idx", 0))

    # 원본 검색 청크들의 chunk_id 수집
    original_chunk_ids = {doc.metadata.get("chunk_id") for doc in original_docs}

    # 대표 원본 Document (score가 가장 높은 것)
    representative_doc = max(original_docs, key=lambda d: d.metadata.get("score", 0))

    # 각 hit의 인덱스에서 원본 청크 위치 찾기
    original_positions = []
    for i, hit in enumerate(sorted_hits):
        chunk_id = hit["_source"].get("chunk_id")
        if chunk_id in original_chunk_ids:
            original_positions.append(i)

    if not original_positions:
        # 원본을 찾지 못한 경우 대표 Document를 그대로 반환
        return representative_doc

    # 원본 범위 설정
    min_pos = min(original_positions)
    max_pos = max(original_positions)

    # 범위 내 청크들 먼저 포함
    included_indices = set(range(min_pos, max_pos + 1))
    total_text = ""
    for i in range(min_pos, max_pos + 1):
        content = sorted_hits[i]["_source"].get("content", "")
        total_text += content + "\n"

    # 범위 내 텍스트만으로 이미 초과하면 그대로 사용
    if len(total_text) >= max_chars:
        pass
    else:
        # 양방향 확장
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

    # 최종 텍스트를 정렬된 인덱스 순서로 다시 조합
    final_indices = sorted(included_indices)
    final_text_parts = []
    for i in final_indices:
        content = sorted_hits[i]["_source"].get("content", "")
        final_text_parts.append(content)
    final_text = "\n".join(final_text_parts)

    # 메타데이터 구성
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

    expanded_metadata = dict(representative_doc.metadata)
    expanded_metadata["expanded"] = True
    expanded_metadata["content_type"] = "text"
    if all_pages:
        expanded_metadata["page_start"] = min(all_pages)
        expanded_metadata["page_end"] = max(all_pages)

    return Document(page_content=final_text, metadata=expanded_metadata)
```

- [ ] **Step 7: `_expand_context_by_section` 메인 함수 추가**

`_build_expanded_chunk` 바로 아래에 추가:

```python
def _expand_context_by_section(
    documents: List[Document],
    workspace_id: str
) -> List[Document]:
    """
    검색된 Document 리스트에 대해 섹션 기반 컨텍스트 확장을 수행.

    1. text 청크에서 section_item_idx 그룹 구축 (중복 제거)
    2. OpenSearch 추가 쿼리로 동일 섹션의 모든 청크 조회
    3. 원본 중심 양방향 확장으로 확장 청크 생성
    4. 멀티모달 청크는 원본 그대로 유지

    Returns:
        확장된 text 청크 + 원본 multimodal 청크 리스트
    """
    # text 청크와 multimodal 청크 분리
    multimodal_docs = [
        doc for doc in documents
        if doc.metadata.get("content_type", "text") != "text"
    ]

    # 섹션 그룹 구축
    section_groups = _collect_section_ids(documents)

    if not section_groups:
        logger.info("확장 대상 섹션이 없음 — 원본 결과를 그대로 반환")
        return documents

    logger.info(f"컨텍스트 확장: {len(section_groups)}개 섹션 그룹 발견")

    # OpenSearch 추가 쿼리
    section_chunks = _query_section_chunks(workspace_id, set(section_groups.keys()))

    # 섹션별 확장 청크 생성
    expanded_docs = []
    for section_key, original_docs in section_groups.items():
        hits = section_chunks.get(section_key, [])
        if not hits:
            # 추가 쿼리 결과가 없으면 원본 중 대표 Document 사용
            representative = max(original_docs, key=lambda d: d.metadata.get("score", 0))
            expanded_docs.append(representative)
            continue

        expanded_doc = _build_expanded_chunk(hits, original_docs)
        expanded_docs.append(expanded_doc)

    logger.info(f"컨텍스트 확장 완료: {len(expanded_docs)}개 확장 청크 + {len(multimodal_docs)}개 멀티모달 청크")

    return expanded_docs + multimodal_docs
```

- [ ] **Step 8: 커밋**

```bash
git add src/lambda/python-sdk/python/genai_core/langchain/workspace_retriever.py
git commit -m "feat: RAG-X 섹션 기반 컨텍스트 확장 핵심 로직 구현"
```

---

## Task 7: 설계 문서 상태 업데이트 및 최종 커밋

**Files:**
- Modify: `docs/documentation/parsing/ragx/context-expansion-design.md:4`

- [ ] **Step 1: 설계 문서 상태를 "구현 완료"로 변경**

`docs/documentation/parsing/ragx/context-expansion-design.md`의 4행:

```markdown
**상태**: 구현 완료
```

- [ ] **Step 2: 커밋**

```bash
git add docs/documentation/parsing/ragx/context-expansion-design.md docs/documentation/parsing/ragx/context-expansion-plan.md
git commit -m "docs: RAG-X 컨텍스트 확장 설계 및 구현 계획 문서 추가"
```
