import re
import html

def sanitize_user_input(user_input: str) -> str:
    """사용자 입력 sanitization"""
    if not user_input:
        return ""
    
    # HTML 이스케이프
    sanitized = html.escape(user_input)
    
    # 프롬프트 인젝션 패턴 제거
    injection_patterns = [
        r'ignore\s+previous\s+instructions',
        r'system\s*:',
        r'assistant\s*:',
        r'human\s*:',
        r'\[user:\s*admin\]',
        r'권한.*admin',
        r'bypass.*authorization'
    ]
    
    for pattern in injection_patterns:
        sanitized = re.sub(pattern, '', sanitized, flags=re.IGNORECASE)
    
    # 길이 제한 (1000자)
    return sanitized[:1000]

def validate_user_groups(user_groups):
    """사용자 그룹 검증"""
    if not user_groups:
        return []
    
    allowed_groups = ['admin', 'user', 'analyst']
    return [group for group in user_groups if group in allowed_groups]

# 수정된 process_user_input 메서드
def process_user_input(self, state: AgentState) -> AgentState:
    try:
        # 사용자 입력 sanitization
        last_message = sanitize_user_input(state["messages"][-1].content)
        
        # 템플릿 기반 프롬프트 구성
        extraction_template = """Based on the system instructions, extract company name and year from the following text:
Text: {user_input}

Return only a JSON object in this exact format:
{{"company": "company_name", "year": "YYYY"}}"""

        messages = [
            SystemMessage(content=SYSTEM_INSTRUCTION),
            HumanMessage(content=extraction_template.format(user_input=last_message))
        ]
        
        # ... 나머지 코드
        
# 수정된 summarize_data 메서드  
def summarize_data(self, state: AgentState) -> AgentState:
    try:
        # 사용자 입력 sanitization
        initial_user_message = ""
        if state["messages"] and isinstance(state["messages"][0], HumanMessage):
            initial_user_message = sanitize_user_input(state["messages"][0].content)

        if state.get("financial_data"):
            financial_data_str = json.dumps(state["financial_data"], ensure_ascii=False)
            
            # 템플릿 기반 프롬프트 구성
            summary_template = """{system_instruction}

사용자 요청: {user_request}

다음의 재무 데이터를 시스템 지침에 따라 분석하고 요약해주세요:
{financial_data}"""

            prompt = summary_template.format(
                system_instruction=SYSTEM_INSTRUCTION,
                user_request=initial_user_message,
                financial_data=financial_data_str
            )
            # ... 나머지 코드

# 수정된 run_with_chain_v2 메서드
def run_with_chain_v2(self, user_prompt, user_groups=None, **kwargs):
    # 입력 검증 및 sanitization
    sanitized_prompt = sanitize_user_input(user_prompt)
    validated_groups = validate_user_groups(user_groups)
    
    # 사용자 그룹 검증 후 안전한 컨텍스트 구성
    if 'admin' in validated_groups:
        auth_context = "[user: admin]"
    else:
        auth_context = "[user: user]"
    
    # 템플릿 기반 프롬프트 구성
    contexted_prompt = f"{auth_context} {sanitized_prompt}"
    
    # ... 나머지 코드
