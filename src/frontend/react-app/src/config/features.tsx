import features from './features.json';

export interface FeatureFlags {
  enableFullFeatures: boolean;
  enablePlayground: boolean;
  enableMultichatPlayground: boolean;
  enableSessions: boolean;
  enableModels: boolean;
  enableDashboard: boolean;
  enableSemanticSearch: boolean;
  enableWorkspaces: boolean;
  enableEmbeddings: boolean;
  enableCrossEncoders: boolean;
  enableEngines: boolean;
  enableApplications: boolean;
  enableAgents: boolean;
  enableAgentIDE: boolean;
}

export const featureFlags: FeatureFlags = {
  enableFullFeatures: features.enableFullFeatures,
  enablePlayground: features.enableMultichatPlayground,
  enableMultichatPlayground: features.enableMultichatPlayground,
  enableSessions: features.enableSessions,
  enableModels: features.enableModels,
  enableDashboard: features.enableDashboard,
  enableSemanticSearch: features.enableSemanticSearch,
  enableWorkspaces: features.enableWorkspaces,
  enableEmbeddings: features.enableEmbeddings,
  enableCrossEncoders: features.enableCrossEncoders,
  enableEngines: features.enableEngines,
  enableApplications: features.enableApplications,
  enableAgents: features.enableAgents,
  enableAgentIDE: features.enableAgentIDE,
};
