#!/bin/bash

###
## 이 스크립트는 Ubuntu 기반 환경에서 개발 도구와 라이브러리를 설정하는 데 사용됩니다.
###

# Parse command line arguments
AWS_BEARER_TOKEN_BEDROCK=""
OPENAI_API_KEY=""
while [[ $# -gt 0 ]]; do
    case $1 in
        --aws-bearer-token-bedrock)
            AWS_BEARER_TOKEN_BEDROCK="$2"
            shift 2
            ;;
        --openai-api-key)
            OPENAI_API_KEY="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Git settings.
echo "Configuring git settings..."
git config core.quotepath false
git config core.precomposeunicode true
git config core.editor vim

# Install git hooks
echo "Installing git hooks..."
REPO_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
if [ -d "$REPO_DIR" ] && [ -f "$REPO_DIR/scripts/install-hooks.sh" ]; then
    cd "$REPO_DIR"
    bash scripts/install-hooks.sh
    cd -
    echo "Git hooks installed successfully."
else
    echo "Repository not found or install-hooks.sh missing. Skipping git hooks installation."
fi

# Install native libraries.
echo "Installing native libraries..."
sudo apt update -y
sudo apt install -y gcc zlib1g-dev libbz2-dev patch libreadline-dev libsqlite3-dev libssl-dev tk-dev
sudo apt install -y libgl1-mesa-dev
sudo apt install -y libffi-dev liblzma-dev libncurses5-dev libgdbm-dev libnss3-dev libdb-dev
sudo apt install -y zip

# Configure Node.
echo "Installing nvm..."
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash

# (2026-01-08) KSH: Unstable in EC2's user data script execution.
#source ~/.bashrc
# Instead, load nvm directly.
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"  # This loads nvm
[ -s "$NVM_DIR/bash_completion" ] && \. "$NVM_DIR/bash_completion"  # This loads nvm bash_completion

nvm install 22
nvm use 22

node --version
npm --version

# AWS CDK.
echo "Installing AWS CDK..."
npm uninstall -g aws-cdk || true
npm install -g aws-cdk

# Python
echo "Installing pyenv..."
curl -fsSL https://pyenv.run | bash
ls -al ~/.pyenv

# Load pyenv into the current shell session.
export PYENV_ROOT="$HOME/.pyenv"
[[ -d $PYENV_ROOT/bin ]] && export PATH="$PYENV_ROOT/bin:$PATH"

echo "Setting up Python environment..."
eval "$(pyenv init - bash)"
eval "$(pyenv init --path)"
eval "$(pyenv init -)"
eval "$(pyenv virtualenv-init -)"
pyenv install 3.12.12
pyenv global 3.12.12
pyenv virtualenv 3.12.12 .venv
pyenv activate .venv
pip install --upgrade pip
pip install ipykernel jupyterlab
pip install uv
python -m ipykernel install --user --name .venv --display-name \".venv\"
pyenv local .venv
pip list
python --version
which python
which uv

./configure-bash-v2.sh
source ~/.bashrc

# Amazon Q
echo "Installing Amazon Q..."
mkdir -p ~/.aws/amazonq
cp misc/mcp/amazonq/mcp-codecatalyst-init.json ~/.aws/amazonq/mcp.json
cd ~
curl --proto '=https' --tlsv1.2 -sSf "https://desktop-release.q.us-east-1.amazonaws.com/latest/q-x86_64-linux.zip" -o "q.zip"
unzip q.zip
./q/install.sh --no-confirm
cd -

# Claude Code CLI
echo "Installing Claude Code CLI..."
curl -fsSL https://claude.ai/install.sh | bash
echo "Claude Code CLI installation completed."

# Resolve AWS IAM User ID for OTEL_RESOURCE_ATTRIBUTES
echo "Resolving AWS IAM User ID..."
CALLER_IDENTITY=$(aws sts get-caller-identity 2>/dev/null) || true
if [ -n "$CALLER_IDENTITY" ]; then
    IAM_ACCOUNT=$(echo "$CALLER_IDENTITY" | grep -o '"Account" *: *"[^"]*"' | head -1 | cut -d'"' -f4)
    IAM_ARN=$(echo "$CALLER_IDENTITY" | grep -o '"Arn" *: *"[^"]*"' | head -1 | cut -d'"' -f4)
    IAM_USER_NAME="${IAM_ARN##*/}"
    AWS_IAM_USER_ID="iam:${IAM_ACCOUNT}:${IAM_USER_NAME}"
