# Embedding Model Support in create-opensearch-workspace.sh

## Summary

Updated the `create-opensearch-workspace.sh` script to support AWS Bedrock Inference Profiles, particularly for Cohere Embed v4.

## Changes Made

### Enhanced `get_embedding_model_full_name()` Function

The function now supports:
1. **Short names** for easy reference
2. **Full model names** passed through directly
3. **Inference Profiles** for Cohere Embed v4

### Supported Model Names

#### Short Names (Convenience)

| Short Name | Resolves To | Description |
|------------|-------------|-------------|
| `amazon.titan` | `amazon.titan-embed-text-v2:0` | Amazon Titan v2 |
| `cohere.multilingual-v3` | `cohere.embed-multilingual-v3` | Cohere Multilingual v3 |
| `cohere.v4` | `us.cohere.embed-v4:0` | Cohere Embed v4 (US) |
| `cohere.embed-v4` | `us.cohere.embed-v4:0` | Cohere Embed v4 (US) |
| `cohere.v4.global` | `global.cohere.embed-v4:0` | Cohere Embed v4 (Global) |
| `global.cohere.embed-v4` | `global.cohere.embed-v4:0` | Cohere Embed v4 (Global) |

#### Full Names (Direct Pass-Through)

If you provide a full model name or inference profile, it will be used as-is:
- `amazon.titan-embed-text-v2:0`
- `cohere.embed-multilingual-v3`
- `us.cohere.embed-v4:0` ✅ **NEW**
- `global.cohere.embed-v4:0` ✅ **NEW**
- `eu.amazon.titan-embed-text-v2:0`
- Any pattern matching: `amazon.titan-*`, `cohere.embed-*`, `us.*`, `global.*`, `eu.*`, `ap.*`

## Usage Examples

### Basic Usage with Cohere Embed v4

```bash
# Using short name
./scripts/create-opensearch-workspace.sh \
  --workspace-name "My-Cohere-v4-Workspace" \
  --embedding-model-short-name cohere.v4

# Using full inference profile directly
./scripts/create-opensearch-workspace.sh \
  --workspace-name "My-Cohere-v4-Workspace" \
  --embedding-model-short-name us.cohere.embed-v4:0
```

### Global Inference Profile

```bash
# Using short name
./scripts/create-opensearch-workspace.sh \
  --workspace-name "Global-Workspace" \
  --embedding-model-short-name cohere.v4.global

# Using full inference profile
./scripts/create-opensearch-workspace.sh \
  --workspace-name "Global-Workspace" \
  --embedding-model-short-name global.cohere.embed-v4:0
```

### Complete Examples

#### Cohere v4 with Custom Parsing

```bash
./scripts/create-opensearch-workspace.sh \
  --workspace-name "Cohere-v4-Custom-Workspace" \
  --embedding-model-short-name cohere.v4 \
  --parsing-strategy custom_pdf \
  --extract-metadata \
  --chunk-size 1000 \
  --chunk-overlap 200 \
  --yes
```

#### Cohere v4 with RAG-X

```bash
./scripts/create-opensearch-workspace.sh \
  --workspace-name "Cohere-v4-RAGX-Workspace" \
  --embedding-model-short-name cohere.v4 \
  --parsing-strategy ragx \
  --languages "korean,english" \
  --yes
```

#### Cohere v4 with Cross Encoder

```bash
./scripts/create-opensearch-workspace.sh \
  --workspace-name "Cohere-v4-CrossEncoder" \
  --embedding-model-short-name cohere.v4 \
  --use-cross-encoder \
  --yes
```

## Help Output

View all available options:

```bash
./scripts/create-opensearch-workspace.sh --help
```

Example output:
```
Options:
  --embedding-model-short-name NAME     Set embedding model short name (default: amazon.titan)
                                        Supported:
                                          - amazon.titan
                                          - cohere.multilingual-v3
                                          - cohere.v4 (Cohere Embed v4 US)
                                          - cohere.v4.global (Cohere Embed v4 Global)
                                        Or use full name: us.cohere.embed-v4:0, etc.
```

## Error Handling

If you provide an unsupported model name, the script will show:

```
❌ Error: Unsupported embedding model short name: invalid-model
Supported models:
  - amazon.titan (Amazon Titan v2)
  - cohere.multilingual-v3 (Cohere Multilingual v3)
  - cohere.v4 or cohere.embed-v4 (Cohere Embed v4 US)
  - cohere.v4.global or global.cohere.embed-v4 (Cohere Embed v4 Global)
Or use full model name/inference profile directly:
  - amazon.titan-embed-text-v2:0
  - cohere.embed-multilingual-v3
  - us.cohere.embed-v4:0
  - global.cohere.embed-v4:0
```

## Testing

All model name conversions have been tested:

```bash
✅ amazon.titan → amazon.titan-embed-text-v2:0
✅ cohere.multilingual-v3 → cohere.embed-multilingual-v3
✅ cohere.v4 → us.cohere.embed-v4:0
✅ cohere.embed-v4 → us.cohere.embed-v4:0
✅ cohere.v4.global → global.cohere.embed-v4:0
✅ global.cohere.embed-v4 → global.cohere.embed-v4:0
✅ us.cohere.embed-v4:0 → us.cohere.embed-v4:0 (pass-through)
✅ global.cohere.embed-v4:0 → global.cohere.embed-v4:0 (pass-through)
```

## Configuration Requirements

Ensure the model is registered in [bin/config.json](../bin/config.json):

```json
{
  "rag": {
    "embeddingsModels": [
      {
        "provider": "bedrock",
        "name": "us.cohere.embed-v4:0",
        "dimensions": 1024
      }
    ]
  }
}
```

## Related Changes

This script update works in conjunction with:
1. **Backend API**: [routes/workspaces.py](../src/lambda/chatbot-api/functions/api-handler/routes/workspaces.py) - Updated validation regex
2. **Embeddings Module**: [embeddings.py](../src/lambda/python-sdk/python/genai_core/embeddings.py) - Inference Profile support
3. **Config**: [bin/config.json](../bin/config.json) - Model registration

## Deployment

After updating the script, no redeployment is needed. The script runs locally and uses the deployed API, so you only need to ensure the backend is deployed with the updated validation regex:

```bash
npm run build
npm run deploy
```

## Troubleshooting

### Issue: Validation Error

If you still get validation errors after the script change:
1. Ensure backend is deployed with updated validation regex
2. Check CloudWatch Logs for the actual error message
3. Verify the model is in `config.json`

### Issue: Model Not Found

If the model is not found:
1. Check [bin/config.json](../bin/config.json) has `us.cohere.embed-v4:0`
2. Verify Bedrock model access in AWS Console
3. Confirm the inference profile exists in your region

## Best Practices

1. **Use Short Names**: For convenience, use short names like `cohere.v4`
2. **Use Full Names**: For clarity in scripts, use full inference profiles like `us.cohere.embed-v4:0`
3. **Auto-approve in CI/CD**: Use `--yes` flag for automated deployments
4. **Document Choices**: Add comments in scripts explaining model selection

## Summary

The script now fully supports Cohere Embed v4 Inference Profiles:
- ✅ Short name aliases for convenience
- ✅ Full inference profile names
- ✅ Pass-through for any valid model name
- ✅ Clear error messages
- ✅ Updated help documentation
- ✅ Comprehensive examples

Use `cohere.v4` or `us.cohere.embed-v4:0` to create workspaces with the latest Cohere embedding model!
