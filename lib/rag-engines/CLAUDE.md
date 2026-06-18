# RAG Engines

멀티엔진 RAG 인프라. 설정 기반 조건부 인스턴스화 (`config.rag.engines.*` 플래그).

## Sub-Engines

| 엔진 | 디렉토리 | 핵심 사항 |
|------|----------|----------|
| **Aurora pgvector** | `aurora-pgvector/` | Serverless v2, PostgreSQL 15.14, IAM 인증, PgVector 확장 (Custom Resource) |
| **OpenSearch Serverless** | `opensearch-vector/` | VECTORSEARCH 컬렉션, VPC 엔드포인트, 선택적 CMK |
| **OpenSearch Service** | `opensearch-server/` | NestedStack, v2.17, 퍼블릭/프라이빗 모드, fine-grained 접근 제어 |
| **Kendra** | `kendra-retrieval/` | S3 데이터 소스, DEVELOPER/ENTERPRISE 에디션 |
| **Neo4j** | `neo4j/` | EC2 기반 (t3.xlarge), APOC 5.26.3, GDS 2.15.0 |
| **Data Import** | `data-import/` | 파일 업로드, 웹 크롤러, RSS 구독, SQS + DLQ |
| **DynamoDB Tables** | `rag-dynamodb-tables/` | workspacesTable, documentsTable (PAY_PER_REQUEST, PITR) |
| **SageMaker Models** | `sagemaker-rag-models/` | 임베딩/cross-encoder (ml.g4dn.xlarge) |
| **Workspaces** | `workspaces/` | 워크스페이스/문서 삭제 워크플로우 (Step Functions) |

## Symlinks (lib/ → src/)

- `aurora-pgvector/functions/` → `src/lambda/rag-engines/aurora-pgvector/functions/`
- `opensearch-vector/functions/` → `src/lambda/rag-engines/opensearch-vector/functions/`
- `data-import/functions/` → `src/lambda/rag-engines/data-import/functions/`
- `workspaces/functions/` → `src/lambda/workspaces/functions/`
- `sagemaker-rag-models/model` → `src/sagemaker-model/hf-custom-script-model/build-script/model`

## Key Patterns

- **Config-driven**: `SystemConfig` 플래그로 엔진별 조건부 생성
- **Workflow 기반**: 복잡한 작업은 Step Functions (Lambda 체인 아님)
- **멀티엔진 동시 지원**: 하나의 워크스페이스가 여러 백엔드에 동기화 가능
- **DLQ 에러 처리**: SQS 3회 재시도 후 DLQ, DynamoDB 상태 추적 (creating → ready/error)
- **NestedStack**: OpenSearch Service만 NestedStack (배포 격리)

## DynamoDB GSI

- **workspacesTable**: PK=workspace_id+SK=object_type, GSI: by_object_type_idx (이름 변경 시 기존 스택 깨짐)
- **documentsTable**: PK=workspace_id+SK=document_id, GSI: by_compound_key_idx, by_status_idx

## Gotchas

- **Neo4j VPC 격리**: 시스템 VPC가 아닌 자체 VPC(10.0.0.0/16) 생성. 포트 7474/7687 전체 공개 (보안 주의)
- **SageMaker GPU KMS 미지원**: ml.g4dn은 하드웨어 암호화 사용, KMS 불가
- **Aurora 버전 고정**: VER_15_14 하드코딩, 수동 업그레이드 계획 필요
- **Upload 버킷 CORS**: 전체 오리진 `*` 허용 — 프로덕션 제한 필요
- **DynamoDB GSI명 하드코딩**: "by_object_type_idx" 등 변경 시 기존 스택 파괴
- **WorkkspacesProps 오타**: workspaces/index.ts에 extra 'k' 있음
