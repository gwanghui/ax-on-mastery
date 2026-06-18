import { useContext, useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { BreadcrumbGroup } from "@cloudscape-design/components";
import useOnFollow from "../../../common/hooks/use-on-follow";
import BaseAppLayout from "../../../components/base-app-layout";
import { useTranslatedConstants } from "../../../common/constants";
import { useTranslation } from "react-i18next";
import { AgentTeam } from "../../../API";
import { ApiClient } from "../../../common/api-client/api-client";
import { AppContext } from "../../../common/app-context";
import AgentTeamDetail from "./agent-team-detail";

export default function AgentTeamDetailPage() {
  const { t } = useTranslation();
  const { teamId } = useParams<{ teamId: string }>();
  const navigate = useNavigate();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const onFollow = useOnFollow();
  const appContext = useContext(AppContext);
  const apiClient = appContext ? new ApiClient(appContext) : null;
  const [team, setTeam] = useState<AgentTeam | null>(null);

  const loadTeam = async () => {
    if (!teamId || !apiClient) return;
    try {
      const result = await apiClient.agentTeams.getTeam(teamId);
      setTeam(result);
    } catch (e) {
      console.error("Failed to load team", e);
    }
  };

  useEffect(() => { loadTeam(); }, [teamId]);

  const handleDelete = async () => {
    if (!teamId || !apiClient) return;
    await apiClient.agentTeams.deleteTeam(teamId);
    navigate("/agents");
  };

  return (
    <BaseAppLayout
      breadcrumbs={
        <BreadcrumbGroup
          onFollow={onFollow}
          items={[
            { text: CHATBOT_NAME, href: "/" },
            { text: t("breadcrumb.agents"), href: "/agents" },
            { text: team?.teamName ?? "Team", href: "#" },
          ]}
        />
      }
      content={team ? <AgentTeamDetail team={team} onRefresh={loadTeam} onDelete={handleDelete} /> : null}
    />
  );
}
