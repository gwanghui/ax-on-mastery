"""
문서 파일을 텍스트 형태로 파싱하고, 청크로 분할한 후 벡터 저장소에 저장하는 기본 파서 배치 작업을 정의합니다.
설정에 따라 텍스트 기반 파서 (Default 및 Custom)와 멀티모달 파서 (RAG-X)를 선택적으로 수행합니다.

---

* 텍스트 기반 파서 (Default 및 Custom)

필요 환경 변수:
- WORKSPACE_ID: 작업할 워크스페이스의 ID
- DOCUMENT_ID: 처리할 문서의 ID
- INPUT_BUCKET_NAME: 입력 파일이 저장된 S3 버킷 이름
- INPUT_OBJECT_KEY: 입력 파일의 S3 객체 키
- PROCESSING_BUCKET_NAME: 처리된 파일을 저장할 S3 버킷 이름
- PROCESSING_OBJECT_KEY: 처리된 파일의 S3 객체 키
- COMPLEMENT_CHUNKS_WITH_METADATA: 메타데이터 추출 및 청크에 추가 여부 (기본값: "false")

---

* RAG-X 파서

문서 파일에서 다양한 형태의 정보 (텍스트, 표, 이미지, 수식 등)를 추출하고 분석한 후 벡터 저장소에 저장하는
확장 파서 배치 작업을 정의합니다.

"RAG-X"란 "Extended Retrieval-Augmented Generation"의 약자를 의미하며, AxOnMastery 솔루션에 확장된 정보 추출 및 분석 기능을
제공하는 것을 목표로 명명되었습니다.

이 배치 작업은 다음과 같은 기능을 포함합니다:
1. 문서 파일에서 텍스트, 표, 이미지, 수식 등의 멀티 모달 정보의 존재와 이의 위치를 식별 (Information Detection)
2. 식별된 정보를 적절한 도구와 기법을 사용하여 추출 (Information Extraction)
3. 추출된 정보의 레이아웃을 분석하여 문서 내에서의 구조와 관계를 이해 (Layout Analysis)
4. 추출된 정보를 분석된 레이아웃 내에서 어떤 순서로 읽어들일지를 결정 (Reading Order Determination)
5. (TBD) 다양한 형태의 멀티 모달 정보의 상호 관계를 파악하여 종합적인 이해를 도출 (Cross-Modal Understanding)
6. (TBD) 크로스 모달/크로스 레이아웃 정보를 활용하여 보다 정교한 정보 추출 및 분석을 위한 그래프 구축 (Graph Construction)

위에서 기술된 기능을 위해 문서 정보의 추출 및 분석에 특화된 다양한 오픈소스 라이브러리와 도구들을 통합하여 사용합니다.

1. MinuerU: 문서 이미지에서 레이아웃 분석 및 정보 추출을 위한 도구
    - PaddlePaddle 기반 기능 내부적으로 사용하며 오픈소스 라이브러리로, 문서 이미지에서 텍스트 블록, 표, 이미지 등의 레이아웃 요소를 감지하고 추출하는 기능 제공
    - 이미지에서 텍스트를 추출하기 위한 PaddleOCR 통합
    - 레이아웃 및 읽기 순서 분석 기능을 위하여 PaddleOCR-VL 사용 (경량 LLM 기반)
    - 따라서 CPU 환경에서 실행 가능하지만, GPU 환경에서 더 나은 성능 발휘
2. Docling: IBM이 개발하고 공개한 문서 이해 및 정보 추출을 위한 라이브러리이며 위 1번의 MinuerU 혹은 Docling 중 선택적으로 사용 가능
3. RAG-Anything: 위 1, 2를 Parser로 사용하여 문서 정보를 추출한 후, 지식 그래프를 구축하는 기능(TBD)을 제공하는 오픈소스 라이브러리
    - 즉, 파서와 그래프 구축 기능 포장(Wrap)하고 이를 Orchestrator로 관리하는 역할 수행
    - RAG-Anything의 그래프 구축 기능 활용은 현재 검토 중이며, 추후 그래프 데이터베이스 구축과 함께 도입 예정

필요 환경 변수:
- WORKSPACE_ID: 작업할 워크스페이스의 ID
- DOCUMENT_ID: 처리할 문서의 ID
- INPUT_BUCKET_NAME: 입력 파일이 저장된 S3 버킷 이름
- INPUT_OBJECT_KEY: 입력 파일의 S3 객체 키
- PROCESSING_BUCKET_NAME: 처리된 파일을 저장할 S3 버킷 이름
- PROCESSING_OBJECT_KEY: 처리된 파일의 S3 객체 키
- COMPLEMENT_CHUNKS_WITH_METADATA: 메타데이터 추출 및 청크에 추가 여부 (기본값: "false")
"""
import os
import sys
import time
import boto3
import genai_core.types
import genai_core.chunks
import genai_core.documents
import genai_core.workspaces

