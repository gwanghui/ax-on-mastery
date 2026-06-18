import { useState, useRef, useEffect, useCallback, useContext } from "react";
import {
  Container,
  Header,
  SpaceBetween,
  ColumnLayout,
  Box,
  StatusIndicator,
  Button,
  CopyToClipboard,
  FormField,
  Input,
  Modal,
  Textarea,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AgentTeam, AgentTeamStatus, ReceiveMessagesSubscription } from "../../../API";
import { generateClient } from "aws-amplify/api";
import { GraphQLSubscription } from "@aws-amplify/api";
import { sendQuery } from "../../../graphql/mutations";
import { receiveMessages } from "../../../graphql/subscriptions";
import { v4 as uuidv4 } from "uuid";
import TeamFlowDiagram from "./team-flow-diagram";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { useNavigate } from "react-router-dom";

const client = generateClient();

const DEFAULT_SUPERVISOR_PROMPT = `You are a supervisor agent that orchestrates multiple specialist agents.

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
- Keep responses focused and concise`;

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  timestamp: string;
}

interface AgentTeamDetailProps {
  team: AgentTeam;
  onRefresh: () => void;
  onDelete: () => void;
}

export default function AgentTeamDetail({ team, onRefresh, onDelete }: AgentTeamDetailProps) {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const navigate = useNavigate();
  const [invokeMessage, setInvokeMessage] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionId] = useState(() => uuidv4());
  const [invoking, setInvoking] = useState(false);
  const [subscribed, setSubscribed] = useState(false);
  const [showEditPrompt, setShowEditPrompt] = useState(false);
  const [editPromptValue, setEditPromptValue] = useState("");
  const [editPromptLoading, setEditPromptLoading] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const currentResponseRef = useRef("");

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Set up subscription for streaming responses
  useEffect(() => {
    if (team.status !== AgentTeamStatus.READY) return;

    const sub = client.graphql<GraphQLSubscription<ReceiveMessagesSubscription>>({
      query: receiveMessages,
      variables: { sessionId },
      authMode: "userPool",
    }).subscribe({
      next: ({ data }) => {
        const messageData = data?.receiveMessages?.data;
        if (!messageData) return;

        try {
          const response = JSON.parse(messageData);
          if (response.action === "heartbeat") return;

          if (response.action === "final_response" || response.action === "error") {
            const content = response.data?.content || currentResponseRef.current || "No response";
            setMessages((prev) => {
              const updated = [...prev];
              for (let i = updated.length - 1; i >= 0; i--) {
                if (updated[i].role === "assistant") {
                  updated[i] = { role: "assistant", content, timestamp: new Date().toLocaleTimeString() };
                  break;
                }
              }
              return updated;
            });
            currentResponseRef.current = "";
            setInvoking(false);
          } else if (response.action === "llm_new_token" && response.data?.token?.value) {
            // Streaming token from LLM
            currentResponseRef.current += response.data.token.value;
            setMessages((prev) => {
              const updated = [...prev];
              for (let i = updated.length - 1; i >= 0; i--) {
                if (updated[i].role === "assistant") {
                  updated[i] = { ...updated[i], content: currentResponseRef.current };
                  break;
                }
              }
              return updated;
            });
          } else if (response.action === "thinking_step" && response.data?.content) {
            // Thinking step - show as intermediate status only if no real content yet
            if (!currentResponseRef.current) {
              setMessages((prev) => {
                const updated = [...prev];
                for (let i = updated.length - 1; i >= 0; i--) {
                  if (updated[i].role === "assistant") {
                    updated[i] = { ...updated[i], content: response.data.content };
                    break;
                  }
              }
              return updated;
            });
            }
          } else if (response.action === "agent_tool_use") {
            // Agent tool use - show which specialist agent is being called
            const toolName = response.data?.tool || "unknown";
            const toolStatus = response.data?.status || "start";
            const statusIcon = toolStatus === "start" ? "⏳" : "✅";
            const statusText = toolStatus === "start" ? "호출 중..." : "완료";
            setMessages((prev) => {
              const updated = [...prev];
              for (let i = updated.length - 1; i >= 0; i--) {
                if (updated[i].role === "assistant") {
                  const existing = updated[i].content || "";
                  // Only show tool status if no real content yet
                  if (!existing || existing.startsWith("🤖")) {
                    updated[i] = { ...updated[i], content: `🤖 ${statusIcon} ${toolName} ${statusText}` };
                  }
                  break;
                }
              }
              return updated;
            });
          }
        } catch (e) {
          console.error("Failed to parse message", e);
        }
      },
      error: (error) => console.warn("Subscription error", error),
    });

    setSubscribed(true);

    // Send heartbeat
    client.graphql({
      query: sendQuery,
      variables: {
        data: JSON.stringify({
          action: "heartbeat",
          modelInterface: "langchain",
          data: { sessionId },
        }),
      },
    }).catch(() => {});

    return () => {
      sub.unsubscribe();
      setSubscribed(false);
    };
  }, [sessionId, team.status]);

  const handleInvoke = useCallback(async () => {
    if (!invokeMessage.trim() || invoking) return;
    const userMsg = invokeMessage.trim();
    setInvokeMessage("");
    setMessages((prev) => [
      ...prev,
      { role: "user", content: userMsg, timestamp: new Date().toLocaleTimeString() },
      { role: "assistant", content: "...", timestamp: new Date().toLocaleTimeString() },
    ]);
    currentResponseRef.current = "";
    setInvoking(true);

    try {
      // Parse supervisor model ID (format: "provider.modelName") for the payload
      const supervisorModelId = (team as any).supervisorModelId || "";
      const specialistModelId = (team as any).specialistModelId || "";
      let modelName, provider;
      if (supervisorModelId && supervisorModelId.includes(".")) {
        const dotIndex = supervisorModelId.indexOf(".");
        provider = supervisorModelId.substring(0, dotIndex);
        modelName = supervisorModelId.substring(dotIndex + 1);
      }

      await client.graphql({
        query: sendQuery,
        variables: {
          data: JSON.stringify({
            action: "run",
            modelInterface: "agent",
            data: {
              mode: "chain",
              text: userMsg,
              agentRuntimeArns: team.agentArns,
              supervisorRuntimeArn: team.supervisorRuntimeArn,
              specialistModelId: specialistModelId || undefined,
              sessionId,
              workspaceId: (team as any).workspaceId || undefined,
              modelName,
              provider,
              documents: [],
              images: [],
              videos: [],
              modelKwargs: { streaming: true, maxTokens: 4096, temperature: 0.1, topP: 0.9 },
            },
          }),
        },
      });
    } catch (err: any) {
      setMessages((prev) => {
        const updated = [...prev];
        if (updated.length > 0 && updated[updated.length - 1].role === "assistant") {
          updated[updated.length - 1] = { role: "assistant", content: `Error: ${err.message || "Unknown error"}`, timestamp: new Date().toLocaleTimeString() };
        }
        return updated;
      });
      setInvoking(false);
    }
  }, [invokeMessage, invoking, team, sessionId]);

  const handleNewConversation = () => {
    setMessages([]);
    currentResponseRef.current = "";
  };

  const handleEditPrompt = async () => {
    if (!appContext) return;
    setEditPromptLoading(true);
    try {
      const apiClient = new ApiClient(appContext);
      await apiClient.agentTeams.updatePrompt(team.teamId, editPromptValue);
      setShowEditPrompt(false);
      onRefresh();
    } catch (err: any) {
      console.error("Failed to update prompt", err);
    } finally {
      setEditPromptLoading(false);
    }
  };

  const handleKeyDown = (e: any) => {
    if (e.detail.key === "Enter" && !invoking && invokeMessage.trim()) {
      handleInvoke();
    }
  };

  return (
    <>
    <SpaceBetween size="l">
      <Container header={<Header variant="h2" actions={
        <SpaceBetween direction="horizontal" size="xs">
          <Button iconName="arrow-left" onClick={() => navigate("/agents")}>{t("admin.page.agents.teams.detail.back")}</Button>
          <Button iconName="refresh" onClick={onRefresh} />
          <Button onClick={onDelete}>{t("admin.page.agents.teams.button.delete")}</Button>
        </SpaceBetween>
      }>{team.teamName}</Header>}>
        <ColumnLayout columns={3} variant="text-grid">
          <div><Box variant="awsui-key-label">{t("admin.page.agents.teams.detail.team-id")}</Box><div>{team.teamId}</div></div>
          <div><Box variant="awsui-key-label">{t("admin.page.agents.teams.detail.status")}</Box><div>
            {team.status === AgentTeamStatus.READY && <StatusIndicator type="success">{t("admin.page.agents.teams.status.ready")}</StatusIndicator>}
            {team.status === AgentTeamStatus.CREATING && <StatusIndicator type="in-progress">{t("admin.page.agents.teams.status.creating")}</StatusIndicator>}
            {team.status === AgentTeamStatus.FAILED && <StatusIndicator type="error">{t("admin.page.agents.teams.status.failed")}</StatusIndicator>}
          </div></div>
          <div><Box variant="awsui-key-label">{t("admin.page.agents.teams.detail.creator", "생성자")}</Box><div>{(team as any).userEmail || team.userId || "-"}</div></div>
          <div><Box variant="awsui-key-label">{t("admin.page.agents.teams.detail.created")}</Box><div>{team.createdAt ? new Date(team.createdAt).toLocaleString() : "-"}</div></div>
          <div><Box variant="awsui-key-label">{t("admin.page.agents.teams.detail.last-accessed")}</Box><div>{team.lastAccessedAt ? new Date(team.lastAccessedAt).toLocaleString() : "-"}</div></div>
          <div><Box variant="awsui-key-label">{t("admin.page.agents.teams.detail.invocations")}</Box><div>{team.invocationCount ?? 0}</div></div>
          <div><Box variant="awsui-key-label">{t("admin.page.agents.teams.detail.errors")}</Box><div>{team.errorCount ?? 0}</div></div>
          <div><Box variant="awsui-key-label">{t("admin.page.agents.teams.detail.supervisor-model")}</Box><div>{(team as any).supervisorModelId || t("admin.page.agents.teams.detail.default")}</div></div>
          <div><Box variant="awsui-key-label">{t("admin.page.agents.teams.detail.specialist-model")}</Box><div>{
            (team as any).specialistModelId === "agent_default" ? t("admin.page.agents.teams.detail.agent-default") :
            (team as any).specialistModelId || t("admin.page.agents.teams.detail.same-as-supervisor")
          }</div></div>
          <div><Box variant="awsui-key-label">Gateway ID</Box><div>{(team as any).gatewayId || "-"}</div></div>
          <div><Box variant="awsui-key-label">Gateway URL</Box><div style={{ wordBreak: "break-all", fontSize: "12px" }}>{(team as any).gatewayUrl || "-"}</div></div>
        </ColumnLayout>
      </Container>

      {team.supervisorRuntimeArn && (
        <Container header={<Header variant="h2" actions={
          <Button onClick={() => {
            setEditPromptValue((team as any).systemPrompt || DEFAULT_SUPERVISOR_PROMPT);
            setShowEditPrompt(true);
          }}>{t("admin.page.agents.teams.detail.edit-prompt")}</Button>
        }>{t("admin.page.agents.teams.detail.supervisor-agent")}</Header>}>
          <FormField label={t("admin.page.agents.teams.detail.runtime-arn")}>
            <CopyToClipboard
              copyButtonAriaLabel="Copy ARN"
              copyErrorText="Copy failed"
              copySuccessText="Copied"
              textToCopy={team.supervisorRuntimeArn}
              variant="inline"
            />
          </FormField>
        </Container>
      )}

      <Container header={<Header variant="h2">{t("admin.page.agents.teams.detail.team-structure")}</Header>}>
        <TeamFlowDiagram team={team} />
      </Container>

      <Container header={<Header variant="h2">{t("admin.page.agents.teams.detail.member-agents")}</Header>}>
        <SpaceBetween size="xs">
          {team.agentArns?.map((arn, i) => (
            <div key={i}>{arn}</div>
          ))}
        </SpaceBetween>
      </Container>

      {team.status === AgentTeamStatus.READY && (
        <Container header={<Header variant="h2" actions={
          <SpaceBetween direction="horizontal" size="xs">
            {subscribed && <Box variant="small" color="text-status-success">● {t("admin.page.agents.teams.detail.connected")}</Box>}
            <Button onClick={handleNewConversation} iconName="add-plus">{t("admin.page.agents.teams.detail.new-conversation")}</Button>
          </SpaceBetween>
        }>{t("admin.page.agents.teams.detail.test-invocation")}</Header>}>
          <SpaceBetween size="m">
            <div style={{ maxHeight: "400px", overflowY: "auto", border: "1px solid #e9ebed", borderRadius: "8px", padding: "12px" }}>
              {messages.length === 0 && (
                <Box textAlign="center" color="text-status-inactive" padding="l">
                  {t("admin.page.agents.teams.detail.start-conversation")}
                </Box>
              )}
              {messages.map((msg, i) => (
                <div key={i} style={{
                  marginBottom: "12px",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: msg.role === "user" ? "flex-end" : "flex-start",
                }}>
                  <Box variant="small" color="text-status-inactive">{msg.role === "user" ? t("admin.page.agents.teams.detail.you") : t("admin.page.agents.teams.detail.agent-team")} · {msg.timestamp}</Box>
                  <div style={{
                    background: msg.role === "user" ? "#0972d3" : "#f2f3f3",
                    color: msg.role === "user" ? "white" : "inherit",
                    padding: "8px 12px",
                    borderRadius: "8px",
                    maxWidth: "80%",
                    whiteSpace: "pre-wrap",
                    wordBreak: "break-word",
                  }}>
                    {msg.content === "..." ? (
                      <StatusIndicator type="loading">{t("admin.page.agents.teams.detail.processing")}</StatusIndicator>
                    ) : msg.role === "assistant" ? (
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                    ) : msg.content}
                  </div>
                </div>
              ))}
              <div ref={chatEndRef} />
            </div>
            <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
              <div style={{ flex: 1 }}>
                <Input
                  value={invokeMessage}
                  onChange={({ detail }) => setInvokeMessage(detail.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={t("admin.page.agents.teams.detail.enter-message")}
                  disabled={invoking}
                />
              </div>
              <Button variant="primary" onClick={handleInvoke} loading={invoking} disabled={!invokeMessage.trim()}>
                {t("admin.page.agents.teams.detail.send")}
              </Button>
            </div>
          </SpaceBetween>
        </Container>
      )}
    </SpaceBetween>

      {/* Edit System Prompt Modal */}
      <Modal
        visible={showEditPrompt}
        onDismiss={() => setShowEditPrompt(false)}
        header={t("admin.page.agents.teams.detail.edit-prompt-header")}
        footer={
          <Box float="right">
            <SpaceBetween direction="horizontal" size="xs">
              <Button onClick={() => setShowEditPrompt(false)}>{t("admin.page.agents.teams.button.cancel")}</Button>
              <Button variant="primary" onClick={handleEditPrompt} loading={editPromptLoading}>
                {t("admin.page.agents.teams.detail.update-redeploy")}
              </Button>
            </SpaceBetween>
          </Box>
        }
      >
        <SpaceBetween size="m">
          <FormField
            label={t("admin.page.agents.teams.detail.system-prompt")}
            description={t("admin.page.agents.teams.detail.edit-prompt-desc")}
          >
            <Textarea
              value={editPromptValue}
              onChange={({ detail }) => setEditPromptValue(detail.value)}
              rows={12}
            />
          </FormField>
          <Button
            variant="link"
            onClick={() => setEditPromptValue(DEFAULT_SUPERVISOR_PROMPT)}
          >
            {t("admin.page.agents.teams.detail.reset-default")}
          </Button>
        </SpaceBetween>
      </Modal>
    </>
  );
}
