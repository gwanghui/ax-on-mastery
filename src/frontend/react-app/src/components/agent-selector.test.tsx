import { describe, it, expect, vi, beforeEach, Mock } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AgentSelector } from './agent-selector';
import { AppContext } from '../common/app-context';
import { Agent, AgentDeploymentStatus } from '../API';
import { ApiClient } from '../common/api-client/api-client';

// Mock the API client module
vi.mock('../common/api-client/api-client', () => ({
  ApiClient: vi.fn(),
}));

describe('AgentSelector', () => {
  const mockOnSelectionChange = vi.fn();
  const mockGetAgents = vi.fn();
  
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

  const mockActiveAgents: Agent[] = [
    {
      __typename: 'Agent',
      agentId: 'agent-1',
      agentName: 'Math Agent',
      status: AgentDeploymentStatus.ACTIVE,
      description: 'Performs mathematical calculations',
      createdAt: '2024-01-01T00:00:00Z',
    },
    {
      __typename: 'Agent',
      agentId: 'agent-2',
      agentName: 'Weather Agent',
      status: AgentDeploymentStatus.ACTIVE,
      description: 'Provides weather information',
      createdAt: '2024-01-02T00:00:00Z',
    },
    {
      __typename: 'Agent',
      agentId: 'agent-3',
      agentName: 'Translation Agent',
      status: AgentDeploymentStatus.ACTIVE,
      description: 'Translates text between languages',
      createdAt: '2024-01-03T00:00:00Z',
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    mockOnSelectionChange.mockClear();
    mockGetAgents.mockClear();
    
    // Default mock implementation
    (ApiClient as Mock).mockImplementation(() => ({
      agents: {
        getAgents: mockGetAgents,
      },
    }));
  });

  describe('Loading State', () => {
    it('should display loading indicator while fetching agents', () => {
      // Mock a promise that never resolves to keep loading state
      mockGetAgents.mockImplementation(() => new Promise(() => {}));

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      expect(screen.getByText('Loading agents...')).toBeInTheDocument();
    });
  });

  describe('Error State', () => {
    it('should display error message when agent fetch fails', async () => {
      mockGetAgents.mockRejectedValue(new Error('Network error'));

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Error loading agents')).toBeInTheDocument();
        expect(screen.getByText('Failed to load agents. Please try again.')).toBeInTheDocument();
      });
    });
  });

  describe('Empty State', () => {
    it('should display info message when no active agents are available', async () => {
      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: [],
        },
      });

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('No agents available')).toBeInTheDocument();
        expect(screen.getByText('No active agents found. Please deploy an agent first.')).toBeInTheDocument();
      });
    });

    it('should filter out non-ACTIVE agents and show empty state', async () => {
      const inactiveAgents: Agent[] = [
        {
          __typename: 'Agent',
          agentId: 'agent-1',
          agentName: 'Creating Agent',
          status: AgentDeploymentStatus.CREATING,
        },
        {
          __typename: 'Agent',
          agentId: 'agent-2',
          agentName: 'Failed Agent',
          status: AgentDeploymentStatus.FAILED,
        },
      ];

      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: inactiveAgents,
        },
      });

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('No agents available')).toBeInTheDocument();
      });
    });
  });

  describe('Normal State with Agents', () => {
    beforeEach(() => {
      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: mockActiveAgents,
        },
      });
    });

    it('should render all active agents as checkboxes', async () => {
      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
        expect(screen.getByText('Weather Agent')).toBeInTheDocument();
        expect(screen.getByText('Translation Agent')).toBeInTheDocument();
      });
    });

    it('should display agent status badges', async () => {
      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        const badges = screen.getAllByText('ACTIVE');
        expect(badges).toHaveLength(3);
      });
    });

    it('should render header with "Select Agent(s)" title', async () => {
      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Select Agent(s)')).toBeInTheDocument();
      });
    });

    it('should handle agent with missing name gracefully', async () => {
      const agentsWithMissingName: Agent[] = [
        {
          __typename: 'Agent',
          agentId: 'agent-1',
          agentName: undefined,
          status: AgentDeploymentStatus.ACTIVE,
        },
      ];

      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: agentsWithMissingName,
        },
      });

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Unnamed Agent')).toBeInTheDocument();
      });
    });
  });

  describe('Agent Selection/Deselection', () => {
    beforeEach(() => {
      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: mockActiveAgents,
        },
      });
    });

    it('should select an agent when checkbox is clicked', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
      });

      const mathAgentCheckbox = screen.getByRole('checkbox', { name: /Math Agent/i });
      await user.click(mathAgentCheckbox);

      expect(mockOnSelectionChange).toHaveBeenCalledWith(['agent-1']);
    });

    it('should deselect an agent when checkbox is clicked again', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
      });

      const mathAgentCheckbox = screen.getByRole('checkbox', { name: /Math Agent/i });
      
      // Select
      await user.click(mathAgentCheckbox);
      expect(mockOnSelectionChange).toHaveBeenCalledWith(['agent-1']);

      // Deselect
      await user.click(mathAgentCheckbox);
      expect(mockOnSelectionChange).toHaveBeenCalledWith([]);
    });

    it('should allow selecting multiple agents', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
      });

      const mathAgentCheckbox = screen.getByRole('checkbox', { name: /Math Agent/i });
      const weatherAgentCheckbox = screen.getByRole('checkbox', { name: /Weather Agent/i });

      await user.click(mathAgentCheckbox);
      expect(mockOnSelectionChange).toHaveBeenCalledWith(['agent-1']);

      await user.click(weatherAgentCheckbox);
      expect(mockOnSelectionChange).toHaveBeenCalledWith(['agent-1', 'agent-2']);
    });

    it('should maintain selection state correctly when toggling multiple agents', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
      });

      const mathAgentCheckbox = screen.getByRole('checkbox', { name: /Math Agent/i });
      const weatherAgentCheckbox = screen.getByRole('checkbox', { name: /Weather Agent/i });
      const translationAgentCheckbox = screen.getByRole('checkbox', { name: /Translation Agent/i });

      // Select all three
      await user.click(mathAgentCheckbox);
      await user.click(weatherAgentCheckbox);
      await user.click(translationAgentCheckbox);
      expect(mockOnSelectionChange).toHaveBeenLastCalledWith(['agent-1', 'agent-2', 'agent-3']);

      // Deselect middle one
      await user.click(weatherAgentCheckbox);
      expect(mockOnSelectionChange).toHaveBeenLastCalledWith(['agent-1', 'agent-3']);
    });
  });

  describe('Multi-Agent Mode Badge', () => {
    beforeEach(() => {
      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: mockActiveAgents,
        },
      });
    });

    it('should not display multi-agent badge when no agents selected', async () => {
      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
      });

      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
    });

    it('should not display multi-agent badge when only one agent selected', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
      });

      const mathAgentCheckbox = screen.getByRole('checkbox', { name: /Math Agent/i });
      await user.click(mathAgentCheckbox);

      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
    });

    it('should display multi-agent badge when two agents selected', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
      });

      const mathAgentCheckbox = screen.getByRole('checkbox', { name: /Math Agent/i });
      const weatherAgentCheckbox = screen.getByRole('checkbox', { name: /Weather Agent/i });

      await user.click(mathAgentCheckbox);
      await user.click(weatherAgentCheckbox);

      await waitFor(() => {
        expect(screen.getByText('Multi-Agent Mode')).toBeInTheDocument();
      });
    });

    it('should display multi-agent badge when three agents selected', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
      });

      const mathAgentCheckbox = screen.getByRole('checkbox', { name: /Math Agent/i });
      const weatherAgentCheckbox = screen.getByRole('checkbox', { name: /Weather Agent/i });
      const translationAgentCheckbox = screen.getByRole('checkbox', { name: /Translation Agent/i });

      await user.click(mathAgentCheckbox);
      await user.click(weatherAgentCheckbox);
      await user.click(translationAgentCheckbox);

      await waitFor(() => {
        expect(screen.getByText('Multi-Agent Mode')).toBeInTheDocument();
      });
    });

    it('should hide multi-agent badge when deselecting down to one agent', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Math Agent')).toBeInTheDocument();
      });

      const mathAgentCheckbox = screen.getByRole('checkbox', { name: /Math Agent/i });
      const weatherAgentCheckbox = screen.getByRole('checkbox', { name: /Weather Agent/i });

      // Select two agents
      await user.click(mathAgentCheckbox);
      await user.click(weatherAgentCheckbox);

      await waitFor(() => {
        expect(screen.getByText('Multi-Agent Mode')).toBeInTheDocument();
      });

      // Deselect one
      await user.click(weatherAgentCheckbox);

      await waitFor(() => {
        expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
      });
    });
  });

  describe('Warning for >3 Agents', () => {
    const manyAgents: Agent[] = [
      {
        __typename: 'Agent',
        agentId: 'agent-1',
        agentName: 'Agent 1',
        status: AgentDeploymentStatus.ACTIVE,
      },
      {
        __typename: 'Agent',
        agentId: 'agent-2',
        agentName: 'Agent 2',
        status: AgentDeploymentStatus.ACTIVE,
      },
      {
        __typename: 'Agent',
        agentId: 'agent-3',
        agentName: 'Agent 3',
        status: AgentDeploymentStatus.ACTIVE,
      },
      {
        __typename: 'Agent',
        agentId: 'agent-4',
        agentName: 'Agent 4',
        status: AgentDeploymentStatus.ACTIVE,
      },
      {
        __typename: 'Agent',
        agentId: 'agent-5',
        agentName: 'Agent 5',
        status: AgentDeploymentStatus.ACTIVE,
      },
    ];

    beforeEach(() => {
      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: manyAgents,
        },
      });
    });

    it('should not display warning when 3 or fewer agents selected', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Agent 1')).toBeInTheDocument();
      });

      const agent1Checkbox = screen.getByRole('checkbox', { name: /Agent 1/i });
      const agent2Checkbox = screen.getByRole('checkbox', { name: /Agent 2/i });
      const agent3Checkbox = screen.getByRole('checkbox', { name: /Agent 3/i });

      await user.click(agent1Checkbox);
      await user.click(agent2Checkbox);
      await user.click(agent3Checkbox);

      expect(screen.queryByText('Performance Notice')).not.toBeInTheDocument();
    });

    it('should display warning when more than 3 agents selected', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Agent 1')).toBeInTheDocument();
      });

      const agent1Checkbox = screen.getByRole('checkbox', { name: /Agent 1/i });
      const agent2Checkbox = screen.getByRole('checkbox', { name: /Agent 2/i });
      const agent3Checkbox = screen.getByRole('checkbox', { name: /Agent 3/i });
      const agent4Checkbox = screen.getByRole('checkbox', { name: /Agent 4/i });

      await user.click(agent1Checkbox);
      await user.click(agent2Checkbox);
      await user.click(agent3Checkbox);
      await user.click(agent4Checkbox);

      await waitFor(() => {
        expect(screen.getByText('Performance Notice')).toBeInTheDocument();
        expect(screen.getByText('Using 4 agents may increase response time')).toBeInTheDocument();
      });
    });

    it('should update warning message with correct agent count', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Agent 1')).toBeInTheDocument();
      });

      const agent1Checkbox = screen.getByRole('checkbox', { name: /Agent 1/i });
      const agent2Checkbox = screen.getByRole('checkbox', { name: /Agent 2/i });
      const agent3Checkbox = screen.getByRole('checkbox', { name: /Agent 3/i });
      const agent4Checkbox = screen.getByRole('checkbox', { name: /Agent 4/i });
      const agent5Checkbox = screen.getByRole('checkbox', { name: /Agent 5/i });

      await user.click(agent1Checkbox);
      await user.click(agent2Checkbox);
      await user.click(agent3Checkbox);
      await user.click(agent4Checkbox);
      await user.click(agent5Checkbox);

      await waitFor(() => {
        expect(screen.getByText('Using 5 agents may increase response time')).toBeInTheDocument();
      });
    });

    it('should hide warning when deselecting down to 3 agents', async () => {
      const user = userEvent.setup();

      render(
        <AppContext.Provider value={mockAppContext}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      await waitFor(() => {
        expect(screen.getByText('Agent 1')).toBeInTheDocument();
      });

      const agent1Checkbox = screen.getByRole('checkbox', { name: /Agent 1/i });
      const agent2Checkbox = screen.getByRole('checkbox', { name: /Agent 2/i });
      const agent3Checkbox = screen.getByRole('checkbox', { name: /Agent 3/i });
      const agent4Checkbox = screen.getByRole('checkbox', { name: /Agent 4/i });

      // Select 4 agents
      await user.click(agent1Checkbox);
      await user.click(agent2Checkbox);
      await user.click(agent3Checkbox);
      await user.click(agent4Checkbox);

      await waitFor(() => {
        expect(screen.getByText('Performance Notice')).toBeInTheDocument();
      });

      // Deselect one
      await user.click(agent4Checkbox);

      await waitFor(() => {
        expect(screen.queryByText('Performance Notice')).not.toBeInTheDocument();
      });
    });
  });

  describe('Context Handling', () => {
    it('should not render when appContext is null', () => {
      mockGetAgents.mockResolvedValue({
        data: {
          listAgents: mockActiveAgents,
        },
      });

      const { container } = render(
        <AppContext.Provider value={null}>
          <AgentSelector onSelectionChange={mockOnSelectionChange} />
        </AppContext.Provider>
      );

      // Component should return early and not render anything
      expect(container.firstChild).toBeNull();
    });
  });
});
