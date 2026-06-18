import {
  Alert,
  Badge,
  Box,
  Button,
  Flashbar,
  FlashbarProps,
  Header,
  Link,
  Modal,
  Pagination,
  PropertyFilter,
  SpaceBetween,
  Table,
} from "@cloudscape-design/components";
import { useCollection } from "@cloudscape-design/collection-hooks";
import { useCallback, useContext, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { TextHelper } from "../../../common/helpers/text-helper";
import { TableNoMatchState } from "../../../components/table-no-match-state";
import { PropertyFilterI18nStrings } from "../../../common/i18n/property-filter-i18n-strings";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { Agent } from "../../../API";
import { Utils } from "../../../common/utils";
import UploadAgentModal from "./upload-agent-modal";
import { useTranslation } from "react-i18next";

export default function AgentTable() {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const navigate = useNavigate();
  const [agents, setAgents] = useState<Agent[]>([]);
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [flashbarItems, setFlashbarItems] = useState<FlashbarProps.MessageDefinition[]>([]);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [deletingAgents, setDeletingAgents] = useState<Agent[]>([]);
  const [deleteLoading, setDeleteLoading] = useState(false);

  const {
    items,
    actions,
    filteredItemsCount,
    collectionProps,
    paginationProps,
    propertyFilterProps,
  } = useCollection(agents, {
    propertyFiltering: {
      filteringProperties: [
        {
          key: "agentName",
          propertyLabel: t("admin.page.agents.table.header.agent-name"),
          groupValuesLabel: t("admin.page.agents.table.filter.agent-names", "Agent Names"),
          operators: [":", "!:", "=", "!="],
        },
        {
          key: "deploymentStatus",
          propertyLabel: t("admin.page.agents.table.header.status"),
          groupValuesLabel: t("admin.page.agents.table.filter.statuses", "Statuses"),
          operators: [":", "!:", "=", "!="],
        },
      ],
      empty: (
        <Box margin={{ vertical: "xs" }} textAlign="center" color="inherit">
          <SpaceBetween size="xxs">
            <div>
              <b>{t("admin.page.agents.empty-state.title")}</b>
              <Box variant="p" color="inherit">
                {t("admin.page.agents.empty-state.description")}
              </Box>
            </div>
            <Button
              variant="primary"
              onClick={() => setShowUploadModal(true)}
            >
              {t("admin.page.agents.button.upload-agent")}
            </Button>
          </SpaceBetween>
        </Box>
      ),
      noMatch: (
        <TableNoMatchState
          onClearFilter={() => {
            actions.setPropertyFiltering({ tokens: [], operation: "and" });
          }}
        />
      ),
    },
    pagination: { pageSize: 50 },
    sorting: {
      defaultState: {
        sortingColumn: {
          sortingField: "createdAt",
        },
        isDescending: true,
      },
    },
    selection: {},
  });

  const getAgents = useCallback(async (showLoadingState = true) => {
    if (!appContext) return;

    if (showLoadingState) {
      setLoading(true);
    }

    const apiClient = new ApiClient(appContext);
    try {
      setGlobalError(undefined);
      const result = await apiClient.agents.getAgents();
      // Filter out system agents (defensive filtering - backend should already filter)
      const allAgents = result.data!.listAgents || [];
      const filteredAgents = allAgents.filter(agent => !agent.isSystemAgent);
      setAgents(filteredAgents);
    } catch (error) {
      console.error(Utils.getErrorMessage(error));
      setGlobalError(Utils.getErrorMessage(error));
    }

    setLoading(false);
  }, [appContext]);

  const handleRefresh = async () => {
    await getAgents(true);
  };

  const handleDelete = async () => {
    if (!appContext) return;

    const agentsToDelete = deletingAgents;
    if (!agentsToDelete || agentsToDelete.length === 0) return;

    setDeleteLoading(true);
    const apiClient = new ApiClient(appContext);

    const succeeded: string[] = [];
    const failed: string[] = [];

    for (const agent of agentsToDelete) {
      if (!agent.agentId) continue;
      try {
        const result = await apiClient.agents.deleteAgent(agent.agentId);
        if (result.data?.deleteAgent === true) {
          succeeded.push(agent.agentName || agent.agentId);
        } else {
          failed.push(agent.agentName || agent.agentId);
        }
      } catch (error) {
        console.error(Utils.getErrorMessage(error));
        failed.push(agent.agentName || agent.agentId);
      }
    }

    const messages: FlashbarProps.MessageDefinition[] = [];
    if (succeeded.length > 0) {
      messages.push({
        type: "success",
        content: t("admin.page.agents.flash-message.delete-success", { agentName: succeeded.join(", ") }),
        dismissible: true,
        onDismiss: () => setFlashbarItems([]),
        id: `delete-success-${Date.now()}`,
      });
    }
    if (failed.length > 0) {
      messages.push({
        type: "error",
        content: t("admin.page.agents.flash-message.delete-error", { error: failed.join(", ") }),
        dismissible: true,
        onDismiss: () => setFlashbarItems([]),
        id: `delete-error-${Date.now()}`,
      });
    }
    setFlashbarItems(messages);

    await getAgents(false);
    setDeleteLoading(false);
    setShowDeleteModal(false);
    setDeletingAgents([]);
  };

  const handleDeleteSelected = () => {
    const selected = collectionProps.selectedItems;
    if (selected && selected.length > 0) {
      setDeletingAgents(selected.filter(a => a.agentId));
      setShowDeleteModal(true);
    }
  };

  useEffect(() => {
    if (!appContext) return;
    getAgents();
  }, [appContext, getAgents]);

  // Auto-refresh: poll every 10 seconds when agents are in non-final states
  useEffect(() => {
    if (!appContext) return;

    const hasActiveDeployments = agents.some(agent => 
      agent.deploymentStatus === 'CREATING' || 
      agent.deploymentStatus === 'DEPLOYING' ||
      agent.deploymentStatus === 'UPDATING' ||
      agent.deploymentStatus === 'DELETING'
    );

    if (!hasActiveDeployments) return;

    const intervalId = setInterval(() => {
      getAgents(false);
    }, 10000);

    return () => clearInterval(intervalId);
  }, [appContext, agents, getAgents]);

  const getStatusBadge = (status?: string) => {
    if (!status) return null;
    
    const statusConfig: Record<string, { color: "blue" | "green" | "red" | "grey", text: string }> = {
      CREATING: { color: "blue", text: t("admin.page.agents.status.creating") },
      UPDATING: { color: "blue", text: t("admin.page.agents.status.updating") },
      DELETING: { color: "grey", text: t("admin.page.agents.status.deleting") },
      ACTIVE: { color: "green", text: t("admin.page.agents.status.active") },
      FAILED: { color: "red", text: t("admin.page.agents.status.failed") },
      DELETED: { color: "grey", text: t("admin.page.agents.status.deleted") },
    };

    const config = statusConfig[status] || { color: "grey" as const, text: status };
    return <Badge color={config.color}>{config.text}</Badge>;
  };

  return (
    <>
      <Flashbar items={flashbarItems} />
      {globalError && (
        <Alert
          statusIconAriaLabel={t("admin.page.agents.table.error", "Error")}
          type="error"
          header={t("admin.page.agents.table.unable-to-load", "Unable to load agents.")}
        >
          {globalError}
        </Alert>
      )}
      <Table
        {...collectionProps}
        items={items}
        columnDefinitions={[
          {
            id: "agentName",
            header: t("admin.page.agents.table.header.agent-name"),
            cell: (item: Agent) => {
              const name = item.agentName || item.agentRuntimeName || "-";
              const isCustomAgent = !!item.agentId;
              
              // Only custom agents have detail pages
              if (isCustomAgent && item.agentId) {
                return (
                  <Link
                    onFollow={(e) => {
                      e.preventDefault();
                      navigate(`/agents/${item.agentId}`);
                    }}
                  >
                    {name}
                  </Link>
                );
              }
              
              return name;
            },
            sortingField: "agentName",
          },
          {
            id: "type",
            header: t("admin.page.agents.table.header.type"),
            cell: (item: Agent) => {
              const isCustomAgent = !!item.agentId;
              return isCustomAgent ? t("admin.page.agents.type.custom") : t("admin.page.agents.type.agentcore-runtime");
            },
          },
          {
            id: "deploymentType",
            header: t("admin.page.agents.table.header.deployment-type"),
            cell: (item: Agent) => {
              if (!item.deploymentType) return "-";
              return item.deploymentType === "direct_code" ? t("admin.page.agents.deployment-type.direct-code") : t("admin.page.agents.deployment-type.container");
            },
            sortingField: "deploymentType",
          },
          {
            id: "description",
            header: t("admin.page.agents.table.header.description"),
            cell: (item: Agent) => item.description || "-",
          },
          {
            id: "status",
            header: t("admin.page.agents.table.header.status"),
            cell: (item: Agent) => getStatusBadge((item.deploymentStatus || item.status) ?? undefined),
            sortingField: "deploymentStatus",
          },
          {
            id: "version",
            header: t("admin.page.agents.table.header.version"),
            cell: (item: Agent) => item.version || item.agentRuntimeVersion || "-",
          },
          {
            id: "createdAt",
            header: t("admin.page.agents.table.header.created"),
            cell: (item: Agent) => item.createdAt ? new Date(item.createdAt).toLocaleString() : "-",
            sortingField: "createdAt",
          },
          {
            id: "actions",
            header: t("admin.page.agents.table.header.actions"),
            cell: (item: Agent) => {
              const isCustomAgent = !!item.agentId;
              
              return (
                <SpaceBetween direction="horizontal" size="xs">
                  {isCustomAgent && item.agentId && (
                    <Button
                      variant="link"
                      onClick={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        navigate(`/agents/${item.agentId}`);
                      }}
                    >
                      {t("admin.page.agents.button.view-details")}
                    </Button>
                  )}
                </SpaceBetween>
              );
            },
          },
        ]}
        selectionType="multi"
        variant="full-page"
        stickyHeader={true}
        resizableColumns={true}
        header={
          <Header
            counter={
              loading
                ? undefined
                : TextHelper.getHeaderCounterText(
                    agents,
                    collectionProps.selectedItems
                  )
            }
            actions={
              <SpaceBetween direction="horizontal" size="xs">
                <Button
                  iconName="refresh"
                  loading={loading}
                  onClick={handleRefresh}
                  ariaLabel={t("admin.page.agents.aria-label.refresh")}
                />
                <Button
                  disabled={
                    !collectionProps.selectedItems ||
                    collectionProps.selectedItems.length === 0 ||
                    !collectionProps.selectedItems[0]?.agentId
                  }
                  onClick={handleDeleteSelected}
                >
                  {t("admin.page.agents.button.delete")}
                </Button>
                <Button
                  variant="primary"
                  onClick={() => setShowUploadModal(true)}
                >
                  {t("admin.page.agents.button.upload-agent")}
                </Button>
              </SpaceBetween>
            }
          >
            {t("admin.page.agents.title")}
          </Header>
        }
        loading={loading}
        loadingText={t("admin.page.agents.table.loading")}
        filter={
          <PropertyFilter
            {...propertyFilterProps}
            i18nStrings={PropertyFilterI18nStrings()}
            filteringPlaceholder={t("admin.page.agents.table.filter.placeholder")}
            countText={TextHelper.getTextFilterCounterText(filteredItemsCount)}
            expandToViewport={true}
          />
        }
        pagination={<Pagination {...paginationProps} />}
      />
      
      {showUploadModal && (
        <UploadAgentModal
          visible={showUploadModal}
          onDismiss={() => setShowUploadModal(false)}
          onSuccess={(agentName: string) => {
            setShowUploadModal(false);
            setFlashbarItems([
              {
                type: "success",
                content: t("admin.page.agents.flash-message.upload-success", { agentName }),
                dismissible: true,
                onDismiss: () => setFlashbarItems([]),
                id: `upload-success-${Date.now()}`,
              },
            ]);
            getAgents(false);
          }}
        />
      )}
      
      {/* Delete Agent Confirmation Modal */}
      {showDeleteModal && deletingAgents.length > 0 && (
        <Modal
          visible={showDeleteModal}
          onDismiss={() => {
            setShowDeleteModal(false);
            setDeletingAgents([]);
          }}
          header={t("admin.page.agents.delete-modal.header")}
          footer={
            <Box float="right">
              <SpaceBetween direction="horizontal" size="xs">
                <Button
                  variant="link"
                  onClick={() => {
                    setShowDeleteModal(false);
                    setDeletingAgents([]);
                  }}
                >
                  {t("admin.page.agents.delete-modal.button-cancel")}
                </Button>
                <Button
                  variant="primary"
                  onClick={handleDelete}
                  loading={deleteLoading}
                >
                  {t("admin.page.agents.delete-modal.button-delete")}
                </Button>
              </SpaceBetween>
            </Box>
          }
        >
          <SpaceBetween size="m">
            <Box>
              {t("admin.page.agents.delete-modal.confirm-message")}{" "}
              <strong>{deletingAgents.map(a => a.agentName).join(", ")}</strong>?
            </Box>
            <Alert type="error">
              {t("admin.page.agents.delete-modal.warning-title")}
              <ul>
                <li>{t("admin.page.agents.delete-modal.warning-items.runtime")}</li>
                <li>{t("admin.page.agents.delete-modal.warning-items.ecr")}</li>
                <li>{t("admin.page.agents.delete-modal.warning-items.s3")}</li>
                <li>{t("admin.page.agents.delete-modal.warning-items.iam")}</li>
                <li>{t("admin.page.agents.delete-modal.warning-items.dynamodb")}</li>
              </ul>
              <Box variant="p" margin={{ top: "s" }}>
                {t("admin.page.agents.delete-modal.warning-footer")}
              </Box>
            </Alert>
          </SpaceBetween>
        </Modal>
      )}
    </>
  );
}
