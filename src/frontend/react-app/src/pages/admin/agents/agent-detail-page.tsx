import { BreadcrumbGroup } from "@cloudscape-design/components";
import useOnFollow from "../../../common/hooks/use-on-follow";
import BaseAppLayout from "../../../components/base-app-layout";
import { useTranslatedConstants } from "../../../common/constants";
import { useTranslation } from "react-i18next";
import AgentDetail from "./agent-detail";

export default function AgentDetailPage() {
  const { CHATBOT_NAME } = useTranslatedConstants();
  const { t } = useTranslation();
  const onFollow = useOnFollow();

  return (
    <BaseAppLayout
      contentType="default"
      breadcrumbs={
        <BreadcrumbGroup
          onFollow={onFollow}
          items={[
            {
              text: CHATBOT_NAME,
              href: "/",
            },
            {
              text: t("breadcrumb.agents"),
              href: "/agents",
            },
            {
              text: t("admin.page.agents.detail.breadcrumb"),
              href: "#",
            },
          ]}
        />
      }
      content={<AgentDetail />}
    />
  );
}
