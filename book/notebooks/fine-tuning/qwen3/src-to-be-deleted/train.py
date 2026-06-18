"""
Qwen3 4B Instruct 모델 QLoRA 파인튜닝 학습 스크립트

Amazon SageMaker Training Job에서 실행되며,
TRL의 SFTTrainer를 사용하여 QLoRA 기법으로 모델을 파인튜닝합니다.
"""
import os
import random
import torch
from dataclasses import dataclass, field
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    set_seed,
    TrainingArguments,
)
from trl.commands.cli_utils import TrlParser
from trl import SFTTrainer
from peft import LoraConfig, AutoPeftModelForCausalLM


# Qwen3 프롬프트 템플릿
QWEN3_PROMPT_TEMPLATE = """<｜begin▁of▁sentence｜>{system_prompt}
<｜User｜>
{question}
<｜Assistant｜>
<think>
{thinking}
</think>

{response}
<｜end▁of▁sentence｜>"""

# 시스템 프롬프트
SYSTEM_PROMPT = """You are a medical expert with advanced knowledge in clinical reasoning, diagnostics, and treatment planning.
Below is an instruction that describes a task, paired with an input that provides further context.
Write a response that appropriately completes the request.
Before answering, think carefully about the question and create a step-by-step chain of thoughts to ensure a logical and accurate response."""


@dataclass
class ScriptArguments:
    """학습에 필요한 인자들을 정의하는 데이터 클래스"""
    model_id: str = field(
        default=None,
        metadata={"help": "사용할 모델의 Hugging Face ID 또는 S3 경로"},
    )
    train_dataset_path: str = field(
        default=None,
        metadata={"help": "학습 데이터셋 경로"},
    )
    test_dataset_path: str = field(
        default=None,
        metadata={"help": "테스트 데이터셋 경로"},
    )
    max_seq_length: int = field(
        default=1500,
        metadata={"help": "최대 시퀀스 길이"},
    )
    lora_r: int = field(
        default=8,
        metadata={"help": "LoRA 랭크"},
    )
    lora_alpha: int = field(
        default=16,
        metadata={"help": "LoRA 알파 (스케일링 팩터)"},
    )
    lora_dropout: float = field(
        default=0.1,
        metadata={"help": "LoRA 드롭아웃 비율"},
    )
    merge_weights: bool = field(
        default=True,
        metadata={"help": "학습 후 가중치 병합 여부"},
    )


def format_example(example):
    """데이터셋의 각 예제를 Qwen3 프롬프트 형식으로 변환"""
    return {
        "text": QWEN3_PROMPT_TEMPLATE.format(
            system_prompt=SYSTEM_PROMPT,
            question=example["Question"],
            thinking=example["Complex_Cot"],
            response=example["Response"],
        )
    }


def training_function(script_args, training_args):
    """메인 학습 함수"""

    # 데이터셋 로드
    train_dataset = load_dataset(
        "json",
        data_files=os.path.join(script_args.train_dataset_path, "dataset.json"),
        split="train",
    )
    test_dataset = None
    if script_args.test_dataset_path:
        test_path = os.path.join(script_args.test_dataset_path, "dataset.json")
        if os.path.exists(test_path):
            test_dataset = load_dataset("json", data_files=test_path, split="train")

    # 프롬프트 형식 적용
    train_dataset = train_dataset.map(format_example, remove_columns=train_dataset.column_names)
    if test_dataset:
        test_dataset = test_dataset.map(format_example, remove_columns=test_dataset.column_names)

    # 샘플 출력
    if training_args.local_rank <= 0:
        for idx in random.sample(range(len(train_dataset)), min(2, len(train_dataset))):
            print(f"=== 학습 데이터 샘플 [{idx}] ===")
            print(train_dataset[idx]["text"][:500])
            print("...")

    # 토크나이저 설정
    tokenizer = AutoTokenizer.from_pretrained(script_args.model_id, use_fast=True)
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    # 4비트 양자화 설정 (QLoRA)
    quantization_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_use_double_quant=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
    )

    # 모델 로드
    model = AutoModelForCausalLM.from_pretrained(
        script_args.model_id,
        quantization_config=quantization_config,
        attn_implementation="flash_attention_2",
        torch_dtype="auto",
        use_cache=False if training_args.gradient_checkpointing else True,
    )

    if training_args.gradient_checkpointing:
        model.gradient_checkpointing_enable()

    # LoRA 설정
    peft_config = LoraConfig(
        lora_alpha=script_args.lora_alpha,
        lora_dropout=script_args.lora_dropout,
        r=script_args.lora_r,
        bias="none",
        target_modules="all-linear",
        task_type="CAUSAL_LM",
    )

    # SFTTrainer 설정 및 학습 시작
    trainer = SFTTrainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=test_dataset,
        processing_class=tokenizer,
        peft_config=peft_config,
    )

    if training_args.local_rank <= 0:
        trainer.model.print_trainable_parameters()

    # 체크포인트에서 재개
    checkpoint = None
    if training_args.resume_from_checkpoint is not None:
        checkpoint = training_args.resume_from_checkpoint

    # 학습 실행
    trainer.train(resume_from_checkpoint=checkpoint)

    # 모델 저장
    if trainer.is_fsdp_enabled:
        trainer.accelerator.state.fsdp_plugin.set_state_dict_type("FULL_STATE_DICT")
    trainer.save_model()

    # 가중치 병합
    if script_args.merge_weights and not trainer.is_fsdp_enabled:
        print("LoRA 가중치를 베이스 모델에 병합합니다...")
        del model
        torch.cuda.empty_cache()

        merged_model = AutoPeftModelForCausalLM.from_pretrained(
            training_args.output_dir,
            torch_dtype=torch.float16,
            low_cpu_mem_usage=True,
        )
        merged_model = merged_model.merge_and_unload()
        merged_model.save_pretrained(
            training_args.output_dir,
            safe_serialization=True,
            max_shard_size="2GB",
        )
        tokenizer.save_pretrained(training_args.output_dir)
        print(f"병합된 모델 저장 완료: {training_args.output_dir}")


if __name__ == "__main__":
    parser = TrlParser((ScriptArguments, TrainingArguments))
    script_args, training_args = parser.parse_args_and_config()

    if training_args.local_rank <= 0:
        print("## ScriptArguments: \n", script_args)
        print("## TrainingArguments: \n", training_args)

    if training_args.gradient_checkpointing:
        training_args.gradient_checkpointing_kwargs = {"use_reentrant": False}

    set_seed(training_args.seed)
    training_function(script_args, training_args)
