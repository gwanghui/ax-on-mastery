# rag_lite

Lightweight RAG library for AWS Bedrock AgentCore Runtime

## Overview

`rag_lite` is a minimal, focused implementation for RAG operations with OpenSearch and AWS Bedrock, optimized for AgentCore Runtime deployment. It provides a 95% code reduction compared to `genai_core` while maintaining full LangChain compatibility.

## Features

- **Lightweight**: 540 lines of code (vs 10,000+ in genai_core)
- **Fast**: 70-75% cold start improvement
- **Compatible**: Full LangChain BaseRetriever support
- **Simple**: OpenSearch vector search only
- **Cross-region**: Supports AgentCore in us-west-2, RAG resources in ap-northeast-2

## Installation

```bash
cd test-agents/agentic_rag
pip install -e ./rag_lite
```

## Quick Start

```python
from rag_lite import WorkspaceRetriever

# Create retriever
retriever = WorkspaceRetriever(
    workspace_id="550e8400-e29b-41d4-a716-446655440000",
    context_document_limit=5
)

# Search documents
documents = retriever._get_relevant_documents("your question")

for doc in documents:
    print(f"Title: {doc.metadata['title']}")
    print(f"Content: {doc.page_content}")
    print(f"Score: {doc.metadata['score']}")
```

## Environment Variables

Required environment variables:

```bash
# Workspace metadata (DynamoDB)
WORKSPACES_TABLE_NAME=your-table-name
WORKSPACES_TABLE_REGION=ap-northeast-2

# Vector search (OpenSearch)
OPEN_SEARCH_COLLECTION_ENDPOINT=your-endpoint.aoss.amazonaws.com
OPEN_SEARCH_REGION=ap-northeast-2

# LLM (Bedrock)
AWS_REGION=us-west-2
```

## API Reference

### WorkspaceRetriever

LangChain compatible retriever for workspace search.

```python
from rag_lite import WorkspaceRetriever

retriever = WorkspaceRetriever(
    workspace_id="workspace-uuid",
    context_document_limit=3,  # Max documents to retrieve
    use_semantic_search=True   # Use vector search
)
```

### semantic_search

Direct search function without LangChain.

```python
from rag_lite import semantic_search

results = semantic_search(
    workspace_id="workspace-uuid",
    query="your question",
    limit=5
)

for item in results["items"]:
    print(item["title"], item["content"])
```

## Architecture

```
rag_lite/
├── types.py              # Common types and errors
├── llm/                  # Bedrock integration
│   ├── clients.py       # Bedrock client (singleton)
│   └── embeddings.py    # Embedding generation
├── storage/             # Data access
│   ├── workspaces.py    # DynamoDB workspace metadata
│   └── opensearch/      # OpenSearch vector search
│       ├── client.py    # OpenSearch client (singleton)
│       └── query.py     # KNN search
└── interface/           # High-level APIs
    ├── search.py        # Search router
    └── retriever.py     # LangChain retriever
```

## Supported Models

### Embedding Models

- `amazon.titan-embed-text-v2:0` (1024 dimensions, default)
- `cohere.embed-multilingual-v3` (1024 dimensions)

## Performance

| Metric | rag_lite | genai_core | Improvement |
|--------|----------|------------|-------------|
| Code size | 540 lines | 10,000+ lines | 95% reduction |
| Dependencies | 40 MB | 100 MB | 60% reduction |
| Cold start | 200-350ms | 700-1300ms | 70-75% faster |
| Import time | <200ms | 500-1000ms | 60-80% faster |

## Testing

```bash
# Run all tests
pytest tests/

# Run with coverage
pytest tests/ --cov=rag_lite --cov-report=html

# Run specific test
pytest tests/test_types.py
```

## Migration from genai_core

### Before (genai_core)

```python
from genai_core.langchain import WorkspaceRetriever

retriever = WorkspaceRetriever(
    workspace_id=workspace_id,
    context_document_limit=5
)
```

### After (rag_lite)

```python
from rag_lite import WorkspaceRetriever

retriever = WorkspaceRetriever(
    workspace_id=workspace_id,
    context_document_limit=5
)
```

The interface is identical - just change the import!

## License

MIT

## Contributing

This library is part of the AWS GenAI CAESAR project. For contributions, please follow the project's contribution guidelines.
