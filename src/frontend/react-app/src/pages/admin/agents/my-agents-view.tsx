import { useCallback, useContext, useEffect, useState } from "react";
import {
  Table, Header, SpaceBetween, Button, StatusIndicator, Box, Badge,
  PropertyFilter, Pagination, Alert, Flashbar, FlashbarProps, Link, Modal,
  ButtonDropdown,
} from "@cloudscape-design/components";
import { useCollection } from "@cloudscape-design/collection-hooks";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { getCurrentUser } from "aws-amplify/auth";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { Agent, AgentSubscription } from "../../../API";
import { Utils } from "../../../common/utils";
import { TextHelper } from "../../../common/helpers/text-helper";
import { PropertyFilterI18nStrings } from "../../../common/i18n/property-filter-i18n-strings";
import { UserContext } from "../../../common/user-context";
import { UserRole } from "../../../common/types";
import UploadAgentModal from "./upload-agent-modal";
import AgentCatalogModal from "./agent-catalog-modal";
import CreateTeamModal from "./create-team-modal";
import RegisterExternalModal from "./register-external-modal";
import TokenIssueModal from "./token-issue-modal";
import IntegrationInfoModal from "./integration-info-modal";
import ActiveTokensTable from "./active-tokens-table";

interface MyAgent {
  id: string;
  name: string;
  description: string;
  status: string;
  access: "owned" | "subscribed";
  category: string;
  version: string;
  agentId?: string;
  agentCardId?: string;
  subscriptionId?: string;
  teamId?: string;
}

