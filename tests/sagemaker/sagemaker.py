import boto3
import json

# Initialize a session using Amazon SageMaker
session = boto3.Session()

# Create a SageMaker runtime client
sagemaker_runtime = session.client('sagemaker-runtime')

# Define the endpoint name and payload
endpoint_name = "your-endpoint-name"
payload = {
    "type": "cross-encoder",
    "model": "your-model-name",
    "input": "your-input",
    "passages": ["passage1", "passage2"]
}

# Invoke the endpoint
response = sagemaker_runtime.invoke_endpoint(
    EndpointName=endpoint_name,
    ContentType="application/json",
    Body=json.dumps(payload)
)

# Read the response
result = json.loads(response['Body'].read().decode())
print(result)
