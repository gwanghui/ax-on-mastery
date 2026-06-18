import { Header } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";

export function ManageApplicationHeader() {
  const { t } = useTranslation();
  return (
    <Header
      variant="h1"
      description={t("admin.page.applications.manage-application.description")}
    >
      {t("admin.page.applications.manage-application.header")}
    </Header>
  );
}
