# 필요한 라이브러리 임포트
from dataclasses import dataclass, field  # 데이터 클래스 정의를 위한 데코레이터와 필드
import os  # 파일 경로 조작을 위한 라이브러리
import random  # 난수 생성을 위한 라이브러리
import torch  # PyTorch 딥러닝 프레임워크
from datasets import load_dataset  # Hugging Face 데이터셋 로딩 유틸리티
from transformers import AutoTokenizer, TrainingArguments  # 트랜스포머 모델 관련 클래스
from trl.commands.cli_utils import TrlParser  # TRL(Transformer Reinforcement Learning) 명령행 파서
from transformers import (
    AutoModelForCausalLM,  # 자동 인과적 언어 모델 로더
    AutoTokenizer,  # 자동 토크나이저 로더
    BitsAndBytesConfig,  # 양자화 설정
    set_seed,  # 시드 설정
)
from trl import setup_chat_format  # 채팅 형식 설정
from peft import LoraConfig  # LoRA(Low-Rank Adaptation) 설정
from trl import SFTTrainer  # 지도 미세조정 트레이너


# Comment in if you want to use the Llama 3 instruct template but make sure to add modules_to_save
# LLAMA_3_CHAT_TEMPLATE="{% set loop_messages = messages %}{% for message in loop_messages %}{% set content = '<|start_header_id|>' + message['role'] + '<|end_header_id|>\n\n'+ message['content'] | trim + '<|eot_id|>' %}{% if loop.index0 == 0 %}{% set content = bos_token + content %}{% endif %}{{ content }}{% endfor %}{% if add_generation_prompt %}{{ '<|start_header_id|>assistant<|end_header_id|>\n\n' }}{% endif %}"

# Anthropic/Vicuna like template without the need for special tokens
# Jinja2 템플릿 형식으로 채팅 메시지 포맷 정의
# messages: 채팅 메시지 리스트
# role: 'system', 'user', 'assistant' 중 하나
# content: 실제 메시지 내용
# eos_token: 문장 끝 토큰
LLAMA_3_CHAT_TEMPLATE = (
    "{% for message in messages %}"
        "{% if message['role'] == 'system' %}"
            "{{ message['content'] }}"
        "{% elif message['role'] == 'user' %}"
            "{{ '\n\nHuman: ' + message['content'] +  eos_token }}"
        "{% elif message['role'] == 'assistant' %}"
            "{{ '\n\nAssistant: '  + message['content'] +  eos_token  }}"
        "{% endif %}"
    "{% endfor %}"
    "{% if add_generation_prompt %}"
    "{{ '\n\nAssistant: ' }}"
    "{% endif %}"
)


# ACCELERATE_USE_FSDP=1 FSDP_CPU_RAM_EFFICIENT_LOADING=1 torchrun --nproc_per_node=4 ./scripts/run_fsdp_qlora.py --config llama_3_70b_fsdp_qlora.yaml

@dataclass
class ScriptArguments:
    # 학습에 필요한 인자들을 정의하는 데이터 클래스
    train_dataset_path: str = field(  # 학습 데이터셋 경로
        default=None,
        metadata={"help": "Path to the train dataset "},
    )
    validation_dataset_path: str = field(  # 검증 데이터셋 경로
        default=None,
        metadata={"help": "Path to the validation dataset"},
    )    
    model_id: str = field(  # 사용할 모델의 ID
        default=None,
        metadata={"help": "Model ID to use for SFT training"}
    )
    max_seq_length: int = field(  # 최대 시퀀스 길이
        default=512,
        metadata={"help": "The maximum sequence length for SFT Trainer"}
    )

