import sys
import os

# 노트북의 현재 위치 기준으로 경로 설정
notebook_dir = os.getcwd()
sdk_path = os.path.abspath(os.path.join(notebook_dir, "../../src/lambda/python-sdk/python"))

# 이미 import된 genai_core 모듈 제거
modules_to_remove = [key for key in sys.modules.keys() if key.startswith('genai_core')]
for module in modules_to_remove:
    del sys.modules[module]
    print(f"Removed cached module: {module}")

# 경로 추가
if sdk_path not in sys.path:
    sys.path.insert(0, sdk_path)
    print(f"✅ Added to sys.path: {sdk_path}")

# 이제 import 시도
try:
    from genai_core.chunking.chunkers.ragx_chunker import separate_content
    print("✅ Successfully imported separate_content")
except ImportError as e:
    print(f"❌ Import failed: {e}")
    import traceback
    traceback.print_exc()