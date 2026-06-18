# 접근 제어

**참고**

이 기능이 포함된 첫 번째 배포 수정 후 프로젝트를 사용하려면 사용자에게 admin 역할을 할당해야 합니다. 역할이 없는 사용자는 챗봇을 사용할 수 없습니다.

사용자는 권한을 정의하는 하나 이상의 역할을 가질 수 있습니다. 이는 아래에 정의된 대로 기능에 대한 접근을 제한하는 데 사용될 수 있습니다.

AWS의 GenAI 챗봇에는 3개의 사전 정의된 역할이 있습니다. 이들은 CDK 코드에 의해 배포 중에 생성됩니다.
1. admin - _전체 접근_
2. workspace_manager - _애플리케이션 관리와 같은 관리자 페이지를 제외한 전체 접근_
3. user - _할당된 애플리케이션에 대한 접근_

사전 정의된 `user` 역할을 사용하는 대신 Cognito에서 새로운 역할을 만들어 애플리케이션에 할당할 수 있습니다.

## 사용자 및 역할 생성

사용자는 Cognito 사용자 풀에서 생성됩니다 - [새 사용자 만들기](https://docs.aws.amazon.com/cognito/latest/developerguide/how-to-create-user-accounts.html). Cognito 페더레이션이 사용되는 경우 사용자는 제3자 ID 공급자에서 생성되어야 합니다. [Cognito 페더레이션](./cognito/overview.md) 구성 예시를 참조하세요.

사용자 역할은 [Cognito 사용자 그룹](https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools-user-groups.html)을 사용하여 정의됩니다. Cognito와 페더레이션을 사용할 때, 사용자의 역할은 "custom:chatbot_role" 사용자 속성을 읽어 사용자 로그인 시 할당됩니다.

## 역할별 페이지 접근

* **admin**
  * ✅ 홈 (문서)
  * ✅ 챗봇 - 플레이그라운드
  * ✅ 챗봇 - 멀티챗 플레이그라운드
  * ✅ 챗봇 - 세션
  * ✅ 챗봇 - 모델
  * ✅ RAG - 대시보드
  * ✅ RAG - 의미 검색
  * ✅ RAG - 워크스페이스
  * ✅ RAG - 임베딩
  * ✅ RAG - 엔진
  * ✅ 관리자 - 애플리케이션
  * ✅ 애플리케이션 - 최종 사용자 보기

* **workspaces_manager**
  * ✅ 홈 (문서)
  * ✅ 챗봇 - 플레이그라운드
  * ✅ 챗봇 - 멀티챗 플레이그라운드
  * ✅ 챗봇 - 세션
  * ✅ 챗봇 - 모델
  * ✅ RAG - 대시보드
  * ✅ RAG - 의미 검색
  * ✅ RAG - 워크스페이스
  * ✅ RAG - 임베딩
  * ✅ RAG - 엔진
  * ⛔️ 관리자 - 애플리케이션
  * ✅ 애플리케이션 - 최종 사용자 보기

* **user**:
  애플리케이션과 연결된 모든 이름의 역할일 수 있습니다.
  * ⛔️ 홈 (문서)
  * ⛔️ 챗봇 - 플레이그라운드
  * ⛔️ 챗봇 - 멀티챗 플레이그라운드
  * ⛔️ 챗봇 - 세션
  * ⛔️ 챗봇 - 모델
  * ⛔️ RAG - 대시보드
  * ⛔️ RAG - 의미 검색
  * ⛔️ RAG - 워크스페이스
  * ⛔️ RAG - 임베딩
  * ⛔️ RAG - 엔진
  * ⛔️ 관리자 - 애플리케이션
  * ✅ 애플리케이션 - 최종 사용자 보기

## 역할별 GraphQL 작업 접근

* **워크스페이스**
  * createKendraWorkspace - _admin, workspace_manager_
  * startKendraDataSync - _admin, workspace_manager_
  * isKendraDataSynching - _admin, workspace_manager_
  * createBedrockKBWorkspace - _admin, workspace_manager_
  * createOpenSearchWorkspace - _admin, workspace_manager_
  * createAuroraWorkspace - _admin, workspace_manager_
  * performSemanticSearch - _admin, workspace_manager_
  * listWorkspaces - _admin, workspace_manager_
  * listKendraIndexes - _admin, workspace_manager_
  * listBedrockKnowledgeBases - _admin, workspace_manager_
  * listRagEngines - _admin, workspace_manager_
  * getWorkspace - _admin, workspace_manager_
  * deleteWorkspace - _admin, workspace_manager_

* **문서**
  * addWebsite - _admin, workspace_manager_
  * addRssFeed - _admin, workspace_manager_
  * updateRssFeed - _admin, workspace_manager_
  * setDocumentSubscriptionStatus - _admin, workspace_manager_
  * addQnADocument - _admin, workspace_manager_
  * addTextDocument - _admin, workspace_manager_
  * getUploadFileURL - _인증된 모든 사용자_
  * getDocument - _admin, workspace_manager_
  * getRSSPosts - _admin, workspace_manager_
  * listDocuments - _admin, workspace_manager_
  * deleteDocument - _admin, workspace_manager_

* **세션**
  * addUserFeedback - _인증된 모든 사용자_
  * deleteSession - _인증된 모든 사용자_
  * deleteUserSessions - _인증된 모든 사용자_
  * listSessions - _인증된 모든 사용자_
  * getSession - _인증된 모든 사용자_

* **모델**
  * listModels - _admin, workspace_manager_
  * listEmbeddingModels - _admin, workspace_manager_
  * listCrossEncoders - _admin, workspace_manager_
  * rankPassages - _admin, workspace_manager_
  * calculateEmbeddings - _admin, workspace_manager_
  * sendQuery - _인증된 모든 사용자_
  * receiveMessages - _인증된 모든 사용자_

* **애플리케이션**
  * createApplication - _admin_
  * updateApplication - _admin_
  * deleteApplication - _admin_
  * getApplication - _admin, workspace_manager, 애플리케이션에 할당된 다른 모든 역할_
  * listApplications - _admin, workspace_manager, 애플리케이션에 할당된 다른 모든 역할_

* **역할**
  * listRoles - _admin_

* **내부**
  * publishResponse - _IAM 챗봇 응답을 전달하는 Lambda에 의해서만 호출될 수 있음_

* **기타**
  * checkHealth - _인증된 모든 사용자_
