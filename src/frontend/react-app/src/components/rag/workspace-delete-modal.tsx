import {
  Modal,
  Box,
  SpaceBetween,
  Button,
  Alert,
} from "@cloudscape-design/components";
import { Workspace } from "../../API";
import { useTranslation } from "react-i18next";

export interface WorkspaceDeleteModalProps {
  visible: boolean;
  workspace?: Workspace;
  onDelete: () => void;
  onDiscard: () => void;
}

export default function WorkspaceDeleteModal(props: WorkspaceDeleteModalProps) {
  const { t } = useTranslation();
  return (
    <Modal
      visible={props.visible}
      onDismiss={props.onDiscard}
      header={t("rag.page.workspaces.dialog.delete.header")}
      closeAriaLabel="Close dialog"
      footer={
        <Box float="right">
          <SpaceBetween direction="horizontal" size="xs">
            <Button variant="link" onClick={props.onDiscard}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={props.onDelete}
              data-testid="submit"
            >
              Delete
            </Button>
          </SpaceBetween>
        </Box>
      }
    >
      {props.workspace && (
        <SpaceBetween size="m">
          <Box variant="span">
            {t("rag.page.workspaces.dialog.delete.message")}
            <Box variant="span" fontWeight="bold">
              {props.workspace.name}
            </Box>
            ? {t("rag.page.workspaces.dialog.delete.warning-undo-impossible")}
          </Box>
          <Box variant="span">{t("rag.page.workspaces.dialog.delete.workspace-id")}: {props.workspace.id}</Box>
          <Alert statusIconAriaLabel="Info">
            {t("rag.page.workspaces.dialog.delete.proceeding-with-this-action")}
          </Alert>
        </SpaceBetween>
      )}
    </Modal>
  );
}
