import os
os.environ["SUPPRESS_TRACE_BACK"] = "true"
import warnings
warnings.filterwarnings('ignore')
warnings.filterwarnings('ignore',
                        message='.*langchain.*',
                        category=DeprecationWarning)
warnings.filterwarnings('ignore', message='Importing chat models from langchain is deprecated.')
import logging
import sys
import argparse
from ragas_utils import QuestionAnswerGenerator
from ragas_utils import DocumentEvaluator

here = os.path.dirname(__file__)

import dotenv
dotenv.load_dotenv(dotenv_path=here + "/../../.env")

sys.path.append(here + "/../../src/lambda/python-sdk/python")
sys.path.append(here + "/../../src/lambda/model-interfaces/langchain/functions/request-handler")
sys.path.append(here + "/../../book/notebooks")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def print_all_environment_variables():
    # Print all the environment variables with sorted keys
    for key in sorted(os.environ.keys()):
        print(f"{key}: {os.environ[key]}")

def perform_ragas(workspace_id: str):
    question_model_id = os.environ.get("AXOM_DAY4_RAGAS_QUESTION_MODEL_ID", "us.anthropic.claude-3-7-sonnet-20250219-v1:0")
    reference_model = os.environ.get("AXOM_DAY4_RAGAS_REFERENCE_MODEL", "gpt-4o")

    logger.info(f"RAGAS 질문 생성 모델: {question_model_id}")
    logger.info(f"RAGAS 참조 답변 모델: {reference_model}")

    # QuestionAnswerGenerator 초기화
    qa_generator = QuestionAnswerGenerator(
        # (2025-10-25) KSH: Reflect Anthropic model's resell policy change by switching over Haiku model to Sonnet 3.5 V2.
        # (2026-4-15) LIS: Reflect Anthropic model's resell policy change by switching over Haiku model to Sonnet 3.7 V1.
        # Console message: Access to this model is not available for channel program accounts. Reach out to your AWS Solution Provider or AWS Distributor for more information.
        question_model_id=question_model_id,

        question_model_kwargs={
            "temperature": 0.5,
            "top_p": 0.9,
            "max_tokens": 2048
        },
        reference_model_kwargs={
            "temperature": 0.3,
            "max_tokens": 2048,
            "model": reference_model,
            "max_retries": 3
        },
        max_workers=3
    )

    # DocumentEvaluator 초기화
    evaluator = DocumentEvaluator(
        workspace_id=workspace_id,
        qa_generator=qa_generator,
        num_questions=2,
        use_chunks=True,
        max_chunks=10
    )
    results = evaluator.evaluate_documents()
    # 결과 출력
    evaluator.print_evaluation_results(results)

if __name__ == "__main__":
    print_all_environment_variables()

    parser = argparse.ArgumentParser(description='RAGAS 실행 스크립트')
    parser.add_argument('-w', '--workspace_id',
                        type=str,
                        required=True,
                        help='워크스페이스 ID')

    args = parser.parse_args()

    perform_ragas(workspace_id=args.workspace_id)
