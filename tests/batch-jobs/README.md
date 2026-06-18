# 배치 작업에 대한 테스트 안내서

---


## 1. 파일 임포트 배치 작업

### 1.1. 워크스페이스 준비

* **워크스페이스 이름**: `DAY2-LAB1-문서로더-테스트`
* **언어**: `한국어`, `영어`
* **임베딩 모델**: `amazon.titan-embed-text-v2:0`
* **고급 RAG**: `사용 안 함`
* **하이브리드 검색**: `사용 안 함`
* **사용자 정의 로더**: `사용 안 함`
* **크로스 인코 모델**: `None`
* **청크 분할 전략**: `재귀적 (Recursive)`, `청크 크기: 1000`, `중첩 크기: 200` (기봅값)

### 1.2. 의존성 설치

```bash
pip install -r src/batch-jobs/file-import-batch-job/requirements.txt
pip install -r tests/batch-jobs/requirements-additional.tx
```
