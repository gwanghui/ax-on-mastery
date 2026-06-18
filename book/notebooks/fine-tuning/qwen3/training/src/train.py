import os
import datetime
from typing import Dict, Optional
from dataclasses import dataclass, field

from accelerate import Accelerator

from huggingface_hub import snapshot_download
from datasets import load_dataset

import mlflow

import torch

from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, TrainingArguments, set_seed
from peft import AutoPeftModelForCausalLM, LoraConfig, prepare_model_for_kbit_training

from trl import SFTTrainer, TrlParser

import subprocess

# ============================================================================
# 스크립트 인자 정의
# ============================================================================

@dataclass
class ScriptArguments:
    """
    파인튜닝 스크립트 실행에 필요한 커스텀 인자 정의.
    TrainingArguments와 함께 TrlParser를 통해 커맨드라인에서 파싱됨.
    """

    # 데이터셋 청킹 시 사용할 토큰 수 (현재 직접 사용되지 않으나 확장용으로 보존)
    chunk_size: Optional[int] = field(
        default=2048,
        metadata={"help": "chunk_size"}
    )

    # SFT 학습 시 입력 시퀀스의 최대 길이 (이보다 긴 시퀀스는 잘림)
    max_seq_length: int = field(
        default=512,
        metadata={"help": "The maximum sequence length for SFT Trainer"}
    )

    # LoRA rank — 낮을수록 파라미터 수가 적고 학습이 빠르지만, 표현력이 줄어듦
    lora_r: Optional[int] = field(
        default=8,
        metadata={"help": "lora_r"}
    )

    # LoRA alpha — scaling factor로, 일반적으로 r의 2배를 사용
    lora_alpha: Optional[int] = field(
        default=16,
        metadata={"help": "lora_dropout"}
    )

    # LoRA 드롭아웃 비율 — 과적합 방지를 위한 정규화
    lora_dropout: Optional[float] = field(
        default=0.1,
        metadata={"help": "lora_dropout"}
    )

    # True이면 학습 후 LoRA 어댑터를 베이스 모델에 병합하여 단일 모델로 저장
    merge_weights: Optional[bool] = field(
        default=False,
        metadata={"help": "Merge adapter with base model"}
    )

    # MLflow 트래킹 서버 URI (SageMaker MLflow ARN 등)
    mlflow_uri: Optional[str] = field(
        default=None,
        metadata={"help": "MLflow tracking ARN"}
    )

    # MLflow 실험 이름 — 여러 학습 실행을 그룹화하는 데 사용
    mlflow_experiment_name: Optional[str] = field(
        default=None,
        metadata={"help": "MLflow experiment name"}
    )

    # 파인튜닝할 베이스 모델 ID (HuggingFace repo ID, S3 경로, 또는 로컬 경로)
    model_id: str = field(
        default=None,
        metadata={"help": "Model ID to use for SFT training"}
    )

    # HuggingFace Hub 인증 토큰 (게이티드 모델 다운로드 시 필요)
    token: str = field(
        default=None,
        metadata={"help": "Hugging Face API token"}
    )

    # 학습 데이터셋 경로 (dataset.json 파일이 포함된 디렉토리)
    train_dataset_path: Optional[str] = field(
        default=None,
        metadata={"help": "Path to the training dataset"}
    )

    # 평가 데이터셋 경로 (선택사항, 제공 시 학습 중 평가 수행)
    test_dataset_path: Optional[str] = field(
        default=None,
        metadata={"help": "Path to the test dataset"}
    )


# ============================================================================
# 분산 학습 초기화
# ============================================================================

def init_distributed():
    """분산 학습 초기화 - 환경 변수가 없으면 단일 GPU 모드로 동작"""
    # 분산 학습 환경 변수가 설정되어 있는지 확인
    if "RANK" in os.environ and "WORLD_SIZE" in os.environ:
        # 분산 학습 모드
        torch.distributed.init_process_group(backend="nccl", timeout=datetime.timedelta(seconds=5400))
        local_rank = int(os.environ["LOCAL_RANK"])
        torch.cuda.set_device(local_rank)
        return local_rank
    else:
        # 단일 GPU 모드
        if torch.cuda.is_available():
            local_rank = 0
            torch.cuda.set_device(local_rank)
            return local_rank
        else:
            # CPU 모드
            return -1


