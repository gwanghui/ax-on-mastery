# AX on Mastery — 멀티플랫폼 아키텍처 레퍼런스 가이드

> 이 문서는 현재 서버리스(AWS CDK) 기반인 AX on Mastery를 VM, Kubernetes,
> 또는 다른 클라우드 플랫폼(SCP 등)에서 구동할 때 참고할 수 있는
> 아키텍처 매핑 및 마이그레이션 레퍼런스입니다.

---

## 목차

1. [현재 서버리스 아키텍처 개요](#1-현재-서버리스-아키텍처-개요)
2. [서비스별 VM / K8S 대체 매핑](#2-서비스별-vm--k8s-대체-매핑)
   - 2.1. [API 및 메시징 계층](#21-api-및-메시징-계층)
   - 2.2. [컴퓨트 계층](#22-컴퓨트-계층)
   - 2.3. [데이터 저장소 계층](#23-데이터-저장소-계층)
   - 2.4. [AI/ML 계층](#24-aiml-계층)
   - 2.5. [보안 및 네트워킹](#25-보안-및-네트워킹)
   - 2.6. [관측성 계층 (Observability)](#26-관측성-계층-observability)
3. [K8S 아키텍처 다이어그램](#3-k8s-아키텍처-다이어그램)
4. [메시지 흐름 비교](#4-메시지-흐름-비교)
   - 4.1. [사용자 질의 처리 (서버리스 vs K8S)](#41-사용자-질의-처리-서버리스-vs-k8s)
   - 4.2. [문서 적재 (서버리스 vs K8S)](#42-문서-적재-서버리스-vs-k8s)
5. [코드 변경이 필요한 부분](#5-코드-변경이-필요한-부분)
   - 5.1. [변경 불필요 (그대로 사용 가능)](#51-변경-불필요-그대로-사용-가능)
   - 5.2. [변경 필요 (인프라 의존 코드)](#52-변경-필요-인프라-의존-코드)
   - 5.3. [변경 규모 추정](#53-변경-규모-추정)
6. [마이그레이션 전략 권장](#6-마이그레이션-전략-권장)
   - 6.1. [하이브리드 접근 (권장)](#61-하이브리드-접근-권장)
   - 6.2. [완전 자체 호스팅 (On-Premise)](#62-완전-자체-호스팅-on-premise)
7. [클라우드 플랫폼별 관리형 서비스 매핑 참고표](#7-클라우드-플랫폼별-관리형-서비스-매핑-참고표)
8. [참고 오픈소스 프로젝트](#8-참고-오픈소스-프로젝트)

---

## 1. 현재 서버리스 아키텍처 개요

```mermaid
graph TB
    subgraph Frontend
        FE["React SPA<br/>CloudFront + S3"]
    end

    subgraph API Layer
        APPSYNC["AppSync<br/>GraphQL + WebSocket"]
        COGNITO["Cognito User Pool<br/>JWT Auth"]
        WAF["WAF v2"]
        LAMBDA_API["Lambda<br/>api-handler<br/>GraphQL resolver for Query and Mutation"]
    end

    subgraph Query Flow
        RESOLVER["Lambda<br/>send-query-resolver"]
        SNS["SNS MessagesTopic<br/>direction + modelInterface filter"]
        SQS_LC["SQS Queue<br/>LangChain"]
        SQS_ID["SQS Queue<br/>IDEFICS"]
        SQS_AG["SQS Queue<br/>Agents"]
        SQS_OUT["SQS Queue<br/>Outgoing Messages"]
    end

    subgraph Compute
        LAMBDA_REQ["Lambda request-handler x3<br/>LangChain / Bedrock Agent / IDEFICS<br/>each with own SQS queue"]
        LAMBDA_OUT["Lambda<br/>outgoing-message-handler<br/>Node.js"]
        LAMBDA_UPLOAD["Lambda<br/>upload-handler"]
        BATCH_FG["AWS Batch Fargate<br/>file import basic"]
        BATCH_GPU["AWS Batch EC2 GPU<br/>RagX GPU parsing"]
        BATCH_CPU["AWS Batch Fargate<br/>RagX CPU parsing"]
        SFN["Step Functions<br/>FileImportWorkflow"]
    end

    subgraph Storage
        DDB["DynamoDB<br/>sessions / workspaces / documents"]
        S3["S3<br/>uploads / files / artifacts"]
        OS["OpenSearch Serverless<br/>vector + text index"]
        PG["Aurora PostgreSQL<br/>pgvector"]
    end

    subgraph AI and ML
        BEDROCK["Bedrock<br/>LLM + Embedding"]
        SM["SageMaker Endpoints<br/>Embedding + Cross-Encoder"]
    end

    subgraph Security
        KMS["KMS"]
        VPC["VPC Private Subnets"]
        IAM["IAM Roles"]
    end

    FE -->|HTTPS| WAF --> APPSYNC
    APPSYNC --> COGNITO
    APPSYNC -->|sendQuery mutation| RESOLVER
    APPSYNC --> LAMBDA_API
    RESOLVER -->|direction=In| SNS
    SNS -->|direction=In + modelInterface=LangChain| SQS_LC
    SNS -->|direction=In + modelInterface=MultiModal| SQS_ID
    SNS -->|modelInterface=agent| SQS_AG
    SNS -->|direction=Out| SQS_OUT
    SQS_LC --> LAMBDA_REQ
    SQS_ID --> LAMBDA_REQ
    SQS_AG --> LAMBDA_REQ
    LAMBDA_REQ --> BEDROCK
    LAMBDA_REQ --> SM
    LAMBDA_REQ --> DDB & OS & PG
    LAMBDA_REQ -->|direction=Out| SNS
    SQS_OUT --> LAMBDA_OUT
    LAMBDA_OUT -->|publishResponse mutation| APPSYNC

    S3 -->|S3 event| SQS_ING["SQS IngestionQueue"]
    SQS_ING --> LAMBDA_UPLOAD
    LAMBDA_UPLOAD --> DDB
    LAMBDA_UPLOAD --> SFN
    SFN --> BATCH_FG & BATCH_GPU & BATCH_CPU
    BATCH_FG --> S3 & OS & PG
    BATCH_GPU --> S3 & OS & PG
    BATCH_CPU --> S3 & OS & PG
```

> **다이어그램 참고:**
> - `request-handler`는 실제로 모델 인터페이스별 3개의 독립 Lambda 함수입니다
>   (LangChain / IDEFICS / Bedrock Agent). 가독성을 위해 하나의 노드로 통합 표현했습니다.
> - LangChain과 IDEFICS 큐는 `direction=In` + `modelInterface` 두 필터로 구독하지만,
>   Bedrock Agent 큐는 `modelInterface=agent` 필터만 사용합니다.
> - S3 업로드 이벤트는 SQS IngestionQueue를 거쳐 upload-handler Lambda로 전달됩니다.
> - SageMaker Endpoints는 임베딩 및 크로스인코더 모델 서빙용이며,
>   request-handler Lambda와 Batch Job에서 호출합니다.
> - 3개 request-handler 중 LangChain만 OpenSearch, Aurora PG, SageMaker에 직접 접근합니다.
>   Bedrock Agent와 IDEFICS request-handler는 세션 테이블(DynamoDB)만 접근하며,
>   RAG 검색이나 벡터 DB 접근은 하지 않습니다.

---

## 2. 서비스별 VM / K8S 대체 매핑

### 2.1. API 및 메시징 계층

| 서버리스 (현재) | 역할 | VM 대체 | K8S 대체 |
|----------------|------|---------|---------|
| AppSync (GraphQL) | GraphQL API + WebSocket subscription | Strawberry/Ariadne + ASGI (Uvicorn) + Nginx 리버스 프록시 | GraphQL Server Pod (Strawberry ASGI) + Ingress (WebSocket 지원) |
| Cognito | 인증/인가 | Keycloak (self-hosted) | Keycloak Operator (K8S native) |
| SNS Topic | 메시지 라우팅 | RabbitMQ (topic exchange) | RabbitMQ Cluster Operator |
| SQS Queues | 비동기 작업 큐 | RabbitMQ (work queue) + Celery | RabbitMQ + Celery Worker Pods |
| WAF v2 | API 보호 | Nginx rate limiting + ModSecurity | Nginx Ingress Controller rate limiting + ModSecurity |

> **참고:** AppSync의 핵심 기능인 GraphQL subscription(WebSocket 기반 실시간 푸시)을
> 자체 구현하려면 `graphql-ws` 프로토콜을 지원하는 서버가 필요합니다.
> Python에서는 Strawberry가 ASGI 기반으로 이 프로토콜을 내장 지원하며,
> Uvicorn + Nginx 조합으로 프로덕션 배포합니다.
> Strawberry는 code-first 방식, Ariadne은 schema-first 방식이므로
> 기존 AppSync GraphQL 스키마를 재사용하려면 Ariadne이 더 적합할 수 있습니다.

### 2.2. 컴퓨트 계층

| 서버리스 (현재) | 역할 | VM 대체 | K8S 대체 |
|----------------|------|---------|---------|
| Lambda (request-handler) | LLM 요청 처리 (LangChain) | Python FastAPI 프로세스 (systemd) | Deployment + HPA (CPU/메모리 기반) 또는 KEDA (큐 길이 기반) |
| Lambda (api-handler) | GraphQL API 리졸버 (sendQuery 제외 전체 Query/Mutation 처리) | 위 FastAPI에 통합 | 위 Deployment에 통합 |
| Lambda (upload-handler) | 파일 업로드 이벤트 처리 (DynamoDB 레코드 생성 + SFN 시작) | Celery Worker 프로세스 | Celery Worker Pod (Deployment) |
| AWS Batch (Fargate) | 문서 파싱/청킹 (기본) | 전용 Worker 프로세스 (systemd) + RabbitMQ consumer | K8S Job (CPU nodeSelector) |
| AWS Batch (GPU EC2) | RagX GPU 파싱 | GPU VM + 전용 Worker 프로세스 | K8S Job (GPU nodeSelector + NVIDIA GPU Operator) |
| AWS Batch (Fargate) | RagX CPU 파싱 | 전용 Worker 프로세스 (systemd) | K8S Job (CPU nodeSelector, 고메모리) |
| Step Functions | 워크플로우 오케스트레이션 | Temporal.io (self-hosted) | Argo Workflows 또는 Temporal (K8S native) |

> **참고:**
> - 실제 아키텍처에서 `request-handler` Lambda는 모델 인터페이스별로 별도 함수입니다:
>   LangChain용, IDEFICS(MultiModal)용, Bedrock Agent용 각각 독립된 Lambda + SQS 큐 쌍으로
>   구성됩니다. 섹션 1 다이어그램에서는 가독성을 위해 하나의 노드로 통합 표현했습니다.
> - LLM 요청 처리 워커는 큐에 쌓인 메시지 수에 따라 스케일링하는 것이 효과적입니다.
>   K8S에서는 KEDA(Kubernetes Event-Driven Autoscaling)를 사용하면 RabbitMQ 큐 길이에
>   따라 Pod 수를 자동 조절할 수 있습니다.
> - 문서 파싱/청킹은 수십 분 이상 걸릴 수 있는 장시간 배치 작업입니다.
>   Celery를 사용할 경우 `task_time_limit`과 `task_soft_time_limit`을 충분히 높게
>   설정해야 합니다. K8S에서는 Job 리소스가 이런 장시간 작업에 더 적합합니다.

### 2.3. 데이터 저장소 계층

| 서버리스 (현재) | 역할 | VM 대체 | K8S 대체 |
|----------------|------|---------|---------|
| DynamoDB | 세션, 워크스페이스, 문서 메타데이터 | PostgreSQL | PostgreSQL (CloudNativePG Operator) |
| S3 | 파일 저장소 | MinIO (S3 호환) | MinIO Operator (K8S native) |
| OpenSearch Serverless | 벡터 + 텍스트 검색 | OpenSearch (self-managed) | OpenSearch K8S Operator |
| Aurora PostgreSQL + pgvector | 벡터 저장소 (옵션) | PostgreSQL + pgvector 확장 | CloudNativePG + pgvector |

> **참고:**
> - 현재 아키텍처에는 Amazon Kendra(엔터프라이즈 검색 엔진)도 선택적으로 활성화할 수 있습니다.
>   Kendra가 활성화된 경우 api-handler와 request-handler Lambda에서 Kendra 인덱스에
>   쿼리를 수행합니다. VM/K8S 전환 시 OpenSearch로 통합하거나 Kendra API를 직접 호출할 수 있습니다.
> - DynamoDB → PostgreSQL 전환 시 트레이드오프가 있습니다. DynamoDB는 무한 수평 확장과
>   한 자릿수 밀리초 지연을 보장하지만, 이 애플리케이션의 규모(수백~수천 사용자)에서는
>   PostgreSQL로 충분합니다. 오히려 JOIN, 트랜잭션, 복잡한 쿼리 등 관계형 DB의 장점을
>   활용할 수 있어 코드가 단순해집니다.
> - pgvector를 함께 사용하면 벡터 저장소까지 단일 DB로 통합할 수 있어
>   운영 복잡도가 줄어듭니다.
> - 현재 아키텍처에는 Redis/ElastiCache가 없지만, K8S 전환 시 Celery 브로커 및
>   캐시 용도로 Redis를 추가하는 것이 일반적입니다. RabbitMQ를 Celery 브로커로
>   겸용하면 Redis 없이도 구성할 수 있습니다.

### 2.4. AI/ML 계층

| 서버리스 (현재) | 역할 | VM 대체 | K8S 대체 |
|----------------|------|---------|---------|
| Bedrock (LLM) | LLM 추론 | vLLM (GPU VM) 또는 Bedrock API 직접 호출 | vLLM Deployment (GPU Pod) 또는 Bedrock API |
| Bedrock (Embedding) | 임베딩 생성 | TEI (Text Embeddings Inference) 또는 Bedrock API | TEI Pod (GPU) 또는 Bedrock API |
| SageMaker Endpoints | 임베딩 + 크로스인코더 모델 서빙 | TEI / Triton Inference Server (GPU VM) | KServe (K8S native model serving) |

> **참고:**
> - vLLM은 현재 LLM 서빙의 사실상 표준으로, continuous batching과 PagedAttention으로
>   높은 처리량을 제공합니다. OpenAI 호환 API를 내장하고 있어 코드 변경이 최소화됩니다.
> - TEI(Text Embeddings Inference)는 HuggingFace의 임베딩 전용 서빙 엔진입니다.
> - KServe는 CNCF 인큐베이팅 프로젝트로, K8S에서 모델 서빙의 표준입니다.
>   (Seldon Core는 오픈소스 중단되어 더 이상 권장하지 않습니다.)

### 2.5. 보안 및 네트워킹

| 서버리스 (현재) | 역할 | VM 대체 | K8S 대체 |
|----------------|------|---------|---------|
| KMS | 시크릿 암호화 / 키 관리 | 앱 레벨 암호화 (PyNaCl / cryptography) + 환경변수 또는 파일 기반 시크릿 | Sealed Secrets 또는 External Secrets Operator |
| VPC + Private Subnets | 네트워크 격리 | VLAN / 방화벽 규칙 | Network Policies (Calico 또는 Cilium) |
| IAM Roles | 서비스 인가 | OS-level 사용자 권한 + 앱 레벨 RBAC | K8S RBAC + ServiceAccount + IRSA (EKS) |
| ACM (인증서) | TLS 인증서 | Let's Encrypt + certbot | cert-manager (K8S 필수 컴포넌트) |

> **참고:**
> - cert-manager는 K8S 프로덕션 환경에서 TLS 인증서 자동 발급/갱신을 위한 필수
>   컴포넌트입니다. Let's Encrypt 또는 내부 CA와 연동합니다.
> - External Secrets Operator는 AWS Secrets Manager, Vault 등 외부 시크릿 저장소의
>   값을 K8S Secret으로 자동 동기화합니다. Sealed Secrets는 Git에 암호화된 시크릿을
>   저장할 수 있어 GitOps 워크플로우에 적합합니다.
> - HashiCorp Vault는 강력하지만 BSL 라이선스(2023~)로 전환되어 상용 환경에서
>   라이선스 비용이 발생할 수 있습니다. 이 애플리케이션 규모에서는
>   External Secrets Operator + 클라우드 시크릿 매니저 조합으로 충분합니다.
> - EKS 사용 시 IRSA(IAM Roles for Service Accounts)로 Pod별 AWS 권한을 부여할 수 있습니다.

### 2.6. 관측성 계층 (Observability)

서버리스에서는 CloudWatch가 로그/메트릭/트레이싱을 통합 제공하지만,
VM/K8S 환경에서는 별도의 관측성 스택이 필수입니다.

| 서버리스 (현재) | 역할 | VM 대체 | K8S 대체 |
|----------------|------|---------|---------|
| CloudWatch Logs | 로그 수집/검색 | Promtail + Loki (또는 Fluent Bit + Loki) | Promtail DaemonSet + Loki |
| CloudWatch Metrics | 메트릭 수집/알람 | Prometheus node-exporter + Alertmanager | Prometheus + Alertmanager (kube-prometheus-stack) |
| CloudWatch Dashboard | 시각화 | Grafana | Grafana |
| X-Ray | 분산 트레이싱 | OpenTelemetry SDK + Jaeger | OpenTelemetry Collector + Jaeger (또는 Tempo) |

> **참고:** Prometheus + Grafana + Loki는 VM/K8S 관측성의 사실상 표준 스택입니다.
> K8S에서는 kube-prometheus-stack Helm chart 하나로 Prometheus, Grafana, Alertmanager,
> node-exporter를 한 번에 배포할 수 있습니다.
> VM에서도 동일한 스택을 systemd 서비스로 설치하여 사용합니다.
> OpenTelemetry는 CNCF Graduated 프로젝트로, 애플리케이션 코드에 계측을 추가하면
> 로그/메트릭/트레이스를 통합 수집할 수 있습니다.

---

## 3. K8S 아키텍처 다이어그램

```mermaid
graph TB
    USER["User / Browser"]

    subgraph Kubernetes Cluster
        subgraph Ingress
            NGINX["Nginx Ingress Controller<br/>+ cert-manager TLS"]
        end

        subgraph Namespace app
            API["Deployment<br/>api-server<br/>Strawberry GraphQL + WebSocket"]
            LC_WORKER["Deployment<br/>langchain-worker<br/>LLM request handler / KEDA autoscale"]
            CELERY["Deployment<br/>celery-worker<br/>file upload orchestration"]
            FRONT["Deployment<br/>frontend<br/>React SPA / Nginx"]
            JOB_CPU["Job<br/>file-import-cpu<br/>basic + RagX CPU"]
            JOB_GPU["Job<br/>file-import-gpu<br/>RagX GPU / NVIDIA GPU Operator"]
        end

        subgraph Namespace middleware
            RABBIT["StatefulSet<br/>RabbitMQ Cluster Operator<br/>message broker + Celery broker"]
            KEYCLOAK["StatefulSet<br/>Keycloak Operator<br/>auth / OIDC"]
        end

        subgraph Namespace data
            PG["StatefulSet<br/>PostgreSQL / CloudNativePG<br/>sessions / metadata / pgvector"]
            OS["StatefulSet<br/>OpenSearch K8S Operator<br/>vector + text index"]
            MINIO["StatefulSet<br/>MinIO Operator<br/>S3 compatible storage"]
        end

        subgraph Namespace ai
            VLLM["Deployment<br/>vLLM<br/>LLM serving / GPU"]
            TEI["Deployment<br/>TEI<br/>embedding serving / GPU"]
            EXT_NOTE["Or external API<br/>Bedrock / OpenAI / Azure OpenAI"]
        end

        subgraph Namespace workflow
            ARGO["Deployment<br/>Argo Workflows<br/>or Temporal Server"]
        end

        subgraph Namespace observability
            PROM["Prometheus + Alertmanager"]
            GRAF["Grafana"]
            LOKI["Loki + Promtail"]
            OTEL["OpenTelemetry Collector"]
        end
    end

    USER -->|HTTPS / WSS| NGINX
    NGINX -->|/graphql /upload| API
    NGINX -->|/static| FRONT

    API --> KEYCLOAK
    API --> RABBIT
    API -->|presigned URL| MINIO
    RABBIT --> LC_WORKER
    RABBIT --> CELERY
    LC_WORKER --> VLLM & TEI
    LC_WORKER --> OS & PG
    CELERY --> PG
    CELERY --> MINIO
    CELERY --> ARGO
    ARGO --> JOB_CPU & JOB_GPU
    JOB_CPU --> OS & PG & MINIO
    JOB_GPU --> OS & PG & MINIO
```

---

## 4. 메시지 흐름 비교

### 4.1. 사용자 질의 처리 (서버리스 vs K8S)

**서버리스:**

```mermaid
graph LR
    U1["User"] --> APPSYNC["AppSync<br/>WebSocket"]
    APPSYNC --> RESOLVER["Lambda<br/>send-query-resolver"]
    RESOLVER -->|direction=In| SNS["SNS<br/>MessagesTopic"]
    SNS --> SQS["SQS<br/>LangChain Queue"]
    SQS --> LC_LAMBDA["Lambda<br/>request-handler"]
    LC_LAMBDA --> BEDROCK["Bedrock /<br/>SageMaker"]
    BEDROCK --> LC_LAMBDA
    LC_LAMBDA -->|direction=Out| SNS2["SNS<br/>MessagesTopic"]
    SNS2 --> SQS_OUT["SQS<br/>Outgoing Queue"]
    SQS_OUT --> OUT_LAMBDA["Lambda<br/>outgoing-message-handler<br/>Node.js"]
    OUT_LAMBDA -->|publishResponse| APPSYNC2["AppSync"] --> U2["User"]
```

**K8S:**

```mermaid
graph LR
    U1["User"] --> NGINX["Nginx Ingress<br/>WebSocket"]
    NGINX --> API["api-server Pod<br/>Strawberry subscription"]
    API --> RMQ1["RabbitMQ"]
    RMQ1 --> WORKER["langchain-worker<br/>Pod"]
    WORKER --> VLLM["vLLM /<br/>Bedrock API"]
    VLLM --> WORKER
    WORKER --> RMQ2["RabbitMQ"]
    RMQ2 --> API2["api-server Pod<br/>WebSocket push"]
    API2 --> U2["User"]
```

### 4.2. 문서 적재 (서버리스 vs K8S)

**서버리스:**

```mermaid
graph LR
    UPLOAD["Upload"] --> S3["S3"]
    S3 -->|S3 event| SQS["SQS<br/>IngestionQueue"]
    SQS --> HANDLER["Lambda<br/>upload-handler"]
    HANDLER -->|DynamoDB 레코드 생성| DDB["DynamoDB"]
    HANDLER --> SFN["Step Functions"]
    SFN -->|parsing_strategy 분기| BATCH["AWS Batch<br/>Fargate / RagX GPU / RagX CPU"]
    BATCH --> OS["OpenSearch"]
    BATCH --> PG["Aurora PostgreSQL"]
```

**K8S:**

```mermaid
graph LR
    UPLOAD["Upload"] --> MINIO["MinIO"]
    MINIO --> RMQ["RabbitMQ"]
    RMQ --> CELERY["celery-worker<br/>Pod"]
    CELERY --> ARGO["Argo Workflow"]
    ARGO --> JOB["K8S Job<br/>CPU / GPU"]
    JOB --> OS["OpenSearch"]
    JOB --> PG["PostgreSQL"]
```

---

## 5. 코드 변경이 필요한 부분

### 5.1. 변경 불필요 (그대로 사용 가능)

| 컴포넌트 | 이유 |
|---------|------|
| LangChain 체인 로직 (`adapters/base/base.py`) | 프레임워크 코드, 인프라 무관 |
| 검색 로직 (`query.py`) | 검색 쿼리 로직 자체는 인프라 무관 (인증 방식은 5.2 참조) |
| 파싱/청킹 로직 (`file_import_job_main.py`) | 순수 Python 비즈니스 로직 |
| 프론트엔드 React 코드 | API 엔드포인트만 환경변수로 변경 |

### 5.2. 변경 필요 (인프라 의존 코드)

| 컴포넌트 | 변경 내용 |
|---------|----------|
| `DynamoDBChatMessageHistory` | PostgreSQL 기반 `ChatMessageHistory`로 교체 (LangChain `PostgresChatMessageHistory` 사용) |
| `genai_core/sessions.py` | DynamoDB → PostgreSQL (SQLAlchemy 또는 asyncpg) |
| `genai_core/workspaces.py` | DynamoDB → PostgreSQL + SFN 시작 → Argo/Temporal API 호출 |
| `genai_core/documents.py` | DynamoDB → PostgreSQL |
| `genai_core/opensearch/*` | OpenSearch Serverless 인증 (AWS SigV4) → 기본 인증 (username/password) |
| Lambda 핸들러 (`index.py`) | SQS 이벤트 파싱 → Celery task 또는 RabbitMQ pika consumer로 변경 |
| S3 관련 코드 | boto3 S3 그대로 사용 가능 (`endpoint_url`만 MinIO 주소로 변경) |
| Cognito 인증 | JWT 검증 로직을 Keycloak OIDC (PyJWT + JWKS) 로 변경 |
| CDK 인프라 코드 전체 | Helm Charts + Kustomize로 재작성 |
| LLM 호출 코드 | Bedrock client → vLLM OpenAI 호환 API (`base_url` 변경만으로 가능) |

### 5.3. 변경 규모 추정

```
변경 불필요 (비즈니스 로직)     ████████████████████  ~60%
설정만 변경 (엔드포인트 등)     ██████                ~20%
코드 재작성 (인프라 의존)      ██████                ~20%
```

비즈니스 로직(LangChain 체인, 검색, 파싱, 청킹, 임베딩)은 인프라와 분리되어 있어
대부분 그대로 재사용할 수 있습니다. 주요 변경은 데이터 접근 계층(DynamoDB → PostgreSQL)과
메시지 소비 방식(SQS → RabbitMQ/Celery)입니다.

> **참고:**
> - vLLM은 OpenAI 호환 API를 제공하므로, LangChain의 `ChatOpenAI` 클래스에
>   `base_url`만 변경하면 Bedrock → vLLM 전환이 가능합니다. Bedrock 전용 클래스
>   (`ChatBedrock`)를 사용하는 경우에만 코드 변경이 필요합니다.
> - S3 관련 코드는 MinIO가 S3 API와 완전 호환되므로 boto3를 그대로 사용할 수 있습니다.
>   별도의 MinIO SDK로 교체할 필요 없이 `endpoint_url` 파라미터만 변경하면 됩니다.

---

## 6. 마이그레이션 전략 권장

### 6.1. 하이브리드 접근 (권장)

모든 것을 한 번에 마이그레이션하지 않고, AWS 관리형 서비스를 일부 유지하면서
컴퓨트만 K8S(EKS)로 이동하는 전략입니다.

```
[유지] Bedrock (LLM/임베딩) — 자체 GPU 클러스터 불필요
[유지] OpenSearch Managed — 운영 부담 감소
[유지] S3 — 파일 저장소 (MinIO 대비 운영 이점)
[유지] ACM — TLS 인증서 (EKS + ALB Ingress 사용 시)
[이동] Lambda → K8S Pods (컴퓨트)
[이동] AppSync → Strawberry GraphQL + WebSocket on K8S (API)
[이동] Step Functions → Argo Workflows (워크플로우)
[이동] DynamoDB → PostgreSQL on K8S (데이터)
[이동] Cognito → Keycloak on K8S (인증)
[이동] SNS/SQS → RabbitMQ on K8S (메시징)
[추가] Prometheus + Grafana + Loki (관측성)
[추가] cert-manager (TLS 인증서 자동화)
[추가] KEDA (큐 기반 오토스케일링)
```

### 6.2. 완전 자체 호스팅 (On-Premise)

AWS 서비스를 전혀 사용하지 않는 경우:

```
[대체] Bedrock → vLLM + TEI (GPU 서버 필요, NVIDIA GPU Operator)
[대체] OpenSearch Serverless → OpenSearch (self-managed, K8S Operator)
[대체] S3 → MinIO
[대체] CloudWatch → Prometheus + Grafana + Loki + OpenTelemetry
[대체] 나머지 → 위 K8S 아키텍처 전체 적용
```

> ⚠️ GPU 서버 확보, LLM 모델 라이선스, OpenSearch 클러스터 운영 등
> 추가 비용과 운영 부담이 상당합니다. 특히 vLLM으로 대형 모델(70B+)을 서빙하려면
> A100/H100 GPU가 필요하며, 모델에 따라 상용 라이선스가 필요할 수 있습니다.

---

## 7. 클라우드 플랫폼별 관리형 서비스 매핑 참고표

이 애플리케이션의 아키텍처는 AWS에 종속되지 않습니다.
다른 클라우드 플랫폼에서도 동일한 패턴을 적용할 수 있으며,
핵심 원칙은 **"관리형 서비스가 있으면 사용하고, 없으면 K8S self-managed로 대체"** 입니다.

아래 표는 AWS와 Samsung Cloud Platform(SCP)을 예시로,
각 서비스 카테고리별 매핑을 정리한 것입니다.
GCP, Azure 등 다른 플랫폼에서도 같은 방식으로 매핑할 수 있습니다.

| 카테고리 | AWS (현재) | Samsung Cloud Platform (SCP) | K8S Self-Managed (플랫폼 무관) |
|---------|-----------|------------------------------|-------------------------------|
| **컨테이너 오케스트레이션** | EKS | Kubernetes Engine | 자체 K8S 클러스터 (kubeadm / k3s) |
| **서버리스 컴퓨트** | Lambda | Cloud Functions | K8S Deployment (상시 구동) 또는 Knative (scale-to-zero 필요 시) |
| **GraphQL API** | AppSync | — (해당 없음) | Strawberry / Ariadne (ASGI) |
| **API 게이트웨이** | API Gateway | API Gateway | Kong / APISIX Ingress |
| **인증/인가** | Cognito | SingleID (IAM) ¹ | Keycloak Operator |
| **오브젝트 스토리지** | S3 | Object Storage | MinIO Operator |
| **블록 스토리지** | EBS | Block Storage | Longhorn / Rook-Ceph |
| **관계형 DB** | Aurora PostgreSQL | PostgreSQL (DBaaS) | CloudNativePG Operator |
| **NoSQL / 세션 저장소** | DynamoDB | — (PostgreSQL DBaaS로 대체) | PostgreSQL (CloudNativePG) |
| **캐시** | ElastiCache | CacheStore (DBaaS) | Redis Operator |
| **검색 엔진 / 벡터 DB** | OpenSearch Serverless | Search Engine | OpenSearch K8S Operator |
| **메시지 큐** | SQS | Queue Service | RabbitMQ Cluster Operator |
| **이벤트 스트리밍** | Kinesis / MSK | Event Streams (Kafka) | Strimzi Kafka Operator |
| **Pub/Sub 라우팅** | SNS | — (해당 없음) | RabbitMQ (topic exchange) |
| **워크플로우 오케스트레이션** | Step Functions | — (해당 없음) | Argo Workflows / Temporal |
| **LLM 서빙** | Bedrock | AIOS | vLLM (GPU Pod) |
| **ML 모델 서빙** | SageMaker | AI&MLOps Platform | KServe |
| **암호화 키 관리** | KMS | Key Management Service | Sealed Secrets / External Secrets Operator |
| **시크릿 관리** | Secrets Manager | Secrets Manager / Secret Vault | External Secrets Operator |
| **TLS 인증서** | ACM | Certificate Manager | cert-manager |
| **WAF** | WAF v2 | WAF | ModSecurity + Nginx Ingress |
| **모니터링** | CloudWatch | Cloud Monitoring | Prometheus + Grafana + Loki |
| **분산 트레이싱** | X-Ray | — (Cloud Monitoring 내 포함 여부 확인 필요) | OpenTelemetry + Jaeger |
| **DNS** | Route 53 | DNS | CoreDNS (K8S 내장) + ExternalDNS |
| **CDN** | CloudFront | Global CDN | — (클라우드 CDN 사용 권장) |
| **컨테이너 레지스트리** | ECR | Container Registry | Harbor |
| **로드 밸런서** | ALB / NLB | Load Balancer | MetalLB (bare-metal) / 클라우드 LB |

> **읽는 법:**
> - SCP 열에 서비스명이 있으면 해당 관리형 서비스를 사용합니다.
> - "—" 표시는 SCP에 직접 대응하는 관리형 서비스가 없는 경우이며,
>   K8S Self-Managed 열의 오픈소스를 K8S 위에 직접 배포합니다.
> - K8S Self-Managed 열은 어떤 클라우드에서든 동일하게 적용 가능한 대안입니다.
>
> ¹ SCP SingleID는 내부 사용자 통합 계정 관리(IAM) 중심입니다.
> Cognito처럼 고객 대면 인증(CIAM: 소셜 로그인, 셀프 서비스 가입 등)이 필요한 경우
> Keycloak self-managed가 더 적합할 수 있습니다.
>
> **SCP 참고:** Samsung Cloud Platform 서비스 라인업은
> [samsungsds.com/cloud](https://cloud.samsungsds.com/) 에서 확인할 수 있습니다.
> 서비스 명칭과 가용 여부는 변경될 수 있으므로 최신 정보를 확인하시기 바랍니다.

---

## 8. 참고 오픈소스 프로젝트

| 프로젝트 | 설명 | 대체 대상 |
|---------|------|----------|
| [vLLM](https://github.com/vllm-project/vllm) | 고성능 LLM 서빙 엔진 (OpenAI 호환 API) | Bedrock / SageMaker |
| [TEI](https://github.com/huggingface/text-embeddings-inference) | 임베딩 전용 서빙 엔진 | Bedrock Embedding |
| [KServe](https://kserve.github.io/website/) | K8S 모델 서빙 플랫폼 (CNCF Incubating) | SageMaker Endpoints |
| [Argo Workflows](https://argoproj.github.io/workflows/) | K8S 네이티브 워크플로우 엔진 (CNCF Graduated) | Step Functions |
| [Temporal](https://temporal.io/) | 분산 워크플로우 오케스트레이션 | Step Functions |
| [Strawberry GraphQL](https://strawberry.rocks/) | Python GraphQL 서버 (ASGI, subscription 내장) | AppSync |
| [Ariadne](https://ariadnegraphql.org/) | Python schema-first GraphQL 서버 (ASGI) | AppSync |
| [MinIO](https://min.io/) | S3 호환 오브젝트 스토리지 | S3 |
| [Keycloak](https://www.keycloak.org/) | 오픈소스 IAM (Red Hat / CNCF Landscape 등재) | Cognito |
| [CloudNativePG](https://cloudnative-pg.io/) | K8S PostgreSQL Operator (CNCF Sandbox) | DynamoDB / Aurora |
| [KEDA](https://keda.sh/) | K8S 이벤트 기반 오토스케일링 (CNCF Graduated) | Lambda 자동 스케일링 |
| [cert-manager](https://cert-manager.io/) | K8S TLS 인증서 자동화 (CNCF Graduated) | ACM |
| [OpenTelemetry](https://opentelemetry.io/) | 관측성 프레임워크 (CNCF Graduated) | CloudWatch / X-Ray |
| [External Secrets Operator](https://external-secrets.io/) | 외부 시크릿 저장소 연동 (CNCF Incubating) | KMS / Secrets Manager |

> **CNCF 성숙도 참고:** Graduated(졸업) > Incubating(인큐베이팅) > Sandbox(샌드박스).
> Graduated 프로젝트는 프로덕션 검증이 완료된 것으로, enterprise 환경에서 안심하고
> 사용할 수 있습니다.
