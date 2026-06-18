import json
import os
import random
import time
from typing import List, Optional

import botocore
import numpy as np
from aws_lambda_powertools import Logger

import genai_core.clients
import genai_core.parameters
from genai_core.types import EmbeddingsModel, CommonError, Provider, Task

SAGEMAKER_RAG_MODELS_ENDPOINT = os.environ.get("SAGEMAKER_RAG_MODELS_ENDPOINT")
logger = Logger()


def extract_provider_from_model_name(model_name: str) -> str:
    """
    Extract the actual provider from a model name, handling inference profiles.

    Inference Profile format: {region}.{provider}.{model}:{version}
    Examples:
    - us.cohere.embed-v4:0 -> cohere
    - global.cohere.embed-v4:0 -> cohere

    Regular model format: {provider}.{model}:{version}
    Examples:
    - cohere.embed-multilingual-v3 -> cohere
    - amazon.titan-embed-text-v2:0 -> amazon

    Args:
        model_name: The model name or inference profile ID

    Returns:
        The provider name (e.g., "cohere", "amazon", "openai")
    """
    parts = model_name.split(".")

    # Check if this is an inference profile (region.provider.model:version)
    if len(parts) >= 3:
        # Inference profiles start with region identifiers
        region_prefixes = ["us", "global", "eu", "ap", "sa", "ca", "af", "me"]
        if parts[0] in region_prefixes:
            return parts[1]  # Return the provider part

    # Regular model format (provider.model:version)
    return parts[0]


def get_model_token_limit(model_name: str) -> int:
    """
    Get the token limit for a given embedding model.

    Args:
        model_name: The model name or inference profile ID

    Returns:
        The maximum token limit for the model
    """
    # Extract provider from model name, handling inference profiles
    model_provider = extract_provider_from_model_name(model_name)

    # https://docs.aws.amazon.com/bedrock/latest/userguide/titan-embedding-models.html
    # https://learn.microsoft.com/en-us/azure/ai-foundry/openai/how-to/embeddings
    # https://docs.cohere.com/v2/docs/cohere-embed
    PROVIDER_TOKEN_LIMITS = {
        Provider.AMAZON.value: 8192,  # Amazon Titan models
        Provider.COHERE.value: 512,  # Cohere legacy models (e.g., embed-multilingual-v3)
        Provider.OPENAI.value: 8191,  # OpenAI models
        "default": 2500,  # Default fallback (2500 * 4 = 10000)
    }

    # Special handling for Cohere Embed v4 which supports 128k tokens
    # https://docs.cohere.com/v2/docs/cohere-embed
    if model_provider == Provider.COHERE.value and "embed-v4" in model_name:
        return 128000

    return PROVIDER_TOKEN_LIMITS.get(model_provider, PROVIDER_TOKEN_LIMITS["default"])


def generate_embeddings(
    model: EmbeddingsModel, input: List[str], task: str = "store", batch_size: int = 50
) -> List[List[float]]:
    try:
        # Get model-specific token limit
        token_limit = get_model_token_limit(model.name)
        char_limit = min(token_limit * 4, 10000)  # Use existing 10000 char limit as max

        # Chunk inputs and track mapping
        chunked_input = []
        chunk_mapping = []
        current_idx = 0

        for text in input:
            # Split text into chunks if it exceeds the limit
            if len(text) <= char_limit:
                chunks = [text]
            else:
                chunks = [
                    text[i : i + char_limit] for i in range(0, len(text), char_limit)
                ]

            # Track which chunks belong to which original input using a chunk map
            chunk_indices = list(range(current_idx, current_idx + len(chunks)))
            chunk_mapping.append(chunk_indices)
            current_idx += len(chunks)

            chunked_input.extend(chunks)

        ret_value = []
        batch_split = [
            chunked_input[i : i + batch_size]
            for i in range(0, len(chunked_input), batch_size)
        ]

        for batch in batch_split:
            if model.provider == Provider.OPENAI.value:
                ret_value.extend(_generate_embeddings_openai(model, batch))
            elif model.provider == Provider.BEDROCK.value:
                ret_value.extend(_generate_embeddings_bedrock(model, batch, task))
            elif model.provider == Provider.SAGEMAKER.value:
                ret_value.extend(_generate_embeddings_sagemaker(model, batch))
            else:
                raise CommonError(f"Unknown provider: {model.provider}")

        # Combine embeddings from the same original input
        final_embeddings = []
        for chunks_idx in chunk_mapping:
            if len(chunks_idx) == 1:
                final_embeddings.append(ret_value[chunks_idx[0]])
            else:
                # Average the embeddings
                chunk_embeddings = [ret_value[idx] for idx in chunks_idx]
                avg_embedding = [
                    sum(values) / len(values) for values in zip(*chunk_embeddings)
                ]
                final_embeddings.append(avg_embedding)

        return final_embeddings
    except Exception as e:
        import traceback
        logger.error(f"Error in generate_embeddings: {str(e)}")
        logger.error(traceback.format_exc())
        raise CommonError(f"Failed to generate embeddings: {str(e)}")


def get_embeddings_models():
    config = genai_core.parameters.get_config()
    models = config["rag"]["embeddingsModels"]

    if not SAGEMAKER_RAG_MODELS_ENDPOINT:
        models = list(filter(lambda x: x["provider"] != "sagemaker", models))

    return models


