# Grafana Data Source Auto-Provisioning Implementation Plan

## Context

**Problem:**
Currently, the Grafana workspace is created but data sources (AMP and Athena) must be manually configured through the Grafana UI. This is error-prone, not repeatable, and defeats Infrastructure as Code principles.

**Why This Change:**
- A `datasources.yaml` file exists at `lib/observability/claude-code-telemetry/grafana/provisioning/datasources/datasources.yaml` that defines the desired data source configuration
- Dashboard JSON files reference data sources by specific UIDs (`amp` and `athena`)
- All required endpoints are available from CDK stacks (AMP query endpoint, Glue database name, region)
- AWS Managed Grafana doesn't support file-based provisioning - must use HTTP API programmatically

**Intended Outcome:**
When the CDK stack deploys, Grafana data sources are automatically created/updated via the Grafana HTTP API, making the deployment fully automated and repeatable.

---

## Implementation Approach

**Selected: Custom CloudFormation Resource with Lambda**

This approach follows the existing `manage-gateway` pattern found in the codebase at `src/lambda/agent-deployer/functions/manage-gateway/index.py`.

**Why this approach:**
1. AWS SDK doesn't support Grafana data source creation - only workspace management
2. Must call Grafana HTTP API directly using Python `requests` library
3. Need full CloudFormation lifecycle (Create/Update/Delete) with error handling
4. Need to wait for Grafana workspace to be `ACTIVE` before making API calls
5. Need idempotency - check if data sources exist before creating
6. Follows established pattern in codebase for complex custom resources

---

## Critical Files

### Files to Create:

1. **`src/lambda/observability/functions/claude-code-telemetry/grafana-datasource-provisioner/index.py`**
   - Main Lambda handler implementing CloudFormation Custom Resource protocol
   - Parse datasources.yaml and substitute dynamic variables
   - Call Grafana HTTP API to create/update data sources
   - Handle workspace readiness polling with retry logic

2. **`src/lambda/observability/functions/claude-code-telemetry/grafana-datasource-provisioner/requirements.txt`**
   - Dependencies: `requests`, `PyYAML`, `boto3`

3. **`src/lambda/observability/functions/claude-code-telemetry/grafana-datasource-provisioner/datasources.yaml`**
   - Copy from `lib/observability/claude-code-telemetry/grafana/provisioning/datasources/datasources.yaml`
   - Will be bundled with Lambda deployment package

### Files to Modify:

4. **`lib/observability/claude-code-telemetry/dashboard/claucde-code-telemetry-dashboard-stack.ts`**
   - Add Lambda function definition (after line 137)
   - Add IAM permissions for Grafana API and Secrets Manager
   - Add CustomResource to trigger provisioning
   - Ensure dependency on grafanaWorkspace

---

## Implementation Details

### Step 1: Create Lambda Function Structure

**Directory:** `src/lambda/observability/functions/claude-code-telemetry/grafana-datasource-provisioner/`

**File: `index.py`** - Key implementation points:

```python
# CloudFormation Custom Resource handler
def handler(event, context):
    request_type = event['RequestType']

    try:
        if request_type == 'Create':
            response_data = create_datasources(event, context)
            send_cfn_response(event, context, 'SUCCESS', response_data)
        elif request_type == 'Update':
            response_data = update_datasources(event, context)
            send_cfn_response(event, context, 'SUCCESS', response_data)
        elif request_type == 'Delete':
            response_data = delete_datasources(event, context)
            send_cfn_response(event, context, 'SUCCESS', response_data)
    except Exception as e:
        send_cfn_response(event, context, 'FAILED', {}, str(e))

# Key functions to implement:
# - send_cfn_response(): Send HTTP PUT to CloudFormation ResponseURL
# - wait_for_workspace_active(): Poll workspace status until ACTIVE
# - create_grafana_api_key(): Use boto3 grafana client to create API key
# - load_datasources_yaml(): Parse YAML and substitute variables
# - create_or_update_datasource(): Call Grafana HTTP API with idempotency
```

**Authentication Strategy:**
- Use boto3 `grafana_client.create_workspace_api_key()` to generate temporary API key
- Set `keyRole='ADMIN'` (required to create data sources)
- Set `secondsToLive=3600` (1 hour - enough for provisioning)
- Use API key in `Authorization: Bearer <token>` header for Grafana HTTP calls

**Grafana HTTP API Endpoints:**
- `GET /api/datasources/uid/{uid}` - Check if data source exists
- `POST /api/datasources` - Create new data source
- `PUT /api/datasources/uid/{uid}` - Update existing data source
- `DELETE /api/datasources/uid/{uid}` - Delete data source

