# LLM 애플리케이션 MCP 테스트

## 1. `OpenDART 에이전트` MCP 서버 테스트

### 1.1. `OpenDART 에이전트` MCP 서버 설정 및 실행

1. 의존성 설치

```bash
cd /home/ubuntu/ax-on-mastery
pip install -r tests/requirements.txt
```

2. (수행하지 않았을 경우) 환경 설정

**(1) `OPENDART_API_KEY` 설정**<br>

`AWS 콘솔` > `Secrets Manager` > `Secrets (보안 암호)` > `SharedApiKeysSecretXXX` > `Secret value (비밀 값)`에서 `OPENDART_API_KEY`를 아래 그림과 같이 설정합니다.

<img src="../../book/notebooks/images/day6-opendart-api-key-secrets-manager.png" alt="opendart-api-key" />


**(2) `env` 파일 설정**<br>

프로젝트 루트에 위치한 `.env` 파일에 에이전트 구동에 필요한 환경 변수를 설정합니다.

```bash
cd /home/ubuntu/ax-on-mastery

./setenv.sh
```

위와 같이 실행하면 아래 그림과 같은 내용이 `.env` 파일에 추가됩니다.

<img src="../../book/notebooks/images/day6-env.png" alt="env" />

> 📕 (참고)<br>
> <br>
> 위 환경 변수 중 `AXOM_USER_ID`는 `AX on Mastery`의 `User ID`를 의미합니다.<br><br>
> 아래 그림과 같이 `AX on Mastery`의 웹 화면에서 `User ID`를 확인할 수 있습니다.<br>
> <br>
> <img src="../../book/notebooks/images/day6-ui-session-info.png" alt="axom-user-id" /><br>
> <br>
> <img src="../../book/notebooks/images/day6-ui-user-id.png" alt="axom-user-id" /><br>

**(3) 기업 정보 적재**<br>

`OpenDART 에이전트`가 기업 이름으로부터 기업 코드를 조회할 수 있도록 기업 코드 정보를 데이터베이스 (`Amazon DynamoDB`)에 적재합니다.

```bash
cd /home/ubuntu/ax-on-mastery/tests/security

python corporation_loader.py
````

3. `OpenDART 에이전트` 실행 테스트

```bash
cd /home/ubuntu/ax-on-mastery/tests/security
python opendart_agent_test.py
```

4. `OpenDART 에이전트` MCP 서버 실행 (`SSE` 모드)

> 📕 (참고)<br>
> <br>
> 아래는 `SSE (Server-sent Event)` 모드로 실행 시에 해당하는 것으로 `STDIO` 모드를 사용할 시에는 별도로 실행시키지 않아도 됩니다.

```bash
cd /home/ubuntu/ax-on-mastery/tests/security

python opendart_agent_mcp_server.py
```
<img src="../../book/notebooks/images/day6-opendart-mcp-server.png" alt="opendart-mcp-server" />

5. `RAG 조회` MCP 서버 실행 (`SSE` 모드)

```bash
cd /home/ubuntu/ax-on-mastery/tests/rag
# 테스트
python rag_mcp_server.py -t true -w "<자신의 워크스페이스 ID: (예) 은행상품-v3-하이브리드검색-재순위화 워큿페이스 ID>"
# RAG MCP 서버 구동
python rag_mcp_server.py -p "sse" -w "<자신의 워크스페이스 ID>"
````

### 1.2. MCP 클라이언트 테스트

1. `MCP Inspector`를 통한 동작 검증

https://modelcontextprotocol.io/docs/tools/inspector

```bash
npx @modelcontextprotocol/inspector
```

표시되는 `URL`에 접속하여 아래와 같이 `OpenDART 에이전트` MCP 서버에 연결하고 테스트합니다.

아래와 같이 `MCP_PROXY_AUTH_TOKEN`이 포함되어 있는 링크를 사용해 주세요.
```bash
🔗 Open inspector with token pre-filled:
   http://localhost:6274/?MCP_PROXY_AUTH_TOKEN=095a959c640a0f36f2acb1f56090d80a32e0be3319d48fedc1a254aaef89xxxx
   (Auto-open is disabled when authentication is enabled)
```

