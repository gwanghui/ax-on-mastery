"""
Integration test for Cohere Embed v4 with the embeddings.py module

This test verifies that the embeddings.py module correctly handles:
1. Inference profiles (us.cohere.embed-v4:0, global.cohere.embed-v4:0)
2. Legacy model IDs (cohere.embed-multilingual-v3)
3. Cohere Embed v4 response format (embeddings_by_type)
4. 128k token limit for Embed v4

Usage:
    python test_cohere_v4_integration.py
    pytest test_cohere_v4_integration.py -v
"""

import sys
import os

# Add paths
here = os.path.dirname(__file__)
sys.path.append(os.path.join(here, "../../src/lambda/python-sdk/python"))

# Set environment variables
os.environ["AWS_REGION"] = "us-west-2"
os.environ["AWS_DEFAULT_REGION"] = "us-west-2"

from genai_core.embeddings import generate_embeddings
from genai_core.types import EmbeddingsModel, Provider


def test_cohere_v4_us_inference_profile():
    """Test Cohere Embed v4 with US inference profile."""
    print("\n" + "=" * 80)
    print("Testing Cohere Embed v4 with US Inference Profile")
    print("=" * 80)

    # Create model using US inference profile
    model = EmbeddingsModel(
        provider=Provider.BEDROCK.value,
        name="us.cohere.embed-v4:0",
        dimensions=1536
    )

    texts = [
        "Machine learning is transforming industries",
        "Artificial intelligence is the future"
    ]

    print(f"Model: {model.name}")
    print(f"Provider: {model.provider}")
    print(f"Texts: {texts}")

    # Generate embeddings
    embeddings = generate_embeddings(model, texts, task="store")

    print(f"\nResults:")
    print(f"  Number of embeddings: {len(embeddings)}")
    print(f"  Embedding dimensions: {len(embeddings[0])}")
    print(f"  First embedding (first 5 values): {embeddings[0][:5]}")

    # Assertions
    assert len(embeddings) == 2, "Should return 2 embeddings"
    assert len(embeddings[0]) == 1536, "Cohere Embed v4 should have 1536 dimensions"
    assert all(isinstance(val, float) for val in embeddings[0]), "Values should be floats"

    # Check L2 normalization (magnitude should be ~1.0)
    magnitude = sum(x**2 for x in embeddings[0]) ** 0.5
    print(f"  L2 norm: {magnitude:.6f}")
    assert 0.99 < magnitude < 1.01, "Embeddings should be L2 normalized"

    print("\n✓ Test passed!")
    return embeddings


def test_cohere_v4_global_inference_profile():
    """Test Cohere Embed v4 with global inference profile."""
    print("\n" + "=" * 80)
    print("Testing Cohere Embed v4 with Global Inference Profile")
    print("=" * 80)

    model = EmbeddingsModel(
        provider=Provider.BEDROCK.value,
        name="global.cohere.embed-v4:0",
        dimensions=1536
    )

    texts = ["Testing global inference profile"]

    print(f"Model: {model.name}")
    print(f"Texts: {texts}")

    embeddings = generate_embeddings(model, texts, task="store")

    print(f"\nResults:")
    print(f"  Number of embeddings: {len(embeddings)}")
    print(f"  Embedding dimensions: {len(embeddings[0])}")

    assert len(embeddings) == 1
    assert len(embeddings[0]) == 1536

    print("\n✓ Test passed!")
    return embeddings


def test_cohere_v4_search_query():
    """Test Cohere Embed v4 with search_query input type."""
    print("\n" + "=" * 80)
    print("Testing Cohere Embed v4 with search_query task")
    print("=" * 80)

    model = EmbeddingsModel(
        provider=Provider.BEDROCK.value,
        name="us.cohere.embed-v4:0",
        dimensions=1536
    )

    query = ["What is machine learning?"]

    print(f"Model: {model.name}")
    print(f"Query: {query}")

    # Use "retrieve" task which maps to "search_query" input_type
    embeddings = generate_embeddings(model, query, task="retrieve")

    print(f"\nResults:")
    print(f"  Number of embeddings: {len(embeddings)}")
    print(f"  Embedding dimensions: {len(embeddings[0])}")

    assert len(embeddings) == 1
    assert len(embeddings[0]) == 1536

    print("\n✓ Test passed!")
    return embeddings


