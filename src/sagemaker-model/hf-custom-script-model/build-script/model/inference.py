import os
import torch
import logging
import torch.nn.functional as F
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# (2025-04-24) Sanghyoun Kim: Marking the changes to reduec the number of models - Just retain "cross-encoder/Dongjin-kr/ko-reranker"
# * Sentence transformers models before removing.
#   - "sentence-transformers/all-MiniLM-L6-v2",
# * Cross-encoder models before removing.
#   - "cross-encoder/ms-marco-MiniLM-L12-v2",
#   - "Dongjin-kr/ko-reranker",
# " - BAAI/bge-reranker-v2-m3"
"""
{
    "type": "embeddings",
    "model": "intfloat/multilingual-e5-large",
    "input": "I love Berlin",
}

{
    "type": "cross-encoder",
    "model": "cross-encoder/ms-marco-MiniLM-L12-v2",
    "input": "I love Berlin",
    "passages": ["I love Paris", "I love London"]
}

"""

embeddings_models = [
    "sentence-transformers/all-MiniLM-L6-v2"
]

# (2025-02-28) Sanghyoun Kim: Add more cross-encoder models
# (2025-04-24) Sanghyyou Kim: Unnecessary models removed
cross_encoder_models = [
    "cross-encoder/ms-marco-MiniLM-L12-v2",
    "Dongjin-kr/ko-reranker"
]


def process_model_list(model_list):
    return list(map(lambda x: x.split("/")[-1], model_list))


def mean_pooling(model_output, attention_mask):
    """Mean Pooling - Take attention mask into account for correct averaging"""
    # First element of model_output contains all token embeddings
    token_embeddings = model_output[0]
    input_mask_expanded = (
        attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    )
    return torch.sum(token_embeddings * input_mask_expanded, 1) / torch.clamp(
        input_mask_expanded.sum(1), min=1e-9
    )


def model_fn(model_dir, context=None):
    logger.info("model_fn")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    config = {}
    for model_id in process_model_list(embeddings_models):
        embeddings_model_dir = f"{model_dir}/{model_id}"
        embeddings_tokenizer = AutoTokenizer.from_pretrained(embeddings_model_dir)
        embeddings_model = AutoModel.from_pretrained(embeddings_model_dir)
        embeddings_model.eval()
        embeddings_model.to(device)

        model_config = {
            "model": embeddings_model,
            "tokenizer": embeddings_tokenizer,
        }

        config[model_id] = model_config

    for model_id in process_model_list(cross_encoder_models):
        cross_encoder_model_dir = os.path.join(model_dir, model_id)
        cross_encoder_model = AutoModelForSequenceClassification.from_pretrained(
            cross_encoder_model_dir
        )
        cross_encoder_tokenizer = AutoTokenizer.from_pretrained(cross_encoder_model_dir)

        cross_encoder_model.eval()
        cross_encoder_model.to(device)

        model_config = {
            "model": cross_encoder_model,
            "tokenizer": cross_encoder_tokenizer,
        }

        config[model_id] = model_config

    return config


def predict_fn(input_object, config, context=None):
    logger.info("predict_fn")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    current_model_id = input_object["model"].split("/")[-1]
    current_model_config = config.get(current_model_id)
    if not current_model_config:
        raise ValueError(f"Model {current_model_id} not found")

    current_model = current_model_config["model"]
    current_tokenizer = current_model_config["tokenizer"]

    if input_object["type"] == "embeddings":
        current_input = input_object["input"]
        if current_model_id == "multilingual-e5-large":
            if isinstance(current_input, list):
                current_input = list(map(lambda val: "query: " + val, current_input))
            else:
                current_input = "query: " + current_input

        with torch.inference_mode():
            encoded_input = current_tokenizer(
                current_input,
                padding=True,
                truncation=True,
                return_tensors="pt",
            )

            encoded_input = encoded_input.to(device)
            model_output = current_model(**encoded_input)

            input_embeddings = mean_pooling(
                model_output, encoded_input["attention_mask"]
            )

            input_embeddings = F.normalize(input_embeddings, p=2, dim=1)
            response = input_embeddings.cpu().numpy()
            ret_value = response.tolist()

            return ret_value
    elif input_object["type"] == "cross-encoder":
        current_input = input_object["input"]
        passages = input_object["passages"]
        data = [[current_input, passage] for passage in passages]

        with torch.inference_mode():
            features = current_tokenizer(
                data, padding=True, truncation=True, return_tensors="pt"
            )
            features = features.to(device)

            # (2025-03-22) KSH 수정 전: Raw Score (마이너스 값 포함)를 Softmax 정규화
            # scores = current_model(**features).logits.cpu().numpy()
            # ret_value = list(
            #     map(
            #         lambda val: val[-1] if isinstance(val, list) else val,
            #         scores.tolist(),
            #     )
            # )

            # (2025-03-22) KSH 수정 후: Raw Score (마이너스 값 포함)를 Softmax 정규화
            logits = current_model(**features).logits.cpu().numpy()

            # Dongjin-kr/ko-reranker 모델이면 softmax로 정규화
            if current_model_id == "ko-reranker":
                # scores = F.softmax(torch.tensor(logits), dim=0).numpy()
                # ret_value = scores[:, -1].tolist()  # 마지막 차원을 score로 사용
                # GPU에서 계산 후 CPU로 이동
                scores = F.softmax(torch.tensor(logits, device=device), dim=0)
                ret_value = scores.detach().cpu().numpy()[:, -1].tolist()
            else:
                # 일반적인 경우
                ret_value = list(
                    map(
                        lambda val: val[-1] if isinstance(val, list) else val,
                        logits.tolist(),
                    )
                )
            return ret_value
    return []