<img src="../../book/notebooks/images/day6-mcp-inspector-connect.png" alt="mcp-inspector-connect" />

<img src="../../book/notebooks/images/day6-mcp-inspector-tools-call.png" alt="mcp-inspector-tools-call" />

`Tool Result`를 복사한 후 `Perplexity (https://www.perplexity.ai/)` 등의 LLM 제공 애플리케이션에 붙여넣기하여 결과를 확인합니다.

<img src="../../book/notebooks/images/day6-mcp-inspector-tools-result-with-perplexity.png" alt="mcp-inspector-tools-result-with-perplexity" />

2. `VS Code` 설정 및 테스트

앞서 구동된 MCP 서버에 연결하기 위해 `VS Code`에서 MCP 클라이언트를 설정하고 시작합니다.

  * `CTRL + SHIFT + P` (MacOS는 `CMD + SHIFT + P`) `Command Palette` > `Preferences: Open Remote Settings (JSON)` 선택

    <img src="../../book/notebooks/images/day6-vscode-command-palette.png" alt="command-palette" />

  * 아래와 같이 MCP 서버 설정을 추가하고 `Start` 버튼을 눌러 세션을 시작합니다. - (참고) 지금 `Start` 하지 않아도 다음 단계의 `VS Code`의 `Copilot` 채팅 기능에서 해당 MCP 서버의 툴을 호출하면 자동으로 세션이 시작됩니다.

    ```json
    {
        "mcp": {
            "servers": {
                "opendart-agent-sse": {
                    "type": "sse",
                    "url": "http://localhost:8000/sse",
                }
            }
        }
    }
    ```

    <img src="../../book/notebooks/images/day6-vscode-mcp-server-start-session.png" alt="mcp-server" />

  * `Tools`이 식별됨을 확인합니다.

    <img src="../../book/notebooks/images/day6-vscode-mcp-server-tools.png" alt="mcp-server-tools" />

  * `Copilot` 채팅 창에서 `get_financial_data` 툴을 호출해 봅니다.<br>
    - `우리은행의 2024년 재무정보를 요약해 주세요.`

    <img src="../../book/notebooks/images/day6-vscode-copilot-chat-01.png" alt="copilot-chat" />
    
    <img src="../../book/notebooks/images/day6-vscode-copilot-chat-02.png" alt="copilot-chat" />
    
    <img src="../../book/notebooks/images/day6-vscode-copilot-chat-03.png" alt="copilot-chat" />

3. `Cursor AI` 설정 및 테스트

유사한 과정을 거쳐 로컬에서 `Cursor AI`를 통하여 리모트의 `OpenDART 에이전트 MCP 서버`에 연결할 수 있습니다.

  * `Cursor Settings` > `MCP`에서 아래 부분을 추가합니다.

    <img src="../../book/notebooks/images/day6-cursor-mcp-server-01.png" alt="cursor-mcp-server-01" />
    
    <img src="../../book/notebooks/images/day6-cursor-mcp-server-02.png" alt="cursor-mcp-server-02" />


    ```json
    {
      "mcpServers": {
        "opendart-agent-sse": {
          "type": "sse",
          "url": "http://localhost:8000/sse"
        }
      }
    }
    ```

  <img src="../../book/notebooks/images/day6-cursor-mcp-server-03.png" alt="cursor-mcp-server-03" />

  <img src="../../book/notebooks/images/day6-cursor-mcp-server-04.png" alt="cursor-mcp-server-04" />

  * `Cursor AI Chat` 창에서 질의를 수행해 봅니다.
    - `우리은행의 2024년 재무정보를 요약해 주세요.`

    <img src="../../book/notebooks/images/day6-cursor-ai-chat-01.png" alt="cursor-ai-chat-01" />

