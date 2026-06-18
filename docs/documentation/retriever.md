# 문서 저장소

이 솔루션은 RAG를 구현하기 위해 확장 가능한 "Pluggable" 문서 저장소를 사용하며, 이를 **엔진**이라고도 합니다. 문서 저장소 구현은 다음 기능을 제공해야 합니다:

- 저장소에서 문서를 검색하는 **query** 함수. 이 함수는 다음 매개변수와 함께 호출됩니다:
  - `workspace_id`: str - 워크스페이스 ID
  - `workspace`: dict - 데이터 저장소와 관련된 추가 메타데이터가 포함된 딕셔너리
  - `query`: str - 문서를 검색하기 위한 쿼리
  - `full_response`: boolean - 응답에 검색 점수도 포함해야 하는지를 나타내는 플래그
- 이 문서 저장소를 사용하는 새 워크스페이스가 생성될 때 호출되는 **create** 함수. 워크스페이스와 독점적으로 연결되어야 하는 리소스를 생성하는 데 필요한 작업 수행
- 워크스페이스가 제거될 때 호출되는 **delete** 함수. 워크스페이스의 독점적 사용을 위해 생성했을 수 있는 모든 리소스 정리

현재 규칙을 유지하기 위해, `src/lambda/python-sdk/python/genai_core/` 내부에 엔진 이름으로 된 새 폴더를 만들고 그 안에 다양한 함수를 생성하세요. 같은 폴더의 `__init__.py` 파일을 통해 모든 다양한 함수를 내보내세요.

엔진 유형에 따라 쿼리 함수 호출을 추가하기 위해 `semantic_search.py` 파일을 수정해야 합니다.

또한 `workspaces.py` 파일에 특정 `create_workspace_<engine>`을 추가해야 합니다. 이 함수는 REST API 워크스페이스 라우트 핸들러 `src/lambda/chatbot-api/functions/api-handler/routes/workspaces.py`에 의해 호출됩니다.

그리고 다음과 같은 사항이 체크되어야 합니다.

[ ] API 핸들러 함수 추가됨

[ ] create_workspace 추가됨

워크스페이스의 **delete** 함수 호출은 `src/lambda/rag-engines/workspaces/functions/delete-workspace-workflow/delete/index.py` 함수에 추가되어야 합니다.

[ ] delete 추가됨

워크스페이스 유형에 대한 지원은 프론트엔드에도 추가되어야 합니다.

- `src/fronteend/react-app/src/components/pages/rag/workspace` - 문서 저장소 특정 설정 구현
- `src/frontend/react-app/src/components/pages/rag/create-workspace` - 이 문서 저장소를 기반으로 새 워크스페이스를 생성하는 데 필요한 컴포넌트 구현

[ ] UI 추가됨
