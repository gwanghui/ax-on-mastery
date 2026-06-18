# Bifrost Gateway Security Group Setup Guide

## Problem

Lambda functions in private subnets need to access the Bifrost Gateway ALB, but the ALB Security Group blocks traffic from unknown sources (0.0.0.0/0). Lambda egress traffic goes through NAT Gateway, so we need to whitelist specific IP addresses or Security Groups.

## Solution

**✅ Automatic Configuration (No Manual Steps Required)**

When both AX on Mastery stack and Bifrost Gateway are deployed together, the security rules are **automatically configured** during deployment:

1. **Lambda Security Group Reference**: Bifrost ALB Security Group automatically allows traffic from LangChain Lambda's security group
2. **NAT Gateway IP Whitelisting**: Bifrost ALB Security Group automatically allows traffic from NAT Gateway Elastic IPs

This happens automatically if `config.aiGateway.bifrost.enabled = true` in your configuration.

### CloudFormation Outputs (For Reference)

The stack still provides CloudFormation Outputs for verification and manual configuration if needed:

### 1. NAT Gateway Elastic IPs (IP-based whitelisting)

**Output Name:** `NatGatewayElasticIps`

**Description:** Comma-separated list of NAT Gateway Elastic IP addresses used by Lambda functions for egress traffic.

**Automatic Configuration:** ✅ **Already configured automatically in Bifrost ALB Security Group**

**Verification:**
```bash
# Get NAT Gateway IPs from CloudFormation output
aws cloudformation describe-stacks \
  --stack-name AxOnMasteryStack \
  --query 'Stacks[0].Outputs[?OutputKey==`NatGatewayElasticIps`].OutputValue' \
  --output text

# Example output: 13.124.XXX.XXX
```

### 2. Lambda Security Group ID (Security Group-based whitelisting)

**Output Name:** `LangChainRequestHandlerSecurityGroupId`

**Description:** Security Group ID attached to LangChain request handler Lambda function.

**Automatic Configuration:** ✅ **Already configured automatically in Bifrost ALB Security Group**

**Verification:**
```bash
# Get Lambda Security Group ID
aws cloudformation describe-stacks \
  --stack-name AxOnMasteryStack \
  --query 'Stacks[0].Outputs[?OutputKey==`LangChainRequestHandlerSecurityGroupId`].OutputValue' \
  --output text

# Example output: sg-0abc123def456789
```

## Manual Configuration (Only if Bifrost is in Separate Stack)

If Bifrost Gateway is deployed separately (not via `config.aiGateway.bifrost.enabled`), you need to manually add ingress rules:

```bash
# Get values from CloudFormation
LAMBDA_SG=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack \
  --query 'Stacks[0].Outputs[?OutputKey==`LangChainRequestHandlerSecurityGroupId`].OutputValue' --output text)

NAT_IP=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack \
  --query 'Stacks[0].Outputs[?OutputKey==`NatGatewayElasticIps`].OutputValue' --output text)

# Add to Bifrost ALB Security Group (replace sg-XXXXXXXXX with actual SG ID)
aws ec2 authorize-security-group-ingress \
  --group-id sg-XXXXXXXXX \
  --protocol tcp \
  --port 80 \
  --source-group ${LAMBDA_SG} \
  --description "Allow Lambda request handler"

aws ec2 authorize-security-group-ingress \
  --group-id sg-XXXXXXXXX \
  --protocol tcp \
  --port 80 \
  --cidr ${NAT_IP}/32 \
  --description "Allow Lambda via NAT Gateway"
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│ AX on Mastery VPC                                       │
│                                                         │
│  ┌──────────────────────┐                              │
│  │ Private Subnet       │                              │
│  │                      │                              │
│  │  ┌────────────────┐  │         ┌──────────────┐    │
│  │  │ Lambda         │──┼────────▶│ NAT Gateway  │    │
│  │  │ (LangChain     │  │         │ (Elastic IP) │    │
│  │  │  Handler)      │  │         └──────┬───────┘    │
│  │  │ [SG: sg-XXX]   │  │                │            │
│  │  └────────────────┘  │                │            │
│  └──────────────────────┘                │            │
│                                           │            │
└───────────────────────────────────────────┼────────────┘
                                            │
                                            ▼
                              Internet / Other VPC
                                            │
                                            ▼
┌───────────────────────────────────────────┼────────────┐
│ Bifrost Gateway VPC                       │            │
│                                           │            │
│  ┌────────────────────────────────────────▼─────────┐  │
│  │ ALB Security Group (sg-YYY)                      │  │
│  │  Ingress Rules:                                  │  │
│  │  - Source: sg-XXX (Lambda SG) [Recommended]     │  │
│  │  - OR Source: 13.124.XXX.XXX/32 (NAT Gateway IP)│  │
│  └──────────────────────────────────────────────────┘  │
│                           │                             │
│                           ▼                             │
│  ┌────────────────────────────────────────┐            │
│  │  Bifrost Gateway ALB                   │            │
│  │  (Port 80/443)                         │            │
│  └────────────────────────────────────────┘            │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

## Verification After Deployment

After deploying the stack with Bifrost enabled (`config.aiGateway.bifrost.enabled = true`), verify the security configuration:

### 1. Check CloudFormation Outputs

```bash
# Verify NAT Gateway IPs
aws cloudformation describe-stacks --stack-name AxOnMasteryStack \
  --query 'Stacks[0].Outputs[?OutputKey==`NatGatewayElasticIps`]'

