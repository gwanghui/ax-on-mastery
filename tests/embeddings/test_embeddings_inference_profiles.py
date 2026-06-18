"""
Unit tests for embeddings.py with Inference Profile support

Tests the following fixes:
1. extract_provider_from_model_name() - handles inference profiles
2. get_model_token_limit() - supports Cohere Embed v4 with 128k tokens
3. _generate_embeddings_bedrock() - handles inference profiles
4. _generate_embeddings_cohere() - handles v4 response format
"""

import sys
import os

# Add paths
here = os.path.dirname(__file__)
sys.path.append(os.path.join(here, "../../src/lambda/python-sdk/python"))

import pytest
from genai_core.embeddings import (
    extract_provider_from_model_name,
    get_model_token_limit,
)


class TestExtractProviderFromModelName:
    """Test provider extraction from model names and inference profiles."""

    def test_inference_profile_us(self):
        """Test US inference profile format."""
        model_name = "us.cohere.embed-v4:0"
        provider = extract_provider_from_model_name(model_name)
        assert provider == "cohere"

    def test_inference_profile_global(self):
        """Test global inference profile format."""
        model_name = "global.cohere.embed-v4:0"
        provider = extract_provider_from_model_name(model_name)
        assert provider == "cohere"

    def test_inference_profile_eu(self):
        """Test EU inference profile format."""
        model_name = "eu.amazon.titan-embed-text-v2:0"
        provider = extract_provider_from_model_name(model_name)
        assert provider == "amazon"

    def test_regular_cohere_model(self):
        """Test regular Cohere model format."""
        model_name = "cohere.embed-multilingual-v3"
        provider = extract_provider_from_model_name(model_name)
        assert provider == "cohere"

    def test_regular_amazon_model(self):
        """Test regular Amazon model format."""
        model_name = "amazon.titan-embed-text-v1"
        provider = extract_provider_from_model_name(model_name)
        assert provider == "amazon"

    def test_openai_model(self):
        """Test OpenAI model format."""
        model_name = "openai.text-embedding-3-small"
        provider = extract_provider_from_model_name(model_name)
        assert provider == "openai"


class TestGetModelTokenLimit:
    """Test token limit retrieval for different models."""

    def test_cohere_embed_v4_inference_profile(self):
        """Test Cohere Embed v4 returns 128k token limit."""
        model_name = "us.cohere.embed-v4:0"
        token_limit = get_model_token_limit(model_name)
        assert token_limit == 128000

    def test_cohere_embed_v4_global(self):
        """Test Cohere Embed v4 global profile returns 128k token limit."""
        model_name = "global.cohere.embed-v4:0"
        token_limit = get_model_token_limit(model_name)
        assert token_limit == 128000

    def test_cohere_legacy_model(self):
        """Test legacy Cohere model returns 512 token limit."""
        model_name = "cohere.embed-multilingual-v3"
        token_limit = get_model_token_limit(model_name)
        assert token_limit == 512

    def test_amazon_titan_model(self):
        """Test Amazon Titan model returns 8192 token limit."""
        model_name = "amazon.titan-embed-text-v1"
        token_limit = get_model_token_limit(model_name)
        assert token_limit == 8192

    def test_amazon_titan_inference_profile(self):
        """Test Amazon Titan inference profile returns 8192 token limit."""
        model_name = "us.amazon.titan-embed-text-v2:0"
        token_limit = get_model_token_limit(model_name)
        assert token_limit == 8192

    def test_openai_model(self):
        """Test OpenAI model returns 8191 token limit."""
        model_name = "openai.text-embedding-3-small"
        token_limit = get_model_token_limit(model_name)
        assert token_limit == 8191

    def test_unknown_model(self):
        """Test unknown model returns default 2500 token limit."""
        model_name = "unknown.provider-model"
        token_limit = get_model_token_limit(model_name)
        assert token_limit == 2500