**Idempotency Logic:**
1. Check if data source with UID exists (GET request)
2. If exists (200 OK): Update with PUT
3. If not exists (404): Create with POST
4. Ignore 409 Conflict errors

**Error Handling:**
- Retry on 503 Service Unavailable (workspace not ready)
- Exponential backoff with max 10 retries
- Wait for workspace `ACTIVE` status before API calls (up to 10 minutes)
- On Delete: Continue even if data sources don't exist (don't block stack deletion)

**Variable Substitution:**
```python
# From datasources.yaml:
# url: "${AMP_QUERY_ENDPOINT}"
# sigV4Region: ap-northeast-2
# database: claude_code_telemetry

# Substitute with:
if ds['uid'] == 'amp':
    ds['url'] = event['ResourceProperties']['AmpQueryEndpoint']
    ds['jsonData']['sigV4Region'] = event['ResourceProperties']['Region']
elif ds['uid'] == 'athena':
    ds['jsonData']['database'] = event['ResourceProperties']['GlueDatabaseName']
    ds['jsonData']['region'] = event['ResourceProperties']['Region']
```

**File: `requirements.txt`**
```
requests>=2.31.0
PyYAML>=6.0
boto3>=1.34.0
```

### Step 2: Update CDK Dashboard Stack

**Location:** `lib/observability/claude-code-telemetry/dashboard/claucde-code-telemetry-dashboard-stack.ts`

**Changes after line 137 (after grafanaWorkspace creation):**

1. **Import statements** (add at top):
```typescript
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as path from "path";
```

2. **Create Lambda Function:**
```typescript
const provisionerFunction = new lambda.Function(this, "GrafanaDataSourceProvisioner", {
  functionName: "ClaudeCodeTelemetryGrafanaDataSourceProvisioner",
  runtime: lambda.Runtime.PYTHON_3_12,
  handler: "index.handler",
  code: lambda.Code.fromAsset(
    path.join(__dirname, "../../../../src/lambda/observability/functions/claude-code-telemetry/grafana-datasource-provisioner")
  ),
  timeout: cdk.Duration.minutes(10),
  memorySize: 512,
  environment: {
    LOG_LEVEL: "INFO",
  },
});
```

3. **Add IAM Permissions:**
```typescript
// Permission to manage Grafana workspace and API keys
provisionerFunction.addToRolePolicy(new iam.PolicyStatement({
  effect: iam.Effect.ALLOW,
  actions: [
    "grafana:DescribeWorkspace",
    "grafana:CreateWorkspaceApiKey",
    "grafana:DeleteWorkspaceApiKey",
  ],
  resources: [grafanaWorkspace.attrArn],
}));
```

4. **Create Custom Resource:**
```typescript
const datasourceProvisioner = new cdk.CustomResource(this, "GrafanaDataSourceProvision", {
  serviceToken: provisionerFunction.functionArn,
  properties: {
    WorkspaceEndpoint: grafanaWorkspace.attrEndpoint,
    WorkspaceId: grafanaWorkspace.attrWorkspaceId,
    AmpQueryEndpoint: props.ampRemoteQueryEndpointUrl,
    GlueDatabaseName: props.glueDatabaseName,
    Region: cdk.Stack.of(this).region,
    // Trigger update on changes
    Timestamp: Date.now().toString(),
  },
});

// Ensure workspace is created before provisioning
datasourceProvisioner.node.addDependency(grafanaWorkspace);
```

### Step 3: Copy datasources.yaml

Copy the existing file to the Lambda directory:
```bash
cp lib/observability/claude-code-telemetry/grafana/provisioning/datasources/datasources.yaml \
   src/lambda/observability/functions/claude-code-telemetry/grafana-datasource-provisioner/
```

This file will be bundled with the Lambda deployment package.

---

## Reference Patterns from Codebase

**Custom CloudFormation Resource Pattern:**
- Reference: `src/lambda/agent-deployer/functions/manage-gateway/index.py`
- Shows: CloudFormation response handling, retry logic, IAM propagation handling
- Lines 27-59: `send_response()` function
- Lines 61-73: `wait_for_iam_propagation()` function
- Lines 75-115: `retry_on_access_denied()` with exponential backoff

**Inline Lambda with boto3:**
- Reference: `lib/observability/claude-code-telemetry/events/claude-code-events-stack.ts`
- Lines 379-457: Shows inline Lambda function with Glue API calls
- Lines 383-435: Python handler with boto3 client usage

**IAM Policy Pattern:**
- Reference: `lib/observability/claude-code-telemetry/dashboard/claucde-code-telemetry-dashboard-stack.ts`
- Lines 35-122: Shows comprehensive IAM policy setup for Grafana role