# Verify Lambda Security Group ID
aws cloudformation describe-stacks --stack-name AxOnMasteryStack \
  --query 'Stacks[0].Outputs[?OutputKey==`LangChainRequestHandlerSecurityGroupId`]'

# Verify Bifrost ALB Endpoint
aws cloudformation describe-stacks --stack-name AxOnMasteryStack \
  --query 'Stacks[0].Outputs[?OutputKey==`BifrostAlbEndpoint`]'
```

### 2. Verify Bifrost ALB Security Group Rules

```bash
# Get Bifrost ALB Security Group ID
ALB_SG=$(aws ec2 describe-security-groups \
  --filters "Name=tag:Name,Values=BifrostAlbSG" \
  --query 'SecurityGroups[0].GroupId' --output text)

# Check ingress rules
aws ec2 describe-security-groups --group-ids ${ALB_SG} \
  --query 'SecurityGroups[0].IpPermissions'

# Expected rules:
# - Port 80 from VPC CIDR
# - Port 80 from Lambda Security Group (ReferencedGroupInfo)
# - Port 80 from NAT Gateway IP/32
```

### 3. Test Gateway Connection

```bash
# Test from Chat Playground
# 1. Select a Gateway model (e.g., gateway.bedrock.us.anthropic.claude-sonnet-4-5-20250929-v1:0)
# 2. Send a message
# 3. Should receive response without connection timeout
```

## Troubleshooting

### Connection Timeout

If you see connection timeout errors in Lambda logs:

```
requests.exceptions.ConnectTimeout: HTTPConnectionPool(...): Max retries exceeded
```

**Solution:** Verify Bifrost ALB Security Group has the correct ingress rule:

```bash
# Check current ingress rules
aws ec2 describe-security-groups --group-ids sg-XXXXXXXXX \
  --query 'SecurityGroups[0].IpPermissions'

# Expected output should include:
# - Source Security Group: sg-XXX (Lambda SG), OR
# - CIDR: NAT Gateway IP/32
```

### Lambda in Different Region

If Lambda and Bifrost Gateway are in different regions:

- **NAT Gateway IP whitelisting** is required (Security Group references don't work across regions)
- Consider deploying Bifrost Gateway in the same region as Lambda

### VPC Peering Setup

If using VPC Peering between AX on Mastery VPC and Bifrost Gateway VPC:

1. Create VPC Peering Connection
2. Update route tables in both VPCs
3. Use **Security Group-based whitelisting** (recommended)
4. Ensure Security Group rules reference the peered VPC's Security Group

## Implementation Details

### CDK Changes

1. **Lambda Security Group** ([lib/model-interfaces/langchain/index.ts](../lib/model-interfaces/langchain/index.ts)):
   - Created dedicated Security Group for Lambda request handler
   - Exported `requestHandlerSecurityGroup` property

2. **NAT Gateway IP Extraction** ([lib/shared/index.ts](../lib/shared/index.ts)):
   - Used Custom Resource to query NAT Gateway Elastic IPs
   - Stored IPs in `natGatewayElasticIps` array

3. **Automatic Bifrost ALB Security Group Configuration** ([lib/ai-gateway/bifrost/index.ts](../lib/ai-gateway/bifrost/index.ts)):
   - Added `lambdaSecurityGroup` and `natGatewayElasticIps` to BifrostStackProps
   - Automatically add ingress rules for Lambda Security Group (if provided)
   - Automatically add ingress rules for NAT Gateway IPs (if provided)
   - Configured during stack creation when Bifrost is enabled

4. **Pass Security Context to Bifrost** ([lib/ax-on-mastery-stack.ts](../lib/ax-on-mastery-stack.ts)):
   - Pass `langchainInterface.requestHandlerSecurityGroup` to Bifrost Stack
   - Pass `shared.natGatewayElasticIps` to Bifrost Stack
   - Enable automatic security group configuration

5. **CloudFormation Outputs** ([lib/ax-on-mastery-stack.ts](../lib/ax-on-mastery-stack.ts)):
   - `NatGatewayElasticIps`: NAT Gateway Elastic IP addresses
   - `LangChainRequestHandlerSecurityGroupId`: Lambda Security Group ID

## Alternative Solutions

### Option 1: Use VPC Endpoints (Not Applicable)

VPC Endpoints work only for AWS services. Since Bifrost Gateway is a custom ALB, VPC Endpoints cannot be used.

### Option 2: Use PrivateLink (Complex)

Create an AWS PrivateLink endpoint service for Bifrost Gateway ALB:

- **Pros**: More secure, no public IP exposure
- **Cons**: Additional cost, complex setup, requires NLB in front of ALB

### Option 3: Open to 0.0.0.0/0 (Not Recommended)

Opening Bifrost ALB to all traffic:

- **Pros**: Simplest setup
- **Cons**: Major security risk, allows unauthorized access

## Related Documentation

- [Gateway Adapter Usage Guide](gateway-adapter-usage.md)
- [Deployment Rules](../CLAUDE.md#deployment-rules)
