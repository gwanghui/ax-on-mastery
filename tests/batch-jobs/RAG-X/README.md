# RAGx Docker Container 사용 가이드

## 빌드

```bash
cd tests/batch-jobs
docker build -f Dockerfile.ragx -t ragx-example .
```

## 실행 방법

### 1. 기본 도움말 확인
```bash
docker run --rm ragx-example
```

### 2. 파일 처리 (기본 설정)
```bash
docker run --rm \
  -v $(pwd)/sample-files:/app/sample-files \
  -v $(pwd)/output:/app/output \
  ragx-example /app/sample-files/your-document.pdf
```

### 3. 모든 매개변수 지정
```bash
docker run --rm \
  -v $(pwd)/sample-files:/app/sample-files \
  -v $(pwd)/output:/app/output \
  ragx-example /app/sample-files/wooricard-quarterly-report-2024-11-14.pdf \
  --parse_method ocr \
  --start_page 0 \
  --end_page 10 \
  --device cuda
```

### 4. 환경변수로 설정 변경
```bash
docker run --rm \
  -v $(pwd)/sample-files:/app/sample-files \
  -v $(pwd)/output:/app/output \
  -e PARSER=docling \
  -e TARGET_LANG=english \
  -e VERBOSE=false \
  ragx-example /app/sample-files/your-document.pdf
```

## 매개변수 설명

### 필수 매개변수
- `file_path`: 처리할 문서 파일 경로

### 선택적 매개변수
- `--parse_method`: 파싱 방법 (auto, txt, ocr) - 기본값: auto
- `--start_page`: 시작 페이지 (0부터 시작) - 기본값: None (전체)
- `--end_page`: 끝 페이지 (0부터 시작) - 기본값: None (전체)
- `--device`: 처리 장치 (cpu, cuda, cuda:0, mps) - 기본값: None (cpu)
- `--working_dir`: 작업 디렉토리 - 기본값: ./rag_storage
- `--output`: 출력 디렉토리 - 기본값: ./outputs
- `--parser`: 파서 선택 (mineru, docling) - 기본값: mineru
- `--lang`: 언어 설정 - 기본값: korean

## 볼륨 마운트

- `/app/sample-files`: 입력 파일들을 위한 디렉토리
- `/app/output`: 출력 결과를 위한 디렉토리
- `/app/rag_storage`: RAG 저장소 (선택적)
- `/app/logs`: 로그 파일 (선택적)

## 환경변수

- `PARSER`: 파서 선택 (기본값: mineru)
- `TARGET_LANG`: 대상 언어 (기본값: korean)
- `LOG_DIR`: 로그 디렉토리 (기본값: /app/logs)
- `VERBOSE`: 상세 로그 출력 (기본값: true)
- `ENABLE_GRAPH_ANALYSIS`: 그래프 분석 활성화 (기본값: Y)