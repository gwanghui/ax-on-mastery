"""
Test cases for module path calculation.

Run with: python test_module_path.py
"""

from index import calculate_module_path


def test_root_level():
    """Test Case 1: Root level agent.py"""
    module_path, filename, is_nested = calculate_module_path("agent.py")
    assert module_path == "agent", f"Expected 'agent', got '{module_path}'"
    assert filename == "agent.py"
    assert is_nested == False
    print("✅ Test 1 passed: Root level agent.py")


def test_single_directory():
    """Test Case 2: Single directory"""
    module_path, filename, is_nested = calculate_module_path("src/agent.py")
    assert module_path == "src.agent", f"Expected 'src.agent', got '{module_path}'"
    assert filename == "agent.py"
    assert is_nested == True
    print("✅ Test 2 passed: Single directory src/agent.py")


def test_nested_directories():
    """Test Case 3: Nested directories"""
    module_path, filename, is_nested = calculate_module_path("src/agents/my_agent.py")
    assert module_path == "src.agents.my_agent", f"Expected 'src.agents.my_agent', got '{module_path}'"
    assert filename == "my_agent.py"
    assert is_nested == True
    print("✅ Test 3 passed: Nested directories src/agents/my_agent.py")


def test_underscore_directories():
    """Test Case 4: Underscore in directory names"""
    module_path, filename, is_nested = calculate_module_path("my_agents/chat_agent.py")
    assert module_path == "my_agents.chat_agent", f"Expected 'my_agents.chat_agent', got '{module_path}'"
    assert filename == "chat_agent.py"
    assert is_nested == True
    print("✅ Test 4 passed: Underscore directories my_agents/chat_agent.py")


def test_deep_nesting():
    """Test Case 5: Deep nesting"""
    module_path, filename, is_nested = calculate_module_path("src/app/agents/handlers/my_agent.py")
    assert module_path == "src.app.agents.handlers.my_agent"
    assert filename == "my_agent.py"
    assert is_nested == True
    print("✅ Test 5 passed: Deep nesting src/app/agents/handlers/my_agent.py")


def test_hyphen_error():
    """Test Case 6: Hyphen in directory name (should raise error)"""
    try:
        calculate_module_path("my-agents/agent.py")
        assert False, "Should have raised ValueError for hyphen in directory name"
    except ValueError as e:
        assert "hyphens" in str(e).lower()
        print("✅ Test 6 passed: Hyphen validation error raised correctly")


def test_windows_path():
    """Test Case 7: Windows-style path separators"""
    module_path, filename, is_nested = calculate_module_path("src\\agents\\my_agent.py")
    assert module_path == "src.agents.my_agent"
    assert filename == "my_agent.py"
    assert is_nested == True
    print("✅ Test 7 passed: Windows path separators handled")


def test_multiple_hyphens():
    """Test Case 8: Multiple directories with hyphens"""
    try:
        calculate_module_path("my-app/my-agents/agent.py")
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "my-app" in str(e) or "my-agents" in str(e)
        print("✅ Test 8 passed: Multiple hyphen directories detected")


if __name__ == "__main__":
    print("Running module path calculation tests...\n")
    
    test_root_level()
    test_single_directory()
    test_nested_directories()
    test_underscore_directories()
    test_deep_nesting()
    test_hyphen_error()
    test_windows_path()
    test_multiple_hyphens()
    
    print("\n✅ All tests passed!")
