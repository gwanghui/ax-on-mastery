APP_NAME:=ax-on-mastery

.PHONY: build start-neo4j stop-neo4j

ci:
	@echo "CDK 배포를 위한 NPM 패키지를 설치합니다."
	@npm ci

bootstrap:
	@echo "CDK 부트스트랩을 수행합니다."
	@npm run bootstrap

build:
	@echo "CDK 배포를 위해 애플리케이션을 빌드합니다."
	@npm run build

deploy-with-sagemaker:
	@echo "SageMaker 커스텀 모델을 포함하여 배포합니다."
	@npm run deploy:with-sagemaker

deploy-without-sagemaker:
	@echo "SageMaker 커스텀 모델을 제외하여 배포합니다."
	@export CONFIRM_WITHOUT_SAGEMAKER=true && npm run deploy

ds: deploy-with-sagemaker

opendart-mcp-server:
	@echo "전자공시 OpenDART 시스템을 대신 호출해주는 MCP 서버를 시작합니다."
	@cd /home/ubuntu/ax-on-mastery/tests/security && python opendart_agent_mcp_server.py

launch-mcp-inspector:
	@echo "MCP Inspector를 시작합니다."
	@npx @modelcontextprotocol/inspector

test-opendart-agent:
	@echo "OpenDART Agent를 테스트합니다."
	@python tests/security/opendart_agent_test.py

backup-solutions:
	@echo "4일차, 6일차의 솔루션 소스를 백업 경로에 복사합니다."
	@cp -f src.final/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py hidden/src.final/solutions/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py
	@cp -f src.final/lambda/python-sdk/python/genai_core/opensearch/query.py hidden/src.final/solutions/lambda/python-sdk/python/genai_core/opensearch/query.py
	@cp -f src.final/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/opendart_agent.py hidden/src.final/solutions/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/opendart_agent.py

reset-solutions:
	@echo "4일차, 6일차의 솔루션 소스를 다시 문제화합니다."
	@cp -f hidden/src.final/assignments/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py src.final/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py
	@cp -f hidden/src.final/assignments/lambda/python-sdk/python/genai_core/opensearch/query.py src.final/lambda/python-sdk/python/genai_core/opensearch/query.py
	@cp -f hidden/src.final/assignments/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/opendart_agent.py src.final/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/opendart_agent.py

make-unsolution-patch:
	@echo "4일차, 6일차의 솔루션 소스를 패치 파일로 만듭니다."
	@diff -u src/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py hidden/src.final/assignments/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py > hidden/src.final/assignments/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.patch || true
	@diff -u src/lambda/python-sdk/python/genai_core/opensearch/query.py hidden/src.final/assignments/lambda/python-sdk/python/genai_core/opensearch/query.py > hidden/src.final/assignments/lambda/python-sdk/python/genai_core/opensearch/query.patch || true
	@diff -u src/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/opendart_agent.py hidden/src.final/assignments/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/opendart_agent.py > hidden/src.final/assignments/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/opendart_agent.patch || true

reset-venv:
	@echo "가상환경을 초기화합니다."
	@pyenv deactivate
	@pyenv uninstall .venv
	@pyenv virtualenv 3.12.12 .venv
	@pyenv activate .venv
	@pip install ipykernel jupyterlab
	@python -m ipykernel install --user --name .venv --display-name ".venv"
	@pyenv local .venv
	@echo "가상환경을 초기화했습니다."

create-n8n-container-volume:
	@echo "n8n 컨테이너 볼륨을 생성합니다."
	@docker volume create n8n_data
	@echo "n8n 컨테이너 볼륨을 생성했습니다."

run-n8n:
	@echo "n8n을 실행합니다."
	@docker run -it --rm --name n8n -p 5678:5678 -v n8n_data:/home/node/.n8n --add-host=host.docker.internal:host-gateway docker.n8n.io/n8nio/n8n
	@echo "n8n을 실행했습니다."

configure-acm:
	@echo "PCA를 구성합니다."
	# Execute scripts/acm/configure.sh in the scripts/acm directory
	@cd scripts/acm && ./configure.sh
	@echo "PCA 구성을 완료했습니다."

list-non-aws-jupyter-files:
	@echo "Non-AWS Jupyter 파일 목록을 출력합니다."
	@grep -L -r -e "boto3" -e "sagemaker" book/notebooks/*.ipynb

start-neo4j:
	@echo "Starting Neo4j container..."
	cd misc/neo4j && docker compose start && cd -
	@echo "Neo4j container started successfully."

stop-neo4j:
	@echo "Stopping Neo4j container..."
	cd misc/neo4j && docker compose stop && cd -
	@echo "Neo4j container stopped successfully."

monitor:
	@echo "Monitoring various status such as disk size pressure..."
	#watch -n 3 'df -h; echo ""; '
	watch -n 5 scripts/monitor-vscode.sh

cleanup-agents:
	@echo "모든 AgentCore Runtime을 삭제합니다."
	@scripts/cleanup-all-agents.sh
