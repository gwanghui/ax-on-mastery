import os
import shutil
import subprocess  # nosec B404
from pathlib import Path

import boto3
from huggingface_hub import snapshot_download
from tenacity import retry, stop_after_attempt, wait_exponential
import botocore.exceptions

# 허깅페이스 다운로드 재시도 설정
os.environ['HF_HUB_DOWNLOAD_TIMEOUT'] = '600'  # 600초

@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=4, max=20)
)
def download_model_with_retry(model_id, local_dir, local_dir_use_symlinks):
    return snapshot_download(
        model_id,
        local_dir=local_dir,
        local_dir_use_symlinks=local_dir_use_symlinks
    )


# 모델 빌드 버킷 작업
s3_client = boto3.client("s3")
# 모델 다운로드 버킷 작업
s3_resource = boto3.resource("s3")
# AWS Account ID 가져오기
sts_client = boto3.client("sts")
account_id = sts_client.get_caller_identity()["Account"]

# 환경 변수
region = os.getenv("AWS_REGION", "ap-northeast-2")
region_short = os.getenv("AWS_REGION_SHORT", "apne2")
local_model_folder = os.getenv("LOCAL_MODEL_FOLDER", "./model")
build_bucket = os.getenv("BUILD_BUCKET", "")
model_bucket = os.getenv("MODEL_BUCKET", f"ax-on-mastery-sm-models-{account_id}-{region_short}")
model_bucket_obj = s3_resource.Bucket(model_bucket)
# Model IDs: e.g., "sentence-transformers/all-MiniLM-L6-v2,Dongjin-kr/ko-reranker"
model_ids = os.getenv("MODEL_ID", "")
models_list = list(map(lambda val: val.strip(), model_ids.split(",")))
models_num = len(models_list)

print(f"Using build bucket: {build_bucket}", flush=True)
print(f"Model IDs: {model_ids}", flush=True)

# 출력 폴더 초기화
out_folder = Path("out")
if out_folder.exists():
    shutil.rmtree(str(out_folder))
out_folder.mkdir(exist_ok=True)

print(f"Creating new code folder: {out_folder}/code", flush=True)
model_code_folder = out_folder / "code"
model_code_folder.mkdir(exist_ok=True)

print(f"Copying contents from {local_model_folder} to {model_code_folder}", flush=True)
shutil.copytree(local_model_folder, str(model_code_folder), dirs_exist_ok=True)

# 다중 모델 지원
for model_id in models_list:
    # (2025-04-26) KSH: 유지보수를 위해 단일/멀티 모델 통합
    model_name = model_id.split("/")[-1]
    model_folder = out_folder / model_name
    if model_folder.exists():
        shutil.rmtree(str(model_folder))
    model_folder.mkdir(exist_ok=True)

    print(f"Model folder prepared: {model_folder}", flush=True)

    prefix = f"{model_name}/"
    found_in_s3 = False
    # print(f"Downloading model snapshot from s3://{model_bucket}/{prefix} → {model_folder}", flush=True)

    try:
        print(f"Trying to download model from s3://{model_bucket}/{prefix} → {model_folder}", flush=True)
        objects = list(model_bucket_obj.objects.filter(Prefix=prefix))
        if objects:
            for obj in objects:
                if obj.key.endswith("/"):
                    continue
                relative_path = os.path.relpath(obj.key, prefix)
                local_path = model_folder / relative_path
                os.makedirs(local_path.parent, exist_ok=True)
                print(f"Downloading: s3://{model_bucket}/{obj.key} → {local_path}", flush=True)
                model_bucket_obj.download_file(obj.key, str(local_path))
            found_in_s3 = True
            print(f"✅ Model downloaded from S3 into: {model_folder}", flush=True)
        else:
            print(f"⚠️ No files found under S3 prefix {prefix}. Will fallback to Hugging Face.", flush=True)
    # except botocore.exceptions.BotoCoreError as e:
    # except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError) as e:
    except Exception as e:
        print(f"⚠️ S3 download failed with error: {e}. Will fallback to Hugging Face.", flush=True)

    if not found_in_s3:
        print(f"Fallback: Downloading model from Hugging Face Hub: {model_id} into {model_folder}", flush=True)
        download_model_with_retry(
            model_id,
            local_dir=str(model_folder),
            local_dir_use_symlinks=False
        )
        print(f"✅ Model downloaded from Hugging Face into: {model_folder}", flush=True)

print(f"Compressing the out folder: {out_folder}", flush=True)

current_folder = os.getcwd()
print(f"Current folder: {current_folder}")
os.chdir(str(out_folder))

print(f"Compressing the model folder: {out_folder}", flush=True)
command = "tar -cf model.tar.gz --use-compress-program=pigz *"
print(f"Running command: {command}", flush=True)
subprocess.run(
    command, shell=True, check=True
)  # nosec B602 Command is not user provided
print(f"Model folder compressed: {out_folder}")
print(f"Moving back to: {current_folder}")
os.chdir(current_folder)

print(f"Uploading the model to S3 bucket: {build_bucket}", flush=True)
s3_client.upload_file(out_folder.joinpath("model.tar.gz"), build_bucket, "out/model.tar.gz")
model_data = f"s3://{build_bucket}/out/model.tar.gz"

print(f"✅ Model archive uploaded to: {model_data}")
