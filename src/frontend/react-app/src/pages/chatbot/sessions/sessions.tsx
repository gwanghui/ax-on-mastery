import { useState } from "react";
import BaseAppLayout from "../../../components/base-app-layout";
import Sessions from "../../../components/chatbot/sessions";
import { BreadcrumbGroup } from "@cloudscape-design/components";
import { useTranslatedConstants } from "../../../common/constants";
import useOnFollow from "../../../common/hooks/use-on-follow";
import { useTranslation } from "react-i18next";

export default function SessionPage() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const [toolsOpen, setToolsOpen] = useState(false);
  const onFollow = useOnFollow();

  return (
    <BaseAppLayout
      contentType="table"
      toolsOpen={toolsOpen}
      onToolsChange={(e) => setToolsOpen(e.detail.open)}
      breadcrumbs={
        <BreadcrumbGroup
          onFollow={onFollow}
          items={[
            {
              text: CHATBOT_NAME,
              href: "/",
            },
            {
              text: t("breadcrumb.sessions"),
              href: "/chatbot/sessions",
            },
          ]}
        />
      }
      content={<Sessions toolsOpen={true} />}
    />
  );
}