# ============================================================================
# 모델 다운로드
# ============================================================================

def download_model(model_name):
    """
    모델을 다운로드하여 로컬 경로에 저장.
    S3, 로컬 경로, HuggingFace Hub 중 소스를 자동 감지하여 처리.
    """

    destination = "/tmp/tmp_folder"

    os.makedirs(destination, exist_ok=True)

    # S3 경로인 경우 AWS CLI로 복사
    if model_name.startswith("s3://"):
        print(f"Downloading model from S3: {model_name}")
        subprocess.run(['aws', 's3', 'cp', model_name, destination, '--recursive', '--quiet'])
    elif os.path.isdir(model_name):
        # 로컬 경로가 존재하면 복사 없이 해당 경로를 그대로 사용
        print(f"Using local model: {model_name}")
        destination = model_name
    else:
        # HuggingFace Hub에서 스냅샷 다운로드
        print(f"Downloading model from HF: {model_name}")
        snapshot_download(repo_id=model_name, local_dir=destination)

    print(f"Model {model_name} available at {destination}")
    return destination


# ============================================================================
# 환경 변수 설정 유틸리티
# ============================================================================

def set_custom_env(env_vars: Dict[str, str]) -> None:
    """
    커스텀 환경 변수를 설정하는 유틸리티 함수.
    타입 검증 후 os.environ에 반영하고 설정된 값을 출력.

    Args:
        env_vars: 설정할 환경 변수 딕셔너리 (키: 변수명, 값: 변수값)

    Raises:
        TypeError: env_vars가 딕셔너리가 아닌 경우
        ValueError: 키 또는 값이 문자열이 아닌 경우
    """
    if not isinstance(env_vars, dict):
        raise TypeError("env_vars must be a dictionary")

    for key, value in env_vars.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise ValueError("All keys and values in env_vars must be strings")

    os.environ.update(env_vars)

    # 설정된 환경 변수 출력
    print("Updated environment variables:")
    for key, value in env_vars.items():
        print(f"  {key}: {value}")


# ============================================================================
# 데이터셋 로드
# ============================================================================

def load_data(training_data_location, test_data_location):
    """
    학습 및 평가 데이터셋을 JSON 파일에서 로드.
    각 경로 하위의 dataset.json 파일을 읽어 HuggingFace Dataset 객체로 반환.
    """
    # 학습 데이터셋 로드
    train_ds = load_dataset(
        "json",
        data_files=os.path.join(training_data_location, "dataset.json"),
        split="train"
    )

    # 평가 데이터셋 로드 (경로가 지정된 경우에만)
    if script_args.test_dataset_path:
        test_ds = load_dataset(
            "json",
            data_files=os.path.join(test_data_location, "dataset.json"),
            split="train"
        )
    else:
        test_ds = None

    return train_ds, test_ds


# ============================================================================
# 메인 학습 함수
# ============================================================================

