import { useCallback, useContext, useEffect, useState } from "react";
import {
  Modal, Table, Header, SpaceBetween, Button, StatusIndicator, Box, Badge,
  TextFilter, Select, Grid, FormField, Alert, Tabs,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { AgentCard, AgentSubscription } from "../../../API";
import IntegrationInfoModal from "./integration-info-modal";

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

interface AgentCatalogModalProps {
  visible: boolean;
  onDismiss: () => void;
  onSubscribed: () => void;
}

export default function AgentCatalogModal({ visible, onDismiss, onSubscribed }: AgentCatalogModalProps) {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [cards, setCards] = useState<AgentCard[]>([]);
  const [mySubs, setMySubs] = useState<AgentSubscription[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterText, setFilterText] = useState("");
  const [statusFilter, setStatusFilter] = useState(STATUS_OPTIONS[0]);
  const [typeFilter, setTypeFilter] = useState(TYPE_OPTIONS[0]);
  const [subscribeLoading, setSubscribeLoading] = useState<string | null>(null);
  const [subscribeConfirm, setSubscribeConfirm] = useState<AgentCard | null>(null);
  const [subscribeReason, setSubscribeReason] = useState("");
  const [activeTab, setActiveTab] = useState("all");
  const [detailCard, setDetailCard] = useState<AgentCard | null>(null);
  const [integrationCard, setIntegrationCard] = useState<AgentCard | null>(null);

  const p = "admin.page.agents.catalogModal";

  const loadData = useCallback(async () => {
    if (!appContext) return;
    setLoading(true);
    try {
      const api = new ApiClient(appContext);
      const [cardsResult, subsResult] = await Promise.all([
        api.agentCatalog.listCards(statusFilter.value || undefined, typeFilter.value || undefined),
        api.agentCatalog.listMySubscriptions().catch(() => []),
      ]);
      setCards(cardsResult);
      setMySubs(subsResult);
    } catch (e) {
      console.error("Failed to load catalog:", e);
    } finally {
      setLoading(false);
    }
  }, [appContext, statusFilter, typeFilter]);

  useEffect(() => { if (visible) loadData(); }, [visible, loadData]);

  const mySubMap = new Map<string, string>();
  mySubs.forEach((s) => mySubMap.set(s.agentCardId, s.status));

  const handleSubscribe = async (card: AgentCard) => {
    if (!appContext) return;
    setSubscribeLoading(card.agentCardId);
    try {
      const api = new ApiClient(appContext);
      await api.agentCatalog.subscribe(card.agentCardId, subscribeReason);
      setSubscribeConfirm(null);
      setSubscribeReason("");
      await loadData();
      onSubscribed();
    } catch (e: any) {
      alert(e.message || "Subscribe failed");
    } finally {
      setSubscribeLoading(null);
    }
  };

  const typeBadge = (type: string) => {
    const labels: Record<string, string> = { agentcore: "AgentCore", external: "External", agent_team: "Team", agentic_rag: "Agentic RAG" };
    const colors: Record<string, any> = { agentcore: "blue", external: "green", agent_team: "grey", agentic_rag: "grey" };
    return <Badge color={colors[type]}>{labels[type] || type}</Badge>;
  };

  const statusBadge = (status: string) => {
    const map: Record<string, "success" | "pending" | "warning" | "error" | "stopped" | "info"> = {
      ACTIVE: "success", PENDING: "pending", UNHEALTHY: "warning", SUSPENDED: "error", DEPRECATED: "stopped",
    };
    return <StatusIndicator type={map[status] || "info"}>{status}</StatusIndicator>;
  };

  const parseOwner = (ownerStr: string) => {
    try {
      const obj = typeof ownerStr === "string" ? JSON.parse(ownerStr) : ownerStr;
      return obj?.team || "-";
    } catch { return ownerStr || "-"; }
  };

  const subscriptionCell = (item: AgentCard) => {
    const subStatus = mySubMap.get(item.agentCardId);
    if (item.status === "DEPRECATED") return <Badge color="grey">Deprecated</Badge>;
    if (subStatus === "ACTIVE") return <Badge color="green">{t(`${p}.subscribed`)}</Badge>;
    if (subStatus === "PENDING") return <Badge color="blue">{t(`${p}.pendingApproval`)}</Badge>;
    return (
      <Button variant="inline-link" loading={subscribeLoading === item.agentCardId}
        onClick={() => setSubscribeConfirm(item)}>
        {t(`${p}.subscribe`)}
      </Button>
    );
  };

  let filtered = cards;
  if (filterText) {
    const q = filterText.toLowerCase();
    filtered = filtered.filter((c) =>
      `${c.name} ${c.description} ${(c.tags || []).join(" ")}`.toLowerCase().includes(q)
    );
  }

  // Group by deploymentType for category view
  const grouped: Record<string, AgentCard[]> = {};
  filtered.forEach((c) => {
    const key = c.deploymentType || "other";
    if (!grouped[key]) grouped[key] = [];
    grouped[key].push(c);
  });

  const categoryLabels: Record<string, string> = {
    agentcore: "AgentCore Agents",
    external: "External Agents",
    agent_team: "Agent Teams",
    agentic_rag: "Agentic RAG",
    other: "Other",
  };

  const tableColumns = [
    { id: "name", header: t(`${p}.col.name`), cell: (item: AgentCard) => (
      <Button variant="inline-link" onClick={() => setDetailCard(item)}>{item.name}</Button>
    ), sortingField: "name" },
    { id: "version", header: t(`${p}.col.version`), cell: (item: AgentCard) => item.version, width: 70 },
    { id: "type", header: t(`${p}.col.type`), cell: (item: AgentCard) => typeBadge(item.deploymentType), width: 100 },
    { id: "status", header: t(`${p}.col.status`), cell: (item: AgentCard) => statusBadge(item.status), width: 110 },
    { id: "owner", header: t(`${p}.col.owner`), cell: (item: AgentCard) => parseOwner(item.owner), width: 130 },
    { id: "description", header: t(`${p}.col.description`), cell: (item: AgentCard) =>
      (item.description?.length > 40 ? item.description.substring(0, 40) + "..." : item.description) },
    { id: "subscribe", header: "", cell: subscriptionCell, width: 110 },
  ];

  return (
    <>
      <Modal visible={visible} onDismiss={onDismiss} size="max"
        header={<Header counter={`(${filtered.length})`}>{t(`${p}.title`)}</Header>}
        footer={<Box float="right"><Button onClick={onDismiss}>{t("common.close", "Close")}</Button></Box>}>

        <SpaceBetween size="m">
          <Grid gridDefinition={[{ colspan: 6 }, { colspan: 3 }, { colspan: 3 }]}>
            <FormField label={t(`${p}.search`, "Search")}>
              <TextFilter filteringText={filterText} filteringPlaceholder={t(`${p}.search`)}
                onChange={({ detail }) => setFilterText(detail.filteringText)} />
            </FormField>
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
          </Grid>

          <Tabs activeTabId={activeTab} onChange={({ detail }) => setActiveTab(detail.activeTabId)}
            tabs={[
              {
                label: t(`${p}.viewAll`),
                id: "all",
                content: (
                  <Table loading={loading} loadingText={t("common.loading")} items={filtered}
                    columnDefinitions={tableColumns}
                    empty={<Box textAlign="center" padding="l">{t(`${p}.empty`)}</Box>} />
                ),
              },
              {
                label: t(`${p}.viewByCategory`),
                id: "category",
                content: (
                  <SpaceBetween size="l">
                    {Object.entries(grouped).map(([key, items]) => (
                      <Table key={key} loading={loading} items={items}
                        columnDefinitions={tableColumns}
                        header={<Header counter={`(${items.length})`}>{categoryLabels[key] || key}</Header>}
                        empty={<Box textAlign="center" padding="s">-</Box>} />
                    ))}
                    {Object.keys(grouped).length === 0 && !loading && (
                      <Box textAlign="center" padding="l">{t(`${p}.empty`)}</Box>
                    )}
                  </SpaceBetween>
                ),
              },
            ]}
          />
        </SpaceBetween>
      </Modal>

      {subscribeConfirm && (
        <Modal visible onDismiss={() => setSubscribeConfirm(null)}
          header={`${t(`${p}.subscribeConfirm`)} - ${subscribeConfirm.name}`}
          footer={
            <SpaceBetween direction="horizontal" size="xs">
              <Button onClick={() => setSubscribeConfirm(null)}>{t("common.cancel", "Cancel")}</Button>
              <Button variant="primary" loading={subscribeLoading === subscribeConfirm.agentCardId}
                onClick={() => handleSubscribe(subscribeConfirm)}>{t(`${p}.subscribe`)}</Button>
            </SpaceBetween>
          }>
          <SpaceBetween size="s">
            <div><strong>{t(`${p}.col.description`)}:</strong> {subscribeConfirm.description}</div>
            <div><strong>{t(`${p}.col.owner`)}:</strong> {parseOwner(subscribeConfirm.owner)}</div>
            <FormField label={t(`${p}.reasonLabel`)} description={t(`${p}.reasonDesc`)}>
              <textarea
                value={subscribeReason}
                onChange={(e) => setSubscribeReason(e.target.value)}
                rows={3}
                style={{ width: "100%", resize: "vertical" }}
                placeholder={t(`${p}.reasonPlaceholder`)}
              />
            </FormField>
            <Alert type="info">{t(`${p}.approvalRequired`)}</Alert>
          </SpaceBetween>
        </Modal>
      )}

      {detailCard && (
        <Modal visible onDismiss={() => setDetailCard(null)} size="medium"
          header={detailCard.name}
          footer={<Box float="right">
            <SpaceBetween direction="horizontal" size="xs">
              {!mySubMap.has(detailCard.agentCardId) && detailCard.status !== "DEPRECATED" && (
                <Button variant="primary" onClick={() => { setDetailCard(null); setSubscribeConfirm(detailCard); }}>
                  {t(`${p}.subscribe`)}
                </Button>
              )}
              <Button iconName="status-info" onClick={() => setIntegrationCard(detailCard)}>
                {t("admin.page.agents.token.integrationInfoButton", "Integration Info")}
              </Button>
              <Button onClick={() => setDetailCard(null)}>{t("common.close", "Close")}</Button>
            </SpaceBetween>
          </Box>}>
          <SpaceBetween size="s">
            <div><Box variant="awsui-key-label">Version</Box>{detailCard.version}</div>
            <div><Box variant="awsui-key-label">Type</Box>{typeBadge(detailCard.deploymentType)}</div>
            <div><Box variant="awsui-key-label">Status</Box>{statusBadge(detailCard.status)}</div>
            <div><Box variant="awsui-key-label">Owner</Box>{parseOwner(detailCard.owner)}</div>
            <div><Box variant="awsui-key-label">Description</Box>{detailCard.description || "-"}</div>
            <div><Box variant="awsui-key-label">Tags</Box>{(detailCard.tags || []).join(", ") || "-"}</div>
            <div><Box variant="awsui-key-label">Health</Box>{detailCard.healthStatus || "-"}</div>
            <div><Box variant="awsui-key-label">Created</Box>{detailCard.createdAt ? new Date(detailCard.createdAt).toLocaleString() : "-"}</div>
            {mySubMap.has(detailCard.agentCardId) && (
              <Alert type="info">
                {mySubMap.get(detailCard.agentCardId) === "ACTIVE" ? t(`${p}.subscribed`) : `Status: ${mySubMap.get(detailCard.agentCardId)}`}
              </Alert>
            )}
          </SpaceBetween>
        </Modal>
      )}

      {integrationCard && (
        <IntegrationInfoModal
          visible={!!integrationCard}
          onDismiss={() => setIntegrationCard(null)}
          agentCard={integrationCard}
        />
      )}
    </>
  );
}
