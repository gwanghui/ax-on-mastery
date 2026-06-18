import { useState, useCallback, useContext, useMemo, useEffect } from "react";
import {
  AppLayout,
  BreadcrumbGroup,
  ContentLayout,
  Header,
  SpaceBetween,
  Button,
  SplitPanel,
  Flashbar,
  FlashbarProps,
  Modal,
  FormField,
  Input,
  Box,
} from "@cloudscape-design/components";
import { useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../../common/api-client/api-client";
import { AppContext } from "../../../common/app-context";
import { useTranslatedConstants } from "../../../common/constants";
import useOnFollow from "../../../common/hooks/use-on-follow";
import NavigationPanel from "../../../components/navigation-panel";
import CodeEditor from "./components/code-editor";
import FileExplorer from "./components/file-explorer";
import EditorTabs from "./components/editor-tabs";
import DeployPanel from "./components/deploy-panel";
import OutputPanel from "./components/output-panel";
import TemplateSelector from "./components/template-selector";
import { AGENT_TEMPLATES } from "./agent-templates";
import {
  AgentFile,
  AgentProject,
  AgentFramework,
  DeploymentState,
} from "./types";

const DEFAULT_PROJECT: AgentProject = {
  agentName: "",
  description: "",
  framework: "strands",
  entrypointFile: "agent.py",
  files: [],
};

export default function AgentIDE() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const onFollow = useOnFollow();
  const appContext = useContext(AppContext);
  const navigate = useNavigate();
  const { agentId } = useParams<{ agentId?: string }>();

  // Project state
  const [project, setProject] = useState<AgentProject>(DEFAULT_PROJECT);
  const [activeFilePath, setActiveFilePath] = useState<string | null>(null);
  const [openFilePaths, setOpenFilePaths] = useState<string[]>([]);
  const [showTemplateSelector, setShowTemplateSelector] = useState(
    !agentId // Show template selector for new projects
  );
  const [showNewFileModal, setShowNewFileModal] = useState(false);
  const [newFileName, setNewFileName] = useState("");

  // Deployment state
  const [deploymentState, setDeploymentState] = useState<DeploymentState>({
    status: "idle",
  });
  const [logs, setLogs] = useState<string[]>([]);
  const [flashItems, setFlashItems] = useState<FlashbarProps.MessageDefinition[]>([]);

  // Split panel state
  const [splitPanelOpen, setSplitPanelOpen] = useState(true);
  const [splitPanelSize, setSplitPanelSize] = useState(250);
  const [splitPanelPosition, setSplitPanelPosition] = useState<"bottom" | "side">("bottom");

  const apiClient = useMemo(() => {
    if (!appContext) return null;
    return new ApiClient(appContext);
  }, [appContext]);

  // Load existing agent source when editing
  useEffect(() => {
    if (!agentId || !apiClient) return;
    let cancelled = false;

    const loadSource = async () => {
      setLogs((prev) => [...prev, t("agentIde.output.loadingSource", { agentId })]);
      try {
        const result = await apiClient.agents.getAgentSource(agentId);
        if (cancelled) return;
        const source = result.data?.getAgentSource;
        if (source) {
          const files: AgentFile[] = source.files.map((f: { path: string; content: string; language: string }) => ({
            path: f.path,
            content: f.content,
            language: f.language,
            isModified: false,
          }));
          setProject({
            agentId: source.agentId,
            agentName: source.agentName,
            description: source.description ?? "",
            framework: source.framework as AgentFramework,
            entrypointFile: source.entrypointFile,
            files,
          });
          setActiveFilePath(source.entrypointFile);
          setOpenFilePaths([source.entrypointFile]);
          setShowTemplateSelector(false);
          setLogs((prev) => [
            ...prev,
            t("agentIde.output.loadedSource", { count: files.length, name: source.agentName }),
          ]);
        } else {
          setLogs((prev) => [...prev, t("agentIde.output.noSourceFound", { agentId })]);
        }
      } catch (err) {
        if (!cancelled) {
          const msg = err instanceof Error ? err.message : "Unknown error";
          setLogs((prev) => [...prev, t("agentIde.output.loadSourceError", { msg })]);
        }
      }
    };

    loadSource();
    return () => { cancelled = true; };
  }, [agentId, apiClient]);

  const hasUnsavedChanges = project.files.some((f) => f.isModified);

  const activeFile = project.files.find((f) => f.path === activeFilePath);

  // --- Handlers ---

  const handleFileSelect = useCallback((path: string) => {
    setActiveFilePath(path);
    setOpenFilePaths((prev) => prev.includes(path) ? prev : [...prev, path]);
  }, []);

  const handleTabClose = useCallback((path: string) => {
    setOpenFilePaths((prev) => {
      const next = prev.filter((p) => p !== path);
      if (path === activeFilePath) {
        setActiveFilePath(next.length > 0 ? next[next.length - 1] : null);
      }
      return next;
    });
  }, [activeFilePath]);

  const handleTemplateSelect = useCallback((framework: AgentFramework) => {
    const template = AGENT_TEMPLATES.find((t) => t.id === framework);
    if (!template) return;

    const files: AgentFile[] = template.files.map((f) => ({
      ...f,
      isModified: false,
    }));

    const entrypoint =
      framework === "crewai" ? "agentcore_wrapper.py" : "agent.py";

    setProject({
      agentName: "",
      description: "",
      framework,
      entrypointFile: entrypoint,
      files,
    });

    setActiveFilePath(entrypoint);
    setOpenFilePaths([entrypoint]);
    setLogs((prev) => [
      ...prev,
      t("agentIde.output.createdProject", { framework }),
      t("agentIde.output.projectFiles", { files: files.map((f) => f.path).join(", ") }),
    ]);
  }, []);

  const handleFileChange = useCallback(
    (value: string) => {
      if (!activeFilePath) return;
      setProject((prev) => ({
        ...prev,
        files: prev.files.map((f) =>
          f.path === activeFilePath
            ? { ...f, content: value, isModified: true }
            : f
        ),
      }));
    },
    [activeFilePath]
  );

  const handleFileCreate = useCallback(() => {
    setNewFileName("");
    setShowNewFileModal(true);
  }, []);

  const handleNewFileConfirm = useCallback(() => {
    if (!newFileName.trim()) return;

    const fileName = newFileName.trim();
    if (project.files.some((f) => f.path === fileName)) {
      setFlashItems([
        {
          type: "error",
          content: `File "${fileName}" already exists`,
          dismissible: true,
          onDismiss: () => setFlashItems([]),
        },
      ]);
      return;
    }

    const ext = fileName.split(".").pop() ?? "py";
    const newFile: AgentFile = {
      path: fileName,
      content: "",
      language: ext,
      isModified: true,
    };

    setProject((prev) => ({
      ...prev,
      files: [...prev.files, newFile],
    }));
    setActiveFilePath(fileName);
    setOpenFilePaths((prev) => prev.includes(fileName) ? prev : [...prev, fileName]);
    setShowNewFileModal(false);
    setLogs((prev) => [...prev, t("agentIde.output.createdFile", { fileName })]);
  }, [newFileName, project.files]);

  const handleFileDelete = useCallback(
    (path: string) => {
      setProject((prev) => ({
        ...prev,
        files: prev.files.filter((f) => f.path !== path),
      }));
      setOpenFilePaths((prev) => {
        const next = prev.filter((p) => p !== path);
        if (activeFilePath === path) {
          setActiveFilePath(next.length > 0 ? next[next.length - 1] : null);
        }
        return next;
      });
      setLogs((prev) => [...prev, t("agentIde.output.deletedFile", { path })]);
    },
    [activeFilePath]
  );

  const handleSave = useCallback(async () => {
    if (!apiClient || !project.agentName.trim()) {
      setFlashItems([{
        type: "error",
        content: "Agent name is required to save",
        dismissible: true,
        onDismiss: () => setFlashItems([]),
      }]);
      return;
    }

    setLogs((prev) => [...prev, t("agentIde.output.savingSource")]);
    setDeploymentState({ status: "saving", message: "Saving files..." });

    try {
      const result = await apiClient.agents.saveAgentSource({
        agentId: project.agentId ?? null,
        agentName: project.agentName.trim(),
        description: project.description,
        framework: project.framework,
        entrypointFile: project.entrypointFile,
        files: project.files.map((f) => ({
          path: f.path,
          content: f.content,
          language: f.language,
        })),
      });

      const data = result.data?.saveAgentSource;
      if (data?.success) {
        setProject((prev) => ({
          ...prev,
          agentId: data.agentId,
          files: prev.files.map((f) => ({ ...f, isModified: false })),
        }));
        setLogs((prev) => [...prev, t("agentIde.output.saveSuccess", { count: data.fileCount ?? project.files.length })]);
        setDeploymentState({ status: "idle" });
        setFlashItems([{
          type: "success",
          content: data.message ?? "Saved successfully",
          dismissible: true,
          onDismiss: () => setFlashItems([]),
        }]);
      } else {
        throw new Error(data?.message ?? "Save failed");
      }
    } catch (error) {
      const msg = error instanceof Error ? error.message : "Unknown error";
      setLogs((prev) => [...prev, t("agentIde.output.saveError", { msg })]);
      setDeploymentState({ status: "error", message: msg });
    }
  }, [apiClient, project]);

  const handleDeploy = useCallback(async () => {
    if (!apiClient || !project.agentName.trim()) return;

    const agentName = project.agentName.trim();

    // Step 1: Save first (ensure source is persisted)
    setLogs((prev) => [
      ...prev,
      "",
      `========================================`,
      `[DEPLOY] Starting deployment: ${agentName}`,
      `========================================`,
    ]);

    setDeploymentState({ status: "packaging", message: "Saving & packaging agent..." });
    setLogs((prev) => [
      ...prev,
      `[SAVE] Persisting source files to S3...`,
    ]);

    try {
      // Save source files first
      const saveResult = await apiClient.agents.saveAgentSource({
        agentId: project.agentId ?? null,
        agentName,
        description: project.description,
        framework: project.framework,
        entrypointFile: project.entrypointFile,
        files: project.files.map((f) => ({
          path: f.path,
          content: f.content,
          language: f.language,
        })),
      });

      const saveData = saveResult.data?.saveAgentSource;
      if (!saveData?.success) {
        throw new Error(saveData?.message ?? "Save failed");
      }

      const savedAgentId = saveData.agentId;
      setProject((prev) => ({
        ...prev,
        agentId: savedAgentId,
        files: prev.files.map((f) => ({ ...f, isModified: false })),
      }));

      setLogs((prev) => [
        ...prev,
        `[SAVE] Source saved (agentId: ${savedAgentId})`,
        `[PACKAGE] Creating ZIP and triggering deployment...`,
      ]);

      // Step 2: Deploy (backend creates ZIP from saved source and triggers pipeline)
      setDeploymentState({ status: "deploying", message: "Deploying to AgentCore..." });

      const deployResult = await apiClient.agents.deployAgentSource({
        agentId: savedAgentId,
      });

      const deployData = deployResult.data?.deployAgentSource;
      if (deployData?.success) {
        setLogs((prev) => [
          ...prev,
          `[DEPLOY] ${deployData.message}`,
          `[DEPLOY] Agent ID: ${deployData.agentId}`,
          t("agentIde.output.checkAgentStatus"),
        ]);

        setDeploymentState({
          status: "success",
          message: deployData.message ?? "Deployment triggered",
          agentId: deployData.agentId,
        });

        setFlashItems([{
          type: "success",
          content: `Agent "${agentName}" deployment triggered. Check the Agents page for status.`,
          dismissible: true,
          onDismiss: () => setFlashItems([]),
          action: (
            <Button onClick={() => navigate("/agents")}>
              View Agents
            </Button>
          ),
        }]);
      } else {
        throw new Error(deployData?.message ?? "Deployment failed");
      }
    } catch (error) {
      const msg = error instanceof Error ? error.message : "Unknown error";
      setLogs((prev) => [...prev, t("agentIde.output.deployError", { msg })]);
      setDeploymentState({ status: "error", message: msg });
      setFlashItems([{
        type: "error",
        content: `Deployment failed: ${msg}`,
        dismissible: true,
        onDismiss: () => setFlashItems([]),
      }]);
    }
  }, [apiClient, project, navigate]);

  // --- Render ---

  return (
    <>
      <AppLayout
        headerSelector="#header"
        navigation={<NavigationPanel />}
        breadcrumbs={
          <BreadcrumbGroup
            onFollow={onFollow}
            items={[
              { text: CHATBOT_NAME, href: "/" },
              { text: t("breadcrumb.agents"), href: "/agents" },
              { text: agentId ? t("agentIde.editAgent") : t("agentIde.title"), href: "#" },
            ]}
          />
        }
        splitPanel={
          <SplitPanel
            header={t("agentIde.output.title")}
            closeBehavior="hide"
          >
            <OutputPanel logs={logs} />
          </SplitPanel>
        }
        splitPanelOpen={splitPanelOpen}
        splitPanelSize={splitPanelSize}
        onSplitPanelToggle={({ detail }) => setSplitPanelOpen(detail.open)}
        onSplitPanelResize={({ detail }) => setSplitPanelSize(detail.size)}
        splitPanelPreferences={{ position: splitPanelPosition }}
        onSplitPanelPreferencesChange={({ detail }) =>
          setSplitPanelPosition(detail.position as "bottom" | "side")
        }
        content={
          <ContentLayout
            header={
              <Header
                variant="h1"
                actions={
                  <SpaceBetween direction="horizontal" size="xs">
                    <Button
                      onClick={() => setShowTemplateSelector(true)}
                      iconName="add-plus"
                    >
                      {t("agentIde.header.newFromTemplate")}
                    </Button>
                    <Button
                      onClick={() => navigate("/agents")}
                      iconName="arrow-left"
                    >
                      {t("agentIde.header.backToAgents")}
                    </Button>
                  </SpaceBetween>
                }
              >
                {t("agentIde.title")}
              </Header>
            }
          >
            <Flashbar items={flashItems} />
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "220px 1fr 430px",
                gap: "8px",
                height: "calc(100vh - 320px)",
                minHeight: "500px",
              }}
            >
              {/* Left: File Explorer */}
              <div
                style={{
                  borderRight: "1px solid var(--color-border-divider-default)",
                  overflow: "auto",
                }}
              >
                <FileExplorer
                  files={project.files}
                  activeFilePath={activeFilePath}
                  entrypointFile={project.entrypointFile}
                  onFileSelect={handleFileSelect}
                  onFileCreate={handleFileCreate}
                  onFileDelete={handleFileDelete}
                />
              </div>

              {/* Center: Code Editor */}
              <div style={{ display: "flex", flexDirection: "column" }}>
                <EditorTabs
                  openFilePaths={openFilePaths}
                  files={project.files}
                  activeFilePath={activeFilePath}
                  onTabChange={handleFileSelect}
                  onTabClose={handleTabClose}
                />
                <div style={{ flex: 1 }}>
                  {activeFile ? (
                    <CodeEditor
                      value={activeFile.content}
                      language={activeFile.language}
                      onChange={handleFileChange}
                    />
                  ) : (
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        height: "100%",
                        color: "var(--color-text-body-secondary)",
                      }}
                    >
                      {project.files.length === 0
                        ? t("agentIde.editor.selectTemplate")
                        : t("agentIde.editor.selectFile")}
                    </div>
                  )}
                </div>
              </div>

              {/* Right: Deploy Panel */}
              <div
                style={{
                  borderLeft: "1px solid var(--color-border-divider-default)",
                  overflow: "auto",
                }}
              >
                <DeployPanel
                  agentName={project.agentName}
                  description={project.description}
                  deploymentState={deploymentState}
                  hasUnsavedChanges={hasUnsavedChanges}
                  onAgentNameChange={(name) =>
                    setProject((prev) => ({ ...prev, agentName: name }))
                  }
                  onDescriptionChange={(desc) =>
                    setProject((prev) => ({ ...prev, description: desc }))
                  }
                  onSave={handleSave}
                  onDeploy={handleDeploy}
                />
              </div>
            </div>
          </ContentLayout>
        }
      />

      {/* Template Selector Modal */}
      <TemplateSelector
        visible={showTemplateSelector}
        onDismiss={() => setShowTemplateSelector(false)}
        onSelect={handleTemplateSelect}
      />

      {/* New File Modal */}
      <Modal
        visible={showNewFileModal}
        onDismiss={() => setShowNewFileModal(false)}
        header={t("agentIde.newFile.header")}
        footer={
          <Box float="right">
            <SpaceBetween direction="horizontal" size="xs">
              <Button
                variant="link"
                onClick={() => setShowNewFileModal(false)}
              >
                {t("agentIde.newFile.cancel")}
              </Button>
              <Button variant="primary" onClick={handleNewFileConfirm}>
                {t("agentIde.newFile.create")}
              </Button>
            </SpaceBetween>
          </Box>
        }
      >
        <FormField
          label={t("agentIde.newFile.label")}
          description={t("agentIde.newFile.description")}
        >
          <Input
            value={newFileName}
            onChange={({ detail }) => setNewFileName(detail.value)}
            placeholder="tools.py"
            autoFocus
          />
        </FormField>
      </Modal>
    </>
  );
}
