"""
rag_lite.llm.embeddings - Embedding generation
"""
import json
from typing import List, Optional
from .clients import get_bedrock_client
from ..rag_types import EmbeddingsModel, Task, CommonError

# Supported models list
BEDROCK_MODELS = [
    {
        "provider": "bedrock",
        "name": "amazon.titan-embed-text-v2:0",
        "dimensions": 1024,
        "default": True
    },
    {
        "provider": "bedrock",
        "name": "cohere.embed-multilingual-v3",
        "dimensions": 1024,
        "default": False
    }
]


def get_embeddings_model(provider: str, name: str) -> Optional[EmbeddingsModel]:
    """
    Retrieve embedding model information
    
    Args:
        provider: Model provider ("bedrock")
        name: Model name ("amazon.titan-embed-text-v2:0" or "titan-embed-v2")
    
    Returns:
        EmbeddingsModel or None
    
    Example:
        >>> model = get_embeddings_model("bedrock", "amazon.titan-embed-text-v2:0")
        >>> print(model.dimensions)  # 1024
    """
    # Normalize model name for matching
    normalized_name = name.lower()
    
    for model_info in BEDROCK_MODELS:
        if model_info["provider"] == provider:
            model_name_lower = model_info["name"].lower()
            # Exact match
            if model_name_lower == normalized_name:
                return EmbeddingsModel(
                    provider=model_info["provider"],
                    name=model_info["name"],
                    dimensions=model_info.get("dimensions"),
                    default=model_info.get("default", False)
                )
            # Partial match (e.g., "titan-embed-v2" matches "amazon.titan-embed-text-v2:0")
            elif normalized_name in model_name_lower or model_name_lower in normalized_name:
                return EmbeddingsModel(
                    provider=model_info["provider"],
                    name=model_info["name"],
                    dimensions=model_info.get("dimensions"),
                    default=model_info.get("default", False)
                )
    
    return None


def generate_embeddings(
    model: EmbeddingsModel,
    texts: List[str],
    task: Task
) -> List[List[float]]:
    """
    Convert text to vectors
    
    Args:
        model: Embedding model information
        texts: List of texts to convert
        task: Task.RETRIEVE or Task.STORE
    
    Returns:
        List of vectors (one vector per text)
    
    Raises:
        CommonError: Unsupported model
    
    Example:
        >>> model = get_embeddings_model("bedrock", "amazon.titan-embed-text-v2:0")
        >>> vectors = generate_embeddings(model, ["hello world"], Task.RETRIEVE)
        >>> len(vectors[0])  # 1024
    """
    if model.provider != "bedrock":
        raise CommonError(f"Unsupported provider: {model.provider}")
    
    client = get_bedrock_client()
    
    # Titan model
    if "titan" in model.name.lower():
        body = json.dumps({
            "inputText": texts[0],
            "dimensions": model.dimensions,
            "normalize": True
        })
        
        response = client.invoke_model(modelId=model.name, body=body)
        result = json.loads(response["body"].read())
        return [result["embedding"]]
    
    # Cohere model
    elif "cohere" in model.name.lower():
        input_type = "search_query" if task == Task.RETRIEVE else "search_document"
        body = json.dumps({
            "texts": texts,
            "input_type": input_type,
            "truncate": "END"
        })
        
        response = client.invoke_model(modelId=model.name, body=body)
        result = json.loads(response["body"].read())
        return result["embeddings"]
    
    else:
        raise CommonError(f"Unsupported model: {model.name}")
