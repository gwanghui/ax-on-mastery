from enum import Enum

class EvaluatorResponse(str, Enum):
    PRECISION_PRECISE = "precise"
    PRECISION_IMPRECISE = "imprecise"
    FAITHFULNESS_HALLUCINATED = "hallucinated"
    FAITHFULNESS_FACTUAL = "factual"
    RESPONSE_RELEVANCY_RELEVANT = "relevant"
    RESPONSE_RELEVANCY_IRRELEVANT = "irrelevant"
