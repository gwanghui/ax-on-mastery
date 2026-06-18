"""
한글을 대상으로 `GPT-2` 토크나이저를 적용할 때, 한글 '안'이 3개의 토큰으로 분해되는 이유는 `UTF-8 인코딩`과 `BPE(Byte Pair Encoding) 토크나이저`의 동작 방식 때문입니다.
이 코드는 이를 확인해 보기 위한 것입니다.
`tiktoken` 라이브러리와 `transformers` 라이브러리를 함께 사용하여 `GPT-2` 토크나이저의 동작 방식을 분석합니다.

* `transformers` 핵심 메서드 정리

| 메서드 | 기능 | 입력 | 출력 |
|--------|------|------|------|
| `encode()` | 텍스트 → 토큰 ID | `str` | `List[int]` |
| `convert_ids_to_tokens()` | **토큰 ID → 토큰** | `List[int]` | `List[str]` |
| `convert_tokens_to_ids()` | 토큰 → 토큰 ID | `List[str]` | `List[int]` |
| `convert_tokens_to_string()` | 토큰 → 텍스트 | `List[str]` | `str` |
| `decode()` | 토큰 ID → 텍스트 | `List[int]` | `str` |


* 유니코드 포인트 ↔ UTF-8 바이트 변환 규칙

1. UTF-8 인코딩 기본 원리

UTF-8은 **가변 길이 인코딩**으로, 유니코드 포인트의 범위에 따라 1~4바이트를 사용합니다.

2. UTF-8 인코딩 규칙표

| 유니코드 범위 | UTF-8 바이트 수 | UTF-8 패턴 |
|---------------|----------------|------------|
| U+0000 ~ U+007F | 1바이트 | `0xxxxxxx` |
| U+0080 ~ U+07FF | 2바이트 | `110xxxxx 10xxxxxx` |
| U+0800 ~ U+FFFF | 3바이트 | `1110xxxx 10xxxxxx 10xxxxxx` |
| U+10000 ~ U+10FFFF | 4바이트 | `11110xxx 10xxxxxx 10xxxxxx 10xxxxxx` |

2-1. Leading Byte (선도 바이트)
110xxxxx, 1110xxxx, 11110xxx 패턴
멀티바이트 시퀀스의 시작을 나타내는 바이트
앞의 1의 개수가 전체 시퀀스 길이를 나타냄

2-2. Continuation Byte (연속 바이트)
10xxxxxx 패턴
멀티바이트 시퀀스의 후속 바이트
Trailing Byte라고도 부름

2-3. Self-synchronizing (자기 동기화)
각 바이트의 첫 2비트만 보면 역할을 알 수 있음
"""
import os
import sys
import argparse
import tiktoken
# from transformers import AutoTokenizer

# os.environ["TOKENIZERS_PARALLELISM"] = "false"