WORKSPACE_ID = os.environ.get("WORKSPACE_ID")
DOCUMENT_ID = os.environ.get("DOCUMENT_ID")
INPUT_BUCKET_NAME = os.environ.get("INPUT_BUCKET_NAME")
INPUT_OBJECT_KEY = os.environ.get("INPUT_OBJECT_KEY")
PROCESSING_BUCKET_NAME = os.environ.get("PROCESSING_BUCKET_NAME")
PROCESSING_OBJECT_KEY = os.environ.get("PROCESSING_OBJECT_KEY")

# (2025-10-01) KSH: 메타데이터 추출 및 청크에 추가 기능 추가
COMPLEMENT_CHUNKS_WITH_METADATA = os.environ.get("COMPLEMENT_CHUNKS_WITH_METADATA", "false").lower() == "true"

s3_client = boto3.client("s3")


def check_gpu_availability():
    """
    GPU 가용성을 확인하고 출력합니다.
    의존성 라이브러리가 없거나 에러가 발생해도 계속 진행됩니다.
    """
    print("\n" + "="*60)
    print("GPU Availability Check")
    print("="*60)

    # 1. NVIDIA GPU 확인 (nvidia-smi)
    try:
        import subprocess
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=index,name,driver_version,memory.total', '--format=csv,noheader'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            print("✅ NVIDIA GPU detected:")
            for line in result.stdout.strip().split('\n'):
                print(f"   {line}")
        else:
            print("❌ No NVIDIA GPU detected (nvidia-smi not available or no GPU found)")
    except Exception as e:
        print(f"❌ nvidia-smi check failed: {type(e).__name__}")

    # 2. PyTorch GPU 확인
    try:
        import torch
        cuda_available = torch.cuda.is_available()
        if cuda_available:
            print(f"✅ PyTorch CUDA available: True")
            print(f"   CUDA version: {torch.version.cuda}")
            print(f"   GPU count: {torch.cuda.device_count()}")
            for i in range(torch.cuda.device_count()):
                print(f"   GPU {i}: {torch.cuda.get_device_name(i)}")
        else:
            print("❌ PyTorch CUDA available: False")
    except ImportError:
        print("⚠️  PyTorch not installed")
    except Exception as e:
        print(f"⚠️  PyTorch GPU check failed: {type(e).__name__}")

    # 3. TensorFlow GPU 확인
    try:
        import tensorflow as tf
        gpus = tf.config.list_physical_devices('GPU')
        if gpus:
            print(f"✅ TensorFlow GPU available: True")
            print(f"   TensorFlow version: {tf.__version__}")
            print(f"   GPU count: {len(gpus)}")
            for gpu in gpus:
                print(f"   {gpu}")
        else:
            print("❌ TensorFlow GPU available: False")
    except ImportError:
        print("⚠️  TensorFlow not installed")
    except Exception as e:
        print(f"⚠️  TensorFlow GPU check failed: {type(e).__name__}")

    print("="*60 + "\n")


