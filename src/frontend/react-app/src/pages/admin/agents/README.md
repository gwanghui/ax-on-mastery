# Agent Management UI

This directory contains the UI components for managing custom agents deployed to Amazon Bedrock AgentCore Runtime.

## Components

### `agents.tsx`
Main page component with breadcrumbs and layout.

### `agent-table.tsx`
Table component that displays:
- List of all agents (AgentCore Runtime + Custom Agents)
- Agent status with color-coded badges
- Filter and pagination
- Delete functionality
- Upload button

### `upload-agent-modal.tsx`
Modal for uploading new agents:
- Agent name and description input
- Zip file upload (max 200MB)
- Upload progress indicator
- Validation for required fields

## GraphQL Integration

The components use the following GraphQL operations (defined in `schema.graphql`):

### Queries
- `listAgents`: Get all agents
- `getAgent(agentId)`: Get specific agent details
- `getAgentDeploymentStatus(agentId)`: Get deployment status

### Mutations
- `uploadAgent(input)`: Upload new agent and get presigned URL
- `updateAgent(input)`: Update agent metadata
- `deleteAgent(agentId)`: Delete agent

## Build Process

The GraphQL queries and mutations are auto-generated during build:
1. Schema is defined in `lib/chatbot-api/schema/schema.graphql`
2. Amplify codegen generates TypeScript files:
   - `src/graphql/queries.ts`
   - `src/graphql/mutations.ts`
   - `src/API.ts` (TypeScript types)

## TODO

- [ ] Add WebSocket integration for real-time deployment status updates
- [ ] Add agent to model selection dropdown in playground
- [ ] Add agent detail view page
- [ ] Add agent update/re-deploy functionality
- [ ] Add deployment logs viewer
- [ ] Add agent testing interface

## Usage

Navigate to `/admin/agents` to access the agent management page.

Only users with `admin` or `workspace_manager` roles can access this page.
