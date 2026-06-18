import {
  Box,
  Button,
  Container,
  Header,
  SpaceBetween,
  StatusIndicator,
  Alert,
} from "@cloudscape-design/components";
import { useContext, useState } from "react";
import { Workspace } from "../../../API";
import { ApiClient } from "../../../common/api-client/api-client";
import { AppContext } from "../../../common/app-context";
import { Utils } from "../../../common/utils";

export interface AgenticRagPanelProps {
  workspace: Workspace;
  onRefresh: () => Promise<void> | void;
}

export default function AgenticRagPanel({ workspace, onRefresh }: AgenticRagPanelProps) {
  const appContext = useContext(AppContext);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | undefined>();
  const [success, setSuccess] = useState<string | undefined>();

  const hasAgent = !!workspace.agenticRagId;
  const status = workspace.agenticRagStatus || "PENDING";

  const statusType = (() => {
    switch (status) {
      case "ACTIVE": return "success" as const;
      case "PENDING": return "pending" as const;
      case "CREATING": return "in-progress" as const;
      default: return "info" as const;
    }
  })();

  const handleCreate = async () => {
    if (!appContext) return;
    setLoading(true);
    setError(undefined);
    setSuccess(undefined);
    try {
      const apiClient = new ApiClient(appContext);
      const result = await apiClient.workspaces.createWorkspaceAgenticRag(workspace.id);
      console.log("createWorkspaceAgenticRag result:", result);
      if (result.errors && result.errors.length > 0) {
        setError(result.errors.map((e: any) => e.message).join(", "));
      } else {
        setSuccess("Agentic RAG 생성이 시작되었습니다. 배포 완료까지 2~5분 소요됩니다.");
        await onRefresh();
      }
    } catch (e) {
      console.error("createWorkspaceAgenticRag error:", e);
      setError(Utils.getErrorMessage(e));
    }
    setLoading(false);
  };

  const handleDelete = async () => {
    if (!appContext || !confirm("Agentic RAG를 삭제하시겠습니까?")) return;
    setLoading(true);
    setError(undefined);
    setSuccess(undefined);
    try {
      const apiClient = new ApiClient(appContext);
      const result = await apiClient.workspaces.deleteWorkspaceAgenticRag(workspace.id);
      if (result.errors && result.errors.length > 0) {
        setError(result.errors.map((e: any) => e.message).join(", "));
      } else {
        setSuccess("Agentic RAG가 삭제되었습니다.");
        await onRefresh();
      }
    } catch (e) {
      console.error("deleteWorkspaceAgenticRag error:", e);
      setError(Utils.getErrorMessage(e));
    }
    setLoading(false);
  };

  return (
    <Container
      header={
        <Header
          variant="h2"
          actions={
            hasAgent ? (
              <Button onClick={handleDelete} loading={loading} disabled={loading}>
                Agentic RAG 삭제
              </Button>
            ) : (
              <Button variant="primary" onClick={handleCreate} loading={loading} disabled={loading}>
                Agentic RAG 생성
              </Button>
            )
          }
        >
          Agentic RAG
        </Header>
      }
    >
      <SpaceBetween size="s">
        {error && (
          <Alert type="error" dismissible onDismiss={() => setError(undefined)}>
            {error}
          </Alert>
        )}
        {success && (
          <Alert type="success" dismissible onDismiss={() => setSuccess(undefined)}>
            {success}
          </Alert>
        )}
        {hasAgent ? (
          <SpaceBetween size="l" direction="horizontal">
            <div>
              <Box variant="awsui-key-label">Agent Name</Box>
              <div>{workspace.agenticRagName || "-"}</div>
            </div>
            <div>
              <Box variant="awsui-key-label">Status</Box>
              <StatusIndicator type={statusType}>{status}</StatusIndicator>
            </div>
            <div>
              <Box variant="awsui-key-label">Agent Card ID</Box>
              <div>{workspace.agenticRagId}</div>
            </div>
          </SpaceBetween>
        ) : (
          !success && (
            <Box color="text-status-inactive">
              이 workspace에 연결된 Agentic RAG가 없습니다. 생성하면 다른 사용자가 Agent Catalog에서 구독하여 사용할 수 있습니다.
            </Box>
          )
        )}
      </SpaceBetween>
    </Container>
  );
}
