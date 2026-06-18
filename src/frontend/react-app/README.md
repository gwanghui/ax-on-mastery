# `Node.js` 버전 업그레이드
```bash
# nvm 설치 (맥/리눅스)
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.0/install.sh | bash

# Windows의 경우 nvm-windows 설치
# https://github.com/coreybutler/nvm-windows/releases

# 최신 Node.js 20 버전 설치
nvm install 20

# Node.js 20 버전으로 전환
nvm use 20
```

# User Interface

## Running locally

You can run this vite react app locally following these steps.

### Deploy infrastructure to AWS

Follow instructions on the root folder README to deploy the cdk app.

You will need the CloudFormation Output values displayed after completion in the following step.

### Option 1: Obtain environment configuration

Grab the `aws-exports.json` from the CloudFront distribution endpoint you obtained from the CDK Output, and save it into `./lib/user-interface/react-app/public/` folder. Then run `npm run dev`.

For example:

```bash
cd lib/user-interface/react-app/public
curl -O https://dxxxxxxxxxxxx.cloudfront.net/aws-exports.json
cd ..
npm run dev
```

### Option 2: Set configuration as env variable

```bash
export AWS_PROJECT_REGION="..."
export AWS_COGNITO_REGION="..."
export AWS_USER_POOLS_ID="..."
export AWS_USER_POOLS_WEB_CLIENT_ID="..."
export API_DISTRIBUTION_DOMAIN_NAME="..."
export RAG_ENABLED=1|0
export DEFAULT_EMBEDDINGS_MODEL="..."
export DEFAULT_CROSS_ENCODER_MODEL="..."
npm run build:dev
npm run dev
```

## Troubleshooting
아래와 같은 문구와 함께 UI 렌더링이 안 될 경우
```text
The file does not exist at "~/ax-on-mastery/lib/user-interface/react-app/node_modules/.vite/deps/chunk-SBLPHS7X.js?v=e3301891" which is in the optimize deps directory. The dependency might be incompatible with the dep optimizer. Try adding it to `optimizeDeps.exclude`.
```

아래 명령어를 실행하여 해결할 수 있습니다.
```bash
npm run dev -- --force
```