4. `Amazon Q Developer CLI` 설정 및 테스트

  * `Amazon Q Developer CLI`를 아래 공식 가이드를 참고하여 설치합니다.
    - https://docs.aws.amazon.com/amazonq/latest/qdeveloper-ug/command-line-installing-ssh-setup-autocomplete.html
  * 설치 파일 다운로드 및 설치
    ```bash
    cd ~/
    curl --proto '=https' --tlsv1.2 -sSf "https://desktop-release.q.us-east-1.amazonaws.com/latest/q-x86_64-linux.zip" -o "q.zip"
    unzip q.zip
    ./q/install.sh

    # (추가 옵션) Playwright MCP 서버 실행을 위한 Chrome 설치
    sudo yum install https://dl.google.com/linux/direct/google-chrome-stable_current_x86_64.rpm
    # Graphic 환경일 경우.
    #sudo yum install xorg-x11-server-Xvfb
    ```
  * 기본적으로 `~/.local/bin` 경로에 설치됩니다.

  * `q` 명령으로 최초 한번 실행 시키고 `/quit`을 입력하여 바로 종료합니다. 이는 `~/.aws/amazonq/` 경로를 생성하기 위합니다.

  * `~/.aws/amazonq/mcp.json` 파일을 아래와 같이 설정합니다.<br>
  > 🚨 (주의)<br>
  > <br>
  > 아래에서 `rag-query-stdio` MCP 서버가 사용하는 `WORKSPACE_ID`는 유효한 워크스페이스 ID 중 하나를 설정하여야 합니다. (예: `은행상품-v3-하이브리드검색-재순위화` 워크스페이스 ID)

  ```json
  {
    "mcpServers": {
      "opendart-agent-stdio": {
        "type": "stdio",
        "command": "/home/mde-user/.pyenv/versions/3.12.12/envs/.venv/bin/python",
        "args": [
          "/home/ubuntu/ax-on-mastery/tests/security/opendart_agent_mcp_server.py",
          "-p",
          "stdio"
        ],
        "env": {
          "AWS_PROFILE": "default"
        }
      },
      "rag-query-stdio": {
        "type": "stdio",
        "command": "/home/mde-user/.pyenv/versions/3.12.12/envs/.venv/bin/python",
        "args": [
          "/home/ubuntu/ax-on-mastery/tests/rag/rag_mcp_server.py",
          "-p",
          "stdio"
        ],
        "env": {
          "WORKSPACE_ID": "8dfbc111-8f1f-41a9-b33d-eddf74ee7600"
        }
      },
      "playwright": {
        "command": "npx",
        "args": [
          "@playwright/mcp@latest",
          "--headless",
          "--executable-path",
          "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        ]
      }
    }
  }
  ```

  * `Amazon Q Developer CLI`를 시작합니다.
    - 📌 (참고) `AWS Builder ID`를 통하여 로그인이 필요합니다.
  * `/tools` 명령을 입력하여 `opendart-agent-stdio` 툴이 정상적으로 인식됨을 확인합니다.

    <img src="../../book/notebooks/images/day6-amazonq-tools.png" />

  * `/tools trustall` 명령어로 모든 툴을 신뢰하도록 설정하면 이후 과정에서 툴을 사용할 때 신뢰 여부를 묻지 않습니다.

  * 테스트를 위해 다음과 같은 프롬프트로 질의해 봅니다.

    - 프롬프트

    ```text
    현재 프로젝트를 프로그램 언어별로 분석해 주고, AWS CDK 문서의 핵심적인 부분을 알려줘.
    ```
    
    혹은

    ```text
    현재 프로젝트를 프로그램 언어별로 상세하게 요약해 주시고, AWS CDK와 관련한 내용도 파
    악해 주세요. 그리고 Amazon Lambda에 적용된 Provisioned Concurrency와 관련된 AWS 문서도 찾아주세요.
    ```

    - 결과

    ```text
    프로젝트를 프로그래밍 언어별로 분석한 결과와 AWS CDK의 핵심적인 부분을 알려드리겠습니다.

    ## 프로젝트 언어별 분석

    현재 ax-on-mastery 프로젝트는 다음과 같은 프로그래밍 언어로 구성되어 있습니다:

    1. Python (231개 파일): 
      • 주로 Lambda 함수, 모델 인터페이스, RAG 엔진, 테스트 코드 등에 사용
      • 특히 src/lambda/model-interfaces/ 경로에 다양한 AI 모델 어댑터 구현
      • genai_core Python SDK를 통해 생성형 AI 기능 제공

    2. TypeScript (102개 파일):
      • AWS CDK 인프라 정의에 주로 사용
      • lib/ 디렉토리에 CDK 스택과 구성요소 정의
      • 프론트엔드 React 애플리케이션 구현 (src/frontend/react-app/)

    3. JavaScript (11개 파일):
      • 일부 Lambda 함수와 리졸버에 사용
      • 설정 파일 및 유틸리티 스크립트

    4. JSON (26개 파일):
      • 설정 파일, 번역 파일, 데이터 파일 등
      • cdk.json, package.json 등 프로젝트 설정

    5. HTML (1개 파일):
      • React 애플리케이션의 진입점 (index.html)

    이 프로젝트는 AWS CDK를 사용하여 인프라를 코드로 정의하고, Python으로 서버리스 함수와 AI 모델 인터페이스를 구현하며, TypeScript/React로 프론트엔드를 개발하는 풀스택 애플리케이션입니다.

    ## AWS CDK 핵심 개념

    AWS CDK(Cloud Development Kit)의 핵심 개념은 다음과 같습니다:

    1. 인프라 as 코드(IaC): 
      • AWS 인프라를 선언적인 CloudFormation 템플릿 대신 프로그래밍 언어로 정의
      • 명령형 프로그래밍을 통해 조건문, 반복문 등을 활용한 유연한 인프라 정의 가능

    2. 구성 요소(Constructs):
      • CDK의 기본 구성 요소로, AWS 리소스와 그 구성을 나타내는 컴포넌트
      • 3가지 수준의 구성 요소 제공:
        • **L1 (CFN Resources)**: CloudFormation 리소스에 직접 매핑되는 저수준 구성 요소 (예: CfnBucket)
        • **L2 (Curated)**: 직관적인 API와 합리적인 기본값을 제공하는 중간 수준 구성 요소 (예: s3.Bucket)
        • **L3 (Patterns)**: 특정 작업을 위해 여러 리소스를 함께 구성하는 고수준 구성 요소 (예: ApplicationLoadBalancedFargateService)

    3. 합성(Composition):
      • 여러 저수준 구성 요소를 조합하여 고수준 추상화 정의
      • 재사용 가능한 컴포넌트를 만들고 코드처럼 공유 가능

    4. 스택(Stack):
      • CloudFormation 스택에 직접 매핑되는 배포 단위
      • ax-on-mastery-stack.ts에서 정의된 AxOnMasteryStack 클래스가 메인 스택

    5. 앱(App):
      • 하나 이상의 스택을 포함하는 CDK 애플리케이션
      • bin/ax-on-mastery.ts에서 정의

    프로젝트의 ax-on-mastery-stack.ts 파일을 보면, 다음과 같은 주요 구성 요소들이 정의되어 있습니다:

    • Authentication: 사용자 인증 관련 리소스
    • Models: AI 모델 관련 리소스
    • RagEngines: RAG(Retrieval-Augmented Generation) 엔진 관련 리소스
    • ChatBotApi: 챗봇 API 관련 리소스
    • LangChainInterface, IdeficsInterface: 다양한 모델 인터페이스
    • UserInterface: 사용자 인터페이스 관련 리소스
    • Monitoring: 모니터링 관련 리소스

    이 프로젝트는 삼성 SDS의 생성형 AI 기술을 활용한 기업용 솔루션으로, AWS CDK를 통해 다양한 대규모 언어 모델과 멀티모달 언어 모델을 실험하고 설정할 수 있는 인프라를 제공합니다. 특히 Amazon Bedrock, SageMaker, 그리고 서드파티 AI 모델 제공업체들과의 통합을 지원하며, 이를 통해 기업의 
    업무 생산성을 향상시키는 하이퍼오토메이션 혁신을 목표로 합니다.
    ```

  * 아래 프롬프트를 입력하여 `MCP 서버`에 등록된 `OpenDART 에이전트 툴`을 호출해 봅니다. 이 때 `t` 혹은 `y`를 눌러 실행을 허락해 줍니다. (혹은 `/tools trustall` 명령으로 전체 툴을 허용할 수도 있습니다.)

    ```우리은행의 2024년 재무정보를 요약해 주세요.```

    <img src="../../book/notebooks/images/day6-opendart-mcp-sver-tested-in-amazonq.png" />

  * 연도별로도 비교해 봅니다.

    ```우리은행의 2023년과 2024년의 재무정보를 비교해 주세요.```

    <img src="../../book/notebooks/images/day6-opendart-mcp-sver-tested-comparison-in-amazonq.png" />

  * `OpenDART 에이전트`와 `RAG 소스 질의`를 연결해 봅니다.

    ```우리은행의 2024년 재무 정보를 요약해 주고, 해당 회사의 상품을 소개해 줘.```

    <img src="../../book/notebooks/images/mcp-integration-opendart-rag-1920.gif" />

  * (옵션) 아래 프롬프트는 `Playwright` 프레임워크 MCP 서버를 사용하여 `Amazon EKS 네트워크 보안 모범사례`를 요약해 줍니다.
  
    ```다음 URL에 적시된 Amazon EKS 보안 모범 사례를 요약해 주세요. https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html```

    <img src="../../book/notebooks/images/day6-amazon-eks-network-security-in-amazonq.png" />

