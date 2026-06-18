# Workspace RAG Agent 자동 배포 설계

## 목적

Workspace 생성 시 옵션으로 agentic_rag agent를 자동 배포하여, 다른 사용자가 구독 시스템을 통해 해당 workspace의 문서를 검색/분석할 수 있도록 한다.

## 현재 상태 (미완성)

```
1. Workspace 생성 + "RAG Agent 자동 생성" 체크
2. 카탈로그에 PENDING 레코드만 등록 (endpoint URL 비어있음)
3. 실제 agent 배포 안 됨
4. 아무도 사용 못 함
```

관련 코드:
- `lib/chatbot-api/functions/api-handler/services/team_manager.py` — `create_workspace_rag_agent()`: 카탈로그에 빈 레코드만 등록
- `lib/chatbot-api/functions/api-handler/routes/workspaces.py` — `create_open_search_workspace()`: `createRagAgent` 플래그 처리

## 목표 상태

```
1. Developer가 workspace 생성 + "RAG Agent 자동 생성" 체크
2. agentic_rag agent 코드를 S3에 업로드
3. 기존 agent 배포 파이프라인 (Step Functions) 트리거
4. AgentCore Runtime에 배포 완료
5. 카탈로그에 ACTIVE로 등록 (endpoint URL, Runtime ARN 포함)
6. 다른 사용자가 구독 → 단독 사용 또는 agent team의 subagent로 사용
```

## 아키텍처

```
Workspace 생성 API
    ↓ (createRagAgent=true)
S3에 agentic_rag ZIP 업로드
    ↓
Step Functions 배포 파이프라인 트리거
    ↓
CodeBuild: 의존성 설치 + Docker 빌드
    ↓
AgentCore Runtime 배포
    ↓
save-agent-metadata Lambda: 카탈로그 ACTIVE 업데이트
    ↓
Agent Catalog에서 구독 가능
```

## 참고: Supervisor Agent 자동 배포 패턴

supervisor agent가 이미 이 패턴으로 자동 배포되고 있다. 동일한 방식을 agentic_rag에 적용하면 된다.

관련 코드:
- `lib/agent-stack/functions/deploy-supervisor-agent/on_event.py` — S3 Asset에서 코드 다운로드 → 재패키징 → 배포 파이프라인 트리거
- `lib/agent-stack/index.ts` — CDK에서 supervisor agent 코드를 S3 Asset으로 패키징

## 구현 계획

### Phase 1: CDK — agentic_rag Asset 패키징

`lib/agent-stack/index.ts`에 agentic_rag 코드를 S3 Asset으로 추가:

```typescript
// supervisor agent와 동일한 패턴
const ragAgentAsset = new s3_assets.Asset(this, "RagAgentAsset", {
  path: path.join(__dirname, "rag-agent"),  // agentic_rag 코드 디렉토리
});
```

필요한 파일:
- `lib/agent-stack/rag-agent/agent.py` — agentic_rag 메인 코드 (book/notebooks/agents/agentic_rag/agent.py 복사)
- `lib/agent-stack/rag-agent/requirements.txt`
- `lib/agent-stack/rag-agent/rag_lite/` — RAG 라이브러리

### Phase 2: Workspace 생성 API 수정

`create_open_search_workspace()`에서 `createRagAgent=true`일 때:

```python
if create_rag_agent and ret_value:
    workspace_id = ret_value.get("id", "")
    workspace_name = ret_value.get("name", "")
    
    # 1. AgentsTable에 agent 레코드 생성
    agent_id = str(uuid.uuid4()).replace('-', '_')
    agent_name = f"rag_agent_{workspace_name}"
    agents_table.put_item(Item={
        "agentId": agent_id,
        "userId": user_id,
        "agentName": agent_name,
        "description": f"{workspace_name} 문서 검색 RAG Agent",
        "deploymentType": "direct_code",
        "deploymentStatus": "CREATING",
        "agentVersion": 1,
        "workspaceId": workspace_id,
        "createdAt": timestamp,
    })
    
    # 2. S3 Asset에서 agentic_rag 코드를 다운로드 → workspace 설정 주입 → 재패키징
    zip_path = _download_and_repackage_rag_agent(
        asset_bucket, asset_key,
        workspace_id, workspace_name,
        user_id, agent_id,
    )
    
    # 3. artifacts bucket에 업로드 (EventBridge가 배포 파이프라인 트리거)
    s3_key = f"agents/{user_id}/{agent_id}/source.zip"
    s3_client.upload_file(zip_path, artifacts_bucket, s3_key)
    
    # 4. 카탈로그에 등록
    catalog_record = tm.create_workspace_rag_agent(workspace_id, workspace_name, user_id)
    catalog_record["agentCoreAgentId"] = agent_id
```

### Phase 3: 코드 재패키징 로직

agentic_rag 코드에 workspace 설정을 주입하는 함수:

```python
def _download_and_repackage_rag_agent(
    asset_bucket, asset_key,
    workspace_id, workspace_name,
    user_id, agent_id,
) -> Path:
    """S3 Asset에서 agentic_rag 코드를 다운로드하고 workspace 설정을 주입."""
    
    # 1. S3에서 원본 ZIP 다운로드
    s3_client.download_file(asset_bucket, asset_key, work_dir / "original.zip")
    
    # 2. ZIP 해제
    with zipfile.ZipFile(work_dir / "original.zip") as zf:
        zf.extractall(work_dir / "source")
    
    # 3. .env 파일 생성 (workspace 설정 주입)
    env_content = f"""
WORKSPACE_ID={workspace_id}
WORKSPACES_TABLE_NAME={os.environ['WORKSPACES_TABLE_NAME']}
WORKSPACES_TABLE_REGION={os.environ.get('WORKSPACES_TABLE_REGION', 'ap-northeast-2')}
OPEN_SEARCH_COLLECTION_ENDPOINT={os.environ.get('OPEN_SEARCH_COLLECTION_ENDPOINT', '')}
OPEN_SEARCH_REGION={os.environ.get('OPEN_SEARCH_REGION', 'ap-northeast-2')}
"""
    (work_dir / "source" / ".env").write_text(env_content)
    
    # 4. 재패키징
    zip_path = work_dir / "deployment.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for file in (work_dir / "source").rglob("*"):
            zf.write(file, file.relative_to(work_dir / "source"))
    
    return zip_path
```

### Phase 4: 배포 파이프라인 연동

기존 agent 배포 파이프라인이 S3 업로드를 감지하여 자동 트리거:

```
S3 PutObject (agents/{userId}/{agentId}/source.zip)
    ↓ EventBridge Rule
Step Functions 실행
    ↓
CodeBuild: pip install + Docker build
    ↓
ECR Push
    ↓
AgentCore Runtime 배포
    ↓
save-agent-metadata Lambda
    ↓
AgentsTable: deploymentStatus → ACTIVE
CatalogTable: status → ACTIVE, endpoint URL 설정
```

이 파이프라인은 이미 존재하므로 추가 구현 불필요. S3에 올바른 경로로 ZIP을 업로드하면 자동으로 동작한다.

### Phase 5: 카탈로그 레코드 연동

`save-agent-metadata` Lambda에서 배포 완료 시:

```python
# 기존: AgentsTable만 업데이트
# 추가: CatalogTable도 업데이트 (workspaceId로 매칭)

if agent_record.get("workspaceId"):
    # workspace RAG agent인 경우 카탈로그도 업데이트
    catalog_items = catalog_table.scan(
        FilterExpression="workspaceId = :wid AND deploymentType = :dt",
        ExpressionAttributeValues={
            ":wid": agent_record["workspaceId"],
            ":dt": "workspace_rag",
        },
    ).get("Items", [])
    
    for item in catalog_items:
        catalog_table.update_item(
            Key={"agentCardId": item["agentCardId"]},
            UpdateExpression="SET #s = :s, endpoint = :ep, agentCoreAgentId = :aid",
            ExpressionAttributeValues={
                ":s": "ACTIVE",
                ":ep": {"url": runtime_arn, "protocol": "MCP/1.0"},
                ":aid": agent_id,
            },
        )
```

## 변경 대상 파일

### CDK / 인프라
- `lib/agent-stack/index.ts` — agentic_rag S3 Asset 추가, 환경변수 전달
- `lib/agent-stack/rag-agent/` — agentic_rag 코드 디렉토리 (신규)

### Backend API
- `lib/chatbot-api/functions/api-handler/routes/workspaces.py` — `create_open_search_workspace()` 수정: 실제 배포 트리거
- `lib/chatbot-api/functions/api-handler/services/team_manager.py` — `create_workspace_rag_agent()` 수정: agentCoreAgentId 연동

### 배포 파이프라인
- `lib/agent-stack/functions/register-agent/index.py` — workspace RAG agent 등록 시 카탈로그 연동
- `lib/agent-stack/functions/deploy-to-agentcore/index.py` — workspace 환경변수 주입 확인

## 사용자 플로우

```
1. Developer → Workspace 생성 화면
   - Workspace Name: "금융상품안내"
   - [✓] RAG Agent 자동 생성
   - [생성] 클릭

2. 시스템 자동 처리:
   - Workspace 생성 (OpenSearch index 등)
   - agentic_rag agent 코드 패키징 (workspace 설정 주입)
   - S3 업로드 → 배포 파이프라인 자동 트리거
   - AgentCore Runtime 배포 (2~5분)
   - 카탈로그에 ACTIVE 등록

3. 나의 에이전트 목록에 "rag_agent_금융상품안내" 표시

4. 다른 사용자:
   - Agent Catalog에서 "rag_agent_금융상품안내" 발견
   - 구독 요청 → Admin 승인
   - 단독 사용 또는 Agent Team의 subagent로 활용
```

## 주의사항

- agentic_rag agent는 workspace별로 독립 배포됨 (workspace마다 별도 AgentCore Runtime 인스턴스)
- 환경변수로 workspace 설정을 주입하므로, 하나의 agent 코드로 여러 workspace를 서비스
- workspace 삭제 시 연결된 RAG agent도 함께 삭제해야 함 (현재 `deleteWorkspace`에 이미 로직 있음)
- 배포 시간 2~5분 소요 — workspace 생성 후 agent가 ACTIVE 되기까지 대기 필요
