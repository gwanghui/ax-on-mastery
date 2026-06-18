import {
  Alert,
  BreadcrumbGroup,
  ContentLayout,
  Flashbar,
  Header,
  SpaceBetween,
  StatusIndicator,
  Tabs,
} from "@cloudscape-design/components";
import useOnFollow from "../../../common/hooks/use-on-follow";
import BaseAppLayout from "../../../components/base-app-layout";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useCallback, useContext, useEffect, useState } from "react";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { Utils } from "../../../common/utils";
import RouterButton from "../../../components/wrappers/router-button";
import RouterButtonDropdown from "../../../components/wrappers/router-button-dropdown";
import AuroraWorkspaceSettings from "./aurora-workspace-settings";
import DocumentsTab from "./documents-tab";
import OpenSearchWorkspaceSettings from "./open-search-workspace-settings";
import AgenticRagPanel from "./agentic-rag-panel";
import KendraWorkspaceSettings from "./kendra-workspace-settings";
import BedrockKBWorkspaceSettings from "./bedrock-kb-workspace-settings";
import { useTranslatedConstants } from "../../../common/constants";
import { Workspace } from "../../../API";
import { useTranslation } from "react-i18next";

export default function WorkspacePane() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const appContext = useContext(AppContext);
  const navigate = useNavigate();
  const onFollow = useOnFollow();
  const { workspaceId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState(searchParams.get("tab") || "file");
  const [loading, setLoading] = useState(true);
  const [workspace, setWorkspace] = useState<Workspace | undefined | null>(
    null
  );
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);

  const getWorkspace = useCallback(async () => {
    if (!appContext || !workspaceId) return;

    const apiClient = new ApiClient(appContext);
    try {
      setGlobalError(undefined);
      const result = await apiClient.workspaces.getWorkspace(workspaceId);
      if (!result.data?.getWorkspace) {
        navigate("/rag/workspaces");
        return;
      }
      setWorkspace(result.data!.getWorkspace);
    } catch (error) {
      console.error(Utils.getErrorMessage(error));
      setGlobalError(Utils.getErrorMessage(error));
    }
    setLoading(false);
  }, [appContext, navigate, workspaceId]);

  useEffect(() => {
    getWorkspace();
  }, [getWorkspace]);

  const showTabs = !workspace?.kendraIndexExternal;
  const disabledTabs =
    workspace?.engine === "kendra" ? ["qna", "website", "rssfeed"] : [];

  return (
    <BaseAppLayout
      contentType="cards"
      breadcrumbs={
        <BreadcrumbGroup
          onFollow={onFollow}
          items={[
            {
              text: CHATBOT_NAME,
              href: "/",
            },
            {
              text: "RAG",
              href: "/rag",
            },
            {
              text: t("breadcrumb.workspaces"),
              href: "/rag/workspaces",
            },
            {
              text: workspace?.name || "",
              href: `/rag/workspaces/${workspace?.id}`,
            },
          ]}
        />
      }
      content={
        <ContentLayout
          header={
            <Header
              variant="h1"
              actions={
                <SpaceBetween direction="horizontal" size="xs">
                  <RouterButton
                    href={`/rag/semantic-search?workspaceId=${workspaceId}`}
                  >
                    {t("rag.page.workspaces.button.semantic-search")}
                  </RouterButton>
                  {workspace?.engine === "opensearch" && (
                    <RouterButton
                      href={`/rag/workspaces/create?duplicateFromId=${workspaceId}`}
                      disabled={loading || !workspace}
                    >
                      {t("rag.page.workspaces.button.duplicate")}
                    </RouterButton>
                  )}
                  {workspace?.kendraIndexExternal ||
                  workspace?.knowledgeBaseExternal ? (
                    <></>
                  ) : (
                    <RouterButtonDropdown
                      disabled={
                        (workspace?.kendraIndexExternal ||
                          workspace?.knowledgeBaseExternal) ??
                        false
                      }
                      items={[
                        {
                          id: "upload-file",
                          text: t("rag.page.workspaces.button.upload-file"),
                          href: `/rag/workspaces/add-data?tab=file&workspaceId=${workspaceId}`,
                        },
                        {
                          id: "add-text",
                          text: t("rag.page.workspaces.button.add-text"),
                          href: `/rag/workspaces/add-data?tab=text&workspaceId=${workspaceId}`,
                        },
                        {
                          id: "add-qna",
                          text: t("rag.page.workspaces.button.add-qna"),
                          href: `/rag/workspaces/add-data?tab=qna&workspaceId=${workspaceId}`,
                        },
                        {
                          id: "crawl-website",
                          text: t("rag.page.workspaces.button.crawl-website"),
                          href: `/rag/workspaces/add-data?tab=website&workspaceId=${workspaceId}`,
                        },
                        {
                          id: "add-rss-subscription",
                          text: t("rag.page.workspaces.button.add-rss-subscription"),
                          href: `/rag/workspaces/add-data?tab=rssfeed&workspaceId=${workspaceId}`,
                        },
                      ]}
                    >
                      {t("rag.page.workspaces.button.add-data")}
                    </RouterButtonDropdown>
                  )}
                </SpaceBetween>
              }
            >
              {loading ? (
                <StatusIndicator type="loading">Loading...</StatusIndicator>
              ) : (
                workspace?.name
              )}
            </Header>
          }
        >
          <SpaceBetween size="l">
            {globalError && (
              <Alert
                statusIconAriaLabel="Error"
                type="error"
                header="Unable to load the workspace."
              >
                {globalError}
              </Alert>
            )}
            {workspace && workspace.engine === "aurora" && (
              <AuroraWorkspaceSettings workspace={workspace} />
            )}
            {workspace && workspace.engine === "opensearch" && (
              <OpenSearchWorkspaceSettings workspace={workspace} />
            )}
            {workspace && workspace.engine === "opensearch" && (
              <AgenticRagPanel workspace={workspace} onRefresh={getWorkspace} />
            )}
            {workspace && workspace.engine === "kendra" && (
              <KendraWorkspaceSettings workspace={workspace} />
            )}
            {workspace && workspace.engine === "bedrock_kb" && (
              <BedrockKBWorkspaceSettings workspace={workspace} />
            )}
            {workspace?.kendraIndexExternal ||
            workspace?.knowledgeBaseExternal ? (
              <Flashbar
                items={[
                  {
                    type: "info",
                    content: (
                      <>Data upload is not available for external retrievers</>
                    ),
                  },
                ]}
              />
            ) : (
              workspace &&
              showTabs && (
                <Tabs
                  tabs={[
                    {
                      label: t("rag.page.workspaces.tab.files.label"),
                      id: "file",
                      content: (
                        <DocumentsTab
                          workspaceId={workspaceId}
                          documentType="file"
                          parsingStrategy={workspace?.parsingStrategy ?? undefined}
                          onWorkspaceRefresh={getWorkspace}
                        />
                      ),
                    },
                    {
                      label: t("rag.page.workspaces.tab.texts.label"),
                      id: "text",
                      content: (
                        <DocumentsTab
                          workspaceId={workspaceId}
                          documentType="text"
                          onWorkspaceRefresh={getWorkspace}
                        />
                      ),
                    },
                    {
                      label: t("rag.page.workspaces.tab.qna.label"),
                      id: "qna",
                      disabled: disabledTabs.includes("qna"),
                      content: (
                        <DocumentsTab
                          workspaceId={workspaceId}
                          documentType="qna"
                          onWorkspaceRefresh={getWorkspace}
                        />
                      ),
                    },
                    {
                      label: t("rag.page.workspaces.tab.websites.label"),
                      id: "website",
                      disabled: disabledTabs.includes("website"),
                      content: (
                        <DocumentsTab
                          workspaceId={workspaceId}
                          documentType="website"
                          onWorkspaceRefresh={getWorkspace}
                        />
                      ),
                    },
                    {
                      label: t("rag.page.workspaces.tab.rss-feeds.label"),
                      id: "rssfeed",
                      disabled: disabledTabs.includes("rssfeed"),
                      content: (
                        <DocumentsTab
                          workspaceId={workspaceId}
                          documentType="rssfeed"
                          onWorkspaceRefresh={getWorkspace}
                        />
                      ),
                    },
                  ]}
                  activeTabId={activeTab}
                  onChange={({ detail: { activeTabId } }) => {
                    setActiveTab(activeTabId);
                    setSearchParams((current) => ({
                      ...Utils.urlSearchParamsToRecord(current),
                      tab: activeTabId,
                    }));
                  }}
                />
              )
            )}
          </SpaceBetween>
        </ContentLayout>
      }
    />
  );
}
