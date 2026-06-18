"""
Standalone test for Cohere Embed v4 using embeddings.py functions directly

This test verifies the core logic without requiring Lambda environment setup.
It tests the updated functions that handle inference profiles.
"""

import sys
import os
import json

# Add paths
here = os.path.dirname(__file__)
sys.path.append(os.path.join(here, "../../src/lambda/python-sdk/python"))

import boto3
from genai_core.embeddings import (
    extract_provider_from_model_name,
    get_model_token_limit,
)


def test_bedrock_invocation_with_inference_profile():
    """Test direct Bedrock invocation with inference profile."""
    print("\n" + "=" * 80)
    print("Testing Direct Bedrock Invocation with Inference Profile")
    print("=" * 80)

    # Test model names
    test_cases = [
        {
            "name": "us.cohere.embed-v4:0",
            "expected_provider": "cohere",
            "expected_limit": 128000,
            "description": "US Inference Profile"
        },
        {
            "name": "global.cohere.embed-v4:0",
            "expected_provider": "cohere",
            "expected_limit": 128000,
            "description": "Global Inference Profile"
        },
        {
            "name": "cohere.embed-multilingual-v3",
            "expected_provider": "cohere",
            "expected_limit": 512,
            "description": "Legacy Cohere Model"
        }
    ]

    for test_case in test_cases:
        model_name = test_case["name"]
        print(f"\nTest Case: {test_case['description']}")
        print(f"  Model Name: {model_name}")

        # Extract provider
        provider = extract_provider_from_model_name(model_name)
        print(f"  Extracted Provider: {provider}")

        # Get token limit
        token_limit = get_model_token_limit(model_name)
        print(f"  Token Limit: {token_limit}")

        # Verify expectations
        assert provider == test_case["expected_provider"], \
            f"Expected provider {test_case['expected_provider']}, got {provider}"
        assert token_limit == test_case["expected_limit"], \
            f"Expected limit {test_case['expected_limit']}, got {token_limit}"

        print(f"  ✓ Test passed!")

    print("\n" + "=" * 80)
    print("All provider extraction tests passed!")
    print("=" * 80)


def test_actual_bedrock_call():
    """Test actual Bedrock API call with inference profile."""
    print("\n" + "=" * 80)
    print("Testing Actual Bedrock API Call")
    print("=" * 80)

    model_id = "us.cohere.embed-v4:0"
    texts = ["Testing Cohere Embed v4"]

    print(f"Model ID: {model_id}")
    print(f"Texts: {texts}")

    # Extract provider using our function
    provider = extract_provider_from_model_name(model_id)
    print(f"Extracted Provider: {provider}")
    assert provider == "cohere", "Provider should be 'cohere'"

    # Get token limit using our function
    token_limit = get_model_token_limit(model_id)
    print(f"Token Limit: {token_limit}")
    assert token_limit == 128000, "Token limit should be 128000"

    # Create Bedrock client
    bedrock = boto3.client(
        service_name="bedrock-runtime",
        region_name="us-west-2"
    )

    # Prepare request body (default 1536 dimensions)
    body = {
        "texts": texts,
        "input_type": "search_document",
        "truncate": "END"
    }

    print(f"\nRequest Body: {json.dumps(body, indent=2)}")

    # Invoke model
    try:
        response = bedrock.invoke_model(
            body=json.dumps(body),
            modelId=model_id,
            accept="application/json",
            contentType="application/json",
        )

        response_body = json.loads(response.get("body").read())

        print(f"\nResponse Keys: {list(response_body.keys())}")

        # Check response format
        if "embeddings" in response_body:
            embeddings_data = response_body["embeddings"]

            # Handle v4 response format (as implemented in our fix)
            if isinstance(embeddings_data, dict):
                print(f"Embedding types available: {list(embeddings_data.keys())}")
                if "float" in embeddings_data:
                    embeddings = embeddings_data["float"]
                else:
                    first_type = list(embeddings_data.keys())[0]
                    embeddings = embeddings_data[first_type]
            else:
                embeddings = embeddings_data

            print(f"\nEmbedding Results:")
            print(f"  Number of embeddings: {len(embeddings)}")
            print(f"  Embedding dimensions: {len(embeddings[0])}")
            print(f"  First 5 values: {embeddings[0][:5]}")

            # Calculate L2 norm
            magnitude = sum(x**2 for x in embeddings[0]) ** 0.5
            print(f"  L2 norm: {magnitude:.6f}")

            assert len(embeddings) == 1, "Should return 1 embedding"
            assert len(embeddings[0]) == 1536, "Should have 1536 dimensions"
            assert 0.99 < magnitude < 1.01, "Should be L2 normalized"

            print("\n✓ Bedrock API call test passed!")
            return embeddings

    except Exception as e:
        print(f"\n✗ Error calling Bedrock API: {str(e)}")
        import traceback
        traceback.print_exc()
        raise


