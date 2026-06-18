import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  Modal,
  Box,
  SpaceBetween,
  Button,
  FormField,
  Textarea,
  Input,
  Alert,
  Tabs,
  StatusIndicator,
  ColumnLayout,
  Badge,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { IssuedToken } from "../../../common/api-client/agent-token-client";

interface TokenIssueModalProps {
  visible: boolean;
  onDismiss: () => void;
  agentCardId: string;
  agentName?: string;
  agentUrl?: string; // 있으면 사용 예시의 $AGENT_URL에 채움
}

type Phase = "idle" | "issuing" | "issued" | "revoking" | "revoked" | "error";

export default function TokenIssueModal({
  visible,
  onDismiss,
  agentCardId,
  agentName,
  agentUrl,
}: TokenIssueModalProps) {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [phase, setPhase] = useState<Phase>("idle");
  const [token, setToken] = useState<IssuedToken | null>(null);
  const [error, setError] = useState<string>("");
  const [now, setNow] = useState<number>(() => Math.floor(Date.now() / 1000));
  const [copiedKey, setCopiedKey] = useState<string>("");
  const tickRef = useRef<number | null>(null);

  const p = "admin.page.agents.token.issueModal";

  // 토큰 발급 후 1초마다 now 갱신 (카운트다운)
  useEffect(() => {
    if (phase !== "issued" || !token) return;
    const id = window.setInterval(() => {
      setNow(Math.floor(Date.now() / 1000));
    }, 1000);
    tickRef.current = id;
    return () => {
      window.clearInterval(id);
      tickRef.current = null;
    };
  }, [phase, token]);

  // 모달 닫을 때 메모리에서 토큰 제거
  useEffect(() => {
    if (!visible) {
      setPhase("idle");
      setToken(null);
      setError("");
      setCopiedKey("");
    }
  }, [visible]);

  const remainingSec = token ? Math.max(0, token.exp - now) : 0;
  const expired = token != null && remainingSec <= 0;

  const handleIssue = useCallback(async () => {
    if (!appContext) return;
    setPhase("issuing");
    setError("");
    try {
      const api = new ApiClient(appContext);
      const t0 = await api.agentToken.issueToken(agentCardId);
      setToken(t0);
      setNow(Math.floor(Date.now() / 1000));
      setPhase("issued");
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(msg);
      setPhase("error");
    }
  }, [appContext, agentCardId]);

  const handleRevoke = useCallback(async () => {
    if (!appContext || !token) return;
    setPhase("revoking");
    setError("");
    try {
      const api = new ApiClient(appContext);
      await api.agentToken.revokeToken(token.accessToken);
      setPhase("revoked");
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(t(`${p}.errorRevoke`, { error: msg }));
      setPhase("issued"); // 상태 복구 (재시도 가능)
    }
  }, [appContext, token, t]);

  const copyToClipboard = async (text: string, key: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey(""), 1500);
    } catch {
      // 권한 거부 시 무시
    }
  };

  const formatRemaining = (sec: number): string => {
    if (sec <= 0) return t(`${p}.expired`, "Expired");
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}:${String(s).padStart(2, "0")}`;
  };

  const urlForExample = agentUrl || "<AGENT_URL>";
  const jwtForExample = token?.accessToken || "<JWT>";

  const curlSnippet = useMemo(
    () =>
      [
        `# Agent 직접 호출 (플랫폼을 거치지 않음)`,
        `curl -i -X POST "${urlForExample}/invoke" \\`,
        `  -H "Authorization: Bearer ${jwtForExample}" \\`,
        `  -H "Content-Type: application/json" \\`,
        `  -d '{"input":"ping"}'`,
      ].join("\n"),
    [urlForExample, jwtForExample]
  );

  const pythonSnippet = useMemo(
    () =>
      [
        `# Python (PyJWT 2.8+)`,
        `import requests`,
        ``,
        `AGENT_URL = "${urlForExample}"`,
        `JWT      = "${jwtForExample}"`,
        ``,
        `resp = requests.post(`,
        `    f"{AGENT_URL}/invoke",`,
        `    headers={"Authorization": f"Bearer {JWT}"},`,
        `    json={"input": "ping"},`,
        `)`,
        `print(resp.status_code, resp.json())`,
      ].join("\n"),
    [urlForExample, jwtForExample]
  );

  const nodeSnippet = useMemo(
    () =>
      [
        `// Node.js (18+ / fetch)`,
        `const AGENT_URL = "${urlForExample}";`,
        `const JWT       = "${jwtForExample}";`,
        ``,
        `const resp = await fetch(\`\${AGENT_URL}/invoke\`, {`,
        `  method: "POST",`,
        `  headers: {`,
        `    "Authorization": \`Bearer \${JWT}\`,`,
        `    "Content-Type": "application/json",`,
        `  },`,
        `  body: JSON.stringify({ input: "ping" }),`,
        `});`,
        `console.log(resp.status, await resp.json());`,
      ].join("\n"),
    [urlForExample, jwtForExample]
  );

  const footer = (
    <Box float="right">
      <SpaceBetween direction="horizontal" size="xs">
        <Button onClick={onDismiss}>{t(`${p}.close`, "Close")}</Button>
      </SpaceBetween>
    </Box>
  );

  return (
    <Modal
      visible={visible}
      onDismiss={onDismiss}
      size="large"
      header={t(`${p}.title`, "Issue JWT Token")}
      footer={footer}
    >
      <SpaceBetween size="m">
        <Box variant="p" color="text-body-secondary">
          {t(`${p}.description`, "Issues a 15-minute Bearer token.")}
        </Box>

        <ColumnLayout columns={2} variant="text-grid">
          <div>
            <Box variant="awsui-key-label">{t(`${p}.agentLabel`, "Agent")}</Box>
            <div>{agentName || agentCardId.substring(0, 12)}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t(`${p}.agentCardIdLabel`, "Agent Card ID")}</Box>
            <div style={{ fontFamily: "monospace", fontSize: "0.85em" }}>{agentCardId}</div>
          </div>
        </ColumnLayout>

        {phase === "idle" || phase === "issuing" ? (
          <Button
            variant="primary"
            loading={phase === "issuing"}
            onClick={handleIssue}
            iconName="key"
          >
            {t(`${p}.issueCta`, "Issue")}
          </Button>
        ) : null}

        {phase === "error" && error ? (
          <Alert type="error" header={t(`${p}.errorGeneral`, { error: "" })}>
            {error}
            <Box padding={{ top: "xs" }}>
              <Button onClick={handleIssue} iconName="refresh">
                {t(`${p}.issueCta`, "Issue")}
              </Button>
            </Box>
          </Alert>
        ) : null}

        {(phase === "issued" || phase === "revoking" || phase === "revoked") && token ? (
          <SpaceBetween size="m">
            <SpaceBetween direction="horizontal" size="s" alignItems="center">
              {phase === "revoked" ? (
                <StatusIndicator type="error">{t(`${p}.revoked`, "Revoked")}</StatusIndicator>
              ) : expired ? (
                <StatusIndicator type="warning">{t(`${p}.expired`, "Expired")}</StatusIndicator>
              ) : (
                <StatusIndicator type="success">
                  {t(`${p}.expiresIn`, "Expires in")}: {formatRemaining(remainingSec)}
                </StatusIndicator>
              )}
              <Badge>jti: {token.jti.substring(0, 8)}…</Badge>
            </SpaceBetween>

            <FormField label={t(`${p}.jwtLabel`, "JWT (Bearer Token)")} stretch>
              <Textarea
                value={token.accessToken}
                readOnly
                rows={5}
                onChange={() => {
                  /* readonly — noop */
                }}
              />
              <Box padding={{ top: "xs" }}>
                <Button
                  iconName="copy"
                  onClick={() => copyToClipboard(token.accessToken, "jwt")}
                >
                  {copiedKey === "jwt" ? t(`${p}.copied`, "Copied") : t(`${p}.copy`, "Copy")}
                </Button>
              </Box>
            </FormField>

            {agentUrl ? (
              <FormField label={t(`${p}.agentUrl`, "Agent Endpoint")} stretch>
                <Input value={agentUrl} readOnly onChange={() => { /* readonly */ }} />
              </FormField>
            ) : null}

            <FormField label={t(`${p}.examples`, "Usage Examples")} stretch>
              <Tabs
                tabs={[
                  {
                    id: "curl",
                    label: t(`${p}.tabCurl`, "curl"),
                    content: (
                      <SpaceBetween size="xs">
                        <Textarea value={curlSnippet} readOnly rows={6} onChange={() => { /* readonly */ }} />
                        <Button
                          iconName="copy"
                          onClick={() => copyToClipboard(curlSnippet, "curl")}
                        >
                          {copiedKey === "curl" ? t(`${p}.copied`, "Copied") : t(`${p}.copy`, "Copy")}
                        </Button>
                      </SpaceBetween>
                    ),
                  },
                  {
                    id: "python",
                    label: t(`${p}.tabPython`, "Python"),
                    content: (
                      <SpaceBetween size="xs">
                        <Textarea value={pythonSnippet} readOnly rows={10} onChange={() => { /* readonly */ }} />
                        <Button
                          iconName="copy"
                          onClick={() => copyToClipboard(pythonSnippet, "python")}
                        >
                          {copiedKey === "python" ? t(`${p}.copied`, "Copied") : t(`${p}.copy`, "Copy")}
                        </Button>
                      </SpaceBetween>
                    ),
                  },
                  {
                    id: "node",
                    label: t(`${p}.tabNode`, "Node.js"),
                    content: (
                      <SpaceBetween size="xs">
                        <Textarea value={nodeSnippet} readOnly rows={11} onChange={() => { /* readonly */ }} />
                        <Button
                          iconName="copy"
                          onClick={() => copyToClipboard(nodeSnippet, "node")}
                        >
                          {copiedKey === "node" ? t(`${p}.copied`, "Copied") : t(`${p}.copy`, "Copy")}
                        </Button>
                      </SpaceBetween>
                    ),
                  },
                ]}
              />
            </FormField>

            <SpaceBetween direction="horizontal" size="xs">
              <Button
                onClick={handleIssue}
                loading={phase === "revoking"}
                iconName="refresh"
              >
                {t(`${p}.reissueCta`, "Re-issue")}
              </Button>
              {phase !== "revoked" ? (
                <Button
                  variant="normal"
                  loading={phase === "revoking"}
                  onClick={handleRevoke}
                  iconName="remove"
                >
                  {t(`${p}.revokeCta`, "Revoke this token")}
                </Button>
              ) : null}
            </SpaceBetween>

            {phase === "revoked" ? (
              <Alert type="info">{t(`${p}.revoked`, "Revoked")}</Alert>
            ) : null}
            {error && phase === "issued" ? (
              <Alert type="warning">{error}</Alert>
            ) : null}
          </SpaceBetween>
        ) : null}
      </SpaceBetween>
    </Modal>
  );
}
