import { useCallback, useContext, useEffect, useState } from "react";
import {
  Table, Header, SpaceBetween, Button, StatusIndicator, Box, Tabs, Badge,
  Modal, Select, Multiselect, FormField, Alert, SegmentedControl,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { AgentSubscription } from "../../../API";
import TokenIssueModal from "./token-issue-modal";
import IntegrationInfoModal from "./integration-info-modal";

export default function ManagementTable() {
  const { t } = useTranslation();
  const p = "admin.page.agents.management";
  const appContext = useContext(AppContext);
  const [allSubs, setAllSubs] = useState<AgentSubscription[]>([]);
  const [pendingSubs, setPendingSubs] = useState<AgentSubscription[]>([]);
  const [agentCards, setAgentCards] = useState<any[]>([]);
  const [cognitoUsers, setCognitoUsers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [showGrantModal, setShowGrantModal] = useState(false);
  const [grantUsers, setGrantUsers] = useState<any[]>([]);
  const [grantAgent, setGrantAgent] = useState<any>(null);
  const [grantLoading, setGrantLoading] = useState(false);
  const [grantError, setGrantError] = useState("");
  const [subFilter, setSubFilter] = useState("pending");
  const [tokenModalSub, setTokenModalSub] = useState<AgentSubscription | null>(null);
  const [integrationModalCard, setIntegrationModalCard] = useState<any | null>(null);

  const load = useCallback(async () => {
    if (!appContext) return;
    setLoading(true);
    try {
      const api = new ApiClient(appContext);
      const [all, pending, users, cards] = await Promise.all([
        api.agentCatalog.listAllSubscriptions(),
        api.agentCatalog.listPendingSubscriptions().catch(() => []),
        api.agentCatalog.listCognitoUsers().catch(() => []),
        api.agentCatalog.listCards().catch(() => []),
      ]);
      setAllSubs(all);
      setPendingSubs(pending);
      setCognitoUsers(users);
      setAgentCards(cards);
    } catch (e) {
      console.error("Failed to load management data:", e);
    } finally {
      setLoading(false);
    }
  }, [appContext]);

  useEffect(() => { load(); }, [load]);

  const act = async (fn: () => Promise<any>, id: string) => {
    setActionLoading(id);
    try { await fn(); load(); } catch (e: any) { alert(e.message || "Failed"); }
    finally { setActionLoading(null); }
  };
  const api = () => new ApiClient(appContext!);
  const handleApprove = (id: string) => act(() => api().agentCatalog.approveSubscription(id), id);
  const handleRevoke = (id: string) => act(() => api().agentCatalog.revokeSubscription(id), id);
  const handleReject = (id: string) => act(() => api().agentCatalog.rejectSubscription(id), id);
  const handleDeleteCard = (id: string) => act(() => api().agentCatalog.deleteCard(id), id);

  const handleGrant = async () => {
    if (!appContext || !grantAgent || grantUsers.length === 0) return;
    setGrantLoading(true); setGrantError("");
    try {
      for (const u of grantUsers) await api().agentCatalog.grantSubscription(u.value, u.label, grantAgent.value);
      setShowGrantModal(false); setGrantUsers([]); setGrantAgent(null); load();
    } catch (e: any) { setGrantError(e.message || "Failed"); }
    finally { setGrantLoading(false); }
  };

  const statusBadge = (s: string) => {
    const m: Record<string, "success"|"in-progress"|"error"|"stopped"> = { ACTIVE: "success", PENDING: "in-progress", REJECTED: "error" };
    return <StatusIndicator type={m[s] || "info"}>{s}</StatusIndicator>;
  };
  const fmt = (d: string | null | undefined) => d ? new Date(d).toLocaleString() : "-";
  const pendingCount = pendingSubs.length;
  const activeCards = agentCards.filter((c: any) => c.status === "ACTIVE");

  const parseOwner = (o: any) => {
    try { const obj = typeof o === "string" ? JSON.parse(o) : o; return obj?.team || "-"; } catch { return o || "-"; }
  };

  // ====== Subscription Management (flat — no sub-tabs) ======
  const filteredSubs = subFilter === "pending" ? pendingSubs : allSubs;

  const subscriptionContent = (
    <SpaceBetween size="m">
      <SpaceBetween direction="horizontal" size="xs" alignItems="center">
        <SegmentedControl
          selectedId={subFilter}
          onChange={({ detail }) => setSubFilter(detail.selectedId)}
          options={[
            { text: `${t(`${p}.pending`, "Pending")} (${pendingCount})`, id: "pending" },
            { text: `${t(`${p}.all`, "All")} (${allSubs.length})`, id: "all" },
          ]}
        />
        <Button variant="primary" onClick={() => setShowGrantModal(true)}>{t(`${p}.grant-btn`, "구독 부여")}</Button>
        <Button iconName="refresh" onClick={load} />
      </SpaceBetween>
      <Table loading={loading} items={filteredSubs}
        columnDefinitions={[
          { id: "userEmail", header: t(`${p}.col.user`, "User"), cell: (item: AgentSubscription) => (item as any).userEmail || item.userId, sortingField: "userEmail", width: 220 },
          { id: "agentName", header: t(`${p}.col.agent`, "Agent"), cell: (item: AgentSubscription) => item.agentName || item.agentCardId.substring(0, 8), sortingField: "agentName" },
          { id: "status", header: t(`${p}.col.status`, "Status"), cell: (item: AgentSubscription) => statusBadge(item.status), width: 120 },
          { id: "reason", header: t(`${p}.col.reason`, "Reason"), cell: (item: AgentSubscription) => (item as any).reason || "-", width: 150 },
          { id: "createdAt", header: t(`${p}.col.requested`, "Requested"), cell: (item: AgentSubscription) => fmt(item.createdAt), width: 160 },
          { id: "actions", header: t(`${p}.col.actions`, "Actions"), cell: (item: AgentSubscription) => {
            if (item.status === "PENDING") return (
              <SpaceBetween direction="horizontal" size="xs">
                <Button variant="primary" loading={actionLoading === item.subscriptionId} onClick={() => handleApprove(item.subscriptionId)}>{t(`${p}.approve`, "Approve")}</Button>
                <Button loading={actionLoading === item.subscriptionId} onClick={() => handleReject(item.subscriptionId)}>{t(`${p}.reject`, "Reject")}</Button>
              </SpaceBetween>
            );
            if (item.status === "ACTIVE") return (
              <SpaceBetween direction="horizontal" size="xs">
                <Button
                  iconName="key"
                  onClick={() => setTokenModalSub(item)}
                >
                  {t("admin.page.agents.token.issueButton", "Issue Token")}
                </Button>
                <Button variant="link" loading={actionLoading === item.subscriptionId} onClick={() => handleRevoke(item.subscriptionId)}>{t(`${p}.revoke`, "Revoke")}</Button>
              </SpaceBetween>
            );
            return <Badge color="grey">{item.status}</Badge>;
          }, width: 260 },
        ]}
        empty={<Box textAlign="center" padding="l">{subFilter === "pending" ? t(`${p}.no-pending`, "No pending requests") : t(`${p}.no-records`, "No records")}</Box>}
      />
    </SpaceBetween>
  );

  // ====== Agent Management ======
  const agentContent = (
    <Table loading={loading} items={agentCards}
      columnDefinitions={[
        { id: "name", header: t(`${p}.col.agent`, "Agent"), cell: (item: any) => item.name, sortingField: "name" },
        { id: "type", header: t(`${p}.col.type`, "Type"), cell: (item: any) => <Badge>{item.deploymentType || "-"}</Badge>, width: 110 },
        { id: "status", header: t(`${p}.col.status`, "Status"), cell: (item: any) => statusBadge(item.status), width: 110 },
        { id: "owner", header: t(`${p}.col.owner`, "Owner"), cell: (item: any) => parseOwner(item.owner), width: 180 },
        { id: "version", header: t(`${p}.col.version`, "Version"), cell: (item: any) => item.version || "-", width: 80 },
        { id: "createdAt", header: t(`${p}.col.created`, "Created"), cell: (item: any) => fmt(item.createdAt), width: 160 },
        { id: "actions", header: t(`${p}.col.actions`, "Actions"), cell: (item: any) => (
          <SpaceBetween direction="horizontal" size="xs">
            <Button
              iconName="status-info"
              onClick={() => setIntegrationModalCard(item)}
            >
              {t("admin.page.agents.token.integrationInfoButton", "Integration Info")}
            </Button>
            <Button variant="link" loading={actionLoading === item.agentCardId}
              onClick={() => { if (confirm(`Delete "${item.name}"?`)) handleDeleteCard(item.agentCardId); }}>
              {item.status === "DEPRECATED" ? t(`${p}.force-delete`, "Force Delete") : t(`${p}.delete`, "Delete")}
            </Button>
          </SpaceBetween>
        ), width: 240 },
      ]}
      header={<Header counter={`(${agentCards.length})`} actions={<Button onClick={load} iconName="refresh" />}>{t(`${p}.agent-mgmt`, "에이전트 관리")}</Header>}
      empty={<Box textAlign="center" padding="l">{t(`${p}.no-agents`, "No agents")}</Box>}
    />
  );

  return (
    <>
    <Tabs tabs={[
      { label: `${t(`${p}.sub-mgmt`, "구독 관리")}${pendingCount > 0 ? ` (${pendingCount})` : ""}`, id: "subscriptions", content: subscriptionContent },
      { label: `${t(`${p}.agent-mgmt`, "에이전트 관리")} (${agentCards.length})`, id: "agents", content: agentContent },
    ]} />

    {tokenModalSub && (() => {
      // AWSJSON endpoint 필드는 문자열 또는 객체일 수 있어 둘 다 처리
      const card = agentCards.find((c: any) => c.agentCardId === tokenModalSub.agentCardId);
      const ep: any = card?.endpoint;
      let url: string | undefined;
      if (typeof ep === "string") {
        try { url = JSON.parse(ep)?.url; } catch { url = undefined; }
      } else if (ep && typeof ep === "object") {
        url = ep.url;
      }
      return (
        <TokenIssueModal
          visible={!!tokenModalSub}
          onDismiss={() => setTokenModalSub(null)}
          agentCardId={tokenModalSub.agentCardId}
          agentName={tokenModalSub.agentName || undefined}
          agentUrl={url}
        />
      );
    })()}

    {integrationModalCard && (
      <IntegrationInfoModal
        visible={!!integrationModalCard}
        onDismiss={() => setIntegrationModalCard(null)}
        agentCard={integrationModalCard}
      />
    )}

    {showGrantModal && (
      <Modal visible onDismiss={() => { setShowGrantModal(false); setGrantError(""); }}
        header={t(`${p}.grant-modal-title`, "에이전트 구독 부여")}
        footer={<Box float="right"><SpaceBetween direction="horizontal" size="xs">
          <Button onClick={() => setShowGrantModal(false)}>{t("common.cancel", "Cancel")}</Button>
          <Button variant="primary" loading={grantLoading} disabled={grantUsers.length === 0 || !grantAgent} onClick={handleGrant}>{t(`${p}.grant-btn`, "구독 부여")}</Button>
        </SpaceBetween></Box>}>
        <SpaceBetween size="l">
          {grantError && <Alert type="error">{grantError}</Alert>}
          <FormField label={t(`${p}.grant-user`, "사용자 선택")}>
            <Multiselect selectedOptions={grantUsers} onChange={({ detail }) => setGrantUsers([...detail.selectedOptions])}
              options={cognitoUsers.map((u: any) => ({ label: u.email, value: u.userId, description: (u.groups || []).join(", ") || "no group" }))}
              placeholder={t(`${p}.grant-user-placeholder`, "사용자를 선택하세요")} filteringType="auto" />
          </FormField>
          <FormField label={t(`${p}.grant-agent`, "에이전트 선택")}>
            <Select selectedOption={grantAgent} onChange={({ detail }) => setGrantAgent(detail.selectedOption)}
              options={activeCards.map((c: any) => ({ label: c.name, value: c.agentCardId, description: c.deploymentType || "" }))}
              placeholder={t(`${p}.grant-agent-placeholder`, "에이전트를 선택하세요")} filteringType="auto" />
          </FormField>
        </SpaceBetween>
      </Modal>
    )}
    </>
  );
}
