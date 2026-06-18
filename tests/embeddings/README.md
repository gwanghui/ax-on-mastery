# Embeddings Test Scripts

This directory contains test scripts and documentation for embedding models on AWS Bedrock, with full support for Inference Profiles.

## 📋 Contents

- [cohere-v4.py](cohere-v4.py) - Interactive CLI tool for testing Cohere Embed v4
- [test_embeddings_inference_profiles.py](test_embeddings_inference_profiles.py) - Unit tests for inference profile support
- [test_cohere_v4_standalone.py](test_cohere_v4_standalone.py) - Standalone integration tests
- [INFERENCE_PROFILE_SUPPORT.md](INFERENCE_PROFILE_SUPPORT.md) - Detailed documentation on inference profile implementation

## 🎯 Quick Start

```bash
# Run all unit tests
pytest tests/embeddings/test_embeddings_inference_profiles.py -v

# Run standalone tests with API calls
python tests/embeddings/test_cohere_v4_standalone.py

# Test Cohere Embed v4 interactively
python tests/embeddings/cohere-v4.py --text "Your text here"
```

## Cohere Embed v4

The [cohere-v4.py](cohere-v4.py) script tests the Cohere Embed v4 model, which provides 1536-dimensional embeddings with support for both text and image inputs.

### Model Information

- **Model ID**: `cohere.embed-v4:0`
- **Inference Profiles**:
  - `us.cohere.embed-v4:0` - Routes to US regions (us-east-1, us-east-2, us-west-2)
  - `global.cohere.embed-v4:0` - Global routing across all supported regions
- **Embedding Dimensions**: 256, 512, 1024, or 1536 (default) via Matryoshka embeddings
- **Input Modalities**: TEXT, IMAGE
- **Output Modalities**: EMBEDDING

### Prerequisites

```bash
# Install required packages (if not already installed)
pip install boto3 botocore

# AWS credentials must be configured
aws configure
```

### Basic Usage

```bash
# Single text embedding
python tests/embeddings/cohere-v4.py --text "Machine learning is transforming industries"

# Korean text
python tests/embeddings/cohere-v4.py --text "인공지능은 미래를 변화시킵니다"

# Multiple texts (batch processing)
python tests/embeddings/cohere-v4.py \
  --text "First document" \
  --text "Second document" \
  --text "Third document"

# Matryoshka embeddings with different dimensions
python tests/embeddings/cohere-v4.py --text "Test text" --dimensions 1024
python tests/embeddings/cohere-v4.py --text "Test text" --dimensions 512
python tests/embeddings/cohere-v4.py --text "Test text" --dimensions 256

# Show actual embedding vectors
python tests/embeddings/cohere-v4.py --text "Test" --show-embeddings
```

### Input Types

The model supports different input types optimized for different use cases:

```bash
# Document embedding (for indexing documents)
python tests/embeddings/cohere-v4.py \
  --text "This is a document about machine learning" \
  --input-type search_document

# Query embedding (for search queries)
python tests/embeddings/cohere-v4.py \
  --text "What is machine learning?" \
  --input-type search_query

# Classification embedding
python tests/embeddings/cohere-v4.py \
  --text "This movie was amazing!" \
  --input-type classification

# Clustering embedding
python tests/embeddings/cohere-v4.py \
  --text "Group similar items together" \
  --input-type clustering
```

### Advanced Options

```bash
# Use global inference profile
python tests/embeddings/cohere-v4.py \
  --text "Test text" \
  --model-id "global.cohere.embed-v4:0"

# Different region
python tests/embeddings/cohere-v4.py \
  --text "Test text" \
  --region us-east-1

# Matryoshka embeddings with custom dimensions
# Smaller dimensions = faster computation, less storage, slight quality tradeoff
python tests/embeddings/cohere-v4.py \
  --text "Test text" \
  --dimensions 1024  # Options: 256, 512, 1024, 1536

# Different truncation strategy
python tests/embeddings/cohere-v4.py \
  --text "Very long text..." \
  --truncate START  # or NONE, END (default)

# Multiple embedding types (if supported)
python tests/embeddings/cohere-v4.py \
  --text "Test" \
  --embedding-types float int8
```

### Output

The script provides comprehensive information about the embeddings:

```
Configuration:
  Model ID: us.cohere.embed-v4:0
  Region: us-west-2
  Input Type: search_document
  Truncate: END
  Number of texts: 1

Generating embeddings...

================================================================================
Cohere Embed v4 Response
================================================================================
Response ID: 6580df54-5fd7-4c7f-9045-04fea22d1c0a
Response Type: embeddings_by_type

Embedding types available: ['float']

Number of embeddings: 1
Embedding dimensions: 1536
Embedding value type: float

(Use --show-embeddings to display actual embedding vectors)

Number of texts: 1
Text 1: Machine learning is transforming industries across the world
================================================================================

First Embedding Statistics:
  Min value: -0.089318
  Max value: 0.133772
  Mean value: 0.000198
  Std dev: 0.025523
  L2 norm (magnitude): 1.000000
```

### Key Features

1. **Normalized Embeddings**: All embeddings are L2-normalized (magnitude = 1.0)
2. **Batch Processing**: Process up to 96 texts in a single request
3. **Multiple Input Types**: Optimized embeddings for different use cases
4. **Matryoshka Embeddings**: Choose dimensions (256, 512, 1024, 1536) for size/quality tradeoff
5. **Detailed Statistics**: Min, max, mean, standard deviation, and L2 norm
6. **Flexible Configuration**: Support for different regions, profiles, and options

### Common Use Cases

#### Document Retrieval System

```bash
# Index documents
python tests/embeddings/cohere-v4.py \
  --text "Machine learning is a subset of artificial intelligence" \
  --text "Deep learning uses neural networks with multiple layers" \
  --text "Natural language processing enables computers to understand text" \
  --input-type search_document

# Query documents
python tests/embeddings/cohere-v4.py \
  --text "What is deep learning?" \
  --input-type search_query
```

#### Semantic Search

```bash
# Create embeddings for search
python tests/embeddings/cohere-v4.py \
  --text "AWS provides cloud computing services" \
  --text "Amazon Web Services offers scalable infrastructure" \
  --input-type search_document
```

### Troubleshooting

#### Access Denied Error

If you get an `AccessDeniedException`:

```bash
# Check model access in your region
aws bedrock get-foundation-model \
  --model-identifier "cohere.embed-v4:0" \
  --region us-west-2

# Request model access if needed (AWS Console > Bedrock > Model access)
```

#### Inference Profile Error

If you get a validation error about inference profiles, ensure you're using the profile ID:
- Use `us.cohere.embed-v4:0` or `global.cohere.embed-v4:0`
- NOT `cohere.embed-v4:0` (this is the base model ID)

### Integration with AX on Mastery

To use Cohere Embed v4 in the AX on Mastery platform:

1. Update [bin/config.json](../../bin/config.json):
```json
{
  "rag": {
    "embeddingsModels": [
      {
        "provider": "bedrock",
        "name": "us.cohere.embed-v4:0",
        "dimensions": 1536
      }
    ]
  }
}
```

2. The platform will automatically use the inference profile for embedding generation.

3. The [embeddings.py](../../src/lambda/python-sdk/python/genai_core/embeddings.py) module already supports Cohere models through the `_generate_embeddings_cohere` function.

### References

- [Cohere Embed v4 Documentation](https://docs.cohere.com/v2/docs/cohere-embed)
- [AWS Bedrock User Guide](https://docs.aws.amazon.com/bedrock/latest/userguide/what-is-bedrock.html)
- [AWS Bedrock Inference Profiles](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles.html)
