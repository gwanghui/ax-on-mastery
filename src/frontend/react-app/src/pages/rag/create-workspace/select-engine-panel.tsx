import {
  Container,
  Header,
  FormField,
  Tiles,
} from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";

export default function SelectEnginePanel(props: {
  engine: string;
  engines: Map<string, boolean>;
  setEngine: (engine: string) => void;
}) {
  const { t } = useTranslation();
  return (
    <Container header={<Header variant="h2">{t("rag.page.create-workspace.container.vector-engine.header")}</Header>}>
      <FormField label={t("rag.page.create-workspace.container.vector-engine.label")} stretch={true}>
        <Tiles
          items={[
            {
              value: "aurora",
              label: "Aurora Serverless v2 PostgreSQL (pgvector)",
              description: t("rag.page.create-workspace.container.vector-engine.description.aurora"),
              disabled: props.engines.get("aurora") !== true,
            },
            {
              value: "opensearch",
              label: "Amazon OpenSearch Serverless",
              description: t("rag.page.create-workspace.container.vector-engine.description.opensearch"),
              disabled: props.engines.get("opensearch") !== true,
            },
            {
              value: "kendra",
              label: "Amazon Kendra",
              description: t("rag.page.create-workspace.container.vector-engine.description.kendra"),
              disabled: props.engines.get("kendra") !== true,
            },
            {
              value: "bedrock_kb",
              label: "Amazon Bedrock Knowledge Base",
              description: t("rag.page.create-workspace.container.vector-engine.description.bedrock_kb"),
              disabled: props.engines.get("bedrock_kb") !== true,
            },
          ]}
          value={props.engine}
          onChange={(e) => props.setEngine(e.detail.value)}
        />
      </FormField>
    </Container>
  );
}
