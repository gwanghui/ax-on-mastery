import logging

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# ThrottlingException 클래스 정의
class ThrottlingException(Exception):
    pass

def log_after_retry(retry_state):
    """재시도 후 로깅"""
    if retry_state.attempt_number > 1:  # 첫 시도가 아닌 경우에만
        logger.info(f"Completed retry attempt {retry_state.attempt_number}")
