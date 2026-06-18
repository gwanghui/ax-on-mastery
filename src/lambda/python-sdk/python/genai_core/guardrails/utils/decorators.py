"""
Utility decorators for guardrails
"""
import functools
import time
import logging
from typing import Callable, Any

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def async_timer(func: Callable) -> Callable:
    """비동기 함수의 실행 시간을 측정하고 로깅하는 데코레이터"""
    @functools.wraps(func)
    async def wrapper(*args, **kwargs) -> Any:
        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            execution_time = time.time() - start_time

            policy_name = args[0].get_policy_name() if args and hasattr(args[0], 'get_policy_name') else func.__name__
            logger.info(f"[{policy_name}] {func.__name__} 실행 완료: {execution_time:.3f}초")
            return result
        except Exception as e:
            execution_time = time.time() - start_time
            policy_name = args[0].get_policy_name() if args and hasattr(args[0], 'get_policy_name') else func.__name__
            logger.error(f"[{policy_name}] {func.__name__} 실행 실패: {execution_time:.3f}초, 오류: {str(e)}")
            raise
    return wrapper
