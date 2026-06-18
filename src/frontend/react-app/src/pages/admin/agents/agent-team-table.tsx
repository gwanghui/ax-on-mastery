import { useCallback, useContext, useEffect, useState } from "react";
import {
  Table,
  Header,
  SpaceBetween,
  Button,
  StatusIndicator,
  Box,
  Modal,
} from "@cloudscape-design/components";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { AgentTeam, AgentTeamStatus } from "../../../API";
import { ApiClient } from "../../../common/api-client/api-client";
import { AppContext } from "../../../common/app-context";
import CreateTeamModal from "./create-team-modal";

export default function AgentTeamTable() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const appContext = useContext(AppContext);
  const [teams, setTeams] = useState<AgentTeam[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [selectedTeams, setSelectedTeams] = useState<AgentTeam[]>([]);

  const loadTeams = useCallback(async (showLoadingState = true) => {
    if (!appContext) return;
    if (showLoadingState) setLoading(true);
    try {
      const apiClient = new ApiClient(appContext);
      const result = await apiClient.agentTeams.listTeams();
      setTeams(result);
    } catch (e) {
      console.error("Failed to load teams", e);
    } finally {
      setLoading(false);
    }
  }, [appContext]);

  useEffect(() => {
    loadTeams();
  }, [loadTeams]);

  // Auto-refresh when teams are CREATING
  useEffect(() => {
    const hasCreating = teams.some((t) => t.status === AgentTeamStatus.CREATING);
    if (!hasCreating) return;
    const interval = setInterval(() => loadTeams(false), 10000);
    return () => clearInterval(interval);
  }, [teams, loadTeams]);

  const isOnlyOneSelected = selectedTeams.length === 1;
  const canDelete = isOnlyOneSelected && selectedTeams[0]?.status !== AgentTeamStatus.CREATING;

  const handleViewDetails = () => {
    if (!isOnlyOneSelected) return;
    navigate(`/agents/teams/${selectedTeams[0].teamId}`);
  };

  const handleDelete = async () => {
    if (!canDelete || !appContext) return;
    const teamToDelete = selectedTeams[0];
    setShowDeleteModal(false);
    // 즉시 UI에 DELETING 상태 반영
    setTeams((prev) => prev.map((t) =>
      t.teamId === teamToDelete.teamId ? { ...t, status: AgentTeamStatus.DELETING } : t
    ));
    setSelectedTeams([]);
    try {
      const apiClient = new ApiClient(appContext);
      await apiClient.agentTeams.deleteTeam(teamToDelete.teamId);
      // 삭제 완료 후 목록에서 제거
      setTeams((prev) => prev.filter((t) => t.teamId !== teamToDelete.teamId));
    } catch (e) {
      console.error("Failed to delete team", e);
      loadTeams(); // 실패 시 원래 상태로 복원
    }
  };

  const statusIndicator = (status: AgentTeamStatus) => {
    switch (status) {
      case AgentTeamStatus.READY:
        return <StatusIndicator type="success">{t("admin.page.agents.teams.status.ready")}</StatusIndicator>;
      case AgentTeamStatus.CREATING:
        return <StatusIndicator type="in-progress">{t("admin.page.agents.teams.status.creating")}</StatusIndicator>;
      case AgentTeamStatus.FAILED:
        return <StatusIndicator type="error">{t("admin.page.agents.teams.status.failed")}</StatusIndicator>;
      case AgentTeamStatus.DELETING:
        return <StatusIndicator type="stopped">{t("admin.page.agents.teams.status.deleting")}</StatusIndicator>;
      default:
        return <StatusIndicator type="info">{status}</StatusIndicator>;
    }
  };

  return (
    <>
      <Table
        loading={loading}
        items={teams}
        selectionType="single"
        selectedItems={selectedTeams}
        onSelectionChange={({ detail }) => setSelectedTeams(detail.selectedItems as AgentTeam[])}
        trackBy="teamId"
        columnDefinitions={[
          {
            id: "teamName",
            header: t("admin.page.agents.teams.column.name"),
            cell: (item) => item.teamName,
          },
          {
            id: "agentCount",
            header: t("admin.page.agents.teams.column.agents"),
            cell: (item) => item.agentArns?.length ?? 0,
          },
          {
            id: "status",
            header: t("admin.page.agents.teams.column.status"),
            cell: (item) => statusIndicator(item.status),
          },
          {
            id: "creator",
            header: t("admin.page.agents.teams.column.creator", "생성자"),
            cell: (item) => (item as any).userEmail || item.userId || "-",
          },
          {
            id: "createdAt",
            header: t("admin.page.agents.teams.column.created"),
            cell: (item) => item.createdAt ? new Date(item.createdAt).toLocaleDateString() : "-",
          },
          {
            id: "lastAccessedAt",
            header: t("admin.page.agents.teams.column.lastUsed"),
            cell: (item) => item.lastAccessedAt ? new Date(item.lastAccessedAt).toLocaleDateString() : "-",
          },
        ]}
        header={
          <Header
            actions={
              <SpaceBetween direction="horizontal" size="xs">
                <Button iconName="refresh" onClick={() => loadTeams()} />
                <Button disabled={!isOnlyOneSelected} onClick={handleViewDetails}>
                  {t("admin.page.agents.teams.button.viewDetails")}
                </Button>
                <Button disabled={!canDelete} onClick={() => setShowDeleteModal(true)}>
                  {t("admin.page.agents.teams.button.delete")}
                </Button>
                <Button variant="primary" onClick={() => setShowCreateModal(true)}>
                  {t("admin.page.agents.teams.button.create")}
                </Button>
              </SpaceBetween>
            }
          >
            {t("admin.page.agents.teams.title")}
          </Header>
        }
        empty={
          <Box textAlign="center" padding="l">
            {t("admin.page.agents.teams.empty")}
          </Box>
        }
      />
      {showCreateModal && (
        <CreateTeamModal
          visible={showCreateModal}
          onDismiss={() => setShowCreateModal(false)}
          onCreated={() => {
            setShowCreateModal(false);
            loadTeams();
          }}
        />
      )}
      <Modal
        visible={showDeleteModal}
        onDismiss={() => setShowDeleteModal(false)}
        header={t("admin.page.agents.teams.delete-confirm.header")}
        footer={
          <SpaceBetween direction="horizontal" size="xs">
            <Button onClick={() => setShowDeleteModal(false)}>{t("admin.page.agents.teams.button.cancel")}</Button>
            <Button variant="primary" onClick={handleDelete}>{t("admin.page.agents.teams.button.confirmDelete")}</Button>
          </SpaceBetween>
        }
      >
        {selectedTeams.length > 0 && t("admin.page.agents.teams.delete-confirm.body", { name: selectedTeams[0].teamName })}
      </Modal>
    </>
  );
}