def main(text="안", encoding_name="gpt2"):
	print("=" * 50)
    
	# 토크나이저 (인코딩) 이름: gpt2 = r50k_base
	encoding = tiktoken.get_encoding(encoding_name)
 
	print(f"사용할 토크나이저(인코딩): {encoding_name}")
    
	# 1. 유티코드 코드포인트 <-> UTF-8 인코딩 변환 확인
	print("\n1. 유니코드 코드포인트 <-> UTF-8 <-> 토큰 ID 인코딩 변환 확인")
 
	print(f"분석할 문자: {text}")

	# 1-1. 유니코드 코드 포인트
	unicode_codepoint = ord(text)
	print(f"유니코드 코드 포인트: U+{unicode_codepoint:04X} ({unicode_codepoint})")

	# 1-2. UTF-8 바이트 인코딩
	utf8_bytes = text.encode('utf-8')
	print(f"UTF-8 바이트: {utf8_bytes}")
	print(f"UTF-8 바이트 (10진수): {list(utf8_bytes)}")
	print(f"UTF-8 바이트 (16진수): {[hex(b) for b in utf8_bytes]}")

	# 1-3. GPT-2 토크나이저 (r50k_base) 결과
	# tokens = tokenizer.tokenize(text)
	token_ids = encoding.encode(text)
	# print(f"[{encoding_name}] 토큰: {tokens}")
	print(f"[{encoding_name}] 토큰 ID: {token_ids}")
 
	# # tiktoken에서는 개별 토큰을 바이트로만 확인 가능
	# for i, token_id in enumerate(token_ids):
	# 	# print(f"{chr(token_id)}")
	# 	char = chr(token_id)
	# 	print(f"토큰 {i}: ID={token_id} → '{char}'")

  
	# 	token_bytes = encoding.decode_single_token_bytes(token_id)
	# 	try:
	# 		token_str = token_bytes.decode('utf-8')
	# 		print(f"토큰 {i}: ID={token_id} → 바이트={token_bytes} → '{token_str}'")
	# 	except:
	# 		print(f"토큰 {i}: ID={token_id} → 바이트={token_bytes} → (불완전한 UTF-8)")

	print("\n📕 요약")
	print(f"📌 매핑 관계: UTF-8 바이트 값과 토큰 ID는 BPE 학습된 어휘 사전을 통해 매핑됩니다.")
	print(f"📌 비선형 관계: 수학적 공식이나 직접적인 변환 관계는 없습니다.")
	print(f"📌 컨텍스트 의존적: 같은 바이트라도 주변 맥락에 따라 다른 토큰으로 매핑될 수 있습니다.")
	print(f"📌 학습 기반: GPT-2 학습 시에 생성된 50,257개 어휘 사전에 의존합니다.")

	print("-" * 50)
 
	# 2. BPE 토크나이저가 어떻게 바이트를 처리하는지 확인
 
	# 2-1. 각 바이트가 어떤 토큰으로 매핑되는지 확인
	utf8_bytes = text.encode('utf-8')
	print("UTF-8 바이트별 토큰화:")
	for i, byte_val in enumerate(utf8_bytes):
		# 단일 바이트를 토큰화
		single_byte = bytes([byte_val])
		try:
			# 바이트를 문자로 디코딩 시도
			char = single_byte.decode('utf-8', errors='ignore')
			if char:
				token_id = encoding.encode(char)
				print(f"바이트 {i}: {byte_val} (0x{byte_val:02X}) → 토큰 ID: {token_id}")
			else:
				print(f"바이트 {i}: {byte_val} (0x{byte_val:02X}) → 디코딩 불가")
		except:
			print(f"바이트 {i}: {byte_val} (0x{byte_val:02X}) → 처리 불가")

	# 2-2.전체 문자의 토큰화
	full_tokens = encoding.encode(text)
	print(f"\n문자 '{text}'의 토큰화: {full_tokens}")

	print("-" * 50)

def parse_arguments():
    """명령줄 인수 파싱"""
    parser = argparse.ArgumentParser(
        description='GPT 토크나이저 분석 도구',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
사용 예시:
  python test_gpt2_tokenizer.py --char "안"
  python test_gpt2_tokenizer.py --char "요" --encoding-name "cl100k_base"
  python test_gpt2_tokenizer.py --char "Hello" --encoding-name "o200k_base"

지원하는 인코딩:
  - gpt2 (r50k_base)    : GPT-2, GPT-3
  - cl100k_base         : GPT-3.5, GPT-4
  - o200k_base          : GPT-4o, GPT-4o-mini
  - p50k_base           : Codex models
        """
    )
    
    parser.add_argument(
        '--char', 
        type=str, 
        default='안',
        help='분석할 문자 또는 문자열 (기본값: "안")'
    )
    
    parser.add_argument(
        '--encoding-name',
        type=str,
        default='gpt2',
        choices=['gpt2', 'r50k_base', 'cl100k_base', 'o200k_base', 'p50k_base'],
        help='사용할 토크나이저 인코딩 이름 (기본값: gpt2)'
    )
    
    return parser.parse_args()

if __name__ == "__main__":
	# 새로운 방식: argparse 사용
	try:
		args = parse_arguments()
		main(text=args.char, encoding_name=args.encoding_name)
	except Exception as e:
		print(f"오류: {e}")
		print("\n도움말:")
		parse_arguments()

