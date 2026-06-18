import sys
import time
start_time = time.time()

# 주요 모듈들 import
import presidio_analyzer
import guardrails
import spacy

# spaCy 모델 로드 테스트
try:
    nlp = spacy.load("en_core_web_lg")
    print(f"spaCy 모델 로드 성공: {nlp.meta['name']}")
except Exception as e:
    print(f"spaCy 모델 로드 실패: {e}")

# Presidio 엔진 초기화 테스트
try:
    from presidio_analyzer import AnalyzerEngine
    analyzer = AnalyzerEngine()
    print("Presidio 엔진 초기화 성공")
except Exception as e:
    print(f"Presidio 엔진 초기화 실패: {e}")

elapsed = time.time() - start_time
print(f"모듈 프리로딩 완료: {elapsed:.2f}초")
