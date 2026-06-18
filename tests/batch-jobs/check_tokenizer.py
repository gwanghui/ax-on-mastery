from transformers import AutoTokenizer


if __name__ == "__main__":
    # SentencePiece 토크나이저 로드
    tokenizer = AutoTokenizer.from_pretrained("amazon/titan-embed-text-v1")

    # 텍스트 토크나이징
    text = "Hello World"
    tokens = tokenizer.encode(text)

    # 토큰 수 확인
    print(f"토큰 수: {len(tokens)}")
