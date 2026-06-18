import re
import tiktoken
from collections import defaultdict
from textwrap import fill

pattern = re.compile(r"[가-힣]")

def get_vocabs(t):
	for i in range(t.n_vocab):
		try:
			yield t.decode_single_token_bytes(i).decode('utf-8', 'replace')
		except Exception as e:
			pass


def get_ko_vocabs(t):
	return filter(pattern.search, get_vocabs(t))


old_enc = tiktoken.get_encoding("cl100k_base")
new_enc = tiktoken.get_encoding("o200k_base")

old_vocab = set(get_ko_vocabs(old_enc))
new_vocab = set(get_ko_vocabs(new_enc))

print(f"cl100k_base 한국어 토큰 개수: {len(old_vocab)}")
print(f"o200k_base 한국어 토큰 개수: {len(new_vocab)}")
print(f"공통 토큰 개수: {len(old_vocab & new_vocab)}")
print(f"cl100k_base에만 있는 토큰 개수: {len(old_vocab - new_vocab)}")
print(f"o200k_base에만 있는 토큰 개수 (새로운 토큰): {len(new_vocab - old_vocab)}")
print("=" * 60)

# newly added vocabs
vocab_by_len = defaultdict(list)
for v in new_vocab - old_vocab:
	vocab_by_len[len(v)].append(v)

total_new_tokens = sum(len(tokens) for tokens in vocab_by_len.values())
print(f"전체 새로운 한국어 토큰 개수: {total_new_tokens}")
print("-" * 50)

# for k in sorted(vocab_by_len.keys(), reverse=True):
# 	print(fill(f"{k}: {' '.join(v.replace(' ', '<s>') for v in vocab_by_len[k])}", subsequent_indent='   '))

for k in sorted(vocab_by_len.keys(), reverse=True):
    token_count = len(vocab_by_len[k])
    print(f"길이 {k} ({token_count}개):")
    print(fill(f"   {' '.join(v.replace(' ', '<s>') for v in vocab_by_len[k])}", 
               subsequent_indent='   '))
    print()