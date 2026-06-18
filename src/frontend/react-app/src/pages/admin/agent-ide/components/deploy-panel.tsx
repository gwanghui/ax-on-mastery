import {
  Box,
  Button,
  SpaceBetween,
  StatusIndicator,
  FormField,
  Input,
  Textarea,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { DeploymentState } from "../types";

interface DeployPanelProps {
  agentName: string;
  description: string;
  deploymentState: DeploymentState;
  hasUnsavedChanges: boolean;
  onAgentNameChange: (name: string) => void;
  onDescriptionChange: (description: string) => void;
  onSave: () => void;
  onDeploy: () => void;
}

export default function DeployPanel({
  agentName,
  description,
  deploymentState,
  hasUnsavedChanges,
  onAgentNameChange,
  onDescriptionChange,
  onSave,
  onDeploy,
}: DeployPanelProps) {
  const { t } = useTranslation();
  const isBusy =
    deploymentState.status === "saving" ||
    deploymentState.status === "packaging" ||
    deploymentState.status === "deploying";

  return (
    <Box padding="s">
      <SpaceBetween size="m">
        <FormField label={t("agentIde.deploy.agentName")}>
          <Input
            value={agentName}
            onChange={({ detail }) => onAgentNameChange(detail.value)}
            placeholder="my_agent"
            disabled={isBusy}
          />
        </FormField>
        <FormField label={t("agentIde.deploy.description")}>
          <Textarea
            value={description}
            onChange={({ detail }) => onDescriptionChange(detail.value)}
            placeholder={t("agentIde.deploy.descriptionPlaceholder")}
            rows={9}
            disabled={isBusy}
          />
        </FormField>
        <SpaceBetween size="xs" direction="horizontal">
          <Button
            onClick={onSave}
            disabled={!hasUnsavedChanges || isBusy}
            iconName="upload"
          >
            {t("agentIde.deploy.save")}
          </Button>
          <Button
            variant="primary"
            onClick={onDeploy}
            loading={isBusy}
            disabled={!agentName.trim()}
            iconName="caret-right-filled"
          >
            {t("agentIde.deploy.deployToAgentCore")}
          </Button>
        </SpaceBetween>
        {deploymentState.status !== "idle" && (
          <StatusIndicator
            type={
              deploymentState.status === "success"
                ? "success"
                : deploymentState.status === "error"
                  ? "error"
                  : "loading"
            }
          >
            {deploymentState.message ?? deploymentState.status}
          </StatusIndicator>
        )}
      </SpaceBetween>
    </Box>
  );
}