else
    echo "WARN: Failed to resolve AWS IAM identity, using default"
    AWS_IAM_USER_ID="default"
fi
echo "AWS_IAM_USER_ID=${AWS_IAM_USER_ID}"

# Function to generate VSCode settings JSON
generate_vscode_settings() {
    local prefix="$1"
    local bearer_token="$2"

    # If bearer_token is empty, use default placeholder
    if [ -z "$bearer_token" ]; then
        bearer_token="<여기에 앞서 생성한 AWS Bedrock API Key를 설정해 주세요!>"
    fi

    cat << EOF
{
    "python.analysis.extraPaths": [
        "./src/batch-jobs/file-import-batch-job",
        "./src/lambda/python-sdk/python",
        "./src/lambda/model-interfaces/langchain/functions/request-handler"
    ],
    "python.autoComplete.extraPaths": [
        "./src/batch-jobs/file-import-batch-job",
        "./src/lambda/python-sdk/python",
        "./src/lambda/model-interfaces/langchain/functions/request-handler"
    ],
    "python.analysis.indexing": true,
    "python.analysis.userFileIndexingLimit": 5000,
    "python.analysis.exclude": [
        "**/node_modules",
        "**/.venv",
        "**/cdk.out",
        "**/dist",
        "**/__pycache__",
        "**/request-handler/genai_core"
    ],
    "explorer.sortOrderLexicographicOptions": "unicode",
    "${prefix}.disableLoginPrompt": true,
    "${prefix}.selectedModel": "global.anthropic.claude-sonnet-4-5-20250929-v1:0",
    "${prefix}.environmentVariables": [
        {
            "name": "AWS_BEARER_TOKEN_BEDROCK",
            "value": "${bearer_token}"
        },
        {
            "name": "CLAUDE_CODE_USE_BEDROCK",
            "value": "1"
        },
        {
            "name": "AWS_REGION",
            "value": "us-west-2"
        },
        {
            "name": "CLAUDE_CODE_ENABLE_TELEMETRY",
            "value": "1"
        },
        {
            "name": "OTEL_METRICS_EXPORTER",
            "value": "otlp"
        },
        {
            "name": "OTEL_LOGS_EXPORTER",
            "value": "otlp"
        },
        {
            "name": "OTEL_EXPORTER_OTLP_PROTOCOL",
            "value": "grpc"
        },
        {
            "name": "OTEL_EXPORTER_OTLP_ENDPOINT",
            "value": "http://ClaudeCodeTelemetryCollectorNLB-e7313759514b26cd.elb.ap-northeast-2.amazonaws.com:4317"
        },
        {
            "name": "OTEL_RESOURCE_ATTRIBUTES",
            "value": "organization=samsung-sds,department=ax-on-mastery,team.id=ci,user.id=${AWS_IAM_USER_ID}"
        },
        {
            "name": "OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE",
            "value": "cumulative"
        }
    ]
}
EOF
}

# Configure code-server settings (Remote level)
echo "Configuring code-server settings for Claude Code (Remote level)..."
mkdir -p ~/.local/share/code-server/Machine
# (2026-03-09) KSH: 아마도 "code-server" 용 Claude Code도 "claudeCode"를 사용하도록 Fix된 듯.
# "claude-code" -> "claudeCode"로 변경.
generate_vscode_settings "claudeCode" "$AWS_BEARER_TOKEN_BEDROCK" > ~/.local/share/code-server/Machine/settings.json
echo "code-server configuration completed."

# Configure vscode-server settings (Workspace level)
echo "Configuring vscode-server settings for Claude Code (Workspace level)..."
mkdir -p "$REPO_DIR/.vscode"
generate_vscode_settings "claudeCode" "$AWS_BEARER_TOKEN_BEDROCK" > "$REPO_DIR/.vscode/settings.json"
echo "vscode-server configuration completed."

# Configure Claude Code settings (.claude/settings.json)
echo "Configuring Claude Code settings (.claude/settings.json)..."
mkdir -p "$REPO_DIR/.claude"

# Set bearer token with default placeholder if empty
BEARER_TOKEN_VALUE="$AWS_BEARER_TOKEN_BEDROCK"
if [ -z "$BEARER_TOKEN_VALUE" ]; then
    BEARER_TOKEN_VALUE="<여기에 앞서 생성한 AWS Bedrock API Key를 설정해 주세요!>"
fi

