#!/usr/bin/env python3
"""
list-bedrock-models.py

Bedrock에서 사용 가능한 On-Demand Foundation Model과 Inference Profile 목록을 조회합니다.

Co-authored with Claude Code (Anthropic Claude Opus 4.7).

Usage:
    python scripts/list-bedrock-models.py [OPTIONS]

Options:
    --region REGION         AWS 리전 지정 (기본값: $AWS_REGION / $AWS_DEFAULT_REGION / ap-northeast-2)
    --provider PROVIDER     프로바이더별 필터링 (예: anthropic, amazon, meta, cohere, ai21, mistral, stability)
    --output-modality M     출력 모달리티 필터링 (예: TEXT, IMAGE, EMBEDDING)
    --input-modality M      입력 모달리티 필터링 (예: TEXT, IMAGE)
    --active-only           ACTIVE 상태인 모델만 표시
    --json                  JSON 형식으로 전체 출력

Examples:
    python scripts/list-bedrock-models.py
    python scripts/list-bedrock-models.py --region us-east-1
    python scripts/list-bedrock-models.py --provider anthropic
    python scripts/list-bedrock-models.py --output-modality TEXT --active-only
    python scripts/list-bedrock-models.py --json
"""

import argparse
import json
import os
import sys
from collections import Counter

import boto3
from botocore.exceptions import ClientError, NoCredentialsError

SEPARATOR = "=" * 120
SUB_SEPARATOR = "-" * 120


def print_section(title: str):
    print(f"\n{SEPARATOR}")
    print(f"  {title}")
    print(f"{SEPARATOR}\n")


def get_caller_identity(sts_client) -> dict:
    """AWS 자격 증명 확인"""
    try:
        return sts_client.get_caller_identity()
    except (ClientError, NoCredentialsError):
        print("ERROR: AWS credentials are not configured or have expired.")
        print()
        print("Please configure your credentials using one of the following methods:")
        print("  1. aws configure")
        print("  2. export AWS_ACCESS_KEY_ID=... && export AWS_SECRET_ACCESS_KEY=...")
        print("  3. export AWS_PROFILE=your-profile")
        print("  4. Use an IAM role (EC2 instance profile, ECS task role, etc.)")
        sys.exit(1)


def list_foundation_models(bedrock_client, args) -> list:
    """ON_DEMAND Foundation Model 목록 조회"""
    api_args = {"byInferenceType": "ON_DEMAND"}

    if args.provider:
        api_args["byProvider"] = args.provider
    if args.output_modality:
        api_args["byOutputModality"] = args.output_modality
    if args.input_modality:
        api_args["byInputModality"] = args.input_modality

    try:
        response = bedrock_client.list_foundation_models(**api_args)
    except ClientError as e:
        print(f"ERROR: Failed to call bedrock list-foundation-models: {e}")
        print("Ensure you have the 'bedrock:ListFoundationModels' permission.")
        sys.exit(1)

    models = response.get("modelSummaries", [])

    if args.active_only:
        models = [
            m for m in models
            if m.get("modelLifecycle", {}).get("status") == "ACTIVE"
        ]

    return models


def list_inference_profiles(bedrock_client) -> list:
    """Inference Profile 목록 조회"""
    try:
        response = bedrock_client.list_inference_profiles()
    except ClientError as e:
        print(f"ERROR: Failed to call bedrock list-inference-profiles: {e}")
        print("Ensure you have the 'bedrock:ListInferenceProfiles' permission.")
        sys.exit(1)

    return response.get("inferenceProfileSummaries", [])


def print_model_table(models: list):
    """Foundation Model 테이블 출력"""
    header = (
        f"{'MODEL ID':<55} {'PROVIDER':<20} {'STATUS':<10} "
        f"{'INPUT':<28} {'OUTPUT':<20} {'STREAMING':<10}"
    )
    print(header)
    print(SUB_SEPARATOR)

    for m in models:
        model_id = m.get("modelId", "N/A")
        provider = m.get("providerName", "N/A")
        status = m.get("modelLifecycle", {}).get("status", "N/A")
        input_mod = ",".join(m.get("inputModalities", []))
        output_mod = ",".join(m.get("outputModalities", []))
        streaming = "Yes" if m.get("responseStreamingSupported") else "No"

        print(
            f"{model_id:<55} {provider:<20} {status:<10} "
            f"{input_mod:<28} {output_mod:<20} {streaming:<10}"
        )


def get_profile_model_ids(profile: dict) -> list:
    """크로스 리전 프로파일은 동일 modelId가 리전별 ARN으로 중복 노출되므로 순서를 유지한 채 중복 제거"""
    seen = []
    for model in profile.get("models", []):
        model_id = model.get("modelArn", "").split("/")[-1]
        if model_id and model_id not in seen:
            seen.append(model_id)
    return seen


def get_profile_provider(profile: dict) -> str:
    """Inference Profile 응답에는 providerName 필드가 없으므로 foundation model ID 접두사에서 유추
    (예: 'anthropic.claude-3-5-sonnet-20240620-v1:0' -> 'anthropic')"""
    model_ids = get_profile_model_ids(profile)
    if not model_ids:
        return "Unknown"
    first_segment = model_ids[0].split(".", 1)[0]
    return first_segment or "Unknown"


