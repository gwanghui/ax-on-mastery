import pytest
from unittest.mock import MagicMock, patch
from genai_core.opensearch.create import create_workspace_index


def test_create_workspace_index_basic(mocker):
    # Mock the OpenSearch client
    mock_client = MagicMock()
    mock_client.indices.create.return_value = {"acknowledged": True}
    mocker.patch("genai_core.opensearch.create.get_open_search_client", return_value=mock_client)

    # Test workspace
    workspace = {
        "workspace_id": "test-workspace-123",
        "embeddings_model_dimensions": 1024,
        "languages": ["english"]
    }

    # Call the function
    create_workspace_index(workspace)

    # Verify client was called
    mock_client.indices.create.assert_called_once()
    
    # Get the call arguments
    call_args = mock_client.indices.create.call_args
    index_name = call_args[0][0]
    index_body = call_args[1]["body"]

    # Verify index name (hyphens replaced)
    assert index_name == "testworkspace123"
    
    # Verify index body structure
    assert "settings" in index_body
    assert "mappings" in index_body
    assert index_body["settings"]["index"]["knn"] is True
    assert index_body["mappings"]["properties"]["content_embeddings"]["dimension"] == 1024


def test_create_workspace_index_with_korean_language(mocker):
    # Mock the OpenSearch client
    mock_client = MagicMock()
    mock_client.indices.create.return_value = {"acknowledged": True}
    mocker.patch("genai_core.opensearch.create.get_open_search_client", return_value=mock_client)

    # Test workspace with Korean language
    workspace = {
        "workspace_id": "test-workspace-456",
        "embeddings_model_dimensions": 512,
        "languages": ["korean", "english"]
    }

    # Call the function
    create_workspace_index(workspace)

    # Get the call arguments
    call_args = mock_client.indices.create.call_args
    index_body = call_args[1]["body"]

    # Verify Korean analyzer is applied
    content_field = index_body["mappings"]["properties"]["content"]
    content_complement_field = index_body["mappings"]["properties"]["content_complement"]
    
    assert content_field["analyzer"] == "nori"
    assert content_complement_field["analyzer"] == "nori"


def test_create_workspace_index_with_custom_parameters_nmslib(mocker):
    # Mock the OpenSearch client
    mock_client = MagicMock()
    mock_client.indices.create.return_value = {"acknowledged": True}
    mocker.patch("genai_core.opensearch.create.get_open_search_client", return_value=mock_client)

    # Test workspace with custom parameters using nmslib engine
    workspace = {
        "workspace_id": "custom-workspace",
        "embeddings_model_dimensions": 768,
        "languages": ["english"],
        "aoss_engine": "nmslib",
        "similarity_metric": "cosinesimil",
        "m_value": 32,
        "ef_construction": 200,
        "ef_search": 150
    }

    # Call the function
    create_workspace_index(workspace)

    # Get the call arguments
    call_args = mock_client.indices.create.call_args
    index_body = call_args[1]["body"]

    # Verify custom parameters
    knn_method = index_body["mappings"]["properties"]["content_embeddings"]["method"]
    assert knn_method["space_type"] == "cosinesimil"
    assert knn_method["engine"] == "nmslib"
    assert knn_method["parameters"]["m"] == 32
    assert knn_method["parameters"]["ef_construction"] == 200
    assert index_body["settings"]["index"]["knn.algo_param.ef_search"] == 150


def test_create_workspace_index_with_custom_parameters_faiss(mocker):
    # Mock the OpenSearch client
    mock_client = MagicMock()
    mock_client.indices.create.return_value = {"acknowledged": True}
    mocker.patch("genai_core.opensearch.create.get_open_search_client", return_value=mock_client)

    # Test workspace with custom parameters using faiss engine
    workspace = {
        "workspace_id": "faiss-workspace",
        "embeddings_model_dimensions": 768,
        "languages": ["english"],
        "aoss_engine": "faiss",
        "similarity_metric": "innerproduct",
        "m_value": 24,
        "ef_construction": 150,
        "ef_search": 120
    }

    # Call the function
    create_workspace_index(workspace)

    # Get the call arguments
    call_args = mock_client.indices.create.call_args
    index_body = call_args[1]["body"]

    # Verify custom parameters
    knn_method = index_body["mappings"]["properties"]["content_embeddings"]["method"]
    assert knn_method["space_type"] == "innerproduct"
    assert knn_method["engine"] == "faiss"
    assert knn_method["parameters"]["m"] == 24
    assert knn_method["parameters"]["ef_construction"] == 150
    assert knn_method["parameters"]["ef_search"] == 120
    # For faiss engine, ef_search should not be in index settings
    assert "knn.algo_param.ef_search" not in index_body["settings"]["index"]


def test_create_workspace_index_default_parameters_faiss(mocker):
    # Mock the OpenSearch client
    mock_client = MagicMock()
    mock_client.indices.create.return_value = {"acknowledged": True}
    mocker.patch("genai_core.opensearch.create.get_open_search_client", return_value=mock_client)

    # Test workspace without custom parameters (defaults to faiss engine)
    workspace = {
        "workspace_id": "default-workspace",
        "embeddings_model_dimensions": 1536,
        "languages": ["english"]
    }

    # Call the function
    create_workspace_index(workspace)

    # Get the call arguments
    call_args = mock_client.indices.create.call_args
    index_body = call_args[1]["body"]

    # Verify default parameters
    knn_method = index_body["mappings"]["properties"]["content_embeddings"]["method"]
    assert knn_method["space_type"] == "l2"
    assert knn_method["engine"] == "faiss"
    assert knn_method["parameters"]["m"] == 16
    assert knn_method["parameters"]["ef_construction"] == 100
    assert knn_method["parameters"]["ef_search"] == 100
    # For faiss engine, ef_search should not be in index settings
    assert "knn.algo_param.ef_search" not in index_body["settings"]["index"]


def test_create_workspace_index_mappings_structure(mocker):
    # Mock the OpenSearch client
    mock_client = MagicMock()
    mock_client.indices.create.return_value = {"acknowledged": True}
    mocker.patch("genai_core.opensearch.create.get_open_search_client", return_value=mock_client)

    # Test workspace
    workspace = {
        "workspace_id": "mapping-test",
        "embeddings_model_dimensions": 1024,
        "languages": ["english"]
    }

    # Call the function
    create_workspace_index(workspace)

    # Get the call arguments
    call_args = mock_client.indices.create.call_args
    index_body = call_args[1]["body"]
    properties = index_body["mappings"]["properties"]

    # Verify all required fields are present
    required_fields = [
        "content_embeddings", "embeddings_model_provider", "embeddings_model_name",
        "embeddings_model_dimensions", "chunk_id", "parent_chunk_id", "workspace_id",
        "document_id", "document_sub_id", "document_type", "document_sub_type",
        "path", "language", "title", "content", "content_complement", "metadata", "created_at"
    ]
    
    for field in required_fields:
        assert field in properties

    # Verify field types
    assert properties["content_embeddings"]["type"] == "knn_vector"
    assert properties["embeddings_model_provider"]["type"] == "keyword"
    assert properties["embeddings_model_dimensions"]["type"] == "integer"
    assert properties["content"]["type"] == "text"
    assert properties["metadata"]["type"] == "object"
    assert properties["created_at"]["type"] == "date"
    
    # Verify KNN vector method configuration
    knn_method = properties["content_embeddings"]["method"]
    assert knn_method["name"] == "hnsw"
    assert knn_method["engine"] == "faiss"  # Default engine
    assert "space_type" in knn_method
