import { useState, useContext } from "react";
import { useTranslation } from "react-i18next";
import {
  Modal, FormField, Input, SpaceBetween, Button, Alert, Textarea, Box,
  Select, ExpandableSection, ColumnLayout,
} from "@cloudscape-design/components";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";

interface Props {
  visible: boolean;
  onDismiss: () => void;
  onRegistered: () => void;
}

const AUTH_OPTIONS = [
  { label: "None", value: "none" },
  { label: "API Key", value: "api_key" },
  { label: "Bearer Token", value: "bearer_token" },
  { label: "OAuth2 Client Credentials", value: "oauth2_client_credentials" },
];

const PROTOCOL_OPTIONS = [
  { label: "MCP/1.0", value: "MCP/1.0" },
  { label: "A2A/1.0", value: "A2A/1.0" },
  { label: "REST/HTTP", value: "REST/HTTP" },
];

export default function RegisterExternalModal({ visible, onDismiss, onRegistered }: Props) {
  const { t } = useTranslation();
  const p = "admin.page.agents.register-external";
  const appContext = useContext(AppContext);
  // Required
  const [name, setName] = useState("");
  const [version, setVersion] = useState("1.0.0");
  const [description, setDescription] = useState("");
  const [endpointUrl, setEndpointUrl] = useState("");
  const [protocol, setProtocol] = useState(PROTOCOL_OPTIONS[0]);
  // Optional
  const [healthCheckUrl, setHealthCheckUrl] = useState("");
  const [authMethod, setAuthMethod] = useState(AUTH_OPTIONS[0]);
  const [authHeaderName, setAuthHeaderName] = useState("");
  const [authTokenEndpoint, setAuthTokenEndpoint] = useState("");
  const [skills, setSkills] = useState("");
  const [tags, setTags] = useState("");
  const [inputSchema, setInputSchema] = useState("");
  const [outputSchema, setOutputSchema] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const isValid = name.trim().length > 0 && endpointUrl.trim().startsWith("https://") && description.trim().length > 0;

  const handleRegister = async () => {
    if (!appContext || !isValid) return;
    setLoading(true);
    setError("");
    try {
      const api = new ApiClient(appContext);

      const endpoint: any = {
        url: endpointUrl.trim(),
        protocol: protocol.value,
      };
      if (healthCheckUrl.trim()) endpoint.healthCheck = healthCheckUrl.trim();

      const input: any = {
        name: name.trim(),
        version: version.trim() || "1.0.0",
        description: description.trim(),
        endpoint: JSON.stringify(endpoint),
        owner: JSON.stringify({ team: "self" }),
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      };

      // Authentication
      if (authMethod.value !== "none") {
        const auth: any = { method: authMethod.value };
        if (authHeaderName.trim()) auth.headerName = authHeaderName.trim();
        if (authTokenEndpoint.trim()) auth.tokenEndpoint = authTokenEndpoint.trim();
        input.authentication = JSON.stringify(auth);
      }

      // Skills
      if (skills.trim()) {
        try {
          input.skills = skills.trim();
        } catch { /* ignore parse error */ }
      }

      // Schemas
      if (inputSchema.trim()) {
        try { JSON.parse(inputSchema.trim()); input.inputSchema = inputSchema.trim(); } catch { /* ignore */ }
      }
      if (outputSchema.trim()) {
        try { JSON.parse(outputSchema.trim()); input.outputSchema = outputSchema.trim(); } catch { /* ignore */ }
      }

      await api.agentCatalog.registerCard(input);
      onRegistered();
    } catch (e: any) {
      setError(e.message || "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal visible={visible} onDismiss={onDismiss} size="large"
      header={t(`${p}.header`, "Register External Agent")}
      footer={
        <Box float="right">
          <SpaceBetween direction="horizontal" size="xs">
            <Button onClick={onDismiss}>{t("common.cancel", "Cancel")}</Button>
            <Button variant="primary" loading={loading} disabled={!isValid} onClick={handleRegister}>{t(`${p}.register`, "Register")}</Button>
          </SpaceBetween>
        </Box>
      }>
      <SpaceBetween size="m">
        {error && <Alert type="error">{error}</Alert>}

        <ColumnLayout columns={2}>
          <FormField label={t(`${p}.field.name`, "Agent Name")} constraintText={t(`${p}.required`, "Required")}>
            <Input value={name} onChange={({ detail }) => setName(detail.value)} placeholder="my-external-agent" />
          </FormField>
          <FormField label={t(`${p}.field.version`, "Version")} constraintText={t(`${p}.field.version-hint`, "Semantic versioning (e.g. 1.0.0)")}>
            <Input value={version} onChange={({ detail }) => setVersion(detail.value)} placeholder="1.0.0" />
          </FormField>
        </ColumnLayout>

        <FormField label={t(`${p}.field.description`, "Description")} constraintText={t(`${p}.required`, "Required")}>
          <Textarea value={description} onChange={({ detail }) => setDescription(detail.value)} rows={2}
            placeholder="이 agent가 무엇을 하는지 설명해주세요" />
        </FormField>

        <ColumnLayout columns={2}>
          <FormField label={t(`${p}.field.endpoint-url`, "Endpoint URL")} constraintText={t(`${p}.field.https-required`, "HTTPS required")}>
            <Input value={endpointUrl} onChange={({ detail }) => setEndpointUrl(detail.value)}
              placeholder="https://api.example.com/agent" />
          </FormField>
          <FormField label={t(`${p}.field.protocol`, "Protocol")}>
            <Select selectedOption={protocol} onChange={({ detail }) => setProtocol(detail.selectedOption as any)}
              options={PROTOCOL_OPTIONS} />
          </FormField>
        </ColumnLayout>

        <FormField label={t(`${p}.field.health-check-url`, "Health Check URL")} description={t(`${p}.field.health-check-desc`, "Optional — agent 상태 모니터링에 사용")}>
          <Input value={healthCheckUrl} onChange={({ detail }) => setHealthCheckUrl(detail.value)}
            placeholder="https://api.example.com/health" />
        </FormField>

        <ExpandableSection headerText={t(`${p}.section.auth`, "Authentication")} defaultExpanded={false}>
          <SpaceBetween size="s">
            <FormField label={t(`${p}.field.auth-method`, "Authentication Method")}>
              <Select selectedOption={authMethod} onChange={({ detail }) => setAuthMethod(detail.selectedOption as any)}
                options={AUTH_OPTIONS} />
            </FormField>
            {authMethod.value === "api_key" && (
              <FormField label={t(`${p}.field.header-name`, "Header Name")} description={t(`${p}.field.api-key-header-desc`, "API Key를 전달할 HTTP header 이름")}>
                <Input value={authHeaderName} onChange={({ detail }) => setAuthHeaderName(detail.value)}
                  placeholder="X-API-Key" />
              </FormField>
            )}
            {authMethod.value === "bearer_token" && (
              <FormField label={t(`${p}.field.header-name`, "Header Name")} description={t(`${p}.field.bearer-header-desc`, "기본값: Authorization")}>
                <Input value={authHeaderName} onChange={({ detail }) => setAuthHeaderName(detail.value)}
                  placeholder="Authorization" />
              </FormField>
            )}
            {authMethod.value === "oauth2_client_credentials" && (
              <FormField label={t(`${p}.field.token-endpoint`, "Token Endpoint")} constraintText={t(`${p}.field.oauth2-required`, "Required for OAuth2")}>
                <Input value={authTokenEndpoint} onChange={({ detail }) => setAuthTokenEndpoint(detail.value)}
                  placeholder="https://auth.example.com/oauth/token" />
              </FormField>
            )}
          </SpaceBetween>
        </ExpandableSection>

        <ExpandableSection headerText={t(`${p}.section.advanced`, "Advanced")} defaultExpanded={false}>
          <SpaceBetween size="s">
            <FormField label={t(`${p}.field.skills`, "Skills")} description='JSON array — e.g. [{"id":"search","name":"Search","description":"문서 검색"}]'>
              <Textarea value={skills} onChange={({ detail }) => setSkills(detail.value)} rows={3}
                placeholder='[{"id": "translate", "name": "Translation", "description": "텍스트 번역"}]' />
            </FormField>
            <FormField label={t(`${p}.field.tags`, "Tags")} description={t(`${p}.field.tags-desc`, "Comma separated")}>
              <Input value={tags} onChange={({ detail }) => setTags(detail.value)} placeholder="nlp, translation, external" />
            </FormField>
            <ColumnLayout columns={2}>
              <FormField label={t(`${p}.field.input-schema`, "Input Schema (JSON)")}>
                <Textarea value={inputSchema} onChange={({ detail }) => setInputSchema(detail.value)} rows={3}
                  placeholder='{"type": "object", "properties": {"prompt": {"type": "string"}}}' />
              </FormField>
              <FormField label={t(`${p}.field.output-schema`, "Output Schema (JSON)")}>
                <Textarea value={outputSchema} onChange={({ detail }) => setOutputSchema(detail.value)} rows={3}
                  placeholder='{"type": "object", "properties": {"result": {"type": "string"}}}' />
              </FormField>
            </ColumnLayout>
          </SpaceBetween>
        </ExpandableSection>
      </SpaceBetween>
    </Modal>
  );
}
