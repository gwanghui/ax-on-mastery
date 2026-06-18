export interface AgentFile {
  path: string;
  content: string;
  language: string;
  isModified: boolean;
}

export interface AgentProject {
  agentId?: string;
  agentName: string;
  description: string;
  framework: AgentFramework;
  entrypointFile: string;
  files: AgentFile[];
}

export type AgentFramework = "strands" | "crewai" | "langgraph";

export interface AgentTemplate {
  id: AgentFramework;
  name: string;
  description: string;
  files: Omit<AgentFile, "isModified">[];
}

export interface DeploymentState {
  status: "idle" | "saving" | "packaging" | "deploying" | "success" | "error";
  message?: string;
  agentId?: string;
}
