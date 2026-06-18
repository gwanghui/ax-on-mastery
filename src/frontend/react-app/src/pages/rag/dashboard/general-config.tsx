import {
  Container,
  ColumnLayout,
  Box,
  Header,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { Utils } from "../../../common/utils";

export interface WorkspacesStatistics {
  count: number;
  documents: number;
  vectors: number;
  sizeInBytes: number;
}

export interface GeneralConfigProps {
  statistics: WorkspacesStatistics | null;
}

export default function GeneralConfig(props: GeneralConfigProps) {
  const { t } = useTranslation();
  return (
    <Container header={<Header variant="h2">{t('rag.page.dashboard.statistics.title')}</Header>}>
      <ColumnLayout columns={4} variant="text-grid">
        <div>
          <Box variant="awsui-key-label">{t('rag.page.dashboard.statistics.workspaces')}</Box>
          <div style={{ padding: "0.8rem 0", fontSize: "2.5rem" }}>
            {!props.statistics ? "-" : props.statistics.count}
          </div>
        </div>
        <div>
          <Box variant="awsui-key-label">{t('rag.page.dashboard.statistics.documents')}</Box>
          <div style={{ padding: "0.8rem 0", fontSize: "2.5rem" }}>
            {!props.statistics ? "-" : props.statistics.documents}
          </div>
        </div>
        <div>
          <Box variant="awsui-key-label">{t('rag.page.dashboard.statistics.vectors')}</Box>
          <div style={{ padding: "0.8rem 0", fontSize: "2.5rem" }}>
            {" "}
            {!props.statistics ? "-" : props.statistics.vectors}
          </div>
        </div>
        <div>
          <Box variant="awsui-key-label">{t('rag.page.dashboard.statistics.size')}</Box>
          <div style={{ padding: "0.8rem 0", fontSize: "2.5rem" }}>
            {!props.statistics
              ? "-"
              : Utils.bytesToSize(props.statistics.sizeInBytes)}
          </div>
        </div>
      </ColumnLayout>
    </Container>
  );
}