5. (작업 중) MCP 클라이언트 설정 - `Anthropic Claude Destkop`

🚨 (참고)
> `Anthropic Claude Desktop`은 아직 `SSE` MCP 서버를 지원하지 않으므로 이 단계는 현재 작업 중입니다.

유사하게 `Claude Desktop`에서도 `OpenDART 에이전트 MCP 서버`에 아래와 같이 연결할 수 있습니다.

> ✅ (참고)
> 로컬에서 실행 중인 `Claude Desktop`과 리모트에서 실행 중인 `OpenDART 에이전트 MCP 서버`를 연결하기 위해서는 `VS Code`의 `Port` 탭에서 `8000` 포트가 설정되어 있어야 합니다.<br>
> <img src="../../book/notebooks/images/day6-vscode-opendart-mcp-server-port.png" alt="vscode-port" />

  * `Settings` > `Developer` > `Edit Config`
  * `mcpServers`에 아래와 같이 추가합니다.

    ```json
    {
      "mcpServers": {
        "opendart-agent-sse": {
          "type": "sse",
          "url": "http://localhost:8000/sse"
        }
      }
    }
    ```

    <img src="../../book/notebooks/images/day6-claude-mcp-server.png" alt="claude-mcp-server" />

  * `Claude Desktop`을 재실행하고 `OpenDART 에이전트 MCP 서버`의 `Tools`이 식별됨을 확인합니다.

