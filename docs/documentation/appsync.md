# AppSync 사용하기

`./lib/chatbot-api/schema`에서 스키마를 정의하거나 변경하세요.

모든 GraphQL 스키마는 `schema.graphql` 파일에 정의되어 있습니다.

스키마에 대한 정의를 수정한 경우, 다음 명령을 사용하여 클라이언트 코드를 재생성할 수 있습니다:

```bash
# 프로젝트 루트에서
npm run build
```

모든 기본값을 수락하세요.

None 데이터 소스를 사용하는 경우, `src/API.ts`에 다음을 추가하여 수정해야 합니다:

```ts
export type NoneQueryVariables = {
  none?: string | null;
};
```
