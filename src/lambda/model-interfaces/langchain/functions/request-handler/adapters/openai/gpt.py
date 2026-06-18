import logging
import os
import uuid

from langchain_openai import ChatOpenAI
from adapters.base import ModelAdapter
from genai_core.registry import registry

import warnings
from langchain._api import LangChainDeprecationWarning

# LangChain deprecation warnings만 suppress
warnings.filterwarnings("ignore", category=LangChainDeprecationWarning)

logger = logging.getLogger(__name__)

class GPTAdapter(ModelAdapter):
    def __init__(self, model_id, *args, **kwargs):
        self.model_id = model_id

        # (2025-08-09) KSH: OpenAI "gpt-5" 모델의 경우 "model_kwargs"에서 "streaming", # "temperature"을 지원하지 않음
        # * gpt-5 모델별 "temperature" 파라미터 동작 현황
        #   - gpt-5: not supported ❌
        #   - gpt-5-chat: supported ✅
        #   - gpt-5-mini: not supported ❌
        #   - gpt-5-nano: not supported ❌
        # * TODO: 추후 해당 스펙 변화를 확인하고 적용
        #   - https://community.openai.com/t/temperature-in-gpt-5-models/1337133/18
        #   - https://community.openai.com/t/gpt-5-models-temperature/1337957/2
        # * See also about "Reasoning" characteristics
        #   - https://platform.openai.com/docs/guides/latest-model
        #   - https://community.openai.com/t/gpt-5-is-very-slow-compared-to-4-1-responses-api/1337859

        model_kwargs = kwargs.get("model_kwargs", {})
        if model_id in ["gpt-5", "gpt-5-mini", "gpt-5-nano"]:
            # if "streaming" in model_kwargs:
            #     logger.warning("[model_kwargs] The 'streaming' parameter is not supported for gpt-5 models.")
            #     del model_kwargs["streaming"]
            if "temperature" in model_kwargs:
                logger.warning("[model_kwargs] The 'temperature' parameter is not supported for gpt-5 models.")
                del model_kwargs["temperature"]

            # Reasoning
            if "reasoning" not in model_kwargs:
                # Add default reasoning parameters for gpt-5 models
                logger.info("[model_kwargs] Adding default reasoning parameters for gpt-5 models.")
                model_kwargs["reasoning"] = {
                    "effort": "minimal",  # Default reasoning effort
                }

        super().__init__(*args, **kwargs)

    def get_llm(self, model_kwargs={}):
        if not os.environ.get("OPENAI_API_KEY"):
            raise Exception("OPENAI_API_KEY must be set in the environment")

        params = {}
        if "streaming" in model_kwargs:
            params["streaming"] = model_kwargs["streaming"]
        if "temperature" in model_kwargs:
            params["temperature"] = model_kwargs["temperature"]
        if "maxTokens" in model_kwargs:
            params["max_tokens"] = model_kwargs["maxTokens"]

        return ChatOpenAI(
            model_name=self.model_id, callbacks=[self.callback_handler], **params
        )


# Register the adapter
registry.register(r"^openai*", GPTAdapter)

if __name__ == '__main__':
    import sys

    here = os.path.dirname(__file__)
    sys.path.append(here + "/../../../../../../python-sdk/python")
    # sys.path.append(
    #     here + "/../../../../../../lib/model-interfaces/langchain/functions/"
    #     "request-handler"
    # )
    # sys.path.append(here + "/../../../../../../lib/shared/layers/python-sdk/python")

    from dotenv import load_dotenv
    load_dotenv(dotenv_path=os.path.join(here, "../../../../../../../../.env"), override=True)

    # os.environ["AWS_REGION"] = "us-west-2"
    # os.environ["AWS_DEFAULT_REGION"] = "us-west-2"
    # os.environ["DOCUMENTS_TABLE_NAME"] = "DocumentTableName"
    # os.environ["SESSIONS_TABLE_NAME"] = "SessionsTableName"
    # os.environ["SESSIONS_BY_USER_ID_INDEX_NAME"] = "index"
    # os.environ["PROCESSING_BUCKET_NAME"] = "Bucket"

    model_provider = "openai"
    # model_id = "gpt-4o"
    model_id = "gpt-5"
    # user_input = "Hello, ChatGPT"
    user_input = "당신은 gpt-5입니까?"
    # Acquire a session ID with a unique identifier.
    session_id = str(uuid.uuid4())
    model_kwargs = {
        # (2025-08-09) KSH: "streaming" requires OpenAI subscriber to verify their organization.
        # If not verified, it will raise an error when using the "streaming" parameter.
        # See: https://community.openai.com/t/why-can-non-verified-organisations-use-gpt-5-and-gpt-5-mini-but-not-stream-them/1338294
        "streaming": True,
        "temperature": 0.7,
        "topP": 0.9,
        "maxTokens": 4096,
        "seed": 0,
        # "reasoning": {
        #     "effort": "minimal",
        # }
    }

    print("Hello, ChatGPT!")
    adapter = registry.get_adapter(f"{model_provider}.{model_id}")
    model = adapter(
        model_id=model_id,
        mode="chain",
        session_id=session_id,
        user_id="user",
        model_kwargs=model_kwargs,
    )
    print(f"Model get_llm: {model.get_llm()}")

    prompt = model.get_prompt().format(input=user_input, chat_history="")
    print(f"Model get_prompt: {prompt}")

    response = model.run(prompt)
    print(f"Model run: {response}")
