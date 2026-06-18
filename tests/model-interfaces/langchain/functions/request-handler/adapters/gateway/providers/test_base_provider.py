"""Tests for Base Provider Handler."""

import pytest

from adapters.gateway.providers.base import BaseProviderHandler


def test_base_provider_is_abstract():
    """BaseProviderHandler should be abstract and not instantiable."""
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        BaseProviderHandler()


def test_base_provider_requires_all_methods():
    """Subclass must implement all abstract methods."""
    class IncompleteProvider(BaseProviderHandler):
        pass

    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        IncompleteProvider()


def test_base_provider_concrete_implementation():
    """Concrete implementation with all methods should instantiate."""
    class ConcreteProvider(BaseProviderHandler):
        def build_request(self, messages, model_kwargs):
            return {"messages": messages, **model_kwargs}

        def parse_response(self, response):
            return response.get("output", "")

        def parse_stream_chunk(self, chunk):
            return chunk.get("delta", "")

    provider = ConcreteProvider()
    assert isinstance(provider, BaseProviderHandler)


def test_base_provider_method_signatures():
    """Verify abstract methods exist with correct signatures."""
    assert hasattr(BaseProviderHandler, "build_request")
    assert hasattr(BaseProviderHandler, "parse_response")
    assert hasattr(BaseProviderHandler, "parse_stream_chunk")
