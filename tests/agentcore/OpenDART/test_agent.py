"""
OpenDART 에이전트 로컬 테스트 스크립트

이 스크립트는 AgentCore 배포 전에 로컬에서 에이전트를 테스트합니다.
실제 AWS 리소스(DynamoDB, Bedrock, Secrets Manager)를 사용하므로
적절한 AWS 자격 증명이 필요합니다.

사용법:
    python test_agent.py
    python test_agent.py --mock  # 모킹된 응답 사용
"""
import os
import sys
import json
import argparse
from unittest.mock import patch, MagicMock

# 환경 변수 설정 (agent.py import 전에 설정)
os.environ.setdefault("AWS_REGION", "us-west-2")
os.environ.setdefault("BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-20250514-v1:0")
os.environ.setdefault("DYNAMODB_TABLE_NAME", "corporation")
os.environ.setdefault("OPENDART_API_KEY_SECRET", "SharedApiKeysSecret9EA666ED-572OnP2nyPDs")


def test_with_mock():
    """모킹된 AWS 서비스를 사용하여 테스트"""
    print("=" * 70)
    print("OpenDART 에이전트 로컬 테스트 (모킹 모드)")
    print("=" * 70)

    # Mock responses
    mock_corp_code_response = {
        'Items': [{'corp_code': '00123456', 'corp_name': '우리은행'}]
    }

    mock_opendart_response = {
        'status': '000',
        'list': [
            {
                'account_nm': '매출액',
                'thstrm_amount': '5000000000000',
                'frmtrm_amount': '4500000000000'
            },
            {
                'account_nm': '당기순이익',
                'thstrm_amount': '500000000000',
                'frmtrm_amount': '450000000000'
            }
        ]
    }

    mock_bedrock_response = {
        'output': {
            'message': {
                'content': [
                    {
                        'text': json.dumps({
                            'company': '우리은행',
                            'year': '2024'
                        })
                    }
                ]
            }
        }
    }

    mock_bedrock_summary_response = {
        'output': {
            'message': {
                'content': [
                    {
                        'text': """우리은행의 2024년 재무 정보는 다음과 같습니다:

1. 매출 및 손익 현황
   - 매출액: 5조원 (전년 대비 11% 증가)
   - 당기순이익: 5천억원 (전년 대비 11% 증가)

2. 경영 분석
   우리은행은 2024년 안정적인 성장세를 보이고 있습니다."""
                    }
                ]
            }
        }
    }

    # DynamoDB 모킹
    with patch('boto3.resource') as mock_dynamodb:
        mock_table = MagicMock()
        mock_table.query.return_value = mock_corp_code_response
        mock_dynamodb.return_value.Table.return_value = mock_table

        # Secrets Manager 모킹
        with patch('boto3.session.Session') as mock_session:
            mock_sm_client = MagicMock()
            mock_sm_client.get_secret_value.return_value = {
                'SecretString': json.dumps({'OPENDART_API_KEY': 'mock-api-key'})
            }
            mock_session.return_value.client.return_value = mock_sm_client

            # Bedrock 모킹
            with patch('boto3.client') as mock_boto_client:
                mock_bedrock_client = MagicMock()
                # 첫 번째 호출은 추출용, 두 번째 호출은 요약용
                mock_bedrock_client.converse.side_effect = [
                    mock_bedrock_response,
                    mock_bedrock_summary_response
                ]
                mock_boto_client.return_value = mock_bedrock_client

                # OpenDART API 모킹
                with patch('requests.get') as mock_requests:
                    mock_response = MagicMock()
                    mock_response.json.return_value = mock_opendart_response
                    mock_response.raise_for_status.return_value = None
                    mock_requests.return_value = mock_response

                    # 에이전트 실행
                    from agent import invoke

                    test_payload = {
                        "prompt": "우리은행의 2024년 재무 정보를 알려줘",
                        "user_groups": ["admin"]
                    }

                    print("\n입력 페이로드:")
                    print(json.dumps(test_payload, ensure_ascii=False, indent=2))
                    print("\n" + "-" * 70)

                    result = invoke(test_payload)

                    print("\n응답:")
                    print(result["response"])
                    print("\n" + "-" * 70)
                    print("\n메타데이터:")
                    print(json.dumps(result["metadata"], ensure_ascii=False, indent=2))
                    print("=" * 70)
                    print("✅ 테스트 성공!")


def test_with_real_aws():
    """실제 AWS 서비스를 사용하여 테스트"""
    print("=" * 70)
    print("OpenDART 에이전트 로컬 테스트 (실제 AWS 모드)")
    print("=" * 70)
    print("주의: 실제 AWS 리소스에 접근합니다. 적절한 권한이 필요합니다.")
    print("-" * 70)

    from agent import invoke

    test_cases = [
        {
            "name": "권한 있는 사용자 - 재무 정보 조회",
            "payload": {
                "prompt": "우리은행의 2024년 재무 정보를 알려줘",
                "user_groups": ["admin"]
            }
        },
        {
            "name": "권한 없는 사용자",
            "payload": {
                "prompt": "우리은행의 2024년 재무 정보를 알려줘",
                "user_groups": ["user"]
            }
        }
    ]

    for i, test_case in enumerate(test_cases, 1):
        print(f"\n테스트 케이스 {i}: {test_case['name']}")
        print("-" * 70)
        print("입력:")
        print(json.dumps(test_case["payload"], ensure_ascii=False, indent=2))

        try:
            result = invoke(test_case["payload"])
            print("\n응답:")
            print(result["response"][:500])  # 처음 500자만 출력
            if len(result["response"]) > 500:
                print(f"... (총 {len(result['response'])} 문자)")
            print("\n메타데이터:")
            print(json.dumps(result["metadata"], ensure_ascii=False, indent=2))
            print("\n✅ 테스트 통과")
        except Exception as e:
            print(f"\n❌ 테스트 실패: {str(e)}")
            import traceback
            traceback.print_exc()

        print("=" * 70)


def main():
    """메인 함수"""
    parser = argparse.ArgumentParser(description="OpenDART 에이전트 로컬 테스트")
    parser.add_argument(
        "--mock",
        action="store_true",
        help="모킹된 AWS 서비스를 사용하여 테스트 (기본값: 실제 AWS 사용)"
    )
    args = parser.parse_args()

    try:
        if args.mock:
            test_with_mock()
        else:
            # AWS 자격 증명 확인
            import boto3
            try:
                sts = boto3.client('sts')
                identity = sts.get_caller_identity()
                print(f"\n✅ AWS 자격 증명 확인: {identity['Arn']}\n")
            except Exception as e:
                print(f"\n❌ AWS 자격 증명 오류: {str(e)}")
                print("AWS 자격 증명을 설정하거나 --mock 옵션을 사용하세요.\n")
                sys.exit(1)

            test_with_real_aws()

    except KeyboardInterrupt:
        print("\n\n테스트가 중단되었습니다.")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ 예상치 못한 오류: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