def train(script_args, training_args):
    """
    QLoRA 파인튜닝의 전체 파이프라인을 실행하는 메인 함수.
    1) 시드 설정 → 2) 모델 다운로드 → 3) 토크나이저 로드 →
    4) 데이터셋 로드 → 5) 양자화 설정 → 6) 모델 로드 →
    7) LoRA 설정 → 8) SFTTrainer로 학습 → 9) 모델 저장/병합
    """

    # 재현성을 위한 랜덤 시드 고정
    set_seed(training_args.seed)

    # MLflow 트래킹 활성화 여부 판단 (URI와 실험명이 모두 유효해야 활성화)
    mlflow_enabled = (
        script_args.mlflow_uri is not None
        and script_args.mlflow_experiment_name is not None
        and script_args.mlflow_uri != ""
        and script_args.mlflow_experiment_name != ""
    )

    # Accelerator 초기화 — 분산 학습 환경을 자동으로 감지하고 설정
    accelerator = Accelerator()

    # HuggingFace 토큰이 제공된 경우 환경 변수에 설정
    if script_args.token is not None:
        os.environ.update({"HF_TOKEN": script_args.token})
        accelerator.wait_for_everyone()

    # ── 모델 다운로드 (단일/다중 노드 환경 분기) ──
    # 단일 노드: 메인 프로세스만 다운로드하여 디스크 I/O 충돌 방지
    # 다중 노드: 각 노드에서 독립적으로 다운로드 (공유 파일시스템이 없을 수 있음)
    if int(os.environ.get("SM_HOST_COUNT", 1)) == 1:
        if accelerator.is_main_process:
            model_location = download_model(script_args.model_id)
        else:
            model_location = None
    else:
        model_location = download_model(script_args.model_id)

    # 모든 프로세스가 다운로드 완료를 대기
    accelerator.wait_for_everyone()

    # 로컬 경로 사용 시 main process의 경로를 다른 프로세스에도 전달
    if model_location is None:
        model_location = script_args.model_id if os.path.isdir(script_args.model_id) else "/tmp/tmp_folder"

    # ── 토크나이저 로드 ──
    tokenizer = AutoTokenizer.from_pretrained(model_location)

    # 패딩 토큰을 EOS 토큰으로 설정 (Qwen3 등 pad_token이 없는 모델 대응)
    tokenizer.pad_token = tokenizer.eos_token

    # # 데이터셋 토큰화 및 청킹 (비활성화됨 — SFTTrainer가 내부적으로 처리)
    # lm_train_dataset = train_ds.map(
    #     lambda sample: tokenizer(sample["text"]), remove_columns=list(train_ds.features)
    # )

    # if test_ds is not None:
    #     lm_test_dataset = test_ds.map(
    #         lambda sample: tokenizer(sample["text"]), remove_columns=list(train_ds.features)
    #     )

    #     print(f"Total number of test samples: {len(lm_test_dataset)}")
    # else:
    #     lm_test_dataset = None

    # ── 데이터셋 로드 ──
    train_ds, test_ds = load_data(script_args.train_dataset_path, script_args.test_dataset_path)

    # 모든 프로세스가 데이터 로딩 완료를 대기
    accelerator.wait_for_everyone()

    # ── 정밀도(precision) 및 모델 설정 ──
    # bf16: 메모리 효율적이며 대부분의 최신 GPU에서 지원 (A100, H100 등)
    # fp16: 구형 GPU 호환, 오버플로우 위험이 있으나 널리 지원됨
    # fp32: 기본값, 메모리 사용량이 가장 크지만 정밀도 최고
    if training_args.bf16:
        print("bf16 enabled (flash_attention_2 disabled for compatibility)")
        torch_dtype = torch.bfloat16

        model_configs = {
            # Flash Attention 2 비활성화 — 로컬에서 CUDA 개발 툴킷 설치 없이 사용하기 위함
            # "attn_implementation": "flash_attention_2",
            "torch_dtype": torch_dtype,
        }
    elif training_args.fp16:
        torch_dtype = torch.float16

        model_configs = {
            "torch_dtype": torch_dtype,
        }
    else:
        torch_dtype = torch.float32

        model_configs = {
            "torch_dtype": torch_dtype,
        }

    print(f"torch_dtype = {torch_dtype}")

    # ── FSDP(Fully Sharded Data Parallel) 설정 ──
    # FSDP가 활성화된 경우 양자화 스토리지 타입과 gradient checkpointing 설정을 조정
    if training_args.fsdp is not None and training_args.fsdp != "" and training_args.fsdp_config is not None and len(training_args.fsdp_config) > 0:

        bnb_config_params = {
            "bnb_4bit_quant_storage": torch_dtype
        }

        trainer_configs = {
            "fsdp": training_args.fsdp,
            "fsdp_config": training_args.fsdp_config,
            "gradient_checkpointing_kwargs": {"use_reentrant": False}
        }
    else:
        bnb_config_params = dict()
        trainer_configs = {
            "gradient_checkpointing": training_args.gradient_checkpointing,
        }

    # ── BitsAndBytes 4비트 양자화 설정 (QLoRA 핵심) ──
    # load_in_4bit: 모델 가중치를 4비트로 양자화하여 로드
    # bnb_4bit_use_double_quant: 양자화 상수도 양자화 (추가 메모리 절약)
    # bnb_4bit_quant_type: NF4 (Normal Float 4) — 정규분포 가중치에 최적화된 양자화 타입
    # bnb_4bit_compute_dtype: 연산 시 사용할 데이터 타입 (bf16/fp16으로 디양자화 후 연산)
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_use_double_quant=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch_dtype,
        **bnb_config_params
    )

    # ── 베이스 모델 로드 ──
    # 4비트 양자화된 상태로 모델을 로드 (GPU 메모리 사용량 대폭 감소)
    # use_cache=False: gradient checkpointing 사용 시 KV 캐시 비활성화 필요
    model = AutoModelForCausalLM.from_pretrained(
        model_location,
        trust_remote_code=True,
        quantization_config=bnb_config,
        use_cache=not training_args.gradient_checkpointing,
        cache_dir="/tmp/.cache",
        **model_configs
    )

    # ── k-bit 학습 준비 ──
    # FSDP 미사용 시: prepare_model_for_kbit_training으로 양자화 모델의 학습 가능하게 설정
    # FSDP 사용 시: FSDP가 자체적으로 모델을 준비하므로 gradient checkpointing만 활성화
    if training_args.fsdp is None and training_args.fsdp_config is None:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=training_args.gradient_checkpointing)

        if training_args.gradient_checkpointing:
            model.gradient_checkpointing_enable()
    else:
        if training_args.gradient_checkpointing:
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})

    # ── LoRA 설정 ──
    # r: LoRA 행렬의 rank (낮을수록 파라미터 적음)
    # lora_alpha: 스케일링 팩터 (alpha/r 비율로 LoRA 출력이 스케일됨)
    # target_modules="all-linear": 모든 Linear 레이어에 LoRA 적용
    # task_type="CAUSAL_LM": 인과적 언어 모델링 태스크
    peft_config = LoraConfig(
        r=script_args.lora_r,
        lora_alpha=script_args.lora_alpha,
        target_modules="all-linear",
        lora_dropout=script_args.lora_dropout,
        bias="none",
        task_type="CAUSAL_LM"
    )

    print(f"max_seq_length: {script_args.max_seq_length}")

    # ── 학습 설정 오버라이드 ──
    # 중간 체크포인트 저장 비활성화 (최종 모델만 저장)
    # 매 스텝마다 로그 기록하여 학습 진행 상황 모니터링
    print("Disabling checkpointing and setting up logging")
    training_args.save_strategy="no"
    training_args.logging_strategy="steps"
    training_args.logging_steps=1
    training_args.log_on_each_node=False
    training_args.ddp_find_unused_parameters=False

    # ── SFTTrainer 초기화 ──
    # SFTTrainer는 TRL 라이브러리의 Supervised Fine-Tuning 전용 트레이너
    # 내부적으로 데이터셋 포맷팅, 토큰화, 패딩을 자동 처리
    trainer = SFTTrainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=test_ds if test_ds is not None else None,
        processing_class=tokenizer,
        peft_config=peft_config
    )

    # 메인 프로세스에서만 학습 가능한 파라미터 수 출력 (LoRA 적용 후)
    if trainer.accelerator.is_main_process:
        trainer.model.print_trainable_parameters()

    # ── 학습 실행 ──
    # MLflow가 활성화된 경우 실행(run)을 시작하고 데이터셋 정보를 로깅
    if mlflow_enabled:
        print("MLflow tracking under ", script_args.mlflow_experiment_name)
        mlflow.start_run(run_name=os.environ.get("MLFLOW_RUN_NAME", None))
        train_dataset_mlflow = mlflow.data.from_pandas(train_ds.to_pandas(), name="train_dataset")
        mlflow.log_input(train_dataset_mlflow, context="train")

        if test_ds is not None:
            test_dataset_mlflow = mlflow.data.from_pandas(test_ds.to_pandas(), name="test_dataset")
            mlflow.log_input(test_dataset_mlflow, context="test")

        trainer.train()
    else:
        trainer.train()

    # ── FSDP 상태 딕셔너리 설정 ──
    # FSDP 사용 시 모델 저장 전에 FULL_STATE_DICT로 설정하여 완전한 모델 가중치를 수집
    if trainer.is_fsdp_enabled:
        trainer.accelerator.state.fsdp_plugin.set_state_dict_type("FULL_STATE_DICT")

    # ── 모델 저장 ──
    if script_args.merge_weights:
        # 어댑터 병합 모드: LoRA 어댑터를 베이스 모델에 통합하여 단일 모델로 저장
        # 추론 시 별도의 어댑터 로딩이 불필요해지므로 배포가 간편해짐
        print(f"merge adapter weights: {script_args.merge_weights}")
        output_dir = "/tmp/model"

        # 먼저 4비트 양자화된 LoRA 모델을 임시 디렉토리에 저장
        trainer.save_model(output_dir)

        if accelerator.is_main_process:
            # 기존 모델 메모리 해제 (병합을 위해 새로 로드해야 하므로)
            print("clearing memory...")
            del model
            del trainer

            print("emptying cuda cache...")
            torch.cuda.empty_cache()

            # PEFT 모델로 다시 로드 (float16으로 디양자화)
            print("loading base model...")
            model = AutoPeftModelForCausalLM.from_pretrained(
                output_dir,
                torch_dtype=torch.float16,
                low_cpu_mem_usage=True,
                trust_remote_code=True,
            )

            # LoRA 어댑터를 베이스 모델에 병합 (가중치를 직접 더함)
            print("merging adapter with base...")
            model = model.merge_and_unload()

            # 병합된 최종 모델을 safetensors 형식으로 저장
            print("saving merged model...")
            model.save_pretrained(
                training_args.output_dir,
                safe_serialization=True
            )
    else:
        # 어댑터만 저장 모드: LoRA 어댑터 가중치만 별도 저장
        # 추론 시 베이스 모델 + 어댑터를 따로 로드하여 사용
        print(f"merge adapter weights: {script_args.merge_weights}")
        trainer.save_model(training_args.output_dir)

    # 토크나이저 저장 (메인 프로세스에서만 — 중복 저장 방지)
    if accelerator.is_main_process:
        tokenizer.save_pretrained(training_args.output_dir)

    # 모든 프로세스가 저장 완료를 대기한 후 종료
    accelerator.wait_for_everyone()


