# `AWS MCP 서버` 사용법

## 1. `AWS Diagram MCP Server`

* 참고: https://github.com/awslabs/mcp/tree/main/src/aws-diagram-mcp-server

### 1.1. 기본 질의 예제

```text
CloudFront -> AppSync -> Lambda -> SNS -> SQS -> Lambda로 호출 흐름이 이어지는 생성형 AI 애플리케이션의 다이어그램을 그려줘.
마지막의 Lambda는 Langchain 라이브러리를 기반으로 수행되며 응답은 웹 소켓을 통하여 CloudFront의 End User로 반환된다.
모든 캡션은 영어로 써 줘.
생성된 다이어그램의 파일은 현재 디렉토리에 저장해 줘.
```