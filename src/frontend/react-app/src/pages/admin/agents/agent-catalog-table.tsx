import { useCallback, useContext, useEffect, useState } from "react";
import {
  Table, Header, SpaceBetween, Button, StatusIndicator, Box, Badge,
  TextFilter, Select, FormField, Grid, Toggle, Alert, Modal,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { AgentCard, AgentSubscription } from "../../../API";

const STATUS_OPTIONS = [
  { label: "All", value: "" },
  { label: "ACTIVE", value: "ACTIVE" },
  { label: "PENDING", value: "PENDING" },
  { label: "UNHEALTHY", value: "UNHEALTHY" },
];

const TYPE_OPTIONS = [
  { label: "All", value: "" },
  { label: "AgentCore", value: "agentcore" },
  { label: "External", value: "external" },
  { label: "Team", value: "agent_team" },
  { label: "Agentic RAG", value: "agentic_rag" },
];

export default function AgentCatalogTable() {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [cards, setCards] = useState<AgentCard[]>([]);
  const [mySubs, setMySubs] = useState<AgentSubscription[]>([]);
  const [pendingSubs, setPendingSubs] = useState<AgentSubscription[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedItems, setSelectedItems] = useState<AgentCard[]>([]);
  const [filterText, setFilterText] = useState("");
  const [statusFilter, setStatusFilter] = useState(STATUS_OPTIONS[0]);
  const [typeFilter, setTypeFilter] = useState(TYPE_OPTIONS[0]);
  const [showMySubsOnly, setShowMySubsOnly] = useState(false);
  const [subscribeModal, setSubscribeModal] = useState<AgentCard | null>(null);
  const [actionLoading, setActionLoading] = useState(false);

  const loadData = useCallback(async () => {
    if (!appContext) return;
    setLoading(true);
    try {
      const api = new ApiClient(appContext);
      const [cardsResult, subsResult, pendingResult] = await Promise.all([
        api.agentCatalog.listCards(statusFilter.value || undefined, typeFilter.value || undefined),
        api.agentCatalog.listMySubscriptions().catch(() => []),
        api.agentCatalog.listPendingSubscriptions().catch(() => []),
      ]);
      setCards(cardsResult);
      setMySubs(subsResult);
      setPendingSubs(pendingResult);
    } catch (e) {
      console.error("Failed to load data:", e);
    } finally {
      setLoading(false);
    }
  }, [appContext, statusFilter, typeFilter]);

  useEffect(() => { loadData(); }, [loadData]);

  const mySubIds = new Set(mySubs.filter(s => s.status === "ACTIVE").map(s => s.agentCardId));

  const handleDelete = async () => {
    if (!appContext || selectedItems.length === 0) return;
    setActionLoading(true);
    try {
      const api = new ApiClient(appContext);
      for (const item of selectedItems) { await api.agentCatalog.deleteCard(item.agentCardId); }
      setSelectedItems([]);
      loadData();
    } catch (e: any) { alert(e.message || "Delete failed"); }
    finally { setActionLoading(false); }
  };

  const handleSubscribe = async (card: AgentCard) => {
    if (!appContext) return;
    setActionLoading(true);
    try {
      const api = new ApiClient(appContext);
      await api.agentCatalog.subscribe(card.agentCardId);
      setSubscribeModal(null);
      loadData();
    } catch (e: any) { alert(e.message || "Subscribe failed"); }
    finally { setActionLoading(false); }
  };

  const handleApprove = async (subId: string) => {
    if (!appContext) return;
    const api = new ApiClient(appContext);
    await api.agentCatalog.approveSubscription(subId);
    loadData();
  };

  const handleReject = async (subId: string) => {
    if (!appContext) return;
    const api = new ApiClient(appContext);
    await api.agentCatalog.revokeSubscription(subId);
    loadData();
  };

  const statusBadge = (status: string) => {
    const map: Record<string, "success" | "pending" | "warning" | "error" | "stopped" | "info"> = {
      ACTIVE: "success", PENDING: "pending", UNHEALTHY: "warning", SUSPENDED: "error", DEPRECATED: "stopped",
    };
    return <StatusIndicator type={map[status] || "info"}>{status}</StatusIndicator>;
  };

  const typeBadge = (type: string) => {
    const labels: Record<string, string> = { agentcore: "AgentCore", external: "External", agent_team: "Team", agentic_rag: "Agentic RAG" };
    const colors: Record<string, any> = { agentcore: "blue", external: "green", agent_team: "grey", agentic_rag: "grey" };
    return <Badge color={colors[type]}>{labels[type] || type}</Badge>;
  };

  const parseOwner = (ownerStr: string) => {
    try {
      const obj = typeof ownerStr === "string" ? JSON.parse(ownerStr) : ownerStr;
      return obj?.team || "-";
    } catch { return ownerStr || "-"; }
  };

  let filtered = cards;
  if (filterText) {
    const q = filterText.toLowerCase();
    filtered = filtered.filter((c) => `${c.name} ${c.description} ${(c.tags || []).join(" ")}`.toLowerCase().includes(q));
  }
  if (showMySubsOnly) {
    filtered = filtered.filter((c) => mySubIds.has(c.agentCardId));
  }

  const p = "admin.page.agents.catalog";

  return (
    <SpaceBetween size="m">
      {pendingSubs.length > 0 && (
        <Alert type="info" header={`${pendingSubs.length} ${t(`${p}.pendingApprovals`)}`}>
          <SpaceBetween size="xs">
            {pendingSubs.map((sub) => (
              <SpaceBetween key={sub.subscriptionId} direction="horizontal" size="xs">
                <span>{sub.userId} → {sub.agentName || sub.agentCardId.substring(0, 8)}</span>
                <Button variant="primary" onClick={() => handleApprove(sub.subscriptionId)}>{t(`${p}.approve`)}</Button>
                <Button onClick={() => handleReject(sub.subscriptionId)}>{t(`${p}.reject`)}</Button>
              </SpaceBetween>
            ))}
          </SpaceBetween>
        </Alert>
      )}

      <Grid gridDefinition={[{ colspan: 5 }, { colspan: 2 }, { colspan: 2 }, { colspan: 1 }, { colspan: 2 }]}>
        <TextFilter filteringText={filterText} filteringPlaceholder={t(`${p}.search`)}
          onChange={({ detail }) => setFilterText(detail.filteringText)} />
        <FormField label={t(`${p}.filterStatus`)}>
          <Select selectedOption={statusFilter}
            onChange={({ detail }) => setStatusFilter(detail.selectedOption as any)}
            options={STATUS_OPTIONS} />
        </FormField>
        <FormField label={t(`${p}.filterType`)}>
          <Select selectedOption={typeFilter}
            onChange={({ detail }) => setTypeFilter(detail.selectedOption as any)}
            options={TYPE_OPTIONS} />
        </FormField>
        <FormField label={t(`${p}.mySubscriptions`)}>
          <Toggle checked={showMySubsOnly}
            onChange={({ detail }) => setShowMySubsOnly(detail.checked)} />
        </FormField>
        <Box padding={{ top: "l" }} textAlign="right">
          <Badge color="blue">{mySubs.filter(s => s.status === "ACTIVE").length} {t(`${p}.subscribed`)}</Badge>
        </Box>
      </Grid>

      <Table loading={loading} loadingText={t("common.loading")}
        selectionType="multi" selectedItems={selectedItems}
        onSelectionChange={({ detail }) => setSelectedItems(detail.selectedItems)}
        items={filtered}
        resizableColumns
        columnDefinitions={[
          { id: "name", header: t(`${p}.col.name`), cell: (item) => item.name, sortingField: "name" },
          { id: "version", header: t(`${p}.col.version`), cell: (item) => item.version, width: 70 },
          { id: "type", header: t(`${p}.col.type`), cell: (item) => typeBadge(item.deploymentType), width: 100 },
          { id: "status", header: t(`${p}.col.status`), cell: (item) => statusBadge(item.status), width: 110 },
          { id: "owner", header: t(`${p}.col.owner`), cell: (item) => parseOwner(item.owner), width: 130 },
          { id: "classification", header: t(`${p}.col.classification`), cell: (item) => item.dataClassification, width: 100 },
          { id: "description", header: t(`${p}.col.description`), cell: (item) =>
            (item.description?.length > 50 ? item.description.substring(0, 50) + "..." : item.description) },
          { id: "subscribe", header: "", cell: (item) => {
            if (mySubIds.has(item.agentCardId)) return <Badge color="green">{t(`${p}.subscribedBadge`)}</Badge>;
            return <Button variant="inline-link" onClick={() => setSubscribeModal(item)}>{t(`${p}.subscribe`)}</Button>;
          }, width: 100 },
        ]}
        header={
          <Header counter={`(${filtered.length})`}
            actions={<SpaceBetween direction="horizontal" size="xs">
              <Button onClick={loadData} iconName="refresh" />
              <Button disabled={selectedItems.length === 0} loading={actionLoading} onClick={handleDelete}>
                {t("common.delete", "Delete")}
              </Button>
            </SpaceBetween>}>
            {t(`${p}.title`)}
          </Header>
        }
        empty={<Box textAlign="center" padding="l">{t(`${p}.empty`)}</Box>}
      />

      {subscribeModal && (
        <Modal visible onDismiss={() => setSubscribeModal(null)}
          header={`${t(`${p}.subscribeConfirm`)} - ${subscribeModal.name}`}
          footer={<SpaceBetween direction="horizontal" size="xs">
            <Button onClick={() => setSubscribeModal(null)}>{t("common.cancel", "Cancel")}</Button>
            <Button variant="primary" loading={actionLoading}
              onClick={() => handleSubscribe(subscribeModal)}>{t(`${p}.subscribe`)}</Button>
          </SpaceBetween>}>
          <SpaceBetween size="s">
            <div><strong>{t(`${p}.col.description`)}:</strong> {subscribeModal.description}</div>
            <div><strong>{t(`${p}.col.classification`)}:</strong> {subscribeModal.dataClassification}</div>
            <div><strong>{t(`${p}.col.owner`)}:</strong> {parseOwner(subscribeModal.owner)}</div>
            {subscribeModal.dataClassification === "confidential" && (
              <Alert type="warning">{t(`${p}.confidentialWarning`)}</Alert>
            )}
          </SpaceBetween>
        </Modal>
      )}
    </SpaceBetween>
  );
}