# ============================================================================
# 스크립트 엔트리포인트
# ============================================================================

if __name__ == "__main__":
    # 분산 학습 초기화 (단일 GPU도 지원)
    local_rank = init_distributed()

    # 분산 학습 환경에서만 barrier 실행 (모든 프로세스 동기화)
    if torch.distributed.is_initialized():
        torch.distributed.barrier(device_ids=[local_rank])

    # 커맨드라인 인자 파싱 (ScriptArguments + TrainingArguments)
    parser = TrlParser((ScriptArguments, TrainingArguments))
    script_args, training_args = parser.parse_args_and_config()

    # HuggingFace Hub 고속 전송 활성화 (hf_transfer 라이브러리 사용)
    set_custom_env({"HF_HUB_ENABLE_HF_TRANSFER": "1"})

    # ── MLflow 초기화 ──
    # URI와 실험명이 모두 유효한 경우에만 MLflow 트래킹 활성화
    # 시스템 메트릭(GPU 사용률 등) 자동 로깅 및 학습 메트릭 자동 기록 설정
    if script_args.mlflow_uri is not None and script_args.mlflow_experiment_name is not None and \
        script_args.mlflow_uri != "" and script_args.mlflow_experiment_name != "":
        print("mlflow init")
        mlflow.enable_system_metrics_logging()
        mlflow.autolog()
        mlflow.set_tracking_uri(script_args.mlflow_uri)
        mlflow.set_experiment(script_args.mlflow_experiment_name)

        # MLflow 실행 이름에 타임스탬프를 추가하여 실행 간 구분 용이하게 설정
        current_datetime = datetime.datetime.now()
        formatted_datetime = current_datetime.strftime("%Y-%m-%d-%H-%M")
        set_custom_env({"MLFLOW_RUN_NAME": f"Fine-tuning-{formatted_datetime}"})
        set_custom_env({"MLFLOW_EXPERIMENT_NAME": script_args.mlflow_experiment_name})

    # 학습 실행
    train(script_args, training_args)
