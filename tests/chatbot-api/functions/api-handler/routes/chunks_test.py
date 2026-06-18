"""
Tests for `src/lambda/chatbot-api/functions/api-handler/routes/chunks.py`.

Add the `src/lambda/chatbot-api/functions/api-handler` directory to `PYTHONPATH`, `sys.path`, or sources root if needed.
"""
from routes.chunks import list_chunking_strategies


def test_list_chunking_strategies(mocker):
    mock_strategies = [
        {
            "name": "recursive",
            "display_name": "recursive",
            "description": "Recursive chunking strategy",
            "parameters": {}
        }
    ]
    mocker.patch("genai_core.chunks.list_chunking_strategies", return_value=mock_strategies)

    result = list_chunking_strategies()
    assert result == mock_strategies
