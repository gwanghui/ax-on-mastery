import {
  Alert,
  Badge,
  Box,
  Button,
  Container,
  ContentLayout,
  Flashbar,
  FlashbarProps,
  Header,
  Modal,
  SpaceBetween,
  Spinner,
  Table,
} from "@cloudscape-design/components";
import { useCallback, useContext, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { Agent } from "../../../API";
import { Utils } from "../../../common/utils";
import UploadAgentModal from "./upload-agent-modal";

interface AgentVersion {
  agentId: string;
  agentVersion: number;
  version: string;
  isActive: boolean;
  imageTag?: string | null;
  containerImageUri?: string | null;
  deploymentStatus?: string | null;
  createdAt?: string | null;
  updatedAt?: string | null;
}

export default function AgentDetail() {
  const appContext = useContext(AppContext);
  const navigate = useNavigate();
  const { agentId } = useParams<{ agentId: string }>();
  const { t } = useTranslation();
  
  const [agent, setAgent] = useState<Agent | null>(null);
  const [versions, setVersions] = useState<AgentVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [versionsLoading, setVersionsLoading] = useState(true);
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);
  const [flashbarItems, setFlashbarItems] = useState<FlashbarProps.MessageDefinition[]>([]);
  const [showDeleteAgentModal, setShowDeleteAgentModal] = useState(false);
  const [deleteAgentLoading, setDeleteAgentLoading] = useState(false);
  const [showUpdateModal, setShowUpdateModal] = useState(false);

  const getAgent = useCallback(async () => {
    if (!appContext || !agentId) return;

    setLoading(true);
    const apiClient = new ApiClient(appContext);
    
    try {
      setGlobalError(undefined);
      const result = await apiClient.agents.getAgent(agentId);
      setAgent(result.data?.getAgent || null);
    } catch (error) {
      console.error(Utils.getErrorMessage(error));
      setGlobalError(Utils.getErrorMessage(error));
    }
    
    setLoading(false);
  }, [appContext, agentId]);

  const getVersions = useCallback(async () => {
    if (!appContext || !agentId) return;

    setVersionsLoading(true);
    const apiClient = new ApiClient(appContext);
    
    try {
      const result = await apiClient.agents.listAgentVersions(agentId);
      console.log("listAgentVersions result:", result);
      const versionsList = result.data?.listAgentVersions || [];
      console.log("Versions list:", versionsList);
      setVersions(versionsList);
    } catch (error) {
      console.error("Error loading versions:", Utils.getErrorMessage(error));
      setFlashbarItems([
        {
          type: "error",
          content: t("admin.page.agents.detail.flash-message.versions-error", { error: Utils.getErrorMessage(error) }),
          dismissible: true,
          onDismiss: () => setFlashbarItems([]),
          id: "versions-error",
        },
      ]);
    }
    
    setVersionsLoading(false);
  }, [appContext, agentId]);

  useEffect(() => {
    if (!appContext || !agentId) return;
    getAgent();
    getVersions();
  }, [appContext, agentId, getAgent, getVersions]);

  const handleDeleteAgent = async () => {
    if (!appContext || !agentId) return;

    setDeleteAgentLoading(true);
    const apiClient = new ApiClient(appContext);
    
    try {
      const result = await apiClient.agents.deleteAgent(agentId);
      
      if (result.data?.deleteAgent === true) {
        setFlashbarItems([
          {
            type: "success",
            content: t("admin.page.agents.detail.flash-message.delete-success", { agentName: agent?.agentName }),
            dismissible: true,
            onDismiss: () => setFlashbarItems([]),
            id: "delete-agent-success",
          },
        ]);
        
        // Navigate back to agents list
        setTimeout(() => navigate("/agents"), 1000);
      } else {
        throw new Error("Deletion returned false");
      }
    } catch (error) {
      console.error(Utils.getErrorMessage(error));
      setFlashbarItems([
        {
          type: "error",
          content: t("admin.page.agents.detail.flash-message.delete-error", { error: Utils.getErrorMessage(error) }),
          dismissible: true,
          onDismiss: () => setFlashbarItems([]),
          id: "delete-agent-error",
        },
      ]);
    }
    
    setDeleteAgentLoading(false);
    setShowDeleteAgentModal(false);
  };

  const getStatusBadge = (status?: string | null) => {
    if (!status) return null;
    
    const statusConfig: Record<string, { color: "blue" | "green" | "red" | "grey", key: string }> = {
      CREATING: { color: "blue", key: "creating" },
      UPDATING: { color: "blue", key: "updating" },
      DELETING: { color: "grey", key: "deleting" },
      ACTIVE: { color: "green", key: "active" },
      FAILED: { color: "red", key: "failed" },
      DELETED: { color: "grey", key: "deleted" },
    };

    const config = statusConfig[status] || { color: "grey" as const, key: status.toLowerCase() };
    return <Badge color={config.color}>{t(`admin.page.agents.status.${config.key}`)}</Badge>;
  };

  if (loading) {
    return (
      <ContentLayout
        header={
          <Header variant="h1">
            <Spinner /> {t("admin.page.agents.detail.loading")}
          </Header>
        }
      >
        <Container>
          <Box textAlign="center" padding="xxl">
            <Spinner size="large" />
          </Box>
        </Container>
      </ContentLayout>
    );
  }

  if (!agent) {
    return (
      <ContentLayout
        header={
          <Header variant="h1">{t("admin.page.agents.detail.not-found.header")}</Header>
        }
      >
        <Container>
          <Alert type="error">
            {t("admin.page.agents.detail.not-found.message", { agentId })}
          </Alert>
          <Box margin={{ top: "m" }}>
            <Button onClick={() => navigate("/agents")}>
              {t("admin.page.agents.detail.not-found.button-back")}
            </Button>
          </Box>
        </Container>
      </ContentLayout>
    );
  }

  return (
    <ContentLayout
      header={
        <Header
          variant="h1"
          actions={
            <SpaceBetween direction="horizontal" size="xs">
              <Button onClick={() => navigate("/agents")}>
                {t("admin.page.agents.detail.button.back")}
              </Button>
              <Button
                onClick={() => setShowUpdateModal(true)}
              >
                {t("admin.page.agents.detail.button.update")}
              </Button>
              <Button
                variant="primary"
                iconName="status-negative"
                onClick={() => setShowDeleteAgentModal(true)}
              >
                {t("admin.page.agents.detail.button.delete")}
              </Button>
            </SpaceBetween>
          }
        >
          {agent.agentName || "Unknown Agent"}
        </Header>
      }
    >
      <SpaceBetween size="l">
        <Flashbar items={flashbarItems} />
        
        {globalError && (
          <Alert
            statusIconAriaLabel="Error"
            type="error"
            header={t("admin.page.agents.detail.error.header")}
          >
            {globalError}
          </Alert>
        )}

        {/* Agent Details */}
        <Container
          header={
            <Header variant="h2">{t("admin.page.agents.detail.section.details")}</Header>
          }
        >
          <SpaceBetween size="m">
            <div>
              <Box variant="awsui-key-label">{t("admin.page.agents.detail.field.agent-name")}</Box>
              <div>{agent.agentName || "-"}</div>
            </div>
            <div>
              <Box variant="awsui-key-label">{t("admin.page.agents.detail.field.agent-id")}</Box>
              <div>{agent.agentId || "-"}</div>
            </div>
            <div>
              <Box variant="awsui-key-label">{t("admin.page.agents.detail.field.description")}</Box>
              <div>{agent.description || "-"}</div>
            </div>
            <div>
              <Box variant="awsui-key-label">{t("admin.page.agents.detail.field.status")}</Box>
              <div>{getStatusBadge(agent.deploymentStatus || agent.status)}</div>
            </div>
            <div>
              <Box variant="awsui-key-label">{t("admin.page.agents.detail.field.current-version")}</Box>
              <div>{agent.version || "-"}</div>
            </div>
            <div>
              <Box variant="awsui-key-label">{t("admin.page.agents.detail.field.deployment-type")}</Box>
              <div>{agent.deploymentType === "direct_code" ? t("admin.page.agents.deployment-type.direct-code") : t("admin.page.agents.deployment-type.container")}</div>
            </div>
            <div>
              <Box variant="awsui-key-label">{t("admin.page.agents.detail.field.created-at")}</Box>
              <div>{agent.createdAt ? new Date(agent.createdAt).toLocaleString() : "-"}</div>
            </div>
            <div>
              <Box variant="awsui-key-label">{t("admin.page.agents.detail.field.updated-at")}</Box>
              <div>{agent.updatedAt ? new Date(agent.updatedAt).toLocaleString() : "-"}</div>
            </div>
          </SpaceBetween>
        </Container>

        {/* Version History */}
        <Container
          header={
            <Header variant="h2">{t("admin.page.agents.detail.section.version-history")}</Header>
          }
        >
          <Table
            columnDefinitions={[
              {
                id: "version",
                header: t("admin.page.agents.detail.version-history.table.header.version"),
                cell: (item: AgentVersion) => (
                  <SpaceBetween direction="horizontal" size="xs">
                    <span>{item.version}</span>
                    {item.isActive && <Badge color="green">{t("admin.page.agents.detail.version-history.table.badge-active")}</Badge>}
                  </SpaceBetween>
                ),
                sortingField: "agentVersion",
              },
              {
                id: "imageTag",
                header: t("admin.page.agents.detail.version-history.table.header.image-tag"),
                cell: (item: AgentVersion) => item.imageTag || "-",
              },
              {
                id: "status",
                header: t("admin.page.agents.detail.version-history.table.header.status"),
                cell: (item: AgentVersion) => getStatusBadge(item.deploymentStatus),
              },
              {
                id: "createdAt",
                header: t("admin.page.agents.detail.version-history.table.header.created"),
                cell: (item: AgentVersion) => 
                  item.createdAt ? new Date(item.createdAt).toLocaleString() : "-",
                sortingField: "createdAt",
              },
              {
                id: "actions",
                header: t("admin.page.agents.detail.version-history.table.header.actions"),
                cell: (item: AgentVersion) => (
                  <SpaceBetween direction="horizontal" size="xs">
                    {item.isActive ? (
                      <Badge color="green">{t("admin.page.agents.detail.version-history.table.badge-active")}</Badge>
                    ) : (
                      <span>-</span>
                    )}
                  </SpaceBetween>
                ),
              },
            ]}
            items={versions}
            loading={versionsLoading}
            loadingText={t("admin.page.agents.detail.version-history.loading")}
            empty={
              <Box textAlign="center" color="inherit">
                <b>{t("admin.page.agents.detail.version-history.empty.title")}</b>
                <Box variant="p" color="inherit">
                  {t("admin.page.agents.detail.version-history.empty.description")}
                </Box>
              </Box>
            }
            sortingDescending={true}
          />
        </Container>
      </SpaceBetween>

      {/* Delete Agent Confirmation Modal */}
      <Modal
        visible={showDeleteAgentModal}
        onDismiss={() => setShowDeleteAgentModal(false)}
        header={t("admin.page.agents.detail.delete-modal.header")}
        footer={
          <Box float="right">
            <SpaceBetween direction="horizontal" size="xs">
              <Button
                variant="link"
                onClick={() => setShowDeleteAgentModal(false)}
              >
                {t("admin.page.agents.detail.delete-modal.button-cancel")}
              </Button>
              <Button
                variant="primary"
                onClick={handleDeleteAgent}
                loading={deleteAgentLoading}
              >
                {t("admin.page.agents.detail.delete-modal.button-delete")}
              </Button>
            </SpaceBetween>
          </Box>
        }
      >
        <SpaceBetween size="m">
          <Box>
            {t("admin.page.agents.detail.delete-modal.confirm-message")}{" "}
            <strong>{agent.agentName}</strong>?
          </Box>
          <Alert type="error">
            {t("admin.page.agents.detail.delete-modal.warning-title")}
            <ul>
              <li>{t("admin.page.agents.detail.delete-modal.warning-items.runtime")}</li>
              <li>{t("admin.page.agents.detail.delete-modal.warning-items.ecr")}</li>
              <li>{t("admin.page.agents.detail.delete-modal.warning-items.s3")}</li>
              <li>{t("admin.page.agents.detail.delete-modal.warning-items.iam")}</li>
              <li>{t("admin.page.agents.detail.delete-modal.warning-items.dynamodb")}</li>
            </ul>
            {t("admin.page.agents.detail.delete-modal.warning-footer")}
          </Alert>
        </SpaceBetween>
      </Modal>

      {/* Update Agent Modal */}
      {showUpdateModal && (
        <UploadAgentModal
          visible={showUpdateModal}
          onDismiss={() => setShowUpdateModal(false)}
          onSuccess={(agentName: string) => {
            setShowUpdateModal(false);
            setFlashbarItems([
              {
                type: "success",
                content: t("admin.page.agents.detail.flash-message.update-success", { agentName }),
                dismissible: true,
                onDismiss: () => setFlashbarItems([]),
                id: `update-success-${Date.now()}`,
              },
            ]);
            // Refresh agent and versions
            getAgent();
            getVersions();
          }}
          existingAgent={agent}
        />
      )}
    </ContentLayout>
  );
}