def print_profile_table(profiles: list):
    """Inference Profile 테이블 출력"""
    header = (
        f"{'INFERENCE PROFILE ID':<55} {'TYPE':<20} {'STATUS':<10} "
        f"{'FOUNDATION MODEL':<45}"
    )
    print(header)
    print(SUB_SEPARATOR)

    for p in profiles:
        profile_id = p.get("inferenceProfileId", "N/A")
        profile_type = p.get("type", "N/A")
        status = p.get("status", "N/A")
        foundation_models = ", ".join(get_profile_model_ids(p))

        print(
            f"{profile_id:<55} {profile_type:<20} {status:<10} "
            f"{foundation_models:<45}"
        )


def print_model_summary(models: list):
    """프로바이더별 요약 출력 (프로바이더 이름 오름차순)"""
    counter = Counter(m.get("providerName", "Unknown") for m in models)
    for provider in sorted(counter):
        print(f"  {provider}: {counter[provider]} models")


def print_profile_summary(profiles: list):
    """타입별 / 프로바이더별 요약 출력 (오름차순)"""
    type_counter = Counter(p.get("type", "Unknown") for p in profiles)
    for profile_type in sorted(type_counter):
        print(f"  {profile_type}: {type_counter[profile_type]} profiles")

    # foundation model ID 접두사에서 프로바이더 유추 (Inference Profile API는 providerName 미제공)
    provider_counter = Counter(get_profile_provider(p) for p in profiles)
    print()
    for provider in sorted(provider_counter):
        print(f"  {provider}: {provider_counter[provider]} profiles")


def main():
    parser = argparse.ArgumentParser(
        description="Bedrock On-Demand Model 및 Inference Profile 목록 조회"
    )
    parser.add_argument(
        "--region",
        help="AWS 리전 지정 (기본값: $AWS_REGION / $AWS_DEFAULT_REGION / ap-northeast-2)",
    )
    parser.add_argument("--provider", help="프로바이더별 필터링 (예: anthropic, amazon)")
    parser.add_argument("--output-modality", help="출력 모달리티 필터링 (예: TEXT, IMAGE, EMBEDDING)")
    parser.add_argument("--input-modality", help="입력 모달리티 필터링 (예: TEXT, IMAGE)")
    parser.add_argument("--active-only", action="store_true", help="ACTIVE 상태인 모델/프로파일만 표시")
    parser.add_argument("--json", dest="json_output", action="store_true", help="JSON 형식으로 전체 출력")
    args = parser.parse_args()

    region = args.region or os.environ.get(
        "AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "ap-northeast-2")
    )

    session = boto3.Session(region_name=region)
    sts_client = session.client("sts")
    bedrock_client = session.client("bedrock")

    # --- AWS 자격 증명 확인 ---
    identity = get_caller_identity(sts_client)

    print_section("AWS Caller Identity")
    print(f"Identity: {identity['Arn']}")
    print(f"Account:  {identity['Account']}")
    print(f"Region:   {region}")

    # --- 필터 정보 표시 ---
    filters = []
    if args.provider:
        filters.append(f"Provider={args.provider}")
    if args.output_modality:
        filters.append(f"OutputModality={args.output_modality}")
    if args.input_modality:
        filters.append(f"InputModality={args.input_modality}")
    if args.active_only:
        filters.append("ActiveOnly")

    if filters:
        print(f"\nFilters: {' '.join(filters)}")

    # === Section 1: On-Demand Foundation Models ===
    print_section("1. On-Demand Foundation Models")

    models = list_foundation_models(bedrock_client, args)
    # 모델 ID 기준 오름차순 정렬 (기본)
    models.sort(key=lambda m: m.get("modelId", ""))

    if args.json_output:
        print(json.dumps(models, indent=2, default=str))
        print(f"\nTotal: {len(models)} models")
    elif not models:
        print("(No models found matching the specified filters)")
    else:
        print(f"Total: {len(models)} models\n")
        print_model_table(models)
        print()
        print_model_summary(models)

    # === Section 2: Inference Profiles ===
    print_section("2. Inference Profiles")

    profiles = list_inference_profiles(bedrock_client)

    if args.active_only:
        profiles = [p for p in profiles if p.get("status") == "ACTIVE"]

    # foundation model ID 기준 오름차순 정렬 (동률일 때 profile ID를 2차 키로 사용)
    profiles.sort(
        key=lambda p: (
            (get_profile_model_ids(p) or [""])[0],
            p.get("inferenceProfileId", ""),
        )
    )

    if args.json_output:
        print(json.dumps(profiles, indent=2, default=str))
        print(f"\nTotal: {len(profiles)} profiles")
    elif not profiles:
        print("(No inference profiles found)")
    else:
        print(f"Total: {len(profiles)} profiles\n")
        print_profile_table(profiles)
        print()
        print_profile_summary(profiles)

    # --- Console URL ---
    print(f"\n{SUB_SEPARATOR}")
    print(f"Console URL: https://{region}.console.aws.amazon.com/bedrock/home?region={region}#/modelaccess")


if __name__ == "__main__":
    main()