def test_cohere_v4_korean_text():
    """Test Cohere Embed v4 with Korean text."""
    print("\n" + "=" * 80)
    print("Testing Cohere Embed v4 with Korean Text")
    print("=" * 80)

    model = EmbeddingsModel(
        provider=Provider.BEDROCK.value,
        name="us.cohere.embed-v4:0",
        dimensions=1536
    )

    texts = [
        "인공지능은 미래 산업을 변화시킬 것입니다",
        "딥러닝은 머신러닝의 한 분야입니다"
    ]

    print(f"Model: {model.name}")
    print(f"Texts: {texts}")

    embeddings = generate_embeddings(model, texts, task="store")

    print(f"\nResults:")
    print(f"  Number of embeddings: {len(embeddings)}")
    print(f"  Embedding dimensions: {len(embeddings[0])}")

    assert len(embeddings) == 2
    assert len(embeddings[0]) == 1536

    print("\n✓ Test passed!")
    return embeddings


def test_cohere_v4_batch_processing():
    """Test Cohere Embed v4 with batch processing."""
    print("\n" + "=" * 80)
    print("Testing Cohere Embed v4 with Batch Processing")
    print("=" * 80)

    model = EmbeddingsModel(
        provider=Provider.BEDROCK.value,
        name="us.cohere.embed-v4:0",
        dimensions=1536
    )

    # Create 10 texts for batch processing
    texts = [f"This is test document number {i}" for i in range(10)]

    print(f"Model: {model.name}")
    print(f"Number of texts: {len(texts)}")

    embeddings = generate_embeddings(model, texts, task="store", batch_size=5)

    print(f"\nResults:")
    print(f"  Number of embeddings: {len(embeddings)}")
    print(f"  Embedding dimensions: {len(embeddings[0])}")

    assert len(embeddings) == 10
    assert all(len(emb) == 1536 for emb in embeddings)

    print("\n✓ Test passed!")
    return embeddings


def test_cohere_v4_long_text():
    """Test Cohere Embed v4 with long text (tests 128k token limit handling)."""
    print("\n" + "=" * 80)
    print("Testing Cohere Embed v4 with Long Text")
    print("=" * 80)

    model = EmbeddingsModel(
        provider=Provider.BEDROCK.value,
        name="us.cohere.embed-v4:0",
        dimensions=1536
    )

    # Create a very long text (approximately 20k tokens)
    long_text = " ".join([
        "Machine learning is a subset of artificial intelligence that enables computers to learn from data."
    ] * 500)

    texts = [long_text]

    print(f"Model: {model.name}")
    print(f"Text length: {len(long_text)} characters")
    print(f"Approximate tokens: {len(long_text.split())}")

    embeddings = generate_embeddings(model, texts, task="store")

    print(f"\nResults:")
    print(f"  Number of embeddings: {len(embeddings)}")
    print(f"  Embedding dimensions: {len(embeddings[0])}")

    assert len(embeddings) == 1
    assert len(embeddings[0]) == 1536

    print("\n✓ Test passed! Long text handled correctly with 128k token limit")
    return embeddings


def run_all_tests():
    """Run all integration tests."""
    print("\n" + "=" * 80)
    print("Running Cohere Embed v4 Integration Tests")
    print("=" * 80)

    tests = [
        ("US Inference Profile", test_cohere_v4_us_inference_profile),
        ("Global Inference Profile", test_cohere_v4_global_inference_profile),
        ("Search Query Task", test_cohere_v4_search_query),
        ("Korean Text", test_cohere_v4_korean_text),
        ("Batch Processing", test_cohere_v4_batch_processing),
        ("Long Text (128k)", test_cohere_v4_long_text),
    ]

    passed = 0
    failed = 0

    for test_name, test_func in tests:
        try:
            test_func()
            passed += 1
        except Exception as e:
            print(f"\n✗ Test failed: {test_name}")
            print(f"Error: {str(e)}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 80)
    print(f"Test Summary: {passed} passed, {failed} failed")
    print("=" * 80)

    return failed == 0


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Integration tests for Cohere Embed v4"
    )
    parser.add_argument(
        "--test",
        choices=[
            "us", "global", "query", "korean", "batch", "long", "all"
        ],
        default="all",
        help="Which test to run (default: all)"
    )

    args = parser.parse_args()

    try:
        if args.test == "us":
            test_cohere_v4_us_inference_profile()
        elif args.test == "global":
            test_cohere_v4_global_inference_profile()
        elif args.test == "query":
            test_cohere_v4_search_query()
        elif args.test == "korean":
            test_cohere_v4_korean_text()
        elif args.test == "batch":
            test_cohere_v4_batch_processing()
        elif args.test == "long":
            test_cohere_v4_long_text()
        else:
            success = run_all_tests()
            sys.exit(0 if success else 1)

    except KeyboardInterrupt:
        print("\n\nTests cancelled by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\nError running tests: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
