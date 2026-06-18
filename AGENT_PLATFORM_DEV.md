# Agent Development Platform - Development Tracker

## 1. Overview

AX on Mastery에 에이전트 개발 플랫폼 기능을 추가하는 프로젝트.
n8n, Dify, Langflow, Flowise와 유사한 그래픽 기반 인터페이스와,
No Code/Low Code 솔루션의 한계를 넘어 개발자가 직접 코딩할 수 있는 UI를 갖춘
통합 에이전트 개발 플랫폼을 구축합니다.

---

## 2. Feasibility Analysis (타당성 검토)

### 2.1 이미 갖추어진 기반 (강점)

| 영역 | 현재 상태 |
|------|-----------|
| **에이전트 관리 UI** | `src/frontend/react-app/src/pages/admin/agents/agents.tsx` - 에이전트 목록/상세/버전/팀 관리 이미 존재 |
| **플로우 다이어그램** | `@xyflow/react` (ReactFlow) 이미 의존성에 포함, `team-flow-diagram.tsx`에서 팀 흐름 시각화 사용 중 |
| **에이전트 배포 파이프라인** | `package.sh` -> S3 업로드 -> Step Functions -> AgentCore 배포 자동화 완성 |
| **어댑터 레지스트리** | 패턴 매칭 기반 동적 디스패치로 새 에이전트 타입 추가가 용이 |
| **3가지 프레임워크 템플릿** | Strands, CrewAI, LangGraph - 다양한 에이전트 패턴의 레퍼런스 존재 |
| **GraphQL API** | 에이전트 CRUD, 팀 관리, 버전 관리 API 이미 구현 |
| **실시간 스트리밍** | WebSocket + AppSync 구독으로 에이전트 실행 결과 스트리밍 지원 |

### 2.2 추가 개발이 필요한 3개 핵심 모듈

#### Module A: 비주얼 워크플로우 에디터 (No-Code/Low-Code)

**목표**: n8n/Dify와 유사한 노드 기반 에이전트 워크플로우 설계 UI

**기술적 판단**:
- `@xyflow/react`가 이미 설치되어 있으나 현재는 **읽기 전용 시각화**에만 사용 중
- 이를 **인터랙티브 에디터**로 확장하면 됨 (노드 추가/삭제/연결, 속성 편집 패널)
- Cloudscape 컴포넌트와 ReactFlow의 조합으로 일관된 AWS 스타일 유지 가능

**필요 작업**:
```
프론트엔드:
  - 워크플로우 캔버스 (ReactFlow 인터랙티브 모드)
  - 노드 팔레트 (LLM, Tool, Condition, RAG, Human-in-the-loop 등)
  - 노드 속성 편집 패널 (사이드바)
  - 워크플로우 실행/디버그 뷰 (실시간 노드 상태 표시)
  - 워크플로우 JSON 스키마 <-> 시각 표현 변환

백엔드:
  - 워크플로우 정의 저장 (DynamoDB 신규 테이블)
  - 워크플로우 -> Python 코드 생성 (LangGraph/Strands 코드 생성기)
  - 워크플로우 실행 엔진 (기존 Lambda 어댑터 확장)
```

**난이도**: 중상 - ReactFlow 에디터 자체는 성숙한 라이브러리이므로 노드 타입 정의와 코드 생성이 핵심 과제

#### Module B: 인브라우저 코드 에디터 (Pro-Code)

**목표**: 브라우저에서 직접 에이전트 Python 코드 편집/실행/배포

**기술적 판단**:
- Monaco Editor (VS Code 엔진) 또는 CodeMirror 6 통합
- 기존 에이전트 템플릿(Strands, CrewAI, LangGraph)을 스캐폴딩으로 제공
- `package.sh`의 로직을 백엔드 Lambda로 포팅하여 브라우저에서 원클릭 패키징+배포

**필요 작업**:
```
프론트엔드:
  - 코드 에디터 컴포넌트 (Monaco/CodeMirror)
  - 파일 탐색기 (에이전트 프로젝트 구조)
  - 터미널/출력 패널 (실행 결과, 로그)
  - 템플릿 선택기 (Strands/CrewAI/LangGraph)
  - 원클릭 배포 버튼 (-> AgentCore)

백엔드:
  - 에이전트 소스코드 저장소 (S3)
  - 코드 실행 샌드박스 (Lambda or ECS task)
  - 패키징 API (package.sh 로직 Lambda화)
  - 배포 트리거 (기존 Step Functions 활용)
```

**난이도**: 중 - Monaco Editor 통합은 잘 문서화되어 있고, 백엔드는 기존 배포 파이프라인 재활용 가능

#### Module C: 비주얼 + 코드 하이브리드 모드

**목표**: n8n의 "Code Node"처럼 비주얼 에디터 내에서 코드 블록 삽입 가능, 또는 비주얼 에디터로 만든 워크플로우의 생성 코드를 코드 에디터에서 미세 조정

