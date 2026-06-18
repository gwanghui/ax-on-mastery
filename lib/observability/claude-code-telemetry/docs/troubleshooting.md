# Claude Code Telemetry Troubleshooting Guide

This document describes common issues and their solutions for the Claude Code Telemetry infrastructure.

## Table of Contents
- [Architecture Overview](#architecture-overview)
- [Issue 1: Metrics Not Appearing in Grafana/AMP](#issue-1-metrics-not-appearing-in-grafanаamp)
- [Issue 2: Plugin Management in Grafana](#issue-2-plugin-management-in-grafana)
- [Verification Steps](#verification-steps)
- [Useful Commands](#useful-commands)

---

## Architecture Overview

The Claude Code Telemetry system consists of the following components:

```
Claude Code (VSCode Extension)
    ↓ OTLP gRPC (port 4317)
    ↓
Network Load Balancer (NLB)
    ↓
ADOT Collector (ECS Fargate)
    ├─→ Metrics → Amazon Managed Prometheus (AMP)
    └─→ Logs → CloudWatch Logs → Firehose → S3 (Parquet)
```

**Key Components:**
- **Claude Code**: Client sending telemetry data via OpenTelemetry SDK
- **NLB**: Load balancer distributing traffic to collector instances
- **ADOT Collector**: OpenTelemetry collector processing and routing telemetry
- **AMP**: Amazon Managed Prometheus for metrics storage
- **CloudWatch Logs**: Log aggregation and downstream processing

---

## Issue 1: Metrics Not Appearing in Grafana/AMP

### Symptoms
- Claude Code successfully connects to the collector (port 4317)
- Logs are being received in CloudWatch Logs (`/claude-code/telemetry-events`)
- **Metrics are NOT appearing in Grafana or AMP**
- No errors in ADOT Collector logs

### Root Cause

**Prometheus Remote Write exporter silently drops non-cumulative (delta) metrics.**

The ADOT Collector's `prometheusremotewrite` exporter requires **cumulative temporality**, but Claude Code by default sends metrics with **delta temporality**. When temporality doesn't match, the exporter **drops the metrics without logging errors**.

From the collector configuration:
```yaml
# IMPORTANT - Client temporality requirement:
#   The prometheusremotewrite exporter SILENTLY DROPS non-cumulative (delta)
#   metrics. Clients MUST use cumulative temporality
```

### Solution

Configure Claude Code to send metrics with **cumulative temporality** by setting the OpenTelemetry environment variable.

#### Step 1: Add Environment Variable to Shell Profile

Edit `~/.profile` (for login shells) and `~/.bashrc` (for interactive shells):

```bash
# Claude Code Telemetry Settings
export CLAUDE_CODE_ENABLE_TELEMETRY=1
export OTEL_METRICS_EXPORTER=otlp
export OTEL_LOGS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_EXPORTER_OTLP_ENDPOINT=http://<NLB-DNS-NAME>:4317
export OTEL_RESOURCE_ATTRIBUTES="department=<your-dept>,team.id=<your-team>"
export OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative  # KEY FIX
```

**Important**: Add to **both** `~/.profile` and `~/.bashrc` to ensure the variable is set for both login and non-login shells.

#### Step 2: Restart VSCode Remote SSH

For VSCode Remote SSH to pick up the new environment variables:

**Option 1: Full VSCode Restart (Recommended)**
1. Command Palette (`Ctrl+Shift+P`)
2. Select **"Remote-SSH: Kill VS Code Server on Host..."**
3. Close VSCode
4. Reconnect via SSH

**Option 2: System Reboot (Most Reliable)**
```bash
sudo reboot
```

#### Step 3: Verify Environment Variable

After reconnecting, verify the Claude Code process has the correct environment variable:

```bash
# Find Claude Code process
ps aux | grep "claude.*native-binary" | grep -v grep

# Check environment (replace <PID> with actual process ID)
cat /proc/<PID>/environ | tr '\0' '\n' | grep OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE
```

Expected output:
```
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative
```

#### Step 4: Verify Metrics in Grafana

1. Access Grafana workspace (from CloudFormation outputs)
2. Navigate to **Explore**
3. Select **Prometheus** data source
4. Browse metrics or query: `{__name__=~"claude_code.*"}`

Metrics should appear within 1-2 minutes after the first API request.

### Why This Happens

**VSCode Remote SSH Environment Handling:**
- VSCode Remote SSH spawns processes with its own environment
- Changes to shell profile files don't automatically propagate to running processes
- The vscode-server caches environment variables from initial connection
- Only a full restart picks up new environment variables

---

## Issue 2: Plugin Management in Grafana

### Symptoms
- Cannot install custom plugins in Grafana UI
- Plugin management menu is disabled or hidden

### Solution

Enable plugin management in the Grafana workspace configuration.

#### CDK Configuration

In `lib/observability/claude-code-telemetry/dashboard/claucde-code-telemetry-dashboard-stack.ts`:

```typescript
const grafanaWorkspace = new grafana.CfnWorkspace(this, "ClaudeCodeTelemetryDashboardGrafanaWorkspace", {
    name: "ClaudeCodeTelemetryDashboardGrafanaWorkspace",
    description: "Claude Code Telemetry Observablity Dashboard",
    accountAccessType: "CURRENT_ACCOUNT",
    authenticationProviders: ["AWS_SSO"],
    permissionType: "SERVICE_MANAGED",
    roleArn: grafanaRole.roleArn,
    dataSources: ["PROMETHEUS", "ATHENA"],
    grafanaVersion: "10.4",
    pluginAdminEnabled: true,  // Enable plugin management in Grafana UI
});
```

#### Deployment

Deploy the updated stack:

```bash
cd /home/ubuntu/ax-on-mastery
npm run deploy
# or for faster deployment (if supported):
npm run hotswap
```

After deployment, the **Administration → Plugins** menu will be available in Grafana.

---

## Verification Steps

### 1. Check Network Connectivity

Verify Claude Code is connected to the collector:

```bash
# Check active connections to port 4317
ss -tnp | grep ":4317" | grep ESTAB
```

Expected output:
```
ESTAB ... <local-ip>:<port> <nlb-ip>:4317 users:(("claude",pid=<PID>,fd=<FD>))
```

### 2. Verify Logs Pipeline

Check that logs are being received:

```bash
# Tail telemetry events
aws logs tail /claude-code/telemetry-events --region ap-northeast-2 --follow

# Check recent events
aws logs tail /claude-code/telemetry-events --region ap-northeast-2 --since 2m --format short
```

You should see JSON events for `api_request`, `tool_decision`, `tool_result`, etc.

### 3. Verify Collector Status

```bash
# Check ECS task status
aws ecs list-tasks --cluster ClaudeCodeTelemetryCollectorCluster --region ap-northeast-2

# Check NLB target health
aws elbv2 describe-target-health \
  --target-group-arn <target-group-arn> \
  --region ap-northeast-2
```

All targets should be in `healthy` state.

### 4. Check Collector Logs

```bash
# View collector logs
aws logs tail /ecs/claude-code-telemetry-collector --region ap-northeast-2 --follow
```

Look for:
- Startup messages: "Starting GRPC server", "Starting HTTP server"
- No error messages related to metric export
- Health check state: "ready"

### 5. Verify AMP Workspace

```bash
# List AMP workspaces
aws amp list-workspaces --region ap-northeast-2

# Get workspace details
aws amp describe-workspace --workspace-id <workspace-id> --region ap-northeast-2
```

Workspace status should be `ACTIVE`.

---

## Useful Commands

### Environment Variable Debugging

```bash
# Current shell environment
env | grep OTEL

# Check login shell environment
bash -l -c 'env | grep OTEL'

# Check specific process environment
cat /proc/<PID>/environ | tr '\0' '\n' | grep OTEL
```

### Network Diagnostics

```bash
# Find Claude Code processes
ps aux | grep "claude.*native-binary"

# Check TCP connections
ss -tnp | grep claude

# Test NLB connectivity
telnet <nlb-dns-name> 4317
```

### Log Analysis

```bash
# Search for errors in collector logs
aws logs filter-log-events \
  --log-group-name /ecs/claude-code-telemetry-collector \
  --region ap-northeast-2 \
  --filter-pattern "error" \
  --max-items 20

# Get specific log stream
aws logs get-log-events \
  --log-group-name /ecs/claude-code-telemetry-collector \
  --log-stream-name <stream-name> \
  --region ap-northeast-2 \
  --limit 50
```

### Stack Deployment

```bash
# Full deployment
npm run deploy

# Fast deployment (Lambda/ECS only)
npm run hotswap

# Watch mode (continuous deployment)
npm run watch

# Destroy stack
npm run destroy
```

---

## Reference Links

- [OpenTelemetry Metrics Temporality](https://opentelemetry.io/docs/reference/specification/metrics/data-model/#temporality)
- [Prometheus Remote Write Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md)
- [AWS Distro for OpenTelemetry](https://aws-otel.github.io/)
- [Amazon Managed Prometheus](https://docs.aws.amazon.com/prometheus/)
- [Amazon Managed Grafana](https://docs.aws.amazon.com/grafana/)

---

## Troubleshooting Session Summary

**Date**: 2026-03-07

**Issue**: Metrics not appearing in Grafana despite successful OTLP connections.

**Investigation Process**:
1. Identified port 4317 connections from Claude Code to NLB
2. Verified NLB target groups are healthy
3. Confirmed ADOT Collector is running without errors
4. Discovered logs pipeline working correctly
5. Identified metrics pipeline receiving no data

**Root Cause**: Temporality mismatch between Claude Code (delta) and Prometheus Remote Write exporter (cumulative).

**Solution**: Set `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative` in shell profile.

**Result**: Metrics successfully flowing to AMP and visible in Grafana.

**Additional Improvements**:
- Enabled Grafana plugin management (`pluginAdminEnabled: true`)
- Documented environment variable propagation issues with VSCode Remote SSH
- Created comprehensive troubleshooting guide

---

*Last Updated: 2026-03-07*