---

## Verification Strategy

### Phase 1: Unit Testing (Python)
```bash
# Create test file: tests/lambda/grafana-datasource-provisioner-test.py
# Test YAML parsing
# Test variable substitution
# Mock Grafana API responses
# Test idempotency logic
```

### Phase 2: Deployment Testing
```bash
# Deploy the stack
npm run build
npm run deploy

# Check CloudFormation events for custom resource
aws cloudformation describe-stack-events \
  --stack-name AxOnMasteryStack \
  --query 'StackEvents[?LogicalResourceId==`GrafanaDataSourceProvision`]'

# Check Lambda logs
aws logs tail /aws/lambda/ClaudeCodeTelemetryGrafanaDataSourceProvisioner --follow
```

### Phase 3: Grafana UI Verification
```bash
# Get Grafana endpoint from stack outputs
GRAFANA_ENDPOINT=$(aws cloudformation describe-stacks \
  --stack-name AxOnMasteryStack \
  --query 'Stacks[0].Outputs[?OutputKey==`ClaudeCodeTelemetryGrafanaEndpoint`].OutputValue' \
  --output text)

echo "Grafana URL: $GRAFANA_ENDPOINT"

# Manual steps:
# 1. Login to Grafana via AWS SSO
# 2. Navigate to: Configuration > Data sources
# 3. Verify two data sources exist:
#    - Name: "AMP", UID: "amp", Type: "prometheus"
#    - Name: "Athena", UID: "athena", Type: "grafana-athena-datasource"
# 4. Test AMP data source:
#    - Click "Test" button
#    - Should see "Data source is working"
#    - Query: claude_code_session_count_total
# 5. Test Athena data source:
#    - Click "Test" button
#    - Should see connection success
#    - Query: SELECT * FROM claude_code_telemetry.events LIMIT 10
```

### Phase 4: Dashboard Verification
```bash
# Open each dashboard and verify no "Data source not found" errors:
# - Overview Dashboard
# - API Performance Dashboard
# - Tool Analytics Dashboard
# - Cost Analysis Dashboard
# - Usage Insights Dashboard
# - Realtime Metrics Dashboard

# All panels should load data successfully
```

### Phase 5: Update/Delete Testing
```bash
# Test update scenario (redeployment)
npm run deploy
# Should complete without errors
# Data sources should be updated, not duplicated

# Test delete scenario (cleanup)
npm run destroy
# Should delete data sources successfully
# Should not block stack deletion even if Grafana API fails
```

---

## Success Criteria

1. **Automated Creation:** Data sources created automatically on stack deployment
2. **Correct Configuration:**
   - AMP data source points to correct AMP workspace query endpoint
   - Athena data source points to correct Glue database
   - UIDs match dashboard references (`amp`, `athena`)
3. **Dashboard Functionality:** All 6 dashboards load without errors
4. **Idempotency:** Redeployment updates existing data sources without creating duplicates
5. **Clean Deletion:** Stack destruction removes data sources gracefully

---

## Potential Issues and Mitigations

| Issue | Mitigation |
|-------|-----------|
| Workspace not ready | Wait up to 10 minutes with exponential backoff |
| API key creation fails | Retry with backoff; log detailed error |
| Network connectivity | Lambda has internet access (not in VPC) |
| Grafana API rate limiting | Implement retry with exponential backoff |
| CloudFormation timeout | Lambda timeout 10 min, CFN waits 1 hour |
| Delete fails | Continue anyway, don't block stack deletion |
| Wrong region hardcoded | Pass region dynamically from Stack.of(this).region |

---

## Implementation Sequence

1. **Day 1 Morning:** Create Lambda directory structure and implement `index.py`
2. **Day 1 Afternoon:** Implement Grafana API integration and error handling
3. **Day 2 Morning:** Update CDK stack with Lambda and CustomResource
4. **Day 2 Afternoon:** Test deployment and verify data sources in Grafana UI
5. **Day 3:** Documentation and edge case testing (update/delete scenarios)

**Estimated Effort:** 2-3 days

---

## Alternative Approaches Considered

**Alternative 1: AwsCustomResource + Lambda**
- Pros: Separates concerns
- Cons: Two resources to manage, more complex
- **Not selected:** Custom CloudFormation Resource is cleaner for this use case

**Alternative 2: Manual Configuration**
- Pros: No code needed
- Cons: Not repeatable, error-prone, violates IaC
- **Not selected:** Defeats automation goal

**Alternative 3: Terraform Grafana Provider**
- Pros: Official provider available
- Cons: Mixing tools, this is a CDK project
- **Not selected:** Keep technology stack consistent