**필요 작업**:
```
  - 워크플로우 JSON <-> Python 코드 양방향 변환
  - "Code Node" 타입 (ReactFlow 노드 안에 Monaco 에디터 내장)
  - 코드 뷰 <-> 비주얼 뷰 토글 (동기화)
  - 디버그 모드 (노드별 입출력 추적)
```

**난이도**: 상 - 양방향 변환의 완전한 구현은 어려우므로, 초기에는 **비주얼->코드 단방향 생성 + 코드 에디터에서 자유 수정** 전략 권장

### 2.3 아키텍처 적합성 평가

```
현재 아키텍처                        확장 포인트
-----------------                    ----------
GraphQL Schema (schema.graphql)  ->  워크플로우 CRUD 타입 추가
API Routes (routes/)             ->  workflow.py 라우트 추가
SNS Topic Filter                 ->  "workflow" 모델 인터페이스 추가
Adapter Registry                 ->  WorkflowAdapter 등록
DynamoDB                         ->  workflowsTable 추가
S3 (agent artifacts)             ->  에이전트 소스코드 저장 활용
Step Functions                   ->  기존 배포 워크플로우 재활용
ReactFlow                        ->  읽기전용 -> 인터랙티브 에디터로 확장
```

기존 아키텍처가 **느슨한 결합**(SNS 토픽 라우팅 + 어댑터 패턴)으로 설계되어 있어, 새 모듈 추가 시 기존 코드 변경이 최소화됩니다.

### 2.4 리스크 및 고려사항

| 리스크 | 완화 방안 |
|--------|-----------|
| **코드 실행 보안** | Lambda 샌드박스 + IAM 최소 권한 + VPC 격리 |
| **비주얼->코드 변환 한계** | 초기에는 단방향(비주얼->코드)만 지원, 코드 수정 후 비주얼 동기화는 점진적 구현 |
| **프론트엔드 번들 크기** | Monaco Editor는 ~2MB, 코드 스플리팅으로 필요 시에만 로드 |
| **Cloudscape 디자인 일관성** | ReactFlow 커스텀 노드를 Cloudscape 스타일로 래핑 |
| **동시 편집/충돌** | Phase 1에서는 단일 사용자, Phase 3에서 협업 기능 추가 |

### 2.5 결론

**충분히 실현 가능합니다.** 핵심 근거:

1. **ReactFlow가 이미 설치**되어 있어 비주얼 에디터의 기술적 진입장벽이 낮음
2. **에이전트 배포 파이프라인이 완성**되어 있어 백엔드 작업량이 크게 줄어듦
3. **어댑터 패턴 + SNS 라우팅**으로 기존 아키텍처 변경 없이 확장 가능
4. **3개 프레임워크 템플릿**이 이미 검증되어 있어 코드 생성기의 타겟이 명확

---

## 3. Implementation Plan (구현 로드맵)

### Phase 1: Code Editor + One-click Deploy (현재 진행 중)

Phase 1(코드 에디터 + 원클릭 배포)부터 시작하면 빠르게 가치를 전달할 수 있고,
이후 점진적으로 비주얼 에디터와 하이브리드 모드를 추가하는 것이 가장 현실적인 접근입니다.

- [x] 개발 추적 문서 생성
- [x] Monaco Editor 프론트엔드 통합 (`@monaco-editor/react` v4.7.0)
- [x] Agent IDE 페이지 (코드 에디터 + 파일 탐색기 + 템플릿 선택기 + 탭 + 배포 패널 + 출력 패널)
- [x] 라우팅 및 네비게이션 추가 (`/admin/agent-ide`, `/admin/agent-ide/:agentId`)
- [x] Feature flag (`enableAgentIDE`) 및 i18n (EN/KO) 추가
- [x] GraphQL 스키마 확장 (`saveAgentSource`, `getAgentSource`, `deployAgentSource`)
- [x] 백엔드 API 라우트 (S3 소스코드 저장/조회, ZIP 패키징 + Step Functions 배포 트리거)
- [x] 프론트엔드 API 클라이언트 + 생성 코드 업데이트
- [x] 프론트엔드 Save/Deploy 핸들러 -> 새 백엔드 API 연결
- [x] 기존 에이전트 편집 시 소스 자동 로드 (`useEffect` + `getAgentSource`)
- [ ] E2E 통합 테스트 (배포 후 검증 필요)

### Phase 2: Visual Workflow Editor (예정)

- [ ] ReactFlow 인터랙티브 에디터 모드
- [ ] 노드 팔레트 (LLM, Tool, Condition, RAG, Human-in-the-loop)
- [ ] 노드 속성 편집 패널
- [ ] 워크플로우 -> LangGraph Python 코드 생성
- [ ] 워크플로우 실행/디버그 뷰

### Phase 3: Hybrid Mode + Advanced (예정)

- [ ] 비주얼 <-> 코드 토글
- [ ] 실시간 디버그 (노드별 실행 추적)
- [ ] 버전 관리, 협업 기능, A/B 테스트

---

## 4. Architecture Decisions

### 4.1 Phase 1 기술 선택

