import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { userEvent } from '@testing-library/user-event';
import { BrowserRouter } from 'react-router-dom';
import Playground from './playground';
import { AppContext } from '../../../common/app-context';
import { Agent, AgentDeploymentStatus } from '../../../API';

// Mock the Chat component
vi.mock('../../../components/chatbot/chat', () => ({
  default: ({ agentIds }: { agentIds: string[] }) => (
    <div data-testid="chat-component" data-agent-ids={JSON.stringify(agentIds)}>
      Chat Component
    </div>
  ),
}));

// Mock the BaseAppLayout component
vi.mock('../../../components/base-app-layout', () => ({
  default: ({ content }: { content: React.ReactNode }) => (
    <div data-testid="base-app-layout">{content}</div>
  ),
}));

// Mock the ApiClient
const mockGetAgents = vi.fn();
vi.mock('../../../common/api-client/api-client', () => ({
  ApiClient: vi.fn().mockImplementation(() => ({
    agents: {
      getAgents: mockGetAgents,
    },
  })),
}));

// Mock react-i18next
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => key,
  }),
  Trans: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

describe('Playground', () => {
  const mockAppContext = {
    aws_project_region: 'us-east-1',
    aws_user_pools_id: 'us-east-1_test',
    aws_user_pools_web_client_id: 'test-client-id',
    config: {
      rag_enabled: false,
      cross_encoders_enabled: false,
      sagemaker_embeddings_enabled: false,
      api_endpoint: 'https://test.example.com/api',
      websocket_endpoint: 'wss://test.example.com/socket',
      default_embeddings_model: 'test-model',
      default_cross_encoder_model: 'test-cross-encoder',
      privateWebsite: false,
    },
  };

  const mockAgents: Agent[] = [
    {
      __typename: 'Agent',
      agentId: 'agent-1',
      agentName: 'Test Agent 1',
      status: AgentDeploymentStatus.ACTIVE,
      createdAt: '2024-01-01',
      updatedAt: '2024-01-01',
    },
    {
      __typename: 'Agent',
      agentId: 'agent-2',
      agentName: 'Test Agent 2',
      status: AgentDeploymentStatus.ACTIVE,
      createdAt: '2024-01-01',
      updatedAt: '2024-01-01',
    },
    {
      __typename: 'Agent',
      agentId: 'agent-3',
      agentName: 'Test Agent 3',
      status: AgentDeploymentStatus.ACTIVE,
      createdAt: '2024-01-01',
      updatedAt: '2024-01-01',
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    mockGetAgents.mockResolvedValue({
      data: {
        listAgents: mockAgents,
      },
    });
  });

  const renderPlayground = () => {
    return render(
      <BrowserRouter>
        <AppContext.Provider value={mockAppContext as any}>
          <Playground />
        </AppContext.Provider>
      </BrowserRouter>
    );
  };

  describe('AgentSelector rendering', () => {
    it('should render the AgentSelector component', async () => {
      renderPlayground();

      await waitFor(() => {
        expect(screen.getByText('Select Agent(s)')).toBeInTheDocument();
      });
    });

    it('should render all active agents as checkboxes', async () => {
      renderPlayground();

      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
        expect(screen.getByText('Test Agent 2')).toBeInTheDocument();
        expect(screen.getByText('Test Agent 3')).toBeInTheDocument();
      });
    });
  });

  describe('Single agent selection', () => {
    it('should update state when a single agent is selected', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Find and click the first agent checkbox
      const checkbox = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      await user.click(checkbox);

      // Verify checkbox is checked
      expect(checkbox).toBeChecked();
    });

    it('should pass the selected agent ID to Chat component', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Select the first agent
      const checkbox = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      await user.click(checkbox);

      // Verify Chat component receives the correct agentIds
      const chatComponent = screen.getByTestId('chat-component');
      const agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-1']);
    });

    it('should NOT display multi-agent badge with single selection', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Select only one agent
      const checkbox = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      await user.click(checkbox);

      // Verify multi-agent badge is NOT present
      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
    });

    it('should allow deselecting an agent', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Select an agent
      const checkbox = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      await user.click(checkbox);
      expect(checkbox).toBeChecked();

      // Deselect the agent
      await user.click(checkbox);
      expect(checkbox).not.toBeChecked();

      // Verify Chat component receives empty array
      const chatComponent = screen.getByTestId('chat-component');
      const agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual([]);
    });

    it('should switch between different single agents', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Select first agent
      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      await user.click(checkbox1);

      let chatComponent = screen.getByTestId('chat-component');
      let agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-1']);

      // Select second agent (both will be selected)
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });
      await user.click(checkbox2);

      chatComponent = screen.getByTestId('chat-component');
      agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-1', 'agent-2']);

      // Deselect first agent (only second remains)
      await user.click(checkbox1);

      chatComponent = screen.getByTestId('chat-component');
      agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-2']);
    });
  });

  describe('Chat component integration', () => {
    it('should render Chat component', async () => {
      renderPlayground();

      await waitFor(() => {
        expect(screen.getByTestId('chat-component')).toBeInTheDocument();
      });
    });

    it('should pass empty array to Chat component initially', async () => {
      renderPlayground();

      await waitFor(() => {
        const chatComponent = screen.getByTestId('chat-component');
        const agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
        expect(agentIds).toEqual([]);
      });
    });

    it('should update Chat component when agent selection changes', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Initially empty
      let chatComponent = screen.getByTestId('chat-component');
      let agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual([]);

      // Select an agent
      const checkbox = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      await user.click(checkbox);

      // Should update
      chatComponent = screen.getByTestId('chat-component');
      agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-1']);
    });
  });

  describe('Error handling', () => {
    it('should handle API errors gracefully', async () => {
      mockGetAgents.mockRejectedValue(new Error('API Error'));
      renderPlayground();

      await waitFor(() => {
        expect(screen.getByText('Failed to load agents. Please try again.')).toBeInTheDocument();
      });
    });

    it('should show info message when no agents are available', async () => {
      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: [],
        },
      });
      renderPlayground();

      await waitFor(() => {
        expect(screen.getByText('No active agents found. Please deploy an agent first.')).toBeInTheDocument();
      });
    });
  });

  describe('Loading states', () => {
    it('should show loading indicator while fetching agents', async () => {
      // Create a promise that we can control
      let resolvePromise: (value: any) => void;
      const promise = new Promise((resolve) => {
        resolvePromise = resolve;
      });
      mockGetAgents.mockReturnValue(promise);

      renderPlayground();

      // Should show loading state
      expect(screen.getByText('Loading agents...')).toBeInTheDocument();

      // Resolve the promise
      resolvePromise!({
        data: {
          listAgents: mockAgents,
        },
      });

      // Wait for loading to complete
      await waitFor(() => {
        expect(screen.queryByText('Loading agents...')).not.toBeInTheDocument();
      });
    });
  });

  describe('Multiple agent selection', () => {
    it('should update state when multiple agents are selected', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Select first agent
      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      await user.click(checkbox1);
      expect(checkbox1).toBeChecked();

      // Select second agent
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });
      await user.click(checkbox2);
      expect(checkbox2).toBeChecked();

      // Both checkboxes should be checked
      expect(checkbox1).toBeChecked();
      expect(checkbox2).toBeChecked();
    });

    it('should pass all selected agent IDs to Chat component', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Select multiple agents
      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });
      const checkbox3 = screen.getByRole('checkbox', { name: /Test Agent 3/i });

      await user.click(checkbox1);
      await user.click(checkbox2);
      await user.click(checkbox3);

      // Verify Chat component receives all selected agent IDs
      const chatComponent = screen.getByTestId('chat-component');
      const agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-1', 'agent-2', 'agent-3']);
    });

    it('should display multi-agent badge when multiple agents are selected', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Initially no badge
      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();

      // Select first agent - still no badge
      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      await user.click(checkbox1);
      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();

      // Select second agent - badge should appear
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });
      await user.click(checkbox2);
      expect(screen.getByText('Multi-Agent Mode')).toBeInTheDocument();
    });

    it('should hide multi-agent badge when deselecting down to one agent', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Select two agents
      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });
      await user.click(checkbox1);
      await user.click(checkbox2);

      // Badge should be visible
      expect(screen.getByText('Multi-Agent Mode')).toBeInTheDocument();

      // Deselect one agent
      await user.click(checkbox2);

      // Badge should disappear
      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
    });

    it('should show warning when more than 3 agents are selected', async () => {
      const user = userEvent.setup();
      
      // Add a fourth agent for this test
      const fourAgents = [
        ...mockAgents,
        {
          __typename: 'Agent' as const,
          agentId: 'agent-4',
          agentName: 'Test Agent 4',
          status: AgentDeploymentStatus.ACTIVE,
          createdAt: '2024-01-01',
          updatedAt: '2024-01-01',
        },
      ];
      
      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: fourAgents,
        },
      });

      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 4')).toBeInTheDocument();
      });

      // Initially no warning
      expect(screen.queryByText(/may increase response time/i)).not.toBeInTheDocument();

      // Select 3 agents - still no warning
      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });
      const checkbox3 = screen.getByRole('checkbox', { name: /Test Agent 3/i });
      
      await user.click(checkbox1);
      await user.click(checkbox2);
      await user.click(checkbox3);
      
      expect(screen.queryByText(/may increase response time/i)).not.toBeInTheDocument();

      // Select 4th agent - warning should appear
      const checkbox4 = screen.getByRole('checkbox', { name: /Test Agent 4/i });
      await user.click(checkbox4);

      expect(screen.getByText(/Using 4 agents may increase response time/i)).toBeInTheDocument();
    });

    it('should hide warning when deselecting down to 3 or fewer agents', async () => {
      const user = userEvent.setup();
      
      // Add a fourth agent for this test
      const fourAgents = [
        ...mockAgents,
        {
          __typename: 'Agent' as const,
          agentId: 'agent-4',
          agentName: 'Test Agent 4',
          status: AgentDeploymentStatus.ACTIVE,
          createdAt: '2024-01-01',
          updatedAt: '2024-01-01',
        },
      ];
      
      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: fourAgents,
        },
      });

      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 4')).toBeInTheDocument();
      });

      // Select all 4 agents
      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });
      const checkbox3 = screen.getByRole('checkbox', { name: /Test Agent 3/i });
      const checkbox4 = screen.getByRole('checkbox', { name: /Test Agent 4/i });
      
      await user.click(checkbox1);
      await user.click(checkbox2);
      await user.click(checkbox3);
      await user.click(checkbox4);

      // Warning should be visible
      expect(screen.getByText(/Using 4 agents may increase response time/i)).toBeInTheDocument();

      // Deselect one agent
      await user.click(checkbox4);

      // Warning should disappear
      expect(screen.queryByText(/may increase response time/i)).not.toBeInTheDocument();
    });

    it('should allow deselecting agents in multi-agent mode', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Select three agents
      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });
      const checkbox3 = screen.getByRole('checkbox', { name: /Test Agent 3/i });

      await user.click(checkbox1);
      await user.click(checkbox2);
      await user.click(checkbox3);

      // Verify all are selected
      let chatComponent = screen.getByTestId('chat-component');
      let agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-1', 'agent-2', 'agent-3']);

      // Deselect middle agent
      await user.click(checkbox2);

      // Verify only two remain
      chatComponent = screen.getByTestId('chat-component');
      agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-1', 'agent-3']);
      expect(checkbox2).not.toBeChecked();
    });

    it('should maintain selection order when selecting multiple agents', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      // Select agents in specific order: 3, 1, 2
      const checkbox3 = screen.getByRole('checkbox', { name: /Test Agent 3/i });
      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });

      await user.click(checkbox3);
      await user.click(checkbox1);
      await user.click(checkbox2);

      // Verify selection order is maintained
      const chatComponent = screen.getByTestId('chat-component');
      const agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-3', 'agent-1', 'agent-2']);
    });

    it('should update Chat component reactively as agents are selected/deselected', async () => {
      const user = userEvent.setup();
      renderPlayground();

      // Wait for agents to load
      await waitFor(() => {
        expect(screen.getByText('Test Agent 1')).toBeInTheDocument();
      });

      const checkbox1 = screen.getByRole('checkbox', { name: /Test Agent 1/i });
      const checkbox2 = screen.getByRole('checkbox', { name: /Test Agent 2/i });
      let chatComponent = screen.getByTestId('chat-component');

      // Initially empty
      let agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual([]);

      // Add first agent
      await user.click(checkbox1);
      chatComponent = screen.getByTestId('chat-component');
      agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-1']);

      // Add second agent
      await user.click(checkbox2);
      chatComponent = screen.getByTestId('chat-component');
      agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-1', 'agent-2']);

      // Remove first agent
      await user.click(checkbox1);
      chatComponent = screen.getByTestId('chat-component');
      agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual(['agent-2']);

      // Remove second agent
      await user.click(checkbox2);
      chatComponent = screen.getByTestId('chat-component');
      agentIds = JSON.parse(chatComponent.getAttribute('data-agent-ids') || '[]');
      expect(agentIds).toEqual([]);
    });
  });
});
