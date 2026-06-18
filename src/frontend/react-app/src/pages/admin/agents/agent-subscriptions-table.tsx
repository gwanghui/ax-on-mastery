import { useCallback, useContext, useEffect, useState } from "react";
import {
  Table, Header, SpaceBetween, Button, StatusIndicator, Box, Tabs,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { AgentSubscription } from "../../../API";

export default function AgentSubscriptionsTable() {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [mySubs, setMySubs] = useState<AgentSubscription[]>([]);
  const [pendingSubs, setPendingSubs] = useState<AgentSubscription[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    if (!appContext) return;
    setLoading(true);
    try {
      const api = new ApiClient(appContext);
      const [my, pending] = await Promise.all([
        api.agentCatalog.listMySubscriptions(),
        api.agentCatalog.listPendingSubscriptions().catch(() => []),
      ]);
      setMySubs(my);
      setPendingSubs(pending);
    } catch (e) {
      console.error("Failed to load subscriptions:", e);
    } finally {
      setLoading(false);
    }
  }, [appContext]);

  useEffect(() => { load(); }, [load]);

  const handleApprove = async (id: string) => {
    if (!appContext) return;
    const api = new ApiClient(appContext);
    await api.agentCatalog.approveSubscription(id);
    load();
  };

  const handleRevoke = async (id: string) => {
    if (!appContext) return;
    const api = new ApiClient(appContext);
    await api.agentCatalog.revokeSubscription(id);
    load();
  };

  const statusIndicator = (status: string) => {
    const map: Record<string, "success" | "pending" | "error"> = {
      ACTIVE: "success", PENDING: "pending", REVOKED: "error",
    };
    return <StatusIndicator type={map[status] || "info"}>{status}</StatusIndicator>;
  };

  const columns = [
    { id: "agentName", header: t("admin.page.agents.subscriptions.col.agent", "Agent"), cell: (item: AgentSubscription) => item.agentName || item.agentCardId.substring(0, 8) },
    { id: "status", header: t("admin.page.agents.subscriptions.col.status", "Status"), cell: (item: AgentSubscription) => statusIndicator(item.status), width: 120 },
    { id: "userId", header: t("admin.page.agents.subscriptions.col.user", "User"), cell: (item: AgentSubscription) => item.userId, width: 150 },
    { id: "createdAt", header: t("admin.page.agents.subscriptions.col.created", "Created"), cell: (item: AgentSubscription) => item.createdAt?.substring(0, 10) || "-", width: 110 },
    { id: "approvedBy", header: t("admin.page.agents.subscriptions.col.approved-by", "Approved By"), cell: (item: AgentSubscription) => item.approvedBy || "-", width: 130 },
  ];

  return (
    <Tabs tabs={[
      {
        label: t("admin.page.agents.subscriptions.my", "My Subscriptions"),
        id: "my",
        content: (
          <Table loading={loading} items={mySubs} columnDefinitions={columns}
            header={<Header counter={`(${mySubs.length})`} actions={<Button onClick={load} iconName="refresh" />}>
              {t("admin.page.agents.subscriptions.my", "My Subscriptions")}
            </Header>}
            empty={<Box textAlign="center" padding="l">{t("admin.page.agents.subscriptions.no-subscriptions", "No subscriptions")}</Box>}
          />
        ),
      },
      {
        label: t("admin.page.agents.subscriptions.pending", "Pending Approvals"),
        id: "pending",
        content: (
          <Table loading={loading} items={pendingSubs}
            columnDefinitions={[
              ...columns,
              { id: "actions", header: t("admin.page.agents.subscriptions.col.actions", "Actions"), cell: (item: AgentSubscription) => (
                <SpaceBetween direction="horizontal" size="xs">
                  <Button variant="primary" onClick={() => handleApprove(item.subscriptionId)}>{t("admin.page.agents.subscriptions.approve", "Approve")}</Button>
                  <Button onClick={() => handleRevoke(item.subscriptionId)}>{t("admin.page.agents.subscriptions.reject", "Reject")}</Button>
                </SpaceBetween>
              ), width: 200 },
            ]}
            header={<Header counter={`(${pendingSubs.length})`} actions={<Button onClick={load} iconName="refresh" />}>
              {t("admin.page.agents.subscriptions.pending", "Pending Approvals")}
            </Header>}
            empty={<Box textAlign="center" padding="l">{t("admin.page.agents.subscriptions.no-pending", "No pending approvals")}</Box>}
          />
        ),
      },
    ]} />
  );
}
