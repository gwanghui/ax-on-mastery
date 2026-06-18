import {
  ColumnLayout,
  SpaceBetween,
  Box,
  StatusIndicator,
  Container,
  Header,
} from "@cloudscape-design/components";
import { useTranslatedConstants} from "../../../common/constants.ts";
import { Workspace } from "../../../API";
import { useTranslation } from "react-i18next";

export interface AuroraWorkspaceSettingsProps {
  workspace: Workspace;
}

export default function AuroraWorkspaceSettings(
  props: AuroraWorkspaceSettingsProps
) {
  const { t } = useTranslation();
  const { Labels } = useTranslatedConstants();
  return (
    <Container header={<Header variant="h2">{t("rag.page.workspace-settings.aurora.header")}</Header>}>
      <ColumnLayout columns={3} variant="text-grid">
        <SpaceBetween size="l">
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.workspace-id.label")}</Box>
            <div>{props.workspace.id}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.engine.label")}</Box>
            <div>{Labels.engineMap[props.workspace.engine]}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.name.label")}</Box>
            <div>{props.workspace.name}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.languages.label")}</Box>
            <div>
              {(props.workspace.languages ?? [])
                .map((c) => Labels.languageMap.get(c!))
                .join(", ")}
            </div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.status.label")}</Box>
            <div>
              <StatusIndicator
                type={Labels.statusTypeMap[props.workspace.status!]}
                data-locator="workspace-status"
              >
                {Labels.statusMap[props.workspace.status!]}
              </StatusIndicator>
            </div>
          </div>
        </SpaceBetween>
        <SpaceBetween size="l">
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.embeddings-provider.label")}</Box>
            <div>{props.workspace.embeddingsModelProvider}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.embeddings-model.label")}</Box>
            <div>{props.workspace.embeddingsModelName}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.embeddings-dimension.label")}</Box>
            <div>{props.workspace.embeddingsModelDimensions}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.cross-encoder-provider.label")}</Box>
            <div>{props.workspace.crossEncoderModelProvider ?? "None"}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.cross-encoder-model.label")}</Box>
            <div>{props.workspace.crossEncoderModelName ?? "None"}</div>
          </div>
        </SpaceBetween>
        <SpaceBetween size="l">
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.metric.label")}</Box>
            <div>
              {
                Labels.distanceFunctionScoreMapAurora[
                  props.workspace.metric ?? ""
                ]
              }
            </div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.aurora.additional-settings.indexing.label")}</Box>
            <div>{props.workspace.index ? "yes" : "no"}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.hybrid-search.label")}</Box>
            <div>{props.workspace.hybridSearch ? "Yes" : "No"}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.chunk-size.label")}</Box>
            <div>{props.workspace.chunkSize}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.chunk-overlap.label")}</Box>
            <div>{props.workspace.chunkOverlap}</div>
          </div>
        </SpaceBetween>
      </ColumnLayout>
    </Container>
  );
}