6. MCP 클라이언트 설정 - `n8n (Nodemation)`

* `n8n`은 `Node.js` 기반의 오픈소스 자동화 툴입니다. 아래와 같이 `Docker`를 통해 설치할 수 있습니다.
  * 참조: https://github.com/n8n-io/n8n<br>
    ```bash
    # 최초 실행 시
    #docker volume create n8n_data
    
    docker run -it --rm --name n8n -p 5678:5678 -v n8n_data:/home/node/.n8n --add-host=host.docker.internal:host-gateway docker.n8n.io/n8nio/n8n
    ```

  * (실행하지 않았다면) `OpenDART 에이전트 MCP 서버` 실행

    ```bash
    cd /home/ubuntu/ax-on-mastery/tests/security
    python opendart_agent_mcp_server.py
    ```

  * (실행하지 않았다면) `RAG 조회 서버` 실행

    ```bash
    cd /home/ubuntu/ax-on-mastery/tests/rag
    python rag_mcp_server.py -p "sse" -w "<자신의 워크스페이스 ID>"
    ```

* `n8n` UI에 접속한 후 아래와 같은 형태로 워크플로우를 생성합니다.<br>
    <img src="../../book/notebooks/images/n8n-mcp-server-opendart-result.png" alt="n8n-mcp-server-workflow" />

  * `MCP Client` 노드에서는 다음과 같이 설정합니다.
    * `SSE Endpoint`: `http://host.docker.internal:8000/sse`<br>
    
        <img src="../../book/notebooks/images/n8n-mcp-server-for-docker-container.png" alt="n8n-mcp-server" />

    * `OpenAI Chat Model`은 아래와 같이 API 키를 설정하고, 모델은 `gpt-4o`를 선택합니다.

        <img src="../../book/notebooks/images/n8n-openai-api-key.png" alt="n8n-mcp-server-openai-chat-model" />