def get_embeddings_model(provider: Provider, name: str) -> Optional[EmbeddingsModel]:
    config = genai_core.parameters.get_config()
    models = config["rag"]["embeddingsModels"]

    for model in models:
        if model["provider"] == provider and model["name"] == name:
            return EmbeddingsModel(**model)

    return None


def _generate_embeddings_openai(model: EmbeddingsModel, input: List[str]):
    openai = genai_core.clients.get_openai_client()

    if not openai:
        raise CommonError("OpenAI API is not available. Please set OPENAI_API_KEY.")

    try:
        response = openai.embeddings.create(input=input, model=model.name)
    except openai.AuthenticationError as e:
        raise CommonError(f'Authentication Error in OpenAI. {e.message if hasattr(e, "message") else e}')

    ret_value = list(map(lambda x: x.embedding, response.data))

    return ret_value


def _generate_embeddings_bedrock(model: EmbeddingsModel, input: List[str], task: Task):
    bedrock = genai_core.clients.get_bedrock_client()

    if not bedrock:
        raise CommonError("Bedrock is not enabled.")

    try:
        # Extract provider, handling inference profiles
        model_provider = extract_provider_from_model_name(model.name)

        if model_provider == Provider.AMAZON.value:
            return _generate_embeddings_amazon(model, input, bedrock)
        elif model_provider == Provider.COHERE.value:
            return _generate_embeddings_cohere(model, input, task, bedrock)
        else:
            raise CommonError(f'Unknown embeddings provider "{model_provider}"')
    except bedrock.exceptions.AccessDeniedException:
        model_name = model.name
        region_name = bedrock.meta.region_name if hasattr(bedrock.meta, 'region_name') else bedrock._client_config.region_name
        raise CommonError(f'Access denied in Bedrock. You may not have access to model "{model_name}" in region "{region_name}".')


def _generate_embeddings_amazon(model: EmbeddingsModel, input: List[str], bedrock):
    ret_value = []
    for value in input:
        body = json.dumps({"inputText": value})
        response = bedrock.invoke_model(
            body=body,
            modelId=model.name,
            accept="application/json",
            contentType="application/json",
        )
        response_body = json.loads(response.get("body").read())
        embedding = response_body.get("embedding")

        ret_value.append(embedding)

    ret_value = np.array(ret_value)
    ret_value = ret_value / np.linalg.norm(ret_value, axis=1, keepdims=True)
    ret_value = ret_value.tolist()
    return ret_value


def _generate_embeddings_cohere(
    model: EmbeddingsModel, input: List[str], task: Task, bedrock
):
    input_type = (
        Task.SEARCH_QUERY.value if task == Task.RETRIEVE else Task.SEARCH_DOCUMENT.value
    )

    # Prepare request body
    body_dict = {
        "texts": input,
        "input_type": input_type
    }

    # Add output_dimension if specified (Cohere Embed v4 Matryoshka embeddings)
    # Supported dimensions: 256, 512, 1024, 1536 (default)
    if hasattr(model, 'dimensions') and model.dimensions and model.dimensions != 1536:
        if model.dimensions in [256, 512, 1024, 1536]:
            body_dict["output_dimension"] = model.dimensions
        else:
            logger.warning(f"Invalid dimensions {model.dimensions} for Cohere model. Supported: 256, 512, 1024, 1536. Using default.")

    body = json.dumps(body_dict)
    # body = json.dumps({"texts": ["이 상품의 특징은?"], "input_type": input_type})
    response = bedrock.invoke_model(
        body=body,
        modelId=model.name,
        accept="application/json",
        contentType="application/json",
    )
    response_body = json.loads(response.get("body").read())
    embeddings_data = response_body.get("embeddings")

    # Handle Cohere Embed v4 response format (embeddings_by_type)
    # v4 returns: {"embeddings": {"float": [[...]], ...}, "response_type": "embeddings_by_type"}
    # Legacy returns: {"embeddings": [[...]]}
    if isinstance(embeddings_data, dict):
        # New format with embedding types - use float embeddings
        if "float" in embeddings_data:
            embeddings = embeddings_data["float"]
        else:
            # Fallback to first available type
            first_type = list(embeddings_data.keys())[0]
            embeddings = embeddings_data[first_type]
            logger.warning(f"Using embedding type '{first_type}' instead of 'float' for model {model.name}")
    else:
        # Legacy format (list of embeddings)
        embeddings = embeddings_data

    return embeddings


def _generate_embeddings_sagemaker(model: EmbeddingsModel, input: List[str]):
    client = genai_core.clients.get_sagemaker_client()

    max_retries = 5
    for attempt in range(max_retries):
        try:
            response = client.invoke_endpoint(
                EndpointName=SAGEMAKER_RAG_MODELS_ENDPOINT,
                ContentType="application/json",
                Body=json.dumps(
                    {"type": "embeddings", "model": model.name, "input": input}
                ),
            )

            ret_value = json.loads(response["Body"].read().decode())

            return ret_value
        except botocore.exceptions.ClientError as error:
            # Check if the error is due to a 500 server error
            error_code = error.response.get("Error", {}).get("Code")
            if (
                error_code == "ServiceUnavailableException"
                or error_code == "InternalServerError"
            ):
                logger.info(f"Attempt {attempt + 1} failed with a 500 error.")
                time.sleep(
                    random.uniform(
                        0.3, 1.5
                    )  # nosec B311 Random value not used for cyptographic purposes
                )
                continue
            else:
                # If the exception was due to another reason, raise it.
                raise error
