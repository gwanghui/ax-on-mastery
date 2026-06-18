# 추가 모델 지원

[functions/request-handler/adapters/](./functions/request-handler/adapters/)에서 모델 어댑터의 예시를 찾을 수 있습니다.

1. [functions/request-handler/adapters/](./functions/request-handler/adapters/)에서 자신만의 어댑터를 생성하세요.

```python
import os

from langchain_community.chat_models import ChatOpenAI

from ..base import ModelAdapter
from ..registry import registry

# 1. 모델을 위한 자체 어댑터 작성
class GPTAdapter(ModelAdapter):
    def __init__(self, model_id, *args, **kwargs):
        self.model_id = model_id

        super().__init__(*args, **kwargs)

    # 2. 대상 모델을 기반으로 langchain LLM 정의
    def get_llm(self, model_kwargs={}):
        if not os.environ.get("OPENAI_API_KEY"):
            raise Exception("OPENAI_API_KEY must be set in the environment")

        return ChatOpenAI(model_name=self.model_id, temperature=0, **model_kwargs)

    # (선택사항) 3. 기본 프롬프트를 재정의해야 하는 경우, get_prompt와 get_qa_prompt 메서드를 재정의하세요.
    # get_qa_prompt는 RAG가 활성화된 경우에만 사용됩니다.
    # 그렇지 않은 경우 이를 제거하고 기본 어댑터의 get_prompt와 get_qa_prompts를 활용할 수 있습니다.
    # PromptTemplate를 반환해야 합니다
    def get_prompt(self):
        template = """다음은 인간과 AI 사이의 친근한 대화입니다. AI가 질문에 대한 답을 모르는 경우, 진실되게 모른다고 말합니다.

        현재 대화:
        {chat_history}

        질문: {input}"""
        input_variables = ["input", "chat_history"]
        prompt_template_args = {
            "chat_history": "{chat_history}",
            "input_variables": input_variables,
            "template": template,
        }
        prompt_template = PromptTemplate(**prompt_template_args)

        return prompt_template

    def get_qa_prompt(self):
        template = """다음 맥락을 사용하여 마지막의 질문에 답하세요. 답을 모르는 경우, 답을 만들려 하지 말고 모른다고만 말하세요.

        {context}

        질문: {question}
        도움이 되는 답변:"""
        qa_prompt_template = PromptTemplate(
            template=template, input_variables=["context", "question"]
        )

        return qa_prompt_template
    ...

# 4. 마지막으로, 선택 UI에서 오는 모델 ID와 일치하도록 어댑터를 등록하세요
# RegEx 표현식을 사용하면 정규식과 일치하는 다른 모델에 대해 동일한 어댑터를 사용할 수 있습니다.
# 예를 들어 `^openai*`는 `openai.gpt-4`와 같이 `openai`로 시작하는 모든 모델 ID와 일치합니다
registry.register(r"^openai*", GPTAdapter)
```

2. `__init__.py` 파일들이 어댑터가 올바르게 임포트되도록 업데이트되었는지 확인하세요.
   - 예시 모델 어댑터 [**init**.py](./functions/request-handler/adapters/openai/gpt.py)
   - 어댑터 [**init**.py](./functions/request-handler/adapters/__init__.py)

레지스트리 정규식이

```
registry.register(r"^openai*", GPTAdapter)
```

UI에서 보낸 모델 ID에서 [어댑터가 올바르게 선택](./functions/request-handler/index.py#L74)되도록 올바른지 확인하세요.
