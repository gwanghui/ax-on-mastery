import { useCallback, useContext, useEffect, useState } from "react";
import {
  Table, Header, SpaceBetween, Button, StatusIndicator, Box, Tabs, Badge,
  Modal, Select, Multiselect, FormField, Alert,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { AgentSubscription } from "../../../API";

export default function AccessManagementTable() {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [allSubs, setAllSubs] = useState<AgentSubscription[]>([]);
  const [pendingSubs, setPendingSubs] = useState<AgentSubscription[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [cognitoUsers, setCognitoUsers] = useState<any[]>([]);
  const [agentCards, setAgentCards] = useState<any[]>([]);
  const [showGrantModal, setShowGrantModal] = useState(false);
  const [grantUsers, setGrantUsers] = useState<any[]>([]);
  const [grantAgent, setGrantAgent] = useState<any>(null);
  const [grantLoading, setGrantLoading] = useState(false);
  const [grantError, setGrantError] = useState("");

  const p = "admin.page.agents.accessMgmt";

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
      setAgentCards(cards.filter((c: any) => c.status === "ACTIVE"));
    } catch (e) {
      console.error("Failed to load access data:", e);
    } finally {
      setLoading(false);
    }
  }, [appContext]);

  useEffect(() => { load(); }, [load]);

  const handleApprove = async (id: string) => {
    if (!appContext) return;
    setActionLoading(id);
    try {
      const api = new ApiClient(appContext);
      await api.agentCatalog.approveSubscription(id);
      load();
    } catch (e) {
      console.error("Approve failed:", e);
    } finally {
      setActionLoading(null);
    }
  };

  const handleRevoke = async (id: string) => {
    if (!appContext) return;
    setActionLoading(id);
    try {
      const api = new ApiClient(appContext);
      await api.agentCatalog.revokeSubscription(id);
      load();
    } catch (e) {
      console.error("Revoke failed:", e);
    } finally {
      setActionLoading(null);
    }
  };

  const handleReject = async (id: string) => {
    if (!appContext) return;
    setActionLoading(id);
    try {
      const api = new ApiClient(appContext);
      await api.agentCatalog.rejectSubscription(id);
      load();
    } catch (e) {
      console.error("Reject failed:", e);
    } finally {
      setActionLoading(null);
    }
  };

  const statusBadge = (status: string) => {
    const map: Record<string, "success" | "in-progress" | "error" | "stopped"> = {
      ACTIVE: "success", PENDING: "in-progress", REJECTED: "error",
    };
    return <StatusIndicator type={map[status] || "info"}>{status}</StatusIndicator>;
  };

  const formatDate = (d: string | null | undefined) => d ? new Date(d).toLocaleString() : "-";

  const handleGrant = async () => {
    if (!appContext || !grantAgent || grantUsers.length === 0) return;
    setGrantLoading(true);
    setGrantError("");
    try {
      const api = new ApiClient(appContext);
      for (const u of grantUsers) {
        await api.agentCatalog.grantSubscription(u.value, u.label, grantAgent.value);
      }
      setShowGrantModal(false);
      setGrantUsers([]);
      setGrantAgent(null);
      load();
    } catch (e: any) {
      setGrantError(e.message || "Failed to grant subscription");
    } finally {
      setGrantLoading(false);
    }
  };

  const pendingCount = pendingSubs.length;

  const baseColumns = [
    { id: "userEmail", header: t(`${p}.col.user`), cell: (item: AgentSubscription) => (item as any).userEmail || item.userId, sortingField: "userEmail", width: 220 },
    { id: "agentName", header: t(`${p}.col.agent`), cell: (item: AgentSubscription) => item.agentName || item.agentCardId.substring(0, 8), sortingField: "agentName" },
    { id: "status", header: t(`${p}.col.status`), cell: (item: AgentSubscription) => statusBadge(item.status), sortingField: "status", width: 130 },
    { id: "reason", header: t(`${p}.col.reason`), cell: (item: AgentSubscription) => (item as any).reason || "-", width: 150 },
    { id: "createdAt", header: t(`${p}.col.requested`), cell: (item: AgentSubscription) => formatDate(item.createdAt), sortingField: "createdAt", width: 160 },
    { id: "approvedBy", header: t(`${p}.col.approvedBy`), cell: (item: AgentSubscription) => item.approvedBy || "-", width: 150 },
  ];

  return (
    <>
    <Tabs tabs={[
      {
        label: `${t(`${p}.tabPending`)}${pendingCount > 0 ? ` (${pendingCount})` : ""}`,
        id: "pending",
        content: (
          <Table loading={loading} items={pendingSubs}
            columnDefinitions={[
              ...baseColumns,
              { id: "actions", header: t(`${p}.col.actions`), cell: (item: AgentSubscription) => (
                <SpaceBetween direction="horizontal" size="xs">
                  <Button variant="primary" loading={actionLoading === item.subscriptionId}
                    onClick={() => handleApprove(item.subscriptionId)}>{t(`${p}.approve`)}</Button>
                  <Button loading={actionLoading === item.subscriptionId}
                    onClick={() => handleReject(item.subscriptionId)}>{t(`${p}.reject`)}</Button>
                </SpaceBetween>
              ), width: 200 },
            ]}
            header={
              <Header counter={`(${pendingCount})`} actions={<Button onClick={load} iconName="refresh" />}>
                {t(`${p}.pendingTitle`)}
              </Header>
            }
            empty={<Box textAlign="center" padding="l">{t(`${p}.noPending`)}</Box>}
          />
        ),
      },
      {
        label: t(`${p}.tabAll`),
        id: "all",
        content: (
          <Table loading={loading} items={allSubs}
            columnDefinitions={[
              ...baseColumns,
              { id: "actions", header: t(`${p}.col.actions`), cell: (item: AgentSubscription) => {
                if (item.status === "ACTIVE") {
                  return (
                    <Button variant="link" loading={actionLoading === item.subscriptionId}
                      onClick={() => handleRevoke(item.subscriptionId)}>{t(`${p}.revoke`)}</Button>
                  );
                }
                if (item.status === "PENDING") {
                  return (
                    <SpaceBetween direction="horizontal" size="xs">
                      <Button variant="primary" loading={actionLoading === item.subscriptionId}
                        onClick={() => handleApprove(item.subscriptionId)}>{t(`${p}.approve`)}</Button>
                      <Button loading={actionLoading === item.subscriptionId}
                        onClick={() => handleReject(item.subscriptionId)}>{t(`${p}.reject`)}</Button>
                    </SpaceBetween>
                  );
                }
                return <Badge color="grey">{item.status}</Badge>;
              }, width: 200 },
            ]}
            header={
              <Header counter={`(${allSubs.length})`} actions={<Button onClick={load} iconName="refresh" />}>
                {t(`${p}.allTitle`)}
              </Header>
            }
            empty={<Box textAlign="center" padding="l">{t(`${p}.noRecords`)}</Box>}
          />
        ),
      },
      {
        label: t(`${p}.tabGrant`, "구독 부여"),
        id: "grant",
        content: (
          <Box padding="l">
            <SpaceBetween size="l">
              <Header actions={<Button onClick={load} iconName="refresh" />}>
                {t(`${p}.grantTitle`, "Agent 구독 직접 부여")}
              </Header>
              <Alert type="info">{t(`${p}.grantDesc`, "선택한 사용자에게 agent 구독을 즉시 부여합니다 (승인 절차 없이).")}</Alert>
              <Button variant="primary" onClick={() => setShowGrantModal(true)}>
                {t(`${p}.grantBtn`, "구독 부여")}
              </Button>
            </SpaceBetween>
          </Box>
        ),
      },
    ]} />

    {showGrantModal && (
      <Modal visible onDismiss={() => { setShowGrantModal(false); setGrantError(""); }}
        header={t(`${p}.grantModalTitle`, "Agent 구독 부여")}
        footer={
          <Box float="right">
            <SpaceBetween direction="horizontal" size="xs">
              <Button onClick={() => setShowGrantModal(false)}>{t("common.cancel", "Cancel")}</Button>
              <Button variant="primary" loading={grantLoading}
                disabled={grantUsers.length === 0 || !grantAgent}
                onClick={handleGrant}>{t(`${p}.grantBtn`, "구독 부여")}</Button>
            </SpaceBetween>
          </Box>
        }>
        <SpaceBetween size="l">
          {grantError && <Alert type="error">{grantError}</Alert>}
          <FormField label={t(`${p}.grantUser`, "사용자 선택")}>
            <Multiselect
              selectedOptions={grantUsers}
              onChange={({ detail }) => setGrantUsers([...detail.selectedOptions])}
              options={cognitoUsers.map((u: any) => ({
                label: u.email,
                value: u.userId,
                description: (u.groups || []).join(", ") || "no group",
              }))}
              placeholder={t(`${p}.grantUserPlaceholder`, "사용자를 선택하세요")}
              filteringType="auto"
            />
          </FormField>
          <FormField label={t(`${p}.grantAgent`, "Agent 선택")}>
            <Select
              selectedOption={grantAgent}
              onChange={({ detail }) => setGrantAgent(detail.selectedOption)}
              options={agentCards.map((c: any) => ({
                label: c.name,
                value: c.agentCardId,
                description: c.deploymentType || "",
              }))}
              placeholder={t(`${p}.grantAgentPlaceholder`, "Agent를 선택하세요")}
              filteringType="auto"
            />
          </FormField>
        </SpaceBetween>
      </Modal>
    )}
  </>
  );
}
