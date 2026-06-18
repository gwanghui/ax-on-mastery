"""
Cohere Embed v4 Model Test

This script tests the Cohere Embed v4 (cohere.embed-v4:0) embedding model on AWS Bedrock.
The model supports both text and image inputs and generates embeddings.

Model Info:
- Model ID: cohere.embed-v4:0
- Provider: Cohere
- Input Modalities: TEXT, IMAGE
- Output Modalities: EMBEDDING
- Region: us-west-2

Usage:
    python cohere-v4.py --text "Your text here"
    python cohere-v4.py --text "Query text" --input-type search_query
"""

import argparse
import json
import os
import sys

import boto3
from botocore.exceptions import ClientError

# Add Python SDK path
here = os.path.dirname(__file__)
sys.path.append(os.path.join(here, "../../src/lambda/python-sdk/python"))

# Constants
# Note: Cohere Embed v4 requires using an inference profile
# Available profiles:
# - us.cohere.embed-v4:0 (US regions: us-east-1, us-east-2, us-west-2)
# - global.cohere.embed-v4:0 (Global routing across all supported regions)
MODEL_ID = "us.cohere.embed-v4:0"  # Using US inference profile
DEFAULT_REGION = "us-west-2"


def create_bedrock_client(region_name: str = DEFAULT_REGION):
    """Create and return a Bedrock Runtime client."""
    return boto3.client(
        service_name="bedrock-runtime",
        region_name=region_name
    )


def generate_embeddings_cohere_v4(
    texts: list[str],
    input_type: str = "search_document",
    region_name: str = DEFAULT_REGION,
    model_id: str = MODEL_ID,
    embedding_types: list[str] = None,
    truncate: str = "END",
    dimensions: int = None
) -> dict:
    """
    Generate embeddings using Cohere Embed v4 model.

    Args:
        texts: List of text strings to embed (max 96 texts per request)
        input_type: Type of input - "search_document", "search_query", "classification", or "clustering"
        region_name: AWS region name
        model_id: Model ID or Inference Profile ID
        embedding_types: List of embedding types to return (e.g., ["float", "int8", "uint8", "binary", "ubinary"])
        truncate: Truncation strategy - "NONE", "START", or "END"
        dimensions: Output dimensions (256, 512, 1024, or 1536). If not specified, uses model default (1536)

    Returns:
        Dictionary containing embeddings and response metadata
    """
    bedrock = create_bedrock_client(region_name)

    # Prepare request body
    body = {
        "texts": texts,
        "input_type": input_type,
        "truncate": truncate
    }

    # Add embedding types if specified
    if embedding_types:
        body["embedding_types"] = embedding_types

    # Add output dimension if specified (Matryoshka embeddings)
    if dimensions:
        body["output_dimension"] = dimensions

    try:
        response = bedrock.invoke_model(
            body=json.dumps(body),
            modelId=model_id,
            accept="application/json",
            contentType="application/json",
        )

        response_body = json.loads(response.get("body").read())
        return response_body

    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code")
        error_message = e.response.get("Error", {}).get("Message")
        print(f"Error invoking model: {error_code} - {error_message}")
        raise
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        raise


