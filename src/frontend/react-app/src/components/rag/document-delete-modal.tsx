import {
  Modal,
  Box,
  SpaceBetween,
  Button,
  Alert,
} from "@cloudscape-design/components";
import { Document } from "../../API";
import { useTranslation } from "react-i18next";

export interface DocumentDeleteModalProps {
  visible: boolean;
  document?: Document;
  onDelete: () => void;
  onDiscard: () => void;
}

export default function DocumentDeleteModal(props: DocumentDeleteModalProps) {
  const { t } = useTranslation();
  return (
    <Modal
      visible={props.visible}
      onDismiss={props.onDiscard}
      header={t("rag.page.workspaces.dialog.delete-document.header")}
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
      {props.document && (
        <SpaceBetween size="m">
          <Box variant="span">
            {t("rag.page.workspaces.dialog.delete-document.message")}
            <Box variant="span" fontWeight="bold">
              {props.document.title}
            </Box>
            ? {t("rag.page.workspaces.dialog.delete-document.warning-undo-impossible")}
          </Box>
          <Box variant="span">{t("rag.page.workspaces.dialog.delete-document.document-id")}: {props.document.id}</Box>
          <Alert statusIconAriaLabel="Info">
            {t("rag.page.workspaces.dialog.delete-document.proceeding-with-this-action")}
          </Alert>
        </SpaceBetween>
      )}
    </Modal>
  );
}