export default function MyAgentsView() {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const userContext = useContext(UserContext);
  const navigate = useNavigate();
  const isAdmin = userContext.userRoles.includes(UserRole.ADMIN);
  const [myAgents, setMyAgents] = useState<MyAgent[]>([]);
  const [pendingSubs, setPendingSubs] = useState<AgentSubscription[]>([]);
  const [loading, setLoading] = useState(true);
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [showCatalogModal, setShowCatalogModal] = useState(false);
  const [showCreateTeamModal, setShowCreateTeamModal] = useState(false);
  const [showRegisterExternalModal, setShowRegisterExternalModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [deletingAgent, setDeletingAgent] = useState<MyAgent | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [flashbarItems, setFlashbarItems] = useState<FlashbarProps.MessageDefinition[]>([]);
  const [approveLoading, setApproveLoading] = useState<string | null>(null);
  const [tokenModalAgent, setTokenModalAgent] = useState<MyAgent | null>(null);
  const [integrationModalAgent, setIntegrationModalAgent] = useState<MyAgent | null>(null);
  const [agentCardMap, setAgentCardMap] = useState<Record<string, any>>({});

  const p = "admin.page.agents";

  const loadData = useCallback(async () => {
    if (!appContext) return;
    setLoading(true);
    try {
      const api = new ApiClient(appContext);
      const user = await getCurrentUser();
      const currentUserId = user?.userId || "";

      const [agentsResult, subsResult, pendingResult, teamsResult, cardsResult] = await Promise.all([
        api.agents.getAgents(),
        api.agentCatalog.listMySubscriptions().catch(() => []),
        api.agentCatalog.listPendingSubscriptions().catch(() => []),
        api.agentTeams.listTeams().catch(() => []),
        api.agentCatalog.listCards().catch(() => []),
      ]);

      // 카드 ID → 카드 객체 맵 (URL/endpoint 해소용)
      const cardMap: Record<string, any> = {};
      for (const c of cardsResult as any[]) {
        if (c?.agentCardId) cardMap[c.agentCardId] = c;
      }
      setAgentCardMap(cardMap);

      const categoryLabel = (dt: string) => {
        const map: Record<string, string> = { agentcore: "AgentCore", external: "External", agent_team: "Team", agentic_rag: "Agentic RAG" };
        return map[dt] || dt || "-";
      };

      // 카탈로그에 등록된 agent는 name으로 카드 매칭 (통합 정보용)
      const cardByName: Record<string, any> = {};
      for (const c of cardsResult as any[]) {
        if (c?.name) cardByName[String(c.name).toLowerCase()] = c;
      }

      // 1. 내가 배포한 agent만 (userId 일치)
      const myDeployedAgents: MyAgent[] = (agentsResult.data?.listAgents || [])
        .filter((a: Agent) => !a.isSystemAgent && a.userId === currentUserId)
        .map((a: Agent) => {
          const nm = a.agentName || a.agentRuntimeName || "-";
          const card = cardByName[nm.toLowerCase()];
          return {
            id: a.agentId || a.agentRuntimeName || "",
            name: nm,
            description: a.description || "-",
            status: a.deploymentStatus || a.status || "-",
            access: "owned" as const,
            category: categoryLabel(a.deploymentType || "agentcore"),
            version: a.version || a.agentRuntimeVersion || "-",
            agentId: a.agentId || undefined,
            agentCardId: card?.agentCardId,
          };
        });

      // 3. 내 team
      const myTeams: MyAgent[] = (teamsResult as any[]).map((t: any) => ({
        id: t.teamId,
        name: t.teamName || t.teamId,
        description: t.description || `Agent Team (${t.agentArns?.length || 0} agents)`,
        status: t.status === "READY" ? "ACTIVE" : t.status,
        access: "owned" as const,
        category: "Team",
        version: `v${t.version || 1}`,
        teamId: t.teamId,
      }));

      // External agents owned by the current user (not in myDeployedAgents)
      const currentUserEmail = userContext.userEmail || "";
      const deployedNames = new Set(myDeployedAgents.map((a) => a.name.toLowerCase()));
      const ownedExternalAgents: MyAgent[] = (cardsResult as any[])
        .filter((c: any) => {
          if (c?.deploymentType !== "external") return false;
          const ownerStr = c?.owner || "";
          try {
            const parsed = JSON.parse(ownerStr);
            return currentUserEmail && parsed?.team === currentUserEmail;
          } catch {
            return currentUserEmail && ownerStr === currentUserEmail;
          }
        })
        .filter((c: any) => !deployedNames.has((c.name || "").toLowerCase()))
        .map((c: any) => ({
          id: c.agentCardId,
          name: c.name || c.agentCardId.substring(0, 12),
          description: c.description || "-",
          status: c.status || "ACTIVE",
          access: "owned" as const,
          category: categoryLabel(c.deploymentType || "external"),
          version: c.version || "-",
          agentCardId: c.agentCardId,
        }));

      // owned에 team 이름도 추가하여 subscribed에서 중복 제거
      const allOwnedNames = new Set([
        ...myDeployedAgents.map((a) => a.name.toLowerCase()),
        ...ownedExternalAgents.map((a) => a.name.toLowerCase()),
        ...myTeams.map((t) => t.name.toLowerCase()),
      ]);

      // 2. 구독한 agent (owned에 없는 것만)
      const subscribedAgents: MyAgent[] = (subsResult as AgentSubscription[])
        .filter((s) => s.status === "ACTIVE" || s.status === "PENDING" || s.status === "REJECTED")
        .filter((s) => !allOwnedNames.has((s.agentName || "").toLowerCase()))
        .map((s) => ({
          id: s.agentCardId,
          name: s.agentName || s.agentCardId.substring(0, 12),
          description: (s as any).agentDescription || "-",
          status: s.status === "PENDING" ? "PENDING_APPROVAL" : s.status === "REJECTED" ? "REJECTED" : "ACTIVE",
          access: "subscribed" as const,
          category: categoryLabel((s as any).agentDeploymentType || ""),
          version: (s as any).agentVersion || "-",
          agentCardId: s.agentCardId,
          subscriptionId: s.subscriptionId,
        }));

      // 구독한 외부 agent (AgentsTable에 없는 것)
      const agentTableNames = new Set((agentsResult.data?.listAgents || []).map((a: any) => (a.agentName || "").toLowerCase()));
      const subscribedCardIds = new Set(subscribedAgents.map((a) => a.agentCardId).filter(Boolean));
      const externalSubs = (subsResult as any[])
        .filter((s: any) => s.status === "ACTIVE" && !agentTableNames.has((s.agentName || "").toLowerCase()) && !allOwnedNames.has((s.agentName || "").toLowerCase()) && !subscribedCardIds.has(s.agentCardId))
        .map((s: any) => ({
          id: `catalog:${s.agentCardId}`,
          name: s.agentName || s.agentCardId.substring(0, 12),
          description: (s as any).agentDescription || "External Agent",
          status: "ACTIVE",
          access: "subscribed" as const,
          category: categoryLabel((s as any).agentDeploymentType || "external"),
          version: (s as any).agentVersion || "-",
          agentCardId: s.agentCardId,
          subscriptionId: s.subscriptionId,
        }));

      setMyAgents([...myDeployedAgents, ...ownedExternalAgents, ...myTeams, ...subscribedAgents, ...externalSubs]);
      setPendingSubs(pendingResult as AgentSubscription[]);
    } catch (e) {
      console.error("Failed to load data:", e);
    } finally {
      setLoading(false);
    }
  }, [appContext, userContext.userEmail]);

  useEffect(() => { loadData(); }, [loadData]);

  // Auto-refresh for deploying agents
  useEffect(() => {
    const hasActive = myAgents.some((a) =>
      a.access === "owned" && ["CREATING", "DEPLOYING", "UPDATING", "DELETING"].includes(a.status)
    );
    if (!hasActive) return;
    const interval = setInterval(() => loadData(), 10000);
    return () => clearInterval(interval);
  }, [myAgents, loadData]);

  const {
    items, filteredItemsCount, collectionProps, paginationProps, propertyFilterProps,
  } = useCollection(myAgents, {
    propertyFiltering: {
      filteringProperties: [
        { key: "name", propertyLabel: t(`${p}.myAgents.col.name`), groupValuesLabel: "Names", operators: [":", "!:", "=", "!="] },
        { key: "access", propertyLabel: t(`${p}.myAgents.col.access`), groupValuesLabel: "Access", operators: ["=", "!="] },
        { key: "status", propertyLabel: t(`${p}.myAgents.col.status`), groupValuesLabel: "Statuses", operators: ["=", "!="] },
      ],
      empty: <Box textAlign="center" padding="l"><b>{t(`${p}.myAgents.empty`)}</b></Box>,
      noMatch: <Box textAlign="center" padding="l">{t(`${p}.myAgents.noMatch`)}</Box>,
    },
    pagination: { pageSize: 50 },
    sorting: { defaultState: { sortingColumn: { sortingField: "name" }, isDescending: false } },
    selection: {},
  });

  const handleDelete = async () => {
    if (!appContext || !deletingAgent) return;
    setDeleteLoading(true);
    try {
      const api = new ApiClient(appContext);
      if (deletingAgent.access === "owned" && deletingAgent.agentId) {
        // 내가 배포한 agent 삭제 (AgentCore + 카탈로그)
        const result = await api.agents.deleteAgent(deletingAgent.agentId);
        if (result?.data?.deleteAgent === false) {
          throw new Error("삭제에 실패했습니다. 팀에 속한 에이전트는 팀 삭제 후 삭제할 수 있습니다.");
        }
      } else if (deletingAgent.access === "owned" && deletingAgent.teamId) {
        // team 삭제
        await api.agentTeams.deleteTeam(deletingAgent.teamId);
      } else if (deletingAgent.access === "subscribed" && deletingAgent.subscriptionId) {
        // 구독 해지
        await api.agentCatalog.revokeSubscription(deletingAgent.subscriptionId);
      } else if (deletingAgent.access === "subscribed" && deletingAgent.agentCardId) {
        const subs = await api.agentCatalog.listMySubscriptions();
        const sub = subs.find((s: AgentSubscription) => s.agentCardId === deletingAgent.agentCardId && s.status === "ACTIVE");
        if (sub) await api.agentCatalog.revokeSubscription(sub.subscriptionId);
      }
      setFlashbarItems([{
        type: "success",
        content: deletingAgent.access === "subscribed"
          ? t(`${p}.myAgents.unsubscribeSuccess`, { agentName: deletingAgent.name })
          : t(`${p}.flash-message.delete-success`, { agentName: deletingAgent.name }),
        dismissible: true, onDismiss: () => setFlashbarItems([]),
      }]);
      loadData();
    } catch (e: any) {
      setFlashbarItems([{
        type: "error",
        content: t(`${p}.flash-message.delete-error`, { error: Utils.getErrorMessage(e) }),
        dismissible: true, onDismiss: () => setFlashbarItems([]),
      }]);
    } finally {
      setDeleteLoading(false);
      setShowDeleteModal(false);
      setDeletingAgent(null);
    }
  };

  const handleApprove = async (subId: string) => {
    if (!appContext) return;
    setApproveLoading(subId);
    try {
      const api = new ApiClient(appContext);
      await api.agentCatalog.approveSubscription(subId);
      loadData();
    } catch (e) {
      console.error("Approve failed:", e);
    } finally {
      setApproveLoading(null);
    }
  };

  const handleReject = async (subId: string) => {
    if (!appContext) return;
    setApproveLoading(subId);
    try {
      const api = new ApiClient(appContext);
      await api.agentCatalog.revokeSubscription(subId);
      loadData();
    } catch (e) {
      console.error("Reject failed:", e);
    } finally {
      setApproveLoading(null);
    }
  };

  const accessBadge = (item: MyAgent) => {
    if (item.access === "owned") {
      if (item.status === "CREATING" || item.status === "DEPLOYING") return <StatusIndicator type="in-progress">{t(`${p}.myAgents.status.deploying`, "Deploying...")}</StatusIndicator>;
      if (item.status === "FAILED") return <StatusIndicator type="error">{t(`${p}.myAgents.status.failed`, "Failed")}</StatusIndicator>;
      return <Badge color="blue">{t(`${p}.myAgents.access.owned`, "Owned")}</Badge>;
    }
    if (item.status === "PENDING_APPROVAL") return <StatusIndicator type="pending">{t(`${p}.myAgents.status.pendingApproval`)}</StatusIndicator>;
    if (item.status === "REJECTED") return <StatusIndicator type="error">{t(`${p}.myAgents.status.rejected`, "Rejected")}</StatusIndicator>;
    return <Badge color="green">{t(`${p}.myAgents.access.subscribed`, "Subscribed")}</Badge>;
  };

  return (
    <>
      <Flashbar items={flashbarItems} />

      {isAdmin && pendingSubs.length > 0 && (
        <Box margin={{ bottom: "m" }}>
          <Alert type="info" header={`${pendingSubs.length} ${t(`${p}.myAgents.pendingApprovals`)}`}>
            <SpaceBetween size="xs">
              {pendingSubs.map((sub) => (
                <SpaceBetween key={sub.subscriptionId} direction="horizontal" size="xs" alignItems="center">
                  <span>{sub.userId} → {sub.agentName || sub.agentCardId.substring(0, 8)}</span>
                  <Button variant="primary" loading={approveLoading === sub.subscriptionId}
                    onClick={() => handleApprove(sub.subscriptionId)}>{t(`${p}.myAgents.approve`)}</Button>
                  <Button loading={approveLoading === sub.subscriptionId}
                    onClick={() => handleReject(sub.subscriptionId)}>{t(`${p}.myAgents.reject`)}</Button>
                </SpaceBetween>
              ))}
            </SpaceBetween>
          </Alert>
        </Box>
      )}

      <Table
        {...collectionProps}
        items={items}
        loading={loading}
        loadingText={t(`${p}.table.loading`)}
        selectionType="multi"
        stickyHeader={true}
        resizableColumns={true}
        columnDefinitions={[
          {
            id: "name", header: t(`${p}.myAgents.col.name`), sortingField: "name",
            cell: (item: MyAgent) => {
              if (item.access === "owned" && item.agentId) {
                return <Link onFollow={(e) => { e.preventDefault(); navigate(`/agents/${item.agentId}`); }}>{item.name}</Link>;
              }
              if (item.access === "owned" && item.teamId) {
                return <Link onFollow={(e) => { e.preventDefault(); navigate(`/agents/teams/${item.teamId}`); }}>{item.name}</Link>;
              }
              if (item.access === "subscribed") {
                return <Link onFollow={(e) => { e.preventDefault(); setShowCatalogModal(true); }}>{item.name}</Link>;
              }
              return item.name;
            },
          },
          { id: "category", header: t(`${p}.myAgents.col.category`), cell: (item: MyAgent) => item.category, width: 110 },
          { id: "status", header: t(`${p}.myAgents.col.status`), cell: (item: MyAgent) => accessBadge(item), width: 140 },
          { id: "version", header: t(`${p}.myAgents.col.version`), cell: (item: MyAgent) => item.version, width: 80 },
          { id: "description", header: t(`${p}.myAgents.col.description`), cell: (item: MyAgent) =>
            item.description.length > 60 ? item.description.substring(0, 60) + "..." : item.description },
          {
            id: "tokenActions",
            header: t(`${p}.myAgents.col.actions`, "Actions"),
            width: 220,
            cell: (item: MyAgent) => {
              // 구독중이며 활성인 경우에만 "토큰 발급"
              if (item.access === "subscribed" && item.status === "ACTIVE" && item.agentCardId) {
                return (
                  <Button
                    iconName="key"
                    onClick={() => setTokenModalAgent(item)}
                  >
                    {t("admin.page.agents.token.issueButton", "Issue Token")}
                  </Button>
                );
              }
              // 소유(owned)이며 agentCardId가 존재(카탈로그 등록된)인 경우 "통합 정보"
              if (item.access === "owned" && item.agentCardId) {
                return (
                  <Button
                    iconName="status-info"
                    onClick={() => setIntegrationModalAgent(item)}
                  >
                    {t("admin.page.agents.token.integrationInfoButton", "Integration Info")}
                  </Button>
                );
              }
              return null;
            },
          },
        ]}
        header={
          <Header
            counter={loading ? undefined : TextHelper.getHeaderCounterText(myAgents, collectionProps.selectedItems)}
            actions={
              <SpaceBetween direction="horizontal" size="xs">
                <Button iconName="refresh" loading={loading} onClick={() => loadData()} />
                <Button disabled={!collectionProps.selectedItems?.length}
                  onClick={() => {
                    if (collectionProps.selectedItems?.[0]) {
                      setDeletingAgent(collectionProps.selectedItems[0]);
                      setShowDeleteModal(true);
                    }
                  }}>{
                    collectionProps.selectedItems?.[0]?.access === "subscribed"
                      ? t(`${p}.myAgents.unsubscribe`)
                      : t(`${p}.button.delete`)
                  }</Button>
                <Button iconName="search" onClick={() => setShowCatalogModal(true)}>
                  {t(`${p}.myAgents.browseCatalog`)}
                </Button>
                <ButtonDropdown
                  variant="primary"
                  items={[
                    { id: "deploy", text: t(`${p}.button.upload-agent`, "Deploy Agent (ZIP)") },
                    { id: "team", text: t(`${p}.button.create-team`, "Create Agent Team") },
                    { id: "external", text: t(`${p}.button.register-external`, "Register External Agent") },
                  ]}
                  onItemClick={({ detail }) => {
                    if (detail.id === "deploy") setShowUploadModal(true);
                    else if (detail.id === "team") setShowCreateTeamModal(true);
                    else if (detail.id === "external") setShowRegisterExternalModal(true);
                  }}
                >
                  {t(`${p}.button.create-agent`, "Create Agent")}
                </ButtonDropdown>
              </SpaceBetween>
            }
          >
            {t(`${p}.myAgents.title`)}
          </Header>
        }
        filter={
          <PropertyFilter {...propertyFilterProps} i18nStrings={PropertyFilterI18nStrings()}
            filteringPlaceholder={t(`${p}.myAgents.filterPlaceholder`)}
            countText={TextHelper.getTextFilterCounterText(filteredItemsCount)}
            expandToViewport={true} />
        }
        pagination={<Pagination {...paginationProps} />}
      />

      {/* 내 활성 JWT 목록 — activeJtis에서 실시간 조회 */}
      <Box margin={{ top: "l" }}>
        <ActiveTokensTable />
      </Box>

      {tokenModalAgent && tokenModalAgent.agentCardId && (
        <TokenIssueModal
          visible={!!tokenModalAgent}
          onDismiss={() => setTokenModalAgent(null)}
          agentCardId={tokenModalAgent.agentCardId}
          agentName={tokenModalAgent.name}
          agentUrl={(() => {
            const ep: any = agentCardMap[tokenModalAgent.agentCardId!]?.endpoint;
            if (typeof ep === "string") {
              try { return JSON.parse(ep)?.url; } catch { return undefined; }
            }
            return ep?.url;
          })()}
        />
      )}

      {integrationModalAgent && integrationModalAgent.agentCardId && (
        <IntegrationInfoModal
          visible={!!integrationModalAgent}
          onDismiss={() => setIntegrationModalAgent(null)}
          agentCard={agentCardMap[integrationModalAgent.agentCardId] || {
            agentCardId: integrationModalAgent.agentCardId,
            name: integrationModalAgent.name,
          } as any}
        />
      )}

      {showUploadModal && (
        <UploadAgentModal visible={showUploadModal} onDismiss={() => setShowUploadModal(false)}
          onSuccess={(agentName: string) => {
            setShowUploadModal(false);
            setFlashbarItems([{
              type: "success", content: t(`${p}.flash-message.upload-success`, { agentName }),
              dismissible: true, onDismiss: () => setFlashbarItems([]),
            }]);
            loadData();
          }} />
      )}

      {showCatalogModal && (
        <AgentCatalogModal visible={showCatalogModal}
          onDismiss={() => setShowCatalogModal(false)}
          onSubscribed={() => { loadData(); }} />
      )}

      {showCreateTeamModal && (
        <CreateTeamModal visible={showCreateTeamModal}
          onDismiss={() => setShowCreateTeamModal(false)}
          onCreated={() => { setShowCreateTeamModal(false); loadData();
            setFlashbarItems([{ type: "success", content: t(`${p}.flash-message.team-create-started`, "에이전트 팀 생성이 시작되었습니다"), dismissible: true, onDismiss: () => setFlashbarItems([]) }]);
          }} />
      )}

      {showRegisterExternalModal && (
        <RegisterExternalModal visible={showRegisterExternalModal}
          onDismiss={() => setShowRegisterExternalModal(false)}
          onRegistered={() => { setShowRegisterExternalModal(false); loadData();
            setFlashbarItems([{ type: "success", content: "External agent registered", dismissible: true, onDismiss: () => setFlashbarItems([]) }]);
          }} />
      )}

      {showDeleteModal && deletingAgent && (
        <Modal visible onDismiss={() => { setShowDeleteModal(false); setDeletingAgent(null); }}
          header={
            deletingAgent.access === "owned" ? t(`${p}.delete-modal.header`)
            : t(`${p}.myAgents.unsubscribeHeader`)
          }
          footer={
            <Box float="right">
              <SpaceBetween direction="horizontal" size="xs">
                <Button onClick={() => { setShowDeleteModal(false); setDeletingAgent(null); }}>{t("common.cancel", "Cancel")}</Button>
                <Button variant="primary" loading={deleteLoading} onClick={handleDelete}>
                  {deletingAgent.access === "subscribed" ? t(`${p}.myAgents.unsubscribe`) : t(`${p}.delete-modal.button-delete`)}
                </Button>
              </SpaceBetween>
            </Box>
          }>
          {deletingAgent.access === "owned" ? (
            <SpaceBetween size="m">
              <Box>{t(`${p}.delete-modal.confirm-message`)} <strong>{deletingAgent.name}</strong>?</Box>
              <Alert type="error">
                {t(`${p}.delete-modal.warning-title`)}
                <ul>
                  <li>{t(`${p}.delete-modal.warning-items.runtime`)}</li>
                  <li>{t(`${p}.delete-modal.warning-items.ecr`)}</li>
                  <li>{t(`${p}.delete-modal.warning-items.s3`)}</li>
                  <li>{t(`${p}.delete-modal.warning-items.iam`)}</li>
                  <li>{t(`${p}.delete-modal.warning-items.dynamodb`)}</li>
                </ul>
              </Alert>
            </SpaceBetween>
          ) : (
            <Box>{t(`${p}.myAgents.unsubscribeConfirm`, { agentName: deletingAgent.name })}</Box>
          )}
        </Modal>
      )}
    </>
  );
}
