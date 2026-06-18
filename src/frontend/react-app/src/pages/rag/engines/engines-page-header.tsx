import { Header, HeaderProps } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";

interface EnginesPageHeaderProps extends HeaderProps {
  title?: string;
}

export function EnginesPageHeader({
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  title = "Engines",
  ...props
}: EnginesPageHeaderProps) {
  const { t } = useTranslation();
  return (
    <Header
      variant="awsui-h1-sticky"
      {...props}
      description={t("rag.page.engines.description")}
    >
      {t("rag.page.engines.title")}
    </Header>
  );
}
