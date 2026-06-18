import { Header } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";

export function CreateWorkspaceHeader() {
  const { t } = useTranslation();
  return (
    <Header
      variant="h1"
      description={t("rag.page.create-workspace.description")}
    >
      {t("rag.page.create-workspace.title")}
    </Header>
  );
}