def training_function(script_args, training_args):
    """
    학습 함수
    Args:
        script_args: ScriptArguments 인스턴스
        training_args: TrainingArguments 인스턴스
    """
    
    # 데이터셋 로드
    train_dataset = load_dataset(
        "json",  # JSON 형식의 데이터셋
        data_files=os.path.join(script_args.train_dataset_path, "train_dataset.json"),
        split="train",  # 학습용 분할
    )
    validation_dataset = load_dataset(
        "json",
        data_files=os.path.join(script_args.validation_dataset_path, "validation_dataset.json"),
        split="train",
    )    
    ################
    # Model & Tokenizer
    ################        
    # 토크나이저 설정
    tokenizer = AutoTokenizer.from_pretrained(
        script_args.model_id,  # 모델 ID
        use_fast=True,  # 빠른 토크나이저 사용
    )
    tokenizer.pad_token = tokenizer.eos_token  # 패딩 토큰을 EOS 토큰으로 설정
    tokenizer.chat_template = LLAMA_3_CHAT_TEMPLATE  # 채팅 템플릿 설정

    # 데이터셋 템플릿 적용 함수
    def template_dataset(examples):
        """채팅 템플릿을 데이터셋에 적용"""
        return{"text": tokenizer.apply_chat_template(examples["messages"], tokenize=False)}
    
    # 데이터셋 변환
    train_dataset = train_dataset.map(template_dataset, remove_columns=["messages"])
    validation_dataset = validation_dataset.map(template_dataset, remove_columns=["messages"])

    # print random sample
    with training_args.main_process_first(
        desc="Log a few random samples from the processed training set"
    ):
        for index in random.sample(range(len(train_dataset)), 2):
            print(train_dataset[index]["text"])

    # 모델 설정
    torch_dtype = torch.bfloat16  # bfloat16 정밀도 사용
    quant_storage_dtype = torch.bfloat16  # 저장소 데이터 타입

    # 4비트 양자화 설정
    quantization_config = BitsAndBytesConfig(
        load_in_4bit=True,  # 4비트 양자화 사용
        bnb_4bit_use_double_quant=True,  # 이중 양자화 사용
        bnb_4bit_quant_type="nf4",  # NF4 양자화 타입
        bnb_4bit_compute_dtype=torch_dtype,  # 연산 데이터 타입
        bnb_4bit_quant_storage=quant_storage_dtype,  # 저장소 데이터 타입
    )

    # 모델 로드
    model = AutoModelForCausalLM.from_pretrained(
        script_args.model_id,  # 모델 ID
        quantization_config=quantization_config,  # 양자화 설정
        attn_implementation="flash_attention_2",  # 어텐션 구현 방식
        torch_dtype="auto",  # 자동 데이터 타입
        use_cache=False if training_args.gradient_checkpointing else True,  # 그래디언트 체크포인팅 설정
    )
    
    # 그래디언트 체크포인팅 활성화
    if training_args.gradient_checkpointing:
        model.gradient_checkpointing_enable()


    ################
    # PEFT
    ################

    # LoRA config based on QLoRA paper & Sebastian Raschka experiment
    # LoRA 설정
    peft_config = LoraConfig(
        lora_alpha=8,  # LoRA 스케일링 파라미터
        lora_dropout=0.05,  # 드롭아웃 비율
        r=16,  # LoRA 랭크
        bias="none",  # 바이어스 학습 비활성화
        target_modules="all-linear",  # 타겟 모듈
        task_type="CAUSAL_LM",  # 태스크 타입
        # modules_to_save = ["lm_head", "embed_tokens"] # add if you want to use the Llama 3 instruct template
    )
    
    ################
    # Training start
    ################
    # 트레이너 설정
    trainer = SFTTrainer(
        model=model,  # 모델
        args=training_args,  # 학습 인자
        train_dataset=train_dataset,  # 학습 데이터셋
        eval_dataset=validation_dataset,  # 검증 데이터셋
        dataset_text_field="text",  # 텍스트 필드
        peft_config=peft_config,  # LoRA 설정
        max_seq_length=script_args.max_seq_length,  # 최대 시퀀스 길이
        tokenizer=tokenizer,  # 토크나이저
        packing=True,  # 시퀀스 패킹
        dataset_kwargs={
            "add_special_tokens": False,  # 특수 토큰 추가 안함
            "append_concat_token": False,  # 연결 토큰 추가 안함
        },
    )
        
    # FSDP 활성화 여부 출력
    print("if trainer.is_fsdp_enabled", trainer.is_fsdp_enabled)

    # 학습 가능한 파라미터 출력
    if trainer.accelerator.is_main_process:
        trainer.model.print_trainable_parameters()

    ##########################
    # Train model
    ##########################
    # 체크포인트 설정
    checkpoint = None
    if training_args.resume_from_checkpoint is not None:
        checkpoint = training_args.resume_from_checkpoint
    
    # 학습 실행
    trainer.train(resume_from_checkpoint=checkpoint)

    ##########################
    # SAVE MODEL FOR SAGEMAKER
    ##########################
    # 모델 저장
    if trainer.is_fsdp_enabled:
        trainer.accelerator.state.fsdp_plugin.set_state_dict_type("FULL_STATE_DICT")
    trainer.save_model()

# 메인 실행 부분
if __name__ == "__main__":
    # 인자 파싱
    parser = TrlParser((ScriptArguments, TrainingArguments))
    script_args, training_args = parser.parse_args_and_config()

    # 메인 프로세스에서만 인자 출력
    if training_args.local_rank == 0:
        print("## script_args: \n", script_args)
        print("## training_args: \n", training_args)    
    
    # 그래디언트 체크포인팅 설정
    # IMPORTANT!! set use reentrant to False when we don't use FSDP    
    if training_args.gradient_checkpointing:
        training_args.gradient_checkpointing_kwargs = {"use_reentrant":False}
    
    # 난수 시드 설정
    set_seed(training_args.seed)
    
    # 학습 시작
    training_function(script_args, training_args)

