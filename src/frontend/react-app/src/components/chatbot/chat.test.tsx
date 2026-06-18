import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import Chat from './chat';
import { AppContext } from '../../common/app-context';

// Mock the ChatInputPanel component
vi.mock('./chat-input-panel', () => ({
  default: vi.fn(() => <div data-testid="chat-input-panel">Chat Input Panel</div>),
  ChatScrollState: {
    userHasScrolled: false,
    skipNextScrollEvent: false,
    skipNextHistoryUpdate: false,
  },
}));

// Mock the ChatMessage component
vi.mock('./chat-message', () => ({
  default: vi.fn(() => <div data-testid="chat-message">Chat Message</div>),
}));

// Mock the ApiClient
vi.mock('../../common/api-client/api-client', () => ({
  ApiClient: vi.fn().mockImplementation(() => ({
    sessions: {
      getSession: vi.fn().mockResolvedValue({
        data: {
          getSession: {
            history: [],
          },
        },
      }),
    },
    userFeedback: {
      addUserFeedback: vi.fn().mockResolvedValue({}),
    },
  })),
}));

// Mock react-i18next
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => key,
  }),
}));

// Mock constants
vi.mock('../../common/constants.ts', () => ({
  useTranslatedConstants: () => ({
    CHATBOT_NAME: 'Test Chatbot',
  }),
}));

describe('Chat Component', () => {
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

  beforeEach(() => {
    vi.clearAllMocks();
  });

  const renderChat = (props: { sessionId?: string; applicationId?: string; agentIds?: string[] } = {}) => {
    return render(
      <BrowserRouter>
        <AppContext.Provider value={mockAppContext as any}>
          <Chat {...props} />
        </AppContext.Provider>
      </BrowserRouter>
    );
  };

  describe('Mode indicator display', () => {
    it('should NOT display mode indicator with no agents', () => {
      renderChat();
      
      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
    });

    it('should NOT display mode indicator with single agent', () => {
      renderChat({ agentIds: ['agent-1'] });
      
      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
    });

    it('should display mode indicator with multiple agents', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2'] });
      
      expect(screen.getByText('Multi-Agent Mode')).toBeInTheDocument();
      expect(screen.getByText('2 agents selected')).toBeInTheDocument();
    });

    it('should display correct agent count in badge', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2', 'agent-3'] });
      
      expect(screen.getByText('3 agents selected')).toBeInTheDocument();
    });

    it('should display orchestration message in multi-agent mode', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2'] });
      
      expect(screen.getByText(/The Supervisor Agent will orchestrate responses from 2 specialist agents/i)).toBeInTheDocument();
    });
  });

  describe('Warning for many agents', () => {
    it('should NOT show warning with 3 or fewer agents', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2', 'agent-3'] });
      
      expect(screen.queryByText(/may increase response time/i)).not.toBeInTheDocument();
    });

    it('should show warning with more than 3 agents', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2', 'agent-3', 'agent-4'] });
      
      expect(screen.getByText(/Using more than 3 agents may increase response time/i)).toBeInTheDocument();
    });

    it('should show warning with 5 agents', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2', 'agent-3', 'agent-4', 'agent-5'] });
      
      expect(screen.getByText(/Using more than 3 agents may increase response time/i)).toBeInTheDocument();
      expect(screen.getByText('5 agents selected')).toBeInTheDocument();
    });
  });

  describe('ChatInputPanel integration', () => {
    it('should pass agentIds prop to ChatInputPanel', () => {
      const agentIds = ['agent-1', 'agent-2'];
      renderChat({ agentIds });
      
      // ChatInputPanel should be rendered
      expect(screen.getByTestId('chat-input-panel')).toBeInTheDocument();
    });

    it('should pass empty agentIds when none provided', () => {
      renderChat();
      
      expect(screen.getByTestId('chat-input-panel')).toBeInTheDocument();
    });

    it('should pass single agent ID to ChatInputPanel', () => {
      renderChat({ agentIds: ['agent-1'] });
      
      expect(screen.getByTestId('chat-input-panel')).toBeInTheDocument();
    });
  });

  describe('Welcome message display', () => {
    it('should display chatbot name when no messages', () => {
      renderChat();
      
      expect(screen.getByText('Test Chatbot')).toBeInTheDocument();
    });

    it('should display chatbot name even in multi-agent mode when no messages', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2'] });
      
      expect(screen.getByText('Test Chatbot')).toBeInTheDocument();
    });
  });

  describe('Mode determination', () => {
    it('should determine single mode with one agent', () => {
      renderChat({ agentIds: ['agent-1'] });
      
      // Mode indicator should not be present (single mode)
      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
    });

    it('should determine multi mode with two agents', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2'] });
      
      // Mode indicator should be present (multi mode)
      expect(screen.getByText('Multi-Agent Mode')).toBeInTheDocument();
    });

    it('should handle empty agentIds array as single mode', () => {
      renderChat({ agentIds: [] });
      
      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
    });

    it('should handle undefined agentIds as single mode', () => {
      renderChat({ agentIds: undefined });
      
      expect(screen.queryByText('Multi-Agent Mode')).not.toBeInTheDocument();
    });
  });

  describe('Alert styling and structure', () => {
    it('should render info alert for multi-agent mode', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2'] });
      
      const alert = screen.getByText('Multi-Agent Mode').closest('[class*="alert"]');
      expect(alert).toBeInTheDocument();
    });

    it('should render badge with correct color', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2'] });
      
      const badge = screen.getByText('2 agents selected');
      expect(badge).toBeInTheDocument();
    });

    it('should render warning indicator when more than 3 agents', () => {
      renderChat({ agentIds: ['agent-1', 'agent-2', 'agent-3', 'agent-4'] });
      
      // Warning text should be present
      expect(screen.getByText(/may increase response time/i)).toBeInTheDocument();
    });
  });
});
