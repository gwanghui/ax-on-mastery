import React, { useState, useEffect, useContext } from 'react';
import {
  Checkbox,
  SpaceBetween,
  Badge,
  StatusIndicator,
  Alert,
  Container,
  Header,
} from '@cloudscape-design/components';
import { useTranslation } from 'react-i18next';
import { AppContext } from '../common/app-context';
import { ApiClient } from '../common/api-client/api-client';
import { Agent, AgentDeploymentStatus } from '../API';

interface AgentSelectorProps {
  onSelectionChange: (agentIds: string[]) => void;
}

export const AgentSelector: React.FC<AgentSelectorProps> = ({ onSelectionChange }) => {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [selectedAgents, setSelectedAgents] = useState<string[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | undefined>(undefined);

  // Early return if no app context
  if (!appContext) {
    return null;
  }

  useEffect(() => {

    const fetchAgents = async () => {
      setLoading(true);
      setError(undefined);

      try {
        const apiClient = new ApiClient(appContext);
        const result = await apiClient.agents.getAgents();

        if (result.data?.listAgents) {
          // Filter to only show ACTIVE agents (check deploymentStatus, not status)
          const activeAgents = result.data.listAgents.filter(
            (agent): agent is Agent => 
              agent !== null && 
              agent.deploymentStatus === AgentDeploymentStatus.ACTIVE
          );
          setAgents(activeAgents);
        }
      } catch (err) {
        console.error('Error fetching agents:', err);
        setError('Failed to load agents. Please try again.');
      } finally {
        setLoading(false);
      }
    };

    fetchAgents();
  }, [appContext]);

  const handleToggle = (agentId: string) => {
    const newSelection = selectedAgents.includes(agentId)
      ? selectedAgents.filter(id => id !== agentId)
      : [...selectedAgents, agentId];

    setSelectedAgents(newSelection);
    onSelectionChange(newSelection);
  };

  if (loading) {
    return (
      <Container>
        <StatusIndicator type="loading">Loading agents...</StatusIndicator>
      </Container>
    );
  }

  if (error) {
    return (
      <Container>
        <Alert type="error" header="Error loading agents">
          {error}
        </Alert>
      </Container>
    );
  }

  if (agents.length === 0) {
    return (
      <Container>
        <Alert type="info" header="No agents available">
          No active agents found. Please deploy an agent first.
        </Alert>
      </Container>
    );
  }

  return (
    <Container
      header={
        <Header
          variant="h2"
          actions={
            selectedAgents.length > 1 && (
              <Badge color="blue">{t("chatbot.chat.multi-agent.mode")}</Badge>
            )
          }
        >
          {t("chatbot.chat.multi-agent.select-agents")}
        </Header>
      }
    >
      <SpaceBetween size="l">
        {agents.map(agent => (
          <Checkbox
            key={agent.agentId}
            checked={selectedAgents.includes(agent.agentId || '')}
            onChange={() => handleToggle(agent.agentId || '')}
          >
            <SpaceBetween direction="horizontal" size="xs">
              <span>{agent.agentName || t("chatbot.chat.multi-agent.unnamed-agent")}</span>
              <Badge color={agent.status === AgentDeploymentStatus.ACTIVE ? 'green' : 'grey'}>
                {agent.status}
              </Badge>
            </SpaceBetween>
          </Checkbox>
        ))}

        {selectedAgents.length > 3 && (
          <Alert type="warning" header={t("chatbot.chat.multi-agent.performance-notice")}>
            {t("chatbot.chat.multi-agent.performance-warning-agents", { count: selectedAgents.length })}
          </Alert>
        )}
      </SpaceBetween>
    </Container>
  );
};
