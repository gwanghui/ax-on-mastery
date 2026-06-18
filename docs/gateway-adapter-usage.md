# Gateway Adapter Usage Guide

## Overview

The Gateway Adapter routes LLM requests through Bifrost Gateway for centralized governance, monitoring, and cost management.

## Model ID Format

Gateway models use the format: `gateway.{provider}.{model_id}`

Examples:
- `gateway.bedrock.claude-3-sonnet-20240229`
- `gateway.bedrock.anthropic.claude-3-5-sonnet-20241022-v2:0`
- `gateway.openai.gpt-4`
- `gateway.openai.gpt-3.5-turbo`

## Configuration

### Prerequisites

1. **Bifrost Gateway deployed** with accessible ALB endpoint
2. **SSM Parameter** `/axonmastery/bifrost/gateway-url` set to Bifrost endpoint
3. **Secrets Manager** secret `API_KEYS_SECRETS_ARN` contains `BIFROST_API_KEY`

### Model Visibility in Chat Playground

When `BIFROST_API_KEY` is configured in Secrets Manager, Gateway models automatically appear in the Chat Playground's model list (similar to how OpenAI models appear when `OPENAI_API_KEY` is set).

Available Gateway models include:
- **Bedrock Claude models**: Sonnet 4.5, Opus 4.6, Haiku 4.5
- **Bedrock Nova models**: Pro, Lite
- **OpenAI models**: GPT-4, GPT-4 Turbo, GPT-3.5 Turbo

All models use the `gateway.{provider}.{model_id}` format and support both streaming and RAG integration.

### Configuration Priority

The Gateway adapter loads configuration in the following order:

1. **Environment Variables** (highest priority)
   - `BIFROST_GATEWAY_URL`
   - `BIFROST_API_KEY`

2. **AWS Services** (runtime lookup if env vars not set)
   - Gateway URL: SSM Parameter `/axonmastery/bifrost/gateway-url`
   - API Key: Secrets Manager secret (from `API_KEYS_SECRETS_ARN`)

This design allows:
- ✅ **Zero downtime**: Deploy Lambda first, then Bifrost - no redeployment needed
- ✅ **Dynamic updates**: Change Bifrost endpoint without Lambda redeployment
- ✅ **Local testing**: Override with environment variables

### Setup Steps

1. **Deploy main stack** (Gateway adapter included):
   ```bash
   npm run build
   npm run deploy
   ```
   ℹ️ At this point, Gateway adapter is deployed but inactive (Bifrost not yet available)

2. **Deploy Bifrost Gateway**:
   ```bash
   # Bifrost deploys and automatically creates SSM Parameter
   # /axonmastery/bifrost/gateway-url = http://alb-endpoint
   ```
   ℹ️ SSM Parameter is automatically created by Bifrost CDK stack

3. **Set API key in Secrets Manager**:
   ```bash
   SECRET_ARN=$(aws cloudformation describe-stacks \
     --stack-name AxOnMasteryStack \
     --query 'Stacks[0].Outputs[?OutputKey==`ApiKeySecretsArn`].OutputValue' \
     --output text)

   aws secretsmanager update-secret \
     --secret-id $SECRET_ARN \
     --secret-string '{
       "OPENAI_API_KEY": "sk-existing-key",
       "BIFROST_API_KEY": "your-bifrost-api-key"
     }'
   ```

4. **Verify configuration**:
   ```bash
   # Check SSM Parameter
   aws ssm get-parameter --name /axonmastery/bifrost/gateway-url

   # Check Secrets Manager
   aws secretsmanager get-secret-value --secret-id $SECRET_ARN
   ```

5. **Test Gateway adapter** (no redeployment needed!):
   - Gateway adapter will automatically load config from SSM/Secrets Manager
   - Next Lambda invocation will use Bifrost Gateway

## Usage Examples

### Python (Direct Adapter Usage)

```python
from adapters.gateway.adapter import GatewayAdapter

# Initialize adapter
adapter = GatewayAdapter(
    model_id="gateway.bedrock.claude-3-sonnet-20240229",
    mode="chain",
    session_id="session-123",
    user_id="user-456",
    model_kwargs={"temperature": 0.7, "max_tokens": 1000}
)

# Run with simple prompt
response = adapter.run(
    prompt="Hello, how are you?",
    user_groups=["admin"]
)

print(response["content"])
```

### With RAG Workspace

```python
response = adapter.run(
    prompt="What does the document say about API limits?",
    workspace_id="workspace-abc",
    user_groups=["admin"]
)

# Response includes retrieved documents
print(response["metadata"]["documents"])
```

### Streaming

```python
adapter = GatewayAdapter(
    model_id="gateway.openai.gpt-4",
    mode="chain",
    session_id="session-123",
    user_id="user-456",
    model_kwargs={"streaming": True}
)

# Chunks will be sent via WebSocket callback
response = adapter.run(
    prompt="Write a short story",
    user_groups=["admin"]
)
```

## Supported Features

- ✅ Streaming and non-streaming responses
- ✅ RAG workspace integration
- ✅ Conversation history (DynamoDB)
- ✅ Guardrails (Bedrock and Internal)
- ✅ Token usage tracking
- ✅ Error handling with user-friendly messages
- ✅ Automatic retry on transient errors

## Troubleshooting

### Error: "Gateway not configured"

**Cause:** `BIFROST_GATEWAY_URL` or `BIFROST_API_KEY` not set.

**Solution:**
1. Verify SSM parameter exists: `aws ssm get-parameter --name /axonmastery/bifrost/gateway-url`
2. Verify API key in Secrets Manager: `aws secretsmanager get-secret-value --secret-id <ARN>`
3. Restart Lambda to reload environment variables

### Error: "Gateway authentication failed"

**Cause:** Invalid or expired API key.

**Solution:**
1. Generate new API key in Bifrost admin console
2. Update Secrets Manager with new key
3. Restart Lambda

### Error: "Unable to connect to Gateway"

**Cause:** Bifrost Gateway is not accessible or down.

**Solution:**
1. Check Bifrost health: `curl http://<alb-endpoint>/health`
2. Verify ECS service is running: `aws ecs list-tasks --cluster bifrost-cluster`
3. Check ALB target health: `aws elbv2 describe-target-health --target-group-arn <arn>`

### High Latency

**Cause:** Gateway adds network hop.

**Mitigation:**
1. Ensure Gateway is in same VPC/region as Lambda
2. Check Gateway logs for slow backend responses
3. Consider increasing Gateway ECS task count

## Monitoring

### CloudWatch Logs

Gateway requests log with:
- Provider and model ID
- Status (success/failure)
- Latency
- Token usage

Search pattern: `Gateway request`

### Metrics

Custom metrics (if implemented):
- `GatewayRequests` - Total requests
- `GatewayErrors` - Failed requests
- `GatewayLatency` - Request latency

### Alarms

Recommended alarms:
- Gateway error rate > 5%
- Gateway p99 latency > 30s
- Gateway unavailable for > 5 minutes