# Generate settings.local.json with the appropriate environment variables and permissions
cat > "$REPO_DIR/.claude/settings.local.json" << EOF
{
  "permissions": {
    "allow": [
      "Bash(journalctl:*)"
    ]
  },
  "claudeCode": {
    "disableLoginPrompt": true,
    "selectedModel": "global.anthropic.claude-sonnet-4-5-20250929-v1:0"
  },
  "env": {
    "AWS_BEARER_TOKEN_BEDROCK": "${BEARER_TOKEN_VALUE}",
    "CLAUDE_CODE_USE_BEDROCK": "1",
    "AWS_REGION": "us-west-2",
    "CLAUDE_CODE_ENABLE_TELEMETRY": "1",
    "OTEL_METRICS_EXPORTER": "otlp",
    "OTEL_LOGS_EXPORTER": "otlp",
    "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc",
    "OTEL_EXPORTER_OTLP_ENDPOINT": "http://ClaudeCodeTelemetryCollectorNLB-e7313759514b26cd.elb.ap-northeast-2.amazonaws.com:4317",
    "OTEL_RESOURCE_ATTRIBUTES": "organization=samsung-sds,department=ax-on-mastery,team.id=ci,user.id=${AWS_IAM_USER_ID}",
    "OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE": "cumulative"
  },
  "otelHeadersHelper" : ".claude/otel-helper"
}
EOF

echo "Claude Code configuration completed."

# OpenAI API Key 설정.
if [ -n "$OPENAI_API_KEY" ] && [ "${OPENAI_API_KEY}" != "" ]; then
    echo "Configuring OPENAI_API_KEY from .env.sample to .env file..."
    export OPENAI_API_KEY=$OPENAI_API_KEY
    envsubst < .env.sample > .env
    echo "OPENAI_API_KEY configured in .env file."
fi

### AWS 서비스 리밋 설정
echo "Setting AWS service limits..."

# (중요) AWS Lambda의 동시 실행 제한 증가 요청
# 현재 쿼터가 100 미만이면 100으로 설정
echo "Checking Lambda concurrent executions quota..."
CURRENT_LAMBDA_QUOTA=$(aws service-quotas get-service-quota --region ap-northeast-2 --service-code lambda --quota-code L-B99A9384 --query 'Quota.Value' --output text 2>/dev/null || echo "0")
echo "Current Lambda concurrent executions quota: $CURRENT_LAMBDA_QUOTA"

# 소숫점을 포함한 비교를 위해 awk 사용 (bc보다 더 일반적으로 설치되어 있음)
if awk -v quota="$CURRENT_LAMBDA_QUOTA" 'BEGIN { exit !(quota < 100) }'; then
    echo "Current quota is less than 100. Requesting increase to 100..."
    aws service-quotas request-service-quota-increase --region ap-northeast-2 --service-code lambda --quota-code L-B99A9384 --desired-value 100 --output text || true
    echo "Requested increase for Lambda concurrent executions to 100."
else
    echo "Current quota ($CURRENT_LAMBDA_QUOTA) is already 100 or higher. No action needed."
fi

# RAG-X 파일 인제스천 배치(Batch) 작업을 위한 GPU 인스턴스(G5) 서비스 제한 설정
# (2026-03-06) KSH: 현재는 비활성화
# echo "Requesting AWS service quota increase for EC2 G5 instances..."
# aws service-quotas request-service-quota-increase --region ap-northeast-2 --service-code ec2 --quota-code L-DB2E81BA --desired-value 16 --output text || true
# echo "Requested increase for EC2 G5 instances."

# 노트북 인스턴스 쿼터
echo "Requesting AWS service quota increase for SageMaker notebook instances..."
aws service-quotas request-service-quota-increase --region us-west-2 --service-code sagemaker --quota-code L-127D4C65 --desired-value 2 --output text || true
aws service-quotas request-service-quota-increase --region ap-northeast-2 --service-code sagemaker --quota-code L-127D4C65 --desired-value 2 --output text || true
echo "Requested increase for SageMaker notebook instances."

# 학습 작업 (Training Job) 쿼터
echo "Requesting AWS service quota increase for SageMaker training jobs..."
aws service-quotas request-service-quota-increase --region us-west-2 --service-code sagemaker --quota-code L-FE869B40 --desired-value 2 --output text || true
aws service-quotas request-service-quota-increase --region ap-northeast-2 --service-code sagemaker --quota-code L-FE869B40 --desired-value 2 --output text || true
echo "Requested increase for SageMaker training jobs."

