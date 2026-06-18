import { Header, SpaceBetween } from "@cloudscape-design/components";
import RouterButton from "../../../components/wrappers/router-button";
import RouterButtonDropdown from "../../../components/wrappers/router-button-dropdown";
import { useTranslation } from "react-i18next";

export default function DashboardHeader() {
  const { t } = useTranslation();
  return (
    <Header
      variant="h1"
      actions={
        <SpaceBetween direction="horizontal" size="xs">
          <RouterButton href="/rag/semantic-search">
            {t('rag.page.dashboard.button.semantic-search')}
          </RouterButton>
          <RouterButtonDropdown
            items={[
              {
                id: "upload-file",
                text: t('rag.page.dashboard.button.upload-file'),
                href: "/rag/workspaces/add-data?tab=file",
              },
              {
                id: "add-text",
                text: t('rag.page.dashboard.button.add-text'),
                href: "/rag/workspaces/add-data?tab=text",
              },
              {
                id: "add-qna",
                text: t('rag.page.dashboard.button.add-qna'),
                href: "/rag/workspaces/add-data?tab=qna",
              },
              {
                id: "crawl-website",
                text: t('rag.page.dashboard.button.crawl-website'),
                href: "/rag/workspaces/add-data?tab=website",
              },
            ]}
          >
            {t('rag.page.dashboard.button.add-data')}
          </RouterButtonDropdown>
        </SpaceBetween>
      }
    >
      {t("rag.page.dashboard.title")}
    </Header>
  );
}