| 항목 | 선택 | 근거 |
|------|------|------|
| 코드 에디터 | Monaco Editor (`@monaco-editor/react`) | VS Code 엔진, Python 지원, 성숙한 React wrapper |
| 에이전트 소스 저장 | S3 (기존 agent artifacts 버킷) | 기존 인프라 활용, 파일 단위 저장 적합 |
| 소스 메타데이터 | DynamoDB (기존 agents 테이블 확장) | 기존 에이전트 관리 테이블에 sourceFiles 필드 추가 |
| 패키징 | Lambda 함수 (package.sh 로직 포팅) | 서버리스, 기존 배포 파이프라인과 연결 |
| 템플릿 | 3종 (Strands, CrewAI, LangGraph) | 기존 book/notebooks/agents/ 템플릿 활용 |

### 4.2 프론트엔드 구조

```
src/frontend/react-app/src/pages/admin/agent-ide/
  +-- agent-ide.tsx              # 메인 IDE 페이지
  +-- components/
  |   +-- code-editor.tsx        # Monaco Editor 래퍼
  |   +-- file-explorer.tsx      # 파일 탐색기 사이드바
  |   +-- template-selector.tsx  # 템플릿 선택 모달
  |   +-- deploy-panel.tsx       # 배포 상태 패널
  |   +-- output-panel.tsx       # 실행 결과/로그 패널
  |   +-- editor-tabs.tsx        # 에디터 탭 관리
  +-- types.ts                   # 타입 정의
```

### 4.3 백엔드 확장

```
GraphQL Schema 추가:
  - getAgentSource(agentId, version) -> AgentSource
  - saveAgentSource(input) -> AgentSource
  - packageAgent(agentId, version) -> PackageResult
  - Subscription: onAgentPackageStatus(agentId)

API Route 추가:
  - routes/agent_source.py  (소스코드 CRUD)

Lambda 추가:
  - agent-packager/  (패키징 로직)
```

---

## 5. Key Paths Reference

| 경로 | 용도 |
|------|------|
| `src/frontend/react-app/` | React 프론트엔드 |
| `src/frontend/react-app/src/pages/admin/agents/` | 기존 에이전트 관리 UI |
| `book/notebooks/agents/` | 에이전트 템플릿 (Strands, CrewAI, LangGraph) |
| `src/lambda/chatbot-api/schema/schema.graphql` | GraphQL 스키마 |
| `src/lambda/chatbot-api/functions/api-handler/routes/` | API 라우트 핸들러 |
| `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/` | 모델 어댑터 |
| `lib/ax-on-mastery-stack.ts` | CDK 메인 스택 |
| `lib/model-interfaces/bedrock-agents/` | Bedrock Agents CDK 구성 |

---

## 6. File Change Log

| Date | Files Changed | Description |
|------|--------------|-------------|
| 2026-03-18 | `AGENT_PLATFORM_DEV.md` | 개발 추적 문서 생성 (타당성 검토 + 구현 계획 포함) |
| 2026-03-18 | `src/frontend/react-app/src/pages/admin/agent-ide/**` | Agent IDE 프론트엔드 컴포넌트 전체 구현 (Monaco Editor, 파일 탐색기, 템플릿 선택기, 배포 패널, 출력 패널, 에디터 탭) |
| 2026-03-18 | `src/frontend/react-app/src/app.tsx` | Agent IDE 라우팅 추가 |
| 2026-03-18 | `src/frontend/react-app/src/components/navigation-panel.tsx` | Agent IDE 네비게이션 링크 추가 |
| 2026-03-18 | `src/frontend/react-app/src/config/features.json`, `features.tsx` | `enableAgentIDE` feature flag 추가 |
| 2026-03-18 | `src/frontend/react-app/src/i18n/locales/{en,ko}/translation.json` | Agent IDE i18n 번역 추가 |
| 2026-03-18 | `src/frontend/react-app/package.json` | `@monaco-editor/react`, `monaco-editor` 의존성 추가 |
| 2026-03-18 | `src/lambda/chatbot-api/schema/schema.graphql` | Agent IDE 타입/쿼리/뮤테이션 추가 (AgentSource, saveAgentSource, getAgentSource, deployAgentSource) |
| 2026-03-18 | `src/lambda/chatbot-api/functions/api-handler/routes/agents.py` | saveAgentSource, getAgentSource, deployAgentSource 리졸버 구현 |
| 2026-03-18 | `src/frontend/react-app/src/API.ts` | Agent IDE 관련 TypeScript 타입 추가 |
| 2026-03-18 | `src/frontend/react-app/src/graphql/queries.ts` | `getAgentSource` 쿼리 추가 |
| 2026-03-18 | `src/frontend/react-app/src/graphql/mutations.ts` | `saveAgentSource`, `deployAgentSource` 뮤테이션 추가 |
| 2026-03-18 | `src/frontend/react-app/src/common/api-client/agents-client.ts` | `getAgentSource`, `saveAgentSource`, `deployAgentSource` API 메서드 추가 |
| 2026-03-18 | `src/frontend/react-app/src/pages/admin/agent-ide/agent-ide.tsx` | Save/Deploy 핸들러를 새 API 연결, 기존 에이전트 소스 자동 로드 추가 |