# 모델 서빙 엔드포인트 쿼터
echo "Requesting AWS service quota increase for SageMaker model serving endpoints..."
aws service-quotas request-service-quota-increase --region us-west-2 --service-code sagemaker --quota-code L-C1B9A48D --desired-value 2 --output text || true
aws service-quotas request-service-quota-increase --region ap-northeast-2 --service-code sagemaker --quota-code L-C1B9A48D --desired-value 2 --output text || true
echo "Requested increase for SageMaker model serving endpoints."

# EC2 On-Demand G and VT 인스턴스 쿼터 (GPU 인스턴스용)
echo "Requesting AWS service quota increase for EC2 Running On-Demand G and VT instances..."
aws service-quotas request-service-quota-increase --region us-west-2 --service-code ec2 --quota-code L-DB2E81BA --desired-value 8 --output text || true
aws service-quotas request-service-quota-increase --region ap-northeast-2 --service-code ec2 --quota-code L-DB2E81BA --desired-value 8 --output text || true
echo "Requested increase for EC2 Running On-Demand G and VT instances (desired: 8 vCPUs)."

# Cross-region inference 쿼터: Anthropic Claude Sonnet 4.5 V1
echo "Requesting AWS service quota increase for Cross-region Anthropic Claude Sonnet 4.5 V1 RPM..."
aws service-quotas request-service-quota-increase --region us-west-2 --service-code bedrock --quota-code L-DB84CE56 --desired-value 10000 --output text || true
echo "Requested increase for Cross-region Anthropic Claude Sonnet 4.5 V1 RPM."

echo "Requesting AWS service quota increase for Cross-region Anthropic Claude Sonnet 4.5 V1 TPM..."
aws service-quotas request-service-quota-increase --region us-west-2 --service-code bedrock --quota-code L-27C57EE8 --desired-value 5000000 --output text || true
echo "Requested increase for Cross-region Anthropic Claude Sonnet 4.5 V1 TPM."

# Cross-region inference 쿼터: Cohere Embed V4
echo "Requesting AWS service quota increase for Cross-region Cohere Embed V4 RPM..."
aws service-quotas request-service-quota-increase --region us-west-2 --service-code bedrock --quota-code L-7089DC7D --desired-value 2000 --output text || true
echo "Requested increase for Cross-region Cohere Embed V4 RPM."

echo "Requesting AWS service quota increase for Cross-region Cohere Embed V4 TPM..."
aws service-quotas request-service-quota-increase --region us-west-2 --service-code bedrock --quota-code L-02DFBB76 --desired-value 300000 --output text || true
echo "Requested increase for Cross-region Cohere Embed V4 TPM."

echo "AWS service limits configuration completed."



# Install project packages in editable mode for debugging
# echo "Installing project packages in editable mode..."
# pip install -e ./src/lambda/python-sdk/python
# pip install -e ./src/lambda/model-interfaces/langchain/functions/request-handler
# pip install -e ./src/batch-jobs/file-import-batch-job
# echo "Project packages installed in editable mode."

# CloudWatch Log Group 정리 (이전 배포에서 남은 로그 그룹 삭제)
echo "Cleaning up CloudWatch Log Groups that might be left over from previous deployments..."
bash "$REPO_DIR/scripts/delete-cloudwatch-log-groups.sh" || echo "WARN: CloudWatch Log Group left over from previous deployments cleanup failed (non-critical)."

# Windows SSH Config 파일 생성 (SSM 프록시를 통한 SSH 접속용)
echo "Generating Windows SSH config file (.ssh-config-windows)..."
TOKEN=$(curl -s -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 21600")
INSTANCE_ID=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/instance-id)

if [ -n "$INSTANCE_ID" ]; then
    cat > "$REPO_DIR/.ssh-config-windows" << EOF
Host vscode-server-ax-on-mastery
    HostName ${INSTANCE_ID}
    User ubuntu
    IdentityFile C:\Users\SDS\.ssh\id_ed25519
    Port 22
    ProxyCommand powershell.exe "aws ssm start-session --profile default --region ap-northeast-2 --target ${INSTANCE_ID} --document-name AWS-StartSSHSession --parameters portNumber=22"
EOF
    echo "Windows SSH config saved to $REPO_DIR/.ssh-config-windows (Instance ID: $INSTANCE_ID)"
else
    echo "WARN: Failed to retrieve EC2 instance ID. Skipping .ssh-config-windows generation."
fi
