import boto3
import json
import uuid

client = boto3.client('bedrock-agentcore', region_name='us-west-2')
payload = json.dumps({
    "userGroups": ["admin"],
    "data": {
        "text": "우리은행의 2024년 재무 정보를 알려줘."
    }
})

response = client.invoke_agent_runtime(
    agentRuntimeArn='arn:aws:bedrock-agentcore:us-west-2:058384207838:runtime/opendart_agent-bNqyFW5D5X',
    runtimeSessionId=str(uuid.uuid4()), # Must be 33+ char. Every new SessionId will create a new MicroVM
    payload=payload,
    # qualifier="<Replace with your Endpoint>" # This is Optional. When the field is not provided, Runtime will use DEFAULT endpoint
)
response_body = response['response'].read()
response_data = json.loads(response_body)
print("Agent Response:", response_data)