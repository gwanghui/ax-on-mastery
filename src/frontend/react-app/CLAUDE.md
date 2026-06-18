# Frontend React App

Cloudscape Design 기반 GenAI 플랫폼 UI.

## Tech Stack

- **React** 18.3.1 + **TypeScript** + **Vite** 6.3.3
- **UI**: Cloudscape Design Components (AWS 네이티브)
- **인증**: AWS Amplify + Cognito
- **라우팅**: React Router v7.5.1 (HashRouter/BrowserRouter 토글 — 프라이빗 웹사이트용)
- **i18n**: i18next (ko/en)
- **코드 에디터**: Monaco Editor
- **그래프 시각화**: @xyflow/react
- **마크다운**: react-markdown + remark-gfm

## Src Structure

```
src/
├── pages/
│   ├── chatbot/       — playground, sessions, models
│   ├── rag/           — dashboard, workspaces, engines, embeddings, semantic-search
│   ├── admin/         — applications, agents, agent-ide
│   └── application/   — 앱별 인터페이스
├── components/
│   ├── chatbot/       — chat, sessions, config-dialog, multi-chat, thinking-steps
│   ├── rag/           — RAG 관련 컴포넌트
│   └── wrappers/      — router-link, router-button
├── common/
│   ├── api-client/    — Singleton ApiClient (21개 도메인별 클라이언트)
│   ├── hooks/         — use-form, use-navigation-panel-state
│   └── helpers/       — storage, metrics, options, text, workspace-duplication
├── graphql/           — queries.ts, mutations.ts, subscriptions.ts (자동 생성)
├── i18n/              — 로케일 파일 (ko, en)
└── styles/
```

## Key Patterns

- **역할 기반 라우팅**: Admin, Workspace Manager, Developer, User 역할별 기능 접근 제어
- **API 클라이언트**: Singleton + lazy-loaded 도메인별 클라이언트 (health, models, agents, workspaces 등 21개)
- **WebSocket**: react-use-websocket으로 실시간 기능
- **Vite 플러그인**: aws-exports.json 자동 생성 (api_endpoint, websocket_endpoint, 기능 플래그)

## Build

```bash
tsc && vite build     # 프로덕션 빌드
vite --port 3000      # 개발 서버
```

## Gotchas

- **GraphQL 자동 생성**: `graphql/` 파일은 Amplify codegen으로 생성 — 직접 수정 금지
- **aws-exports.json**: Vite 플러그인이 빌드 시 환경변수로 생성
- **SCSS 지원**: Cloudscape 글로벌 스타일 + 커스텀 SCSS
- **테스트**: vitest + jsdom 환경
