import argparse
import os
import sys
import uuid
import boto3
s3_client = boto3.client("s3")

here = os.path.dirname(__file__)
sys.path.append(here + "/../../src/batch-jobs/file-import-batch-job")
sys.path.append(here + "/../../src/lambda/python-sdk/python")

# IaC (CloudFormation)로 생성된 리소스의 이름을 가져오기 위한 유틸리티 함수
def get_cloudformation_output(stack_name, output_key, region="ap-northeast-2"):
    cf_client = boto3.client('cloudformation', region_name=region)
    response = cf_client.describe_stacks(StackName=f"{stack_name}")
    outputs = response['Stacks'][0].get('Outputs', [])
    for output in outputs:
        if output['OutputKey'] == output_key:
            return output['OutputValue']
    return None

# TODO: Prefix 고려할 것.
STACK_NAME = "AwsGenAICaesarStack"
def set_required_env_vars(prefix=""):
    # 파일 적재에 필요한 환경 변수 설정 - From CloudFormation
    # 이는 파일 적재 배치 작업 (file_import_job_main.py)에서 필요로 하는 환경 변수들입니다.
    #   - See: src/batch-jobs/file-import-batch-job/file_import_job_main.py
    vars_to_set = {
        "CONFIG_PARAMETER_NAME": "SharedConfigParameterName",
        "WORKSPACES_TABLE_NAME": "WorkspacesTableName",
        "DOCUMENTS_TABLE_NAME": "DocumentsTableName",
        "UPLOAD_BUCKET_NAME": "DataImportUploadBucketName",
        "PROCESSING_BUCKET_NAME": "DataImportProcessingBucketName",
        "OPEN_SEARCH_COLLECTION_ENDPOINT": "OpenSearchCollectionEndpoint"
    }
    for var, output_key in vars_to_set.items():
        if var not in os.environ or not os.environ[var]:
            value = get_cloudformation_output(
                stack_name=f"{prefix}{STACK_NAME}",
                output_key=output_key,
                region=os.environ.get("AWS_REGION", "ap-northeast-2")
            )
            if value is not None:
                os.environ[var] = value
                print(f"Environment variable {var} set to: {value}")
            else:
                raise ValueError(f"Could not retrieve value for {var} from CloudFormation stack {STACK_NAME} outputs {output_key}.")

    # 상수로부터
    vars_to_set_direct = {
        "DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME": "by_compound_key_idx",
        "DOCUMENTS_BY_STATUS_INDEX": "by_status_idx"
    }
    for var, value in vars_to_set_direct.items():
        if var not in os.environ or not os.environ[var]:
            os.environ[var] = value
            print(f"Environment variable {var} set to: {value}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="File Import (RAG-X) Batch Job Test")

    # .env 파일 경로
    parser.add_argument(
        "-e",
        "--env",
        type=str,
        default=os.path.join(os.path.dirname(__file__), "../../.env"),
        help=".env 파일의 경로 (기본값: 프로젝트 루트 경로의 .env)",
    )

    # 임포트할 파일 경로
    parser.add_argument(
        "-f",
        "--file_path",
        type=str,
        default="./sample-files/youth-dream.pdf",
        help="임포트할 파일의 경로 (필수)",
    )

    # 워크스페이스 ID: MCP 모드일 때는 환경 변수로 지정됨
    parser.add_argument(
        "-w",
        "--workspace_id",
        type=str,
        default=None,
        help="워크스페이스 ID (기본값: None)",
    )
    
    # CloudFormation 스택 이름 접두사
    parser.add_argument(
        "-p",
        "--stack_prefix",
        type=str,
        default="",
        help="CloudFormation 스택 이름 접두사 (기본값: 빈 문자열)",
    )

    args = parser.parse_args()
    print(f"Importing file from {args.file_path}")
    print(f"Loading environment variables from {args.env}")
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=args.env, override=True)

    if args.workspace_id:
        os.environ["WORKSPACE_ID"] = args.workspace_id

    if not os.environ.get("WORKSPACE_ID"):
        raise ValueError("워크스페이스 ID를 제공해야 합니다. -w 혹은 --workspace_id 매개변수를 입력하거나 환경 변수 WORKSPACE_ID를 설정하세요 (export 명령 혹은 .env 파일 내).")

    set_required_env_vars(prefix=args.stack_prefix)

    print("############## Environment Variables: ##############")
    for key in sorted(os.environ.keys()):
        print(f"{key}: {os.environ[key]}")
    print("############## End of Environment Variables ##############")

    # Upload the specified file to the S3 bucket.
    aws_region = os.environ.get("AWS_REGION", "ap-northeast-2")
    file_path = args.file_path
    filename = os.path.basename(file_path)
    extension = os.path.splitext(file_path)[-1].lower()
    # Calculate the size of the file to be uploaded.
    file_size = os.path.getsize(file_path)

    # Create document through genai_core, which will add item in the document DynamoDB table.
    from genai_core.documents import create_document
    result = create_document(
        workspace_id=os.environ["WORKSPACE_ID"],
        document_type="file",
        path=filename,
        title=filename,
        size_in_bytes=file_size,
    )
    if not result:
        raise ValueError("Document creation failed. Please check the provided parameters and try again.")

    upload_bucket_name = os.environ.get("UPLOAD_BUCKET_NAME", "upload-bucket")
    document_id = os.environ["DOCUMENT_ID"] = result["document_id"]
    file_upload_object_key = f"{os.environ['WORKSPACE_ID']}/{filename}"

    # 파일 업로드
    try:
        print(f"Uploading file to S3 bucket: s3://{upload_bucket_name}/{file_upload_object_key}")
        s3_client.upload_file(
            Bucket=upload_bucket_name,
            Filename=file_path,
            Key=file_upload_object_key
        )
        print(f"File uploaded successfully at: s3://{upload_bucket_name}/{file_upload_object_key}")
    finally:
        pass

    # Set the environment variable as needed by the file import batch job main.py.
    # os.environ["WORKSPACE_ID"]    # Already set from command line argument or .env file.
    os.environ["INPUT_BUCKET_NAME"] = upload_bucket_name
    os.environ["INPUT_OBJECT_KEY"] = file_upload_object_key
    # os.environ["PROCESSING_BUCKET_NAME"]  # Already set from the CloudFormation outputs.
    os.environ["PROCESSING_OBJECT_KEY"] = f"{os.environ['WORKSPACE_ID']}/{document_id}/content.txt"
    os.environ["AUGMENT_CHUNKS"] = "false"

    # This should be all after the environment variables are set.
    from file_import_job_main import main as import_batch_job_main

    # Trigger the file import batch job.
    import_batch_job_main()