def test_char_limit_calculation():
    """Test that char_limit is calculated correctly with new token limits."""
    print("\n" + "=" * 80)
    print("Testing Character Limit Calculation")
    print("=" * 80)

    test_cases = [
        {
            "model": "us.cohere.embed-v4:0",
            "expected_token_limit": 128000,
            "expected_char_limit": 10000  # min(128000 * 4, 10000)
        },
        {
            "model": "cohere.embed-multilingual-v3",
            "expected_token_limit": 512,
            "expected_char_limit": 2048  # min(512 * 4, 10000)
        }
    ]

    for test_case in test_cases:
        model_name = test_case["model"]
        print(f"\nModel: {model_name}")

        token_limit = get_model_token_limit(model_name)
        char_limit = min(token_limit * 4, 10000)

        print(f"  Token Limit: {token_limit}")
        print(f"  Calculated Char Limit: {char_limit}")

        assert token_limit == test_case["expected_token_limit"]
        assert char_limit == test_case["expected_char_limit"]

        print(f"  ✓ Test passed!")

    print("\n✓ Character limit calculation tests passed!")


def test_matryoshka_dimensions():
    """Test Cohere Embed v4 Matryoshka embeddings with different dimensions."""
    print("\n" + "=" * 80)
    print("Testing Matryoshka Embeddings (Different Dimensions)")
    print("=" * 80)

    dimensions_to_test = [256, 512, 1024, 1536]
    model_id = "us.cohere.embed-v4:0"
    text = "Testing Matryoshka embeddings"

    bedrock = boto3.client(
        service_name="bedrock-runtime",
        region_name="us-west-2"
    )

    for dimensions in dimensions_to_test:
        print(f"\nTesting {dimensions} dimensions:")

        # Prepare request body
        body = {
            "texts": [text],
            "input_type": "search_document",
            "truncate": "END"
        }

        # Add output_dimension (skip for 1536 as it's default)
        if dimensions != 1536:
            body["output_dimension"] = dimensions

        try:
            response = bedrock.invoke_model(
                body=json.dumps(body),
                modelId=model_id,
                accept="application/json",
                contentType="application/json",
            )

            response_body = json.loads(response.get("body").read())

            # Parse embeddings
            embeddings_data = response_body.get("embeddings")
            if isinstance(embeddings_data, dict) and "float" in embeddings_data:
                embeddings = embeddings_data["float"]
            else:
                embeddings = embeddings_data

            actual_dimensions = len(embeddings[0])
            print(f"  Expected: {dimensions}, Actual: {actual_dimensions}")

            assert actual_dimensions == dimensions, \
                f"Expected {dimensions} dimensions, got {actual_dimensions}"

            # Check L2 normalization
            magnitude = sum(x**2 for x in embeddings[0]) ** 0.5
            print(f"  L2 norm: {magnitude:.6f}")
            assert 0.99 < magnitude < 1.01, "Should be L2 normalized"

            print(f"  ✓ Test passed!")

        except Exception as e:
            print(f"  ✗ Error: {str(e)}")
            raise

    print("\n✓ All Matryoshka embedding tests passed!")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Standalone tests for Cohere Embed v4"
    )
    parser.add_argument(
        "--skip-api",
        action="store_true",
        help="Skip actual API calls (only test logic)"
    )
    parser.add_argument(
        "--test-dimensions",
        action="store_true",
        help="Test all Matryoshka dimensions (256, 512, 1024, 1536)"
    )

    args = parser.parse_args()

    try:
        # Always run logic tests
        test_bedrock_invocation_with_inference_profile()
        test_char_limit_calculation()

        # Optionally run actual API test
        if not args.skip_api:
            test_actual_bedrock_call()

            # Optionally test all dimensions
            if args.test_dimensions:
                test_matryoshka_dimensions()
        else:
            print("\n(Skipping actual API calls)")

        print("\n" + "=" * 80)
        print("All tests passed! ✓")
        print("=" * 80)

    except KeyboardInterrupt:
        print("\n\nTests cancelled by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\nError running tests: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
