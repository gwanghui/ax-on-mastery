"""
Test model name validation regex patterns

This test verifies that the SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX
pattern correctly validates both regular model names and inference profile model names.
"""

import sys
import os
import re

# Add paths
here = os.path.dirname(__file__)
sys.path.append(os.path.join(here, "../../src/lambda/chatbot-api/functions/api-handler"))

from common.constant import (
    SAFE_STR_MODEL_NAME_REGEX,
    SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX,
)


def test_regex_pattern(pattern: str, test_string: str) -> bool:
    """Test if a string matches a regex pattern."""
    return bool(re.match(pattern, test_string))


def test_legacy_model_names():
    """Test that legacy model names are still supported."""
    print("\n" + "=" * 80)
    print("Testing Legacy Model Names")
    print("=" * 80)

    legacy_models = [
        "cohere.embed-multilingual-v3",
        "amazon.titan-embed-text-v1",
        "amazon.titan-embed-text-v2:0",
        "openai.text-embedding-3-small",
        "openai.text-embedding-3-large",
    ]

    for model in legacy_models:
        # Test with old regex
        old_result = test_regex_pattern(SAFE_STR_MODEL_NAME_REGEX, model)
        # Test with new regex
        new_result = test_regex_pattern(SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX, model)

        print(f"\nModel: {model}")
        print(f"  Old regex: {'✓ PASS' if old_result else '✗ FAIL'}")
        print(f"  New regex: {'✓ PASS' if new_result else '✗ FAIL'}")

        assert old_result, f"Old regex should accept legacy model: {model}"
        assert new_result, f"New regex should accept legacy model: {model}"

    print("\n✓ All legacy model names validated successfully!")


def test_inference_profile_names():
    """Test that inference profile names are supported."""
    print("\n" + "=" * 80)
    print("Testing Inference Profile Names")
    print("=" * 80)

    inference_profiles = [
        "us.cohere.embed-v4:0",
        "global.cohere.embed-v4:0",
        "eu.amazon.titan-embed-text-v2:0",
        "ap.cohere.embed-multilingual-v3",
        "us.openai.text-embedding-3-small",
    ]

    for model in inference_profiles:
        # Test with old regex
        old_result = test_regex_pattern(SAFE_STR_MODEL_NAME_REGEX, model)
        # Test with new regex
        new_result = test_regex_pattern(SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX, model)

        print(f"\nModel: {model}")
        print(f"  Old regex: {'✓ PASS' if old_result else '✗ FAIL'}")
        print(f"  New regex: {'✓ PASS' if new_result else '✗ FAIL'}")

        # Old regex should also pass (it allows dots)
        assert old_result, f"Old regex should accept inference profile: {model}"
        assert new_result, f"New regex should accept inference profile: {model}"

    print("\n✓ All inference profile names validated successfully!")


def test_invalid_model_names():
    """Test that invalid model names are rejected."""
    print("\n" + "=" * 80)
    print("Testing Invalid Model Names")
    print("=" * 80)

    invalid_models = [
        "",  # Empty string
        " ",  # Just space
        "model with@special",  # @ not allowed
        "model#with#hash",  # # not allowed
        "model$with$dollar",  # $ not allowed
        "model%with%percent",  # % not allowed
        "model&with&ampersand",  # & not allowed
        "model*with*asterisk",  # * not allowed
        "model(with)parens",  # () not allowed
        "model[with]brackets",  # [] not allowed
        "model{with}braces",  # {} not allowed
    ]

    for model in invalid_models:
        # Test with new regex
        new_result = test_regex_pattern(SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX, model)

        print(f"\nInvalid model: '{model}'")
        print(f"  New regex: {'✗ INCORRECTLY PASSED' if new_result else '✓ CORRECTLY REJECTED'}")

        assert not new_result, f"New regex should reject invalid model: {model}"

    print("\n✓ All invalid model names rejected successfully!")


def test_edge_cases():
    """Test edge cases for model names."""
    print("\n" + "=" * 80)
    print("Testing Edge Cases")
    print("=" * 80)

    edge_cases = [
        ("a", True, "Single character"),
        ("0", True, "Single digit"),
        ("model-name", True, "Model with hyphen"),
        ("model_name", True, "Model with underscore"),
        ("model.name", True, "Model with dot"),
        ("model:version", True, "Model with colon"),
        ("model name", True, "Model with space"),
        ("model/path", True, "Model with slash"),
        ("region.provider.model:0", True, "Full inference profile"),
        ("a.b.c.d.e:1", True, "Multiple dots"),
        ("-model", False, "Starting with hyphen (should fail)"),
        (".model", False, "Starting with dot (should fail)"),
        (":model", False, "Starting with colon (should fail)"),
    ]

    for model, should_pass, description in edge_cases:
        result = test_regex_pattern(SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX, model)

        print(f"\n{description}: '{model}'")
        print(f"  Expected: {'PASS' if should_pass else 'REJECT'}")
        print(f"  Result: {'✓ PASS' if result else '✗ REJECT'}")

        if should_pass:
            assert result, f"Should pass: {model} ({description})"
        else:
            assert not result, f"Should reject: {model} ({description})"

    print("\n✓ All edge cases validated successfully!")


def test_pydantic_validation():
    """Test that Pydantic validation works with the new regex."""
    print("\n" + "=" * 80)
    print("Testing Pydantic Validation")
    print("=" * 80)

    from pydantic import BaseModel, Field, ValidationError

    class ModelNameTest(BaseModel):
        model_name: str = Field(
            min_length=0,
            max_length=500,
            pattern=SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX
        )

    # Test valid models
    valid_models = [
        "cohere.embed-multilingual-v3",
        "us.cohere.embed-v4:0",
        "global.cohere.embed-v4:0",
    ]

    for model in valid_models:
        try:
            obj = ModelNameTest(model_name=model)
            print(f"\n✓ Valid: {model}")
        except ValidationError as e:
            print(f"\n✗ Failed: {model}")
            print(f"  Error: {e}")
            raise AssertionError(f"Should accept valid model: {model}")

    # Test invalid models
    invalid_models = [
        "model@with@special",
        ".starts-with-dot",
        "-starts-with-hyphen",
    ]

    for model in invalid_models:
        try:
            obj = ModelNameTest(model_name=model)
            print(f"\n✗ Should have rejected: {model}")
            raise AssertionError(f"Should reject invalid model: {model}")
        except ValidationError:
            print(f"\n✓ Correctly rejected: {model}")

    print("\n✓ Pydantic validation works correctly!")


def run_all_tests():
    """Run all validation tests."""
    print("\n" + "=" * 80)
    print("Running Model Name Validation Tests")
    print("=" * 80)

    tests = [
        ("Legacy Model Names", test_legacy_model_names),
        ("Inference Profile Names", test_inference_profile_names),
        ("Invalid Model Names", test_invalid_model_names),
        ("Edge Cases", test_edge_cases),
        ("Pydantic Validation", test_pydantic_validation),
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
    import sys

    try:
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
