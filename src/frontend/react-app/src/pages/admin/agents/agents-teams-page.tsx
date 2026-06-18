import { BreadcrumbGroup } from "@cloudscape-design/components";
import useOnFollow from "../../../common/hooks/use-on-follow";
import BaseAppLayout from "../../../components/base-app-layout";
import { useTranslatedConstants } from "../../../common/constants";
import AgentTeamTable from "./agent-team-table";
import { useTranslation } from "react-i18next";

export default function AgentsTeamsPage() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const onFollow = useOnFollow();

  return (
    <BaseAppLayout
      contentType="table"
      breadcrumbs={
        <BreadcrumbGroup
          onFollow={onFollow}
          items={[
            { text: CHATBOT_NAME, href: "/" },
            { text: t("breadcrumb.agents", "Agents"), href: "/agents" },
            { text: t("breadcrumb.teams", "Teams"), href: "/agents/teams" },
          ]}
        />
      }
      content={<AgentTeamTable />}
    />
  );
}
