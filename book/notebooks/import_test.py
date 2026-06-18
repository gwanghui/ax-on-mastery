import sys
import os

# 노트북의 현재 위치 기준으로 경로 설정
notebook_dir = os.getcwd()
sdk_path = os.path.abspath(os.path.join(notebook_dir, "../../src/lambda/python-sdk/python"))

print(f"Current directory: {notebook_dir}")
print(f"SDK path: {sdk_path}")
print(f"Path exists: {os.path.exists(sdk_path)}")

# genai_core 디렉토리 구조 확인
genai_core_path = os.path.join(sdk_path, "genai_core")
if os.path.exists(genai_core_path):
    print(f"\n✅ genai_core exists")
    print(f"Contents of genai_core: {os.listdir(genai_core_path)}")
    
    # chunking 디렉토리 확인
    chunking_path = os.path.join(genai_core_path, "chunking")
    if os.path.exists(chunking_path):
        print(f"✅ chunking exists")
        print(f"Contents of chunking: {os.listdir(chunking_path)}")
        
        # chunkers 디렉토리 확인
        chunkers_path = os.path.join(chunking_path, "chunkers")
        if os.path.exists(chunkers_path):
            print(f"✅ chunkers exists")
            print(f"Contents of chunkers: {os.listdir(chunkers_path)}")
            
            # ragx_chunker.py 파일 확인
            ragx_file = os.path.join(chunkers_path, "ragx_chunker.py")
            print(f"✅ ragx_chunker.py exists: {os.path.exists(ragx_file)}")

# sys.path 확인
print(f"\nCurrent sys.path:")
for p in sys.path[:5]:  # 처음 5개만 출력
    print(f"  {p}")

# 경로 추가 및 import 시도
if sdk_path not in sys.path:
    sys.path.insert(0, sdk_path)
    print(f"\n✅ Added {sdk_path} to sys.path")

try:
    from genai_core.chunking.chunkers.ragx_chunker import separate_content
    print("\n✅ Successfully imported separate_content")
except ImportError as e:
    print(f"\n❌ Import failed: {e}")
    print(f"\nFull error details:")
    import traceback
    traceback.print_exc()