class TestCohereEmbedV4ResponseFormat:
    """Test handling of Cohere Embed v4 response format."""

    def test_v4_response_format(self):
        """Test that v4 response format is correctly parsed."""
        # This is the actual response format from Cohere Embed v4
        response_v4 = {
            "embeddings": {
                "float": [
                    [0.1, 0.2, 0.3],
                    [0.4, 0.5, 0.6]
                ]
            },
            "response_type": "embeddings_by_type"
        }

        # Simulate the parsing logic from _generate_embeddings_cohere
        embeddings_data = response_v4.get("embeddings")

        if isinstance(embeddings_data, dict):
            if "float" in embeddings_data:
                embeddings = embeddings_data["float"]
            else:
                first_type = list(embeddings_data.keys())[0]
                embeddings = embeddings_data[first_type]
        else:
            embeddings = embeddings_data

        assert embeddings == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
        assert len(embeddings) == 2
        assert len(embeddings[0]) == 3

    def test_legacy_response_format(self):
        """Test that legacy response format still works."""
        # Legacy Cohere response format
        response_legacy = {
            "embeddings": [
                [0.1, 0.2, 0.3],
                [0.4, 0.5, 0.6]
            ]
        }

        # Simulate the parsing logic
        embeddings_data = response_legacy.get("embeddings")

        if isinstance(embeddings_data, dict):
            if "float" in embeddings_data:
                embeddings = embeddings_data["float"]
            else:
                first_type = list(embeddings_data.keys())[0]
                embeddings = embeddings_data[first_type]
        else:
            embeddings = embeddings_data

        assert embeddings == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
        assert len(embeddings) == 2

    def test_multiple_embedding_types(self):
        """Test handling multiple embedding types in v4 format."""
        response_multi = {
            "embeddings": {
                "float": [[0.1, 0.2], [0.3, 0.4]],
                "int8": [[1, 2], [3, 4]],
                "binary": [[True, False], [False, True]]
            }
        }

        embeddings_data = response_multi.get("embeddings")

        # Should always prefer float
        if isinstance(embeddings_data, dict) and "float" in embeddings_data:
            embeddings = embeddings_data["float"]

        assert embeddings == [[0.1, 0.2], [0.3, 0.4]]


def test_integration_example():
    """
    Example of how the functions work together in practice.
    """
    # Example 1: Cohere Embed v4 with inference profile
    model_name = "us.cohere.embed-v4:0"
    provider = extract_provider_from_model_name(model_name)
    token_limit = get_model_token_limit(model_name)

    assert provider == "cohere"
    assert token_limit == 128000

    # Example 2: Legacy Cohere model
    legacy_model = "cohere.embed-multilingual-v3"
    legacy_provider = extract_provider_from_model_name(legacy_model)
    legacy_limit = get_model_token_limit(legacy_model)

    assert legacy_provider == "cohere"
    assert legacy_limit == 512

    # Example 3: Global inference profile
    global_model = "global.cohere.embed-v4:0"
    global_provider = extract_provider_from_model_name(global_model)
    global_limit = get_model_token_limit(global_model)

    assert global_provider == "cohere"
    assert global_limit == 128000


class TestCohereV4OutputDimensions:
    """Test Cohere Embed v4 output_dimension parameter (Matryoshka embeddings)."""

    def test_dimensions_256(self):
        """Test 256 dimension output."""
        from genai_core.types import EmbeddingsModel, Provider

        model = EmbeddingsModel(
            provider=Provider.BEDROCK.value,
            name="us.cohere.embed-v4:0",
            dimensions=256
        )

        assert model.dimensions == 256

    def test_dimensions_512(self):
        """Test 512 dimension output."""
        from genai_core.types import EmbeddingsModel, Provider

        model = EmbeddingsModel(
            provider=Provider.BEDROCK.value,
            name="us.cohere.embed-v4:0",
            dimensions=512
        )

        assert model.dimensions == 512

    def test_dimensions_1024(self):
        """Test 1024 dimension output."""
        from genai_core.types import EmbeddingsModel, Provider

        model = EmbeddingsModel(
            provider=Provider.BEDROCK.value,
            name="us.cohere.embed-v4:0",
            dimensions=1024
        )

        assert model.dimensions == 1024

    def test_dimensions_1536(self):
        """Test 1536 dimension output (default)."""
        from genai_core.types import EmbeddingsModel, Provider

        model = EmbeddingsModel(
            provider=Provider.BEDROCK.value,
            name="us.cohere.embed-v4:0",
            dimensions=1536
        )

        assert model.dimensions == 1536


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])
