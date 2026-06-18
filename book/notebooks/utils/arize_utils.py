# Phoenix 실행
import phoenix as px
from openinference.instrumentation.langchain import LangChainInstrumentor
from phoenix.otel import register

# Phoenix 초기화 및 시작
# 사용법:
# session, trace_provider = start_phoenix()
def start_phoenix(project_name="default"):
    """Phoenix 초기화 및 시작 함수"""
    import phoenix as px
    from openinference.instrumentation.langchain import LangChainInstrumentor
    from phoenix.otel import register
    
    session = px.launch_app()
    trace_provider = register(endpoint="http://localhost:4317", project_name=project_name)
    LangChainInstrumentor().instrument(trace_provider=trace_provider)
    
    return session, trace_provider

# Phoenix 종료
# 🚨 (주의) 모든 데이터가 초기화됩니다.
# 사용법:
# stop_phoenix()  # 기본 사용
# stop_phoenix(session)  # session 객체와 함께 사용
def stop_phoenix(session=None):
    """
    Phoenix 종료 함수
    
    Args:
        session: Phoenix session 객체 (선택사항)
    """
    import phoenix as px
    
    try:
        # session이 제공된 경우 해당 변수 정리
        if session is not None:
            del session
            
        # Phoenix 앱 종료
        px.close_app()
        print("Phoenix 앱이 성공적으로 종료되었습니다.")
        
    except Exception as e:
        print(f"Phoenix 종료 중 오류 발생: {e}")