def print_embedding_info(response: dict, show_embeddings: bool = False):
    """Print embedding response information."""
    print("\n" + "=" * 80)
    print("Cohere Embed v4 Response")
    print("=" * 80)

    # Print metadata
    if "id" in response:
        print(f"Response ID: {response['id']}")

    if "response_type" in response:
        print(f"Response Type: {response['response_type']}")

    # Handle new embeddings_by_type format (Cohere Embed v4)
    if "embeddings" in response:
        embeddings_data = response["embeddings"]

        # Check if it's the new format with types
        if isinstance(embeddings_data, dict):
            print(f"\nEmbedding types available: {list(embeddings_data.keys())}")

            # Use float embeddings by default
            if "float" in embeddings_data:
                embeddings = embeddings_data["float"]
            else:
                # Use first available type
                first_type = list(embeddings_data.keys())[0]
                embeddings = embeddings_data[first_type]
                print(f"Using embedding type: {first_type}")
        else:
            # Old format (list of embeddings)
            embeddings = embeddings_data

        print(f"\nNumber of embeddings: {len(embeddings)}")

        if embeddings:
            first_embedding = embeddings[0]
            print(f"Embedding dimensions: {len(first_embedding)}")
            print(f"Embedding value type: {type(first_embedding[0]).__name__}")

            if show_embeddings:
                print("\nFirst embedding (first 10 values):")
                print(first_embedding[:10])
            else:
                print("\n(Use --show-embeddings to display actual embedding vectors)")

    # Print text info
    if "texts" in response:
        texts = response["texts"]
        print(f"\nNumber of texts: {len(texts)}")
        for idx, text in enumerate(texts):
            print(f"Text {idx + 1}: {text[:100]}..." if len(text) > 100 else f"Text {idx + 1}: {text}")

    print("=" * 80 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Test Cohere Embed v4 model on AWS Bedrock",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single text embedding
  python cohere-v4.py --text "Machine learning is transforming industries"

  # Multiple texts
  python cohere-v4.py --text "First document" --text "Second document"

  # Search query embedding
  python cohere-v4.py --text "What is machine learning?" --input-type search_query

  # With 1024 dimensions (Matryoshka embeddings)
  python cohere-v4.py --text "Test text" --dimensions 1024

  # With different region
  python cohere-v4.py --text "Test text" --region us-east-1

  # Show actual embeddings
  python cohere-v4.py --text "Test" --show-embeddings

Input Types:
  - search_document: For documents to be searched over (default)
  - search_query: For search queries
  - classification: For classification tasks
  - clustering: For clustering tasks
        """
    )

    parser.add_argument(
        "--text",
        action="append",
        required=True,
        help="Text to embed (can be specified multiple times for batch processing)"
    )

    parser.add_argument(
        "--input-type",
        choices=["search_document", "search_query", "classification", "clustering"],
        default="search_document",
        help="Type of input (default: search_document)"
    )

    parser.add_argument(
        "--region",
        default=DEFAULT_REGION,
        help=f"AWS region (default: {DEFAULT_REGION})"
    )

    parser.add_argument(
        "--model-id",
        default=MODEL_ID,
        help=f"Model ID or Inference Profile ID (default: {MODEL_ID})"
    )

    parser.add_argument(
        "--embedding-types",
        nargs="+",
        choices=["float", "int8", "uint8", "binary", "ubinary"],
        help="Embedding types to return (e.g., float int8)"
    )

    parser.add_argument(
        "--truncate",
        choices=["NONE", "START", "END"],
        default="END",
        help="Truncation strategy (default: END)"
    )

    parser.add_argument(
        "--dimensions",
        type=int,
        choices=[256, 512, 1024, 1536],
        help="Output dimensions for Matryoshka embeddings (256, 512, 1024, or 1536). Default: 1536"
    )

    parser.add_argument(
        "--show-embeddings",
        action="store_true",
        help="Show actual embedding vectors"
    )

    args = parser.parse_args()

    # Print configuration
    print("\nConfiguration:")
    print(f"  Model ID: {args.model_id}")
    print(f"  Region: {args.region}")
    print(f"  Input Type: {args.input_type}")
    print(f"  Truncate: {args.truncate}")
    print(f"  Number of texts: {len(args.text)}")
    if args.dimensions:
        print(f"  Dimensions: {args.dimensions}")
    if args.embedding_types:
        print(f"  Embedding Types: {args.embedding_types}")

    # Generate embeddings
    print("\nGenerating embeddings...")
    response = generate_embeddings_cohere_v4(
        texts=args.text,
        input_type=args.input_type,
        region_name=args.region,
        model_id=args.model_id,
        embedding_types=args.embedding_types,
        truncate=args.truncate,
        dimensions=args.dimensions
    )

    # Print results
    print_embedding_info(response, show_embeddings=args.show_embeddings)

    # Additional statistics
    if "embeddings" in response and response["embeddings"]:
        import statistics

        embeddings_data = response["embeddings"]

        # Handle new embeddings_by_type format
        if isinstance(embeddings_data, dict):
            # Use float embeddings for statistics
            if "float" in embeddings_data:
                embeddings = embeddings_data["float"]
            else:
                first_type = list(embeddings_data.keys())[0]
                embeddings = embeddings_data[first_type]
        else:
            embeddings = embeddings_data

        if embeddings:
            # Calculate some basic statistics on the first embedding
            first_emb = embeddings[0]
            print("First Embedding Statistics:")
            print(f"  Min value: {min(first_emb):.6f}")
            print(f"  Max value: {max(first_emb):.6f}")
            print(f"  Mean value: {statistics.mean(first_emb):.6f}")
            print(f"  Std dev: {statistics.stdev(first_emb):.6f}")

            # Calculate magnitude (L2 norm)
            magnitude = sum(x**2 for x in first_emb) ** 0.5
            print(f"  L2 norm (magnitude): {magnitude:.6f}")
            print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\nError: {str(e)}")
        sys.exit(1)
