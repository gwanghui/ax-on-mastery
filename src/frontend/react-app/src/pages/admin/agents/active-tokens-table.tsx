import { useCallback, useContext, useEffect, useRef, useState } from "react";
import {
  Table,
  Header,
  Box,
  Button,
  SpaceBetween,
  StatusIndicator,
  Alert,
  Badge,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { ActiveTokenInfo } from "../../../API";

const REFRESH_INTERVAL_MS = 60_000;

export default function ActiveTokensTable() {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [items, setItems] = useState<ActiveTokenInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [now, setNow] = useState<number>(() => Math.floor(Date.now() / 1000));
  const timerRef = useRef<number | null>(null);
  const tickRef = useRef<number | null>(null);

  const p = "admin.page.agents.token.activeTokens";

  const load = useCallback(async () => {
    if (!appContext) return;
    setLoading(true);
    setError("");
    try {
      const api = new ApiClient(appContext);
      const list = await api.agentToken.listMyActiveTokens();
      setItems(list);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [appContext]);

  useEffect(() => {
    load();
    // 60초마다 자동 갱신
    const id = window.setInterval(load, REFRESH_INTERVAL_MS);
    timerRef.current = id;
    return () => {
      if (timerRef.current !== null) window.clearInterval(timerRef.current);
    };
  }, [load]);

  // 1초마다 현재시각 갱신 (남은 시간 표시용)
  useEffect(() => {
    const id = window.setInterval(() => setNow(Math.floor(Date.now() / 1000)), 1000);
    tickRef.current = id;
    return () => {
      if (tickRef.current !== null) window.clearInterval(tickRef.current);
    };
  }, []);

  const fmt = (iso: string): string => {
    if (!iso) return "-";
    try {
      return new Date(iso).toLocaleString();
    } catch {
      return iso;
    }
  };

  const remaining = (exp: number): { label: string; type: "success" | "warning" | "error" } => {
    const sec = Math.max(0, exp - now);
    if (sec <= 0) return { label: t(`admin.page.agents.token.issueModal.expired`, "Expired"), type: "error" };
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    const label = `${m}:${String(s).padStart(2, "0")}`;
    return { label, type: sec < 60 ? "warning" : "success" };
  };

  return (
    <SpaceBetween size="m">
      <Table
        loading={loading}
        items={items}
        columnDefinitions={[
          {
            id: "agent",
            header: t(`${p}.col.agent`, "Agent"),
            cell: (item: ActiveTokenInfo) => item.agentName || item.agentCardId.substring(0, 12),
          },
          {
            id: "jti",
            header: t(`${p}.col.jti`, "Token ID"),
            cell: (item: ActiveTokenInfo) => (
              <Badge>{item.jti.substring(0, 8)}…</Badge>
            ),
            width: 120,
          },
          {
            id: "issued",
            header: t(`${p}.col.issued`, "Issued"),
            cell: (item: ActiveTokenInfo) => {
              // iat = exp - 900 (15분)
              const iatIso = new Date((item.exp - 900) * 1000).toISOString();
              return fmt(iatIso);
            },
            width: 180,
          },
          {
            id: "expires",
            header: t(`${p}.col.expires`, "Expires"),
            cell: (item: ActiveTokenInfo) => fmt(item.expIso),
            width: 180,
          },
          {
            id: "remaining",
            header: t(`${p}.col.remaining`, "Remaining"),
            cell: (item: ActiveTokenInfo) => {
              const r = remaining(item.exp);
              return <StatusIndicator type={r.type}>{r.label}</StatusIndicator>;
            },
            width: 120,
          },
        ]}
        header={
          <Header
            counter={`(${items.length})`}
            description={t(`${p}.subtitle`, "")}
            actions={
              <SpaceBetween direction="horizontal" size="xs">
                <Box variant="small" color="text-body-secondary">
                  {t(`${p}.autoRefresh`, "Auto-refreshing every 60 seconds")}
                </Box>
                <Button iconName="refresh" onClick={load}>
                  {t(`${p}.refresh`, "Refresh")}
                </Button>
              </SpaceBetween>
            }
          >
            {t(`${p}.title`, "My Active Tokens")}
          </Header>
        }
        empty={
          <Box textAlign="center" padding="l">
            {t(`${p}.empty`, "No active tokens.")}
          </Box>
        }
      />
      {error ? <Alert type="error">{error}</Alert> : null}
      <Alert type="info">{t(`${p}.revokeHint`, "")}</Alert>
    </SpaceBetween>
  );
}
