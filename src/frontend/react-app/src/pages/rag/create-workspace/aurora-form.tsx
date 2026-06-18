import {
  Container,
  ExpandableSection,
  FormField,
  Header,
  Input,
  RadioGroup,
  RadioGroupProps,
  SpaceBetween,
  Toggle,
} from "@cloudscape-design/components";

import { AuroraWorkspaceCreateInput } from "../../../common/types";

import EmbeddingSelector from "./embeddings-selector-field";
import { LanguageSelectorField } from "./language-selector-field";
import { CrossEncoderSelectorField } from "./cross-encoder-selector-field";
// import { ChunkSelectorField } from "./chunks-selector";
import { HybridSearchField } from "./hybrid-search-field";
import { useState } from "react";
import { useTranslation } from "react-i18next";

export interface AuroraFormProps {
  data: AuroraWorkspaceCreateInput;
  crossEncodingEnabled: boolean;
  onChange: (data: Partial<AuroraWorkspaceCreateInput>) => void;
  errors: Record<string, string | string[]>;
  submitting: boolean;
  metrics: RadioGroupProps.RadioButtonDefinition[];
}

export default function AuroraForm(props: AuroraFormProps) {
  const { t } = useTranslation();
  return (
    <Container
      header={<Header variant="h2">{t("rag.page.create-workspace.form.aurora.header")}</Header>}
      footer={
        <AuroraFooter
          data={props.data}
          crossEncodingEnabled={props.crossEncodingEnabled}
          onChange={props.onChange}
          errors={props.errors}
          submitting={props.submitting}
          metrics={props.metrics}
        />
      }
    >
      <SpaceBetween size="l">
        <FormField label={t("rag.page.create-workspace.form.common.workspace-name.label")} errorText={props.errors.name}>
          <Input
            placeholder={t("rag.page.create-workspace.form.common.workspace-name.placeholder")}
            data-locator="name"
            disabled={props.submitting}
            value={props.data.name}
            onChange={({ detail: { value } }) =>
              props.onChange({ name: value })
            }
          />
        </FormField>

        <EmbeddingSelector
          errors={props.errors}
          submitting={props.submitting}
          selectedModel={props.data.embeddingsModel}
          onChange={props.onChange}
        />
        <LanguageSelectorField
          errors={props.errors}
          onChange={props.onChange}
          submitting={props.submitting}
          selectedLanguages={props.data.languages}
        />
        <FormField
          label={t("rag.page.create-workspace.form.common.additional-settings.custom-loaders.label")}
          description={t("rag.page.create-workspace.form.common.additional-settings.custom-loaders.description")}
        >
          <Toggle
            disabled={props.submitting}
            checked={props.data.useCustomLoaders || false}
            onChange={({ detail: { checked } }: { detail: { checked: boolean } }) =>
              props.onChange({ useCustomLoaders: checked })
            }
          >
            {t("rag.page.create-workspace.form.common.additional-settings.custom-loaders.toggle")}
          </Toggle>
        </FormField>
      </SpaceBetween>
    </Container>
  );
}

function AuroraFooter(props: {
  data: AuroraWorkspaceCreateInput;
  crossEncodingEnabled: boolean;
  onChange: (data: Partial<AuroraWorkspaceCreateInput>) => void;
  errors: Record<string, string | string[]>;
  submitting: boolean;
  metrics: RadioGroupProps.RadioButtonDefinition[];
}) {
  const { t } = useTranslation();
  const [noEncodingSelected, setNoEncodingSelected] = useState(
    !props.crossEncodingEnabled
  );
  return (
    <ExpandableSection headerText={t("rag.page.create-workspace.form.common.additional-settings.header")} variant="footer">
      <SpaceBetween size="l">
        <FormField
          label={t("rag.page.create-workspace.form.aurora.metric.label")}
          stretch={true}
          errorText={props.errors.metric}
        >
          <RadioGroup
            items={props.metrics.map((item) => {
              return {
                ...item,
                disabled: props.submitting,
              };
            })}
            value={props.data.metric}
            onChange={({ detail: { value } }) =>
              props.onChange({ metric: value })
            }
          />
        </FormField>
        <FormField
          label={t("rag.page.create-workspace.form.aurora.indexing.label")}
          description={t("rag.page.create-workspace.form.aurora.indexing.description")}
          errorText={props.errors.index}
        >
          <Toggle
            disabled={props.submitting}
            checked={props.data.index}
            onChange={({ detail: { checked } }) =>
              props.onChange({ index: checked })
            }
          >
            {t("rag.page.create-workspace.form.aurora.indexing.create-index-toggle")}
          </Toggle>
        </FormField>
        <CrossEncoderSelectorField
          errors={props.errors}
          submitting={props.submitting}
          disabled={!props.crossEncodingEnabled}
          selectedModel={props.data.crossEncoderModel}
          onChange={(data) => {
            setNoEncodingSelected(data.crossEncoderModel?.value === "__none__");
            props.onChange(data);
          }}
        />
        {/*(2025-03-18) KSH: 하이브리드 검색이 크로스인코더에 종속될 필요는 없어서 조건 분리*/}
        <HybridSearchField
          submitting={props.submitting}
          // disabled={!props.crossEncodingEnabled || noEncodingSelected}
          disabled={noEncodingSelected && false}
          errors={props.errors}
          checked={props.data.hybridSearch && props.crossEncodingEnabled}
          onChange={props.onChange}
        />
        // TODO ChunkSelectorField 정리 후 다시 반영
        {/*<ChunkSelectorField*/}
        {/*  submitting={props.submitting}*/}
        {/*  onChange={props.onChange}*/}
        {/*  data={props.data}*/}
        {/*  errors={props.errors}*/}
        {/*/>*/}
      </SpaceBetween>
    </ExpandableSection>
  );
}
