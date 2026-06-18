import os
import json
import genai_core.types
import genai_core.clients
import genai_core.parameters
from typing import List, Optional


SAGEMAKER_RAG_MODELS_ENDPOINT = os.environ.get("SAGEMAKER_RAG_MODELS_ENDPOINT")


def rank_passages(
    model: genai_core.types.CrossEncoderModel, input: str, passages: List[str]
):
    input = input[:10000]
    passages = passages[:1000]
    passages = list(map(lambda x: x[:10000], passages))

    if model.provider == "sagemaker":
        return _rank_passages_sagemaker(model, input, passages)

    raise genai_core.typesCommonError("Unknown provider")


def get_cross_encoder_models():
    config = genai_core.parameters.get_config()
    models = config["rag"]["crossEncoderModels"]

    # (2025-03-13) KSH: Re-read the environment variable.
    sagemaker_rag_models_endpoint = SAGEMAKER_RAG_MODELS_ENDPOINT
    if sagemaker_rag_models_endpoint is None:
        sagemaker_rag_models_endpoint = os.environ.get("SAGEMAKER_RAG_MODELS_ENDPOINT")
    if not sagemaker_rag_models_endpoint:
        models = list(filter(lambda x: x["provider"] != "sagemaker", models))

    return models


def get_cross_encoder_model(
    provider: str, name: str
) -> Optional[genai_core.types.CrossEncoderModel]:
    config = genai_core.parameters.get_config()
    models = config["rag"]["crossEncoderModels"]

    for model in models:
        if model["provider"] == provider and model["name"] == name:
            return genai_core.types.CrossEncoderModel(**model)

    return None


def _rank_passages_sagemaker(
    model: genai_core.types.CrossEncoderModel, input: str, passages: List[str]
):
    client = genai_core.clients.get_sagemaker_client()

    # TODO: For ko-reranker.
    # payload = json.dumps(
    #     {
    #         "inputs": [
    #             {"text": "나는 너를 싫어해", "text_pair": "나는 너를 사랑해"},
    #             {"text": "나는 너를 좋아해", "text_pair": "너에 대한 나의 감정은 사랑 일 수도 있어"}
    #         ]
    #     }
    # )

    # (2025-03-13) KSH: Re-read the environment variable.
    sagemaker_rag_models_endpoint = SAGEMAKER_RAG_MODELS_ENDPOINT
    if sagemaker_rag_models_endpoint is None:
        sagemaker_rag_models_endpoint = os.environ.get("SAGEMAKER_RAG_MODELS_ENDPOINT")
    response = client.invoke_endpoint(
        EndpointName=sagemaker_rag_models_endpoint,
        ContentType="application/json",
        Body=json.dumps(
            {
                "type": "cross-encoder",
                "model": model.name,
                "input": input,
                "passages": passages,
            }
        ),
    )

    ret_value = json.loads(response["Body"].read().decode())

    return ret_value

if __name__ == "__main__":
    models = get_cross_encoder_models()
    print(models)
    model_names = list(map(lambda x: x["name"], models))
    source_passage = "뉴진스는 몇 년도에 데뷔했나요?"
    target_passages = [
        "안녕하세요?",
        "뉴진스의 데뷔 연도는 2022년입니다.",
        "2022년에는 뉴진스, 르세라핌, 엔믹스가 데뷔했습니다.",
        "뉴진스는 2022년에 데뷔하여 Hype boy 등 여러 노래를 발표했습니다."
    ]
    [print(f"Result: {model_name} -> {rank_passages(get_cross_encoder_model('sagemaker', model_name), source_passage, target_passages)}") for model_name in model_names]
