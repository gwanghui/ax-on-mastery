import { useContext, useEffect, useState } from "react";
import {
  Modal,
  FormField,
  Input,
  Multiselect,
  Select,
  SpaceBetween,
  Button,
  Alert,
  Textarea,
  ExpandableSection,
  Box,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { getCurrentUser } from "aws-amplify/auth";
import { ApiClient } from "../../../common/api-client/api-client";
import { AppContext } from "../../../common/app-context";

interface CreateTeamModalProps {
  visible: boolean;
  onDismiss: () => void;
  onCreated: () => void;
}

export default function CreateTeamModal({ visible, onDismiss, onCreated }: CreateTeamModalProps) {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const apiClient = appContext ? new ApiClient(appContext) : null;

  const [teamName, setTeamName] = useState("");
  const [teamDescription, setTeamDescription] = useState("");
  const [selectedAgents, setSelectedAgents] = useState<any[]>([]);
  const [supervisorModel, setSupervisorModel] = useState<any>(null);
  const [specialistModel, setSpecialistModel] = useState<any>(null);
  const [systemPrompt, setSystemPrompt] = useState("");
  const [agents, setAgents] = useState<any[]>([]);
  const [teams, setTeams] = useState<any[]>([]);
  const [models, setModels] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const loadData = async () => {
      if (!apiClient) return;
      try {
        const user = await getCurrentUser();
        const currentUserId = user?.userId || "";

        const [agentsResult, modelsResult, teamsResult, subsResult] = await Promise.all([
          apiClient.agents.getAgents(),
          apiClient.models.getModels(),
          apiClient.agentTeams.listTeams(),
          apiClient.agentCatalog.listMySubscriptions().catch(() => []),
        ]);

        // 내가 소유한 agent (userId 일치)
        const allAgents = agentsResult.data?.listAgents || [];
        const myAgents = allAgents.filter((a: any) => !a.isSystemAgent && a.userId === currentUserId);

        // 구독 승인된 agent의 이름 목록 (ACTIVE만)
        const subscribedNames = new Set(
          (subsResult as any[]).filter((s: any) => s.status === "ACTIVE").map((s: any) => s.agentName)
        );

        // 구독된 agent 중 내가 소유하지 않은 것도 포함
        const subscribedAgents = allAgents.filter((a: any) =>
          !a.isSystemAgent && a.userId !== currentUserId && subscribedNames.has(a.agentName)
        );

        // 구독한 외부 agent (AgentsTable에 없는 것) — catalog: prefix로 구분
        const agentTableNames = new Set(allAgents.map((a: any) => (a.agentName || "").toLowerCase()));
        const externalSubs = (subsResult as any[])
          .filter((s: any) => s.status === "ACTIVE" && !agentTableNames.has((s.agentName || "").toLowerCase()))
          .map((s: any) => ({
            agentId: `catalog:${s.agentCardId}`,
            agentName: s.agentName || s.agentCardId.substring(0, 12),
            description: (s as any).agentDescription || "External Agent",
            deploymentType: (s as any).agentDeploymentType || "external",
          }));

        setAgents([...myAgents, ...subscribedAgents, ...externalSubs]);
        setTeams(teamsResult.filter((t: any) => t.status === "READY"));
        const allModels = modelsResult.data?.listModels || [];
        setModels(allModels.filter((m: any) => m.streaming));
      } catch (e) {
        console.error("Failed to load data", e);
        // 에러 시에도 빈 배열로 초기화하여 UI가 멈추지 않도록
        setAgents([]);
        setTeams([]);
        setModels([]);
      }
    };
    if (visible) loadData();
  }, [visible]);

  const handleCreate = async () => {
    if (!apiClient) return;
    setLoading(true);
    setError("");
    try {
      await apiClient.agentTeams.createTeam({
        teamName,
        description: teamDescription.trim() || undefined,
        agentIds: selectedAgents.map((a) => a.value),
        supervisorModelId: supervisorModel?.value || undefined,
        specialistModelId: specialistModel?.value || undefined,
        systemPrompt: systemPrompt.trim() || undefined,
      });
      onCreated();
    } catch (e: any) {
      setError(e.message || "Failed to create team");
    } finally {
      setLoading(false);
    }
  };

  const isValid = teamName.trim().length > 0 && selectedAgents.length >= 2 && selectedAgents.length <= 10;

  return (
    <Modal
      visible={visible}
      onDismiss={onDismiss}
      header={t("admin.page.agents.teams.create-modal.header")}
      footer={
        <SpaceBetween direction="horizontal" size="xs">
          <Button onClick={onDismiss}>{t("admin.page.agents.teams.button.cancel")}</Button>
          <Button variant="primary" onClick={handleCreate} loading={loading} disabled={!isValid}>
            {t("admin.page.agents.teams.button.create")}
          </Button>
        </SpaceBetween>
      }
    >
      <SpaceBetween size="l">
        {error && <Alert type="error">{error}</Alert>}
        <FormField label={t("admin.page.agents.teams.create-modal.team-name")}>
          <Input value={teamName} onChange={({ detail }) => setTeamName(detail.value)} />
        </FormField>
        <FormField label={t("admin.page.agents.teams.create-modal.description", "Description")}
          description={t("admin.page.agents.teams.create-modal.description-info", "이 team이 무엇을 하는지 설명해주세요. 다른 사용자가 카탈로그에서 이 team을 발견할 때 표시됩니다.")}>
          <Input value={teamDescription} onChange={({ detail }) => setTeamDescription(detail.value)}
            placeholder={t("admin.page.agents.teams.create-modal.description-placeholder", "예: 문서 분석 + 번역을 수행하는 멀티 에이전트 팀")} />
        </FormField>
        <FormField
          label={t("admin.page.agents.teams.create-modal.select-agents")}
          description={t("admin.page.agents.teams.create-modal.info")}
        >
          <Multiselect
            selectedOptions={selectedAgents}
            onChange={({ detail }) => setSelectedAgents([...detail.selectedOptions])}
            options={[
              ...agents.map((a) => {
                const dt = a.deploymentType || "";
                const icon = dt === "external" ? "🌐" : "🤖";
                const desc = dt === "external" ? "External" : "Agent";
                return { label: `${icon} ${a.agentName}`, value: a.agentId, description: desc };
              }),
              ...teams.map((tm: any) => ({ label: `👥 ${tm.teamName}`, value: `team:${tm.teamId}`, description: t("admin.page.agents.teams.detail.agent-team", "Agent Team") })),
            ]}
            placeholder={t("admin.page.agents.teams.create-modal.select-agents")}
          />
        </FormField>
        <FormField
          label={t("admin.page.agents.teams.create-modal.supervisor-model")}
          description={t("admin.page.agents.teams.create-modal.supervisor-model-info")}
        >
          <Select
            selectedOption={supervisorModel}
            onChange={({ detail }) => setSupervisorModel(detail.selectedOption)}
            options={[
              { label: "Default", value: "" },
              ...models.map((m: any) => ({ label: `${m.provider} - ${m.name}`, value: `${m.provider}.${m.name}` })),
            ]}
            placeholder="Default"
          />
        </FormField>
        <FormField
          label={t("admin.page.agents.teams.create-modal.specialist-model")}
          description={t("admin.page.agents.teams.create-modal.specialist-model-info")}
        >
          <Select
            selectedOption={specialistModel}
            onChange={({ detail }) => setSpecialistModel(detail.selectedOption)}
            options={[
              { label: t("admin.page.agents.teams.detail.same-as-supervisor", "Same as Supervisor"), value: "" },
              { label: t("admin.page.agents.teams.detail.agent-default", "Agent Default (each agent's own model)"), value: "agent_default" },
              ...models.map((m: any) => ({ label: `${m.provider} - ${m.name}`, value: `${m.provider}.${m.name}` })),
            ]}
            placeholder={t("admin.page.agents.teams.detail.same-as-supervisor", "Same as Supervisor")}
          />
        </FormField>
        <FormField
          label={t("admin.page.agents.teams.create-modal.system-prompt", "Supervisor System Prompt")}
          description={t("admin.page.agents.teams.create-modal.system-prompt-info", "커스텀 시스템 프롬프트를 입력하세요. 비워두면 기본 프롬프트가 사용됩니다.")}
        >
          <Textarea
            value={systemPrompt}
            onChange={({ detail }) => setSystemPrompt(detail.value)}
            placeholder={t("admin.page.agents.teams.create-modal.system-prompt-placeholder", "기본 Supervisor 프롬프트가 사용됩니다. 커스텀 프롬프트를 입력하려면 여기에 작성하세요.")}
            rows={4}
          />
          <ExpandableSection headerText={t("admin.page.agents.teams.create-modal.default-prompt-header", "기본 프롬프트 보기")}>
            <Box variant="code">
              <pre style={{ whiteSpace: "pre-wrap", fontSize: "12px", margin: 0 }}>
{`You are a supervisor agent that orchestrates multiple specialist agents.

## Workflow
When a user asks a question:
1. Plan: Briefly tell the user which specialist agent(s) you will consult and why
2. Execute: Call the appropriate agent tool(s). Call multiple agents in parallel when possible.
3. Validate: Check each specialist's response for quality and relevance
4. Synthesize: Combine validated results into a coherent, concise response

## Response Optimization
- Extract only the KEY FINDINGS from each specialist's response
- Do NOT repeat the specialist's full output verbatim
- Summarize lengthy responses into actionable insights

## Output Guidelines
- Be conversational and helpful while remaining analytical
- Briefly mention which agents you consulted and why
- Format responses with Markdown for readability
- Keep responses focused and concise`}
              </pre>
            </Box>
          </ExpandableSection>
        </FormField>
      </SpaceBetween>
    </Modal>
  );
}