def main():
    # GPU 가용성 확인
    check_gpu_availability()

    print("Starting file converter batch job...")
    print("Workspace ID: {}".format(WORKSPACE_ID))
    print("Document ID: {}".format(DOCUMENT_ID))
    print("Input bucket name: {}".format(INPUT_BUCKET_NAME))
    print("Input object key: {}".format(INPUT_OBJECT_KEY))
    print("Output bucket name: {}".format(PROCESSING_BUCKET_NAME))
    print("Output object key: {}".format(PROCESSING_OBJECT_KEY))

    workspace = genai_core.workspaces.get_workspace(WORKSPACE_ID)
    if not workspace:
        raise genai_core.types.CommonError(f"Workspace {WORKSPACE_ID} does not exist")

    # 파싱 전략 확인
    parsing_strategy = workspace.get("parsing_strategy")
    print("📌 Parsing strategy: {}".format(parsing_strategy))

    document = genai_core.documents.get_document(WORKSPACE_ID, DOCUMENT_ID)
    if not document:
        raise genai_core.types.CommonError(
            f"Document {WORKSPACE_ID}/{DOCUMENT_ID} does not exist"
        )

    # 에러 발생 여부를 추적하기 위한 플래그
    error_occurred = False

    try:
        # ------------------------------------------------------------
        # Parsing
        #

        parse_result = genai_core.chunks.parse_document(
            workspace,
            INPUT_BUCKET_NAME,
            INPUT_OBJECT_KEY
        )

        # (Note) Parse 결과 "parse_result"는 str, RagXParseResult 등 다양한 형태일 수 있음.
        # 어떤 것이든 str() 호출 시 적절한 텍스트 표현을 얻을 수 있어야 함.
        # 따라서, 별도의 분기 처리 없이 str()로 변환하여 content로 사용
        content_to_save = str(parse_result)

        if INPUT_BUCKET_NAME != PROCESSING_BUCKET_NAME and INPUT_OBJECT_KEY != PROCESSING_OBJECT_KEY:
            s3_client.put_object(Bucket=PROCESSING_BUCKET_NAME, Key=PROCESSING_OBJECT_KEY, Body=content_to_save)

        genai_core.chunks.save_intermediate_documents(
            workspace=workspace,
            document=document,
            processing_bucket_name=PROCESSING_BUCKET_NAME,
            document_sub_id=None
        )

        # ------------------------------------------------------------
        # Chunking
        #

        # 전체 내용을 여러 청크로 나눔
        chunks = genai_core.chunks.split_content(
            workspace,
            document,
            parse_result
        )

        # ------------------------------------------------------------
        # Embedding and Indexing
        #

        # 청크를 임베딩으로 변환 후 벡터 저장소에 저장
        genai_core.chunks.store_chunks(
            workspace=workspace,
            document=document,
            document_sub_id=None,
            chunks=chunks,
            # chunk_complements (메타데이터)는 Lazy하게 처리 (if extract_metadata = True)
            chunk_complements=None,
            replace=True,
        )
    except Exception as error:
        error_occurred = True
        genai_core.documents.set_status(WORKSPACE_ID, DOCUMENT_ID, "error")
        print(error)
        raise error
    finally:
        # skip_ingestion_pipeline이 True인 경우 Step Functions가 호출되지 않으므로
        # 여기서 직접 처리 상태를 설정
        # 에러가 발생하지 않았을 때만 "processed"로 설정 (에러 시에는 except에서 이미 "error"로 설정됨)
        skip_ingestion_pipeline = document.get("skip_ingestion_pipeline", False)
        if skip_ingestion_pipeline and not error_occurred:
            print("\n" + "="*60)
            print("📌 skip_ingestion_pipeline=True: Setting document status to 'processed'")
            print("="*60)
            genai_core.documents.set_status(WORKSPACE_ID, DOCUMENT_ID, "processed")

    # 정상 종료 메시지
    print("\n" + "="*60)
    print("✅ File import batch job completed successfully")
    print("="*60)


def run_main_with_timing():
    """
    main() 함수를 실행하고 처리 시간을 측정하여 저장합니다.

    이 함수는 다음을 수행합니다:
    1. main() 함수 실행 및 처리 시간 측정
    2. 처리 시간을 DynamoDB에 저장
    3. 처리 시간을 Human Readable 형태로 출력
    4. 에러 발생 시에도 처리 시간 저장

    Returns:
        int: 종료 코드 (0: 정상, 1: 에러)
    """
    # 처리 시간 측정 시작
    start_time = time.time()

    exit_code = 0
    try:
        main()

        # 처리 시간 측정 및 저장
        end_time = time.time()
        processing_time_seconds = end_time - start_time

        # DynamoDB에 처리 시간 저장 (safe version - does not raise exceptions)
        success = genai_core.documents.set_document_processing_time_safe(
            WORKSPACE_ID, DOCUMENT_ID, processing_time_seconds
        )

        if not success:
            print("Warning: Failed to save processing time to DynamoDB")

        # 처리 시간을 Human Readable 형태로 출력
        hours = int(processing_time_seconds // 3600)
        minutes = int((processing_time_seconds % 3600) // 60)
        seconds = processing_time_seconds % 60

        if hours > 0:
            time_str = str(hours) + "h " + str(minutes) + "m " + "{:.2f}".format(seconds) + "s"
        elif minutes > 0:
            time_str = str(minutes) + "m " + "{:.2f}".format(seconds) + "s"
        else:
            time_str = "{:.2f}".format(seconds) + "s"

        print("\n⏱️  Total processing time: " + time_str)
    except Exception as e:
        # 에러 발생 시에도 처리 시간 저장 (선택적)
        end_time = time.time()
        processing_time_seconds = end_time - start_time
        success = genai_core.documents.set_document_processing_time_safe(
            WORKSPACE_ID, DOCUMENT_ID, processing_time_seconds
        )

        if not success:
            print("Warning: Failed to save processing time on error")

        print("\n❌ Fatal error occurred: " + str(e))
        import traceback
        print(traceback.format_exc())

        exit_code = 1

    return exit_code


if __name__ == "__main__":
    exit_code = run_main_with_timing()

    # ECS 컨테이너에 명시적으로 종료 상태 전달
    # exit_code 0: 정상 종료
    # exit_code 1: 에러로 인한 종료
    print("\nExiting with code: " + str(exit_code))
    sys.exit(exit_code)
