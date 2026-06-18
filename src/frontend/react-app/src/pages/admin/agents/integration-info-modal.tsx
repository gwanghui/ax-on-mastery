import { useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  Modal,
  Box,
  SpaceBetween,
  Button,
  FormField,
  Input,
  Tabs,
  Textarea,
  Link,
  Alert,
  Spinner,
  ColumnLayout,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { AgentCard, AgentTokenEndpoints } from "../../../API";

interface IntegrationInfoModalProps {
  visible: boolean;
  onDismiss: () => void;
  agentCard: AgentCard | null;
}

export default function IntegrationInfoModal({
  visible,
  onDismiss,
  agentCard,
}: IntegrationInfoModalProps) {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [endpoints, setEndpoints] = useState<AgentTokenEndpoints | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copiedKey, setCopiedKey] = useState("");

  const p = "admin.page.agents.token.integrationModal";

  const load = useCallback(async () => {
    if (!appContext || !visible) return;
    setLoading(true);
    setError("");
    try {
      const api = new ApiClient(appContext);
      const ep = await api.agentToken.getEndpoints();
      setEndpoints(ep);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [appContext, visible]);

  useEffect(() => {
    load();
  }, [load]);

  const copy = async (text: string, key: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey(""), 1500);
    } catch {
      // ignore
    }
  };

  const agentCardId = agentCard?.agentCardId || "<AGENT_CARD_ID>";
  const issuer = endpoints?.issuer || "<ISSUER>";
  const jwksUri = endpoints?.jwksUri || "<JWKS_URI>";

  const pythonSnippet = useMemo(
    () =>
      [
        `# Python (PyJWT 2.8+ with cryptography)`,
        `import jwt`,
        ``,
        `ISSUER         = "${issuer}"`,
        `JWKS_URI       = "${jwksUri}"`,
        `MY_AGENT_CARD  = "${agentCardId}"`,
        ``,
        `jwks_client = jwt.PyJWKClient(JWKS_URI)`,
        ``,
        `def validate(authz_header: str) -> dict:`,
        `    token = authz_header.removeprefix("Bearer ").strip()`,
        `    signing_key = jwks_client.get_signing_key_from_jwt(token).key`,
        `    claims = jwt.decode(`,
        `        token, signing_key, algorithms=["ES256"],`,
        `        audience=MY_AGENT_CARD, issuer=ISSUER,`,
        `        options={"require": ["exp", "iat", "sub", "aud", "iss", "jti"]},`,
        `    )`,
        `    return claims  # 통과 시 claims dict. 실패 시 PyJWT 예외`,
      ].join("\n"),
    [issuer, jwksUri, agentCardId]
  );

  const nodeSnippet = useMemo(
    () =>
      [
        `// Node.js (jose ^5)`,
        `import { createRemoteJWKSet, jwtVerify } from "jose";`,
        ``,
        `const ISSUER        = "${issuer}";`,
        `const JWKS_URI      = "${jwksUri}";`,
        `const MY_AGENT_CARD = "${agentCardId}";`,
        ``,
        `const JWKS = createRemoteJWKSet(new URL(JWKS_URI));`,
        ``,
        `export async function validate(authzHeader) {`,
        `  const token = authzHeader.replace(/^Bearer\\s+/i, "").trim();`,
        `  const { payload } = await jwtVerify(token, JWKS, {`,
        `    issuer: ISSUER,`,
        `    audience: MY_AGENT_CARD,`,
        `    algorithms: ["ES256"],`,
        `  });`,
        `  return payload;`,
        `}`,
      ].join("\n"),
    [issuer, jwksUri, agentCardId]
  );

  const goSnippet = useMemo(
    () =>
      [
        `// Go (github.com/go-jose/go-jose/v4)`,
        `package verify`,
        ``,
        `import (`,
        `    "context"`,
        `    "time"`,
        ``,
        `    "github.com/go-jose/go-jose/v4"`,
        `    "github.com/go-jose/go-jose/v4/jwt"`,
        `)`,
        ``,
        `const (`,
        `    Issuer       = "${issuer}"`,
        `    JwksUri      = "${jwksUri}"`,
        `    MyAgentCard  = "${agentCardId}"`,
        `)`,
        ``,
        `// JWKS는 반드시 1시간 캐싱하세요 (go-jose의 jose.JSONWebKeySet 사용).`,
        `// 상세: book/notebooks/day7/agent-subscription-token/04-agent-integration.md`,
      ].join("\n"),
    [issuer, jwksUri, agentCardId]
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
      header={t(`${p}.title`, "Agent Integration Info")}
      footer={footer}
    >
      <SpaceBetween size="m">
        <Box variant="p" color="text-body-secondary">
          {t(`${p}.description`, "")}
        </Box>

        {loading ? (
          <Spinner />
        ) : error ? (
          <Alert type="error">{error}</Alert>
        ) : (
          <>
            <ColumnLayout columns={1} variant="text-grid">
              <div>
                <Box variant="awsui-key-label">{t(`${p}.issuer`, "Issuer")}</Box>
                <SpaceBetween direction="horizontal" size="xs">
                  <Input value={issuer} readOnly onChange={() => { /* readonly */ }} />
                  <Button iconName="copy" onClick={() => copy(issuer, "issuer")}>
                    {copiedKey === "issuer" ? t(`${p}.copied`, "Copied") : "Copy"}
                  </Button>
                </SpaceBetween>
              </div>
              <div>
                <Box variant="awsui-key-label">{t(`${p}.jwks`, "JWKS URI")}</Box>
                <SpaceBetween direction="horizontal" size="xs">
                  <Input value={jwksUri} readOnly onChange={() => { /* readonly */ }} />
                  <Button iconName="copy" onClick={() => copy(jwksUri, "jwks")}>
                    {copiedKey === "jwks" ? t(`${p}.copied`, "Copied") : "Copy"}
                  </Button>
                </SpaceBetween>
              </div>
              <div>
                <Box variant="awsui-key-label">
                  {t(`${p}.audience`, "Expected Audience (agentCardId)")}
                </Box>
                <SpaceBetween direction="horizontal" size="xs">
                  <Input value={agentCardId} readOnly onChange={() => { /* readonly */ }} />
                  <Button iconName="copy" onClick={() => copy(agentCardId, "aud")}>
                    {copiedKey === "aud" ? t(`${p}.copied`, "Copied") : "Copy"}
                  </Button>
                </SpaceBetween>
              </div>
              <div>
                <Box variant="awsui-key-label">{t(`${p}.tokenEndpoint`, "Token Endpoint")}</Box>
                <Input
                  value={endpoints?.tokenEndpoint || ""}
                  readOnly
                  onChange={() => { /* readonly */ }}
                />
              </div>
              <div>
                <Box variant="awsui-key-label">
                  {t(`${p}.revocationEndpoint`, "Revocation Endpoint")}
                </Box>
                <Input
                  value={endpoints?.revocationEndpoint || ""}
                  readOnly
                  onChange={() => { /* readonly */ }}
                />
              </div>
            </ColumnLayout>

            <FormField label={t(`${p}.codeExamples`, "Verification Code Examples")} stretch>
              <Tabs
                tabs={[
                  {
                    id: "python",
                    label: t(`${p}.tabPython`, "Python (PyJWT)"),
                    content: (
                      <SpaceBetween size="xs">
                        <Textarea value={pythonSnippet} readOnly rows={14} onChange={() => { /* readonly */ }} />
                        <Button iconName="copy" onClick={() => copy(pythonSnippet, "py")}>
                          {copiedKey === "py" ? t(`${p}.copied`, "Copied") : "Copy"}
                        </Button>
                      </SpaceBetween>
                    ),
                  },
                  {
                    id: "node",
                    label: t(`${p}.tabNode`, "Node.js (jose)"),
                    content: (
                      <SpaceBetween size="xs">
                        <Textarea value={nodeSnippet} readOnly rows={14} onChange={() => { /* readonly */ }} />
                        <Button iconName="copy" onClick={() => copy(nodeSnippet, "node")}>
                          {copiedKey === "node" ? t(`${p}.copied`, "Copied") : "Copy"}
                        </Button>
                      </SpaceBetween>
                    ),
                  },
                  {
                    id: "go",
                    label: t(`${p}.tabGo`, "Go (go-jose)"),
                    content: (
                      <SpaceBetween size="xs">
                        <Textarea value={goSnippet} readOnly rows={14} onChange={() => { /* readonly */ }} />
                        <Button iconName="copy" onClick={() => copy(goSnippet, "go")}>
                          {copiedKey === "go" ? t(`${p}.copied`, "Copied") : "Copy"}
                        </Button>
                      </SpaceBetween>
                    ),
                  },
                ]}
              />
            </FormField>

            <Box variant="small">
              <Link
                external
                href="https://github.com/samsung-sds/ax-on-mastery/blob/main/book/notebooks/day7/agent-subscription-token/04-agent-integration.md"
              >
                {t(`${p}.docsLink`, "Open full integration guide")}
              </Link>
            </Box>
          </>
        )}
      </SpaceBetween>
    </Modal>
  );
}
