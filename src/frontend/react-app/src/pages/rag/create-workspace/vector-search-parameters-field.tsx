import { useTranslation } from "react-i18next";
import { FormField, Input, Select, SelectProps, SpaceBetween } from "@cloudscape-design/components";
import { OpenSearchWorkspaceCreateInput } from "../../../common/types";

interface VectorSearchParametersProps {
  data: Record<string, string | number | SelectProps.Option>;
  onChange: (data: Partial<OpenSearchWorkspaceCreateInput>) => void;
  submitting: boolean;
  errors: Record<string, string | string[]>;
}

export function VectorSearchParametersField(props: VectorSearchParametersProps) {
  const { t } = useTranslation();

  const aossEngineOptions = [
    { label: "FAISS", value: "faiss" },
    { label: "Lucene", value: "lucene" },
    { label: "nmslib (deprecated)", value: "nmslib" },
  ]

  const _selectedAossEngineOption = props.data["aoss_engine"] as SelectProps.Option;
  let similarityMetricOptions = null;
  if (_selectedAossEngineOption.value === "faiss") {
    similarityMetricOptions = [
      { label: "L2", value: "l2" },
      { label: "Inner Product", value: "innerproduct" },
      { label: "Cosine Similarity", value: "cosinesimil" },
    ]
  } else if (_selectedAossEngineOption.value === "lucene") {
    similarityMetricOptions = [
      { label: "L2", value: "l2" },
      { label: "Cosine Similarity", value: "cosinesimil" },
      { label: "Inner Product", value: "innerproduct" },
    ]
  } else {  // nmslib
    similarityMetricOptions = [
      { label: "L2", value: "l2" },
      { label: "Inner Product", value: "innerproduct" },
      { label: "Cosine Similarity", value: "cosinesimil" },
      { label: "L1", value: "l1" },
      { label: "L∞", value: "linf" },
    ]
  }

  // ---------------------------------------------------------------------------

  return (
    <SpaceBetween size="m">

      {/* aoss_engine */}

      <FormField
        label={t("rag.page.create-workspace.form.common.vector-search-parameters.aoss-engine.label")}
        description={t("rag.page.create-workspace.form.common.vector-search-parameters.aoss-engine.description")}
        errorText={props.errors.aossEngine}
      >

        <Select
          options={aossEngineOptions}
          selectedOption={_selectedAossEngineOption}
          disabled={props.submitting}
          statusType="finished"
          placeholder={t("rag.page.create-workspace.form.common.vector-search-parameters.aoss-engine.placeholder")}
          selectedAriaLabel="Selected"
          onChange={({ detail: { selectedOption } }) => {
            props.data["aoss_engine"] = selectedOption;
            props.onChange({
              vectorSearchParameters: props.data
            });
          }}
        />
      </FormField>

      {/* similarity_metric */}

      <FormField
        label={t("rag.page.create-workspace.form.common.vector-search-parameters.similarity-metric.label")}
        description={t("rag.page.create-workspace.form.common.vector-search-parameters.similarity-metric.description")}
        errorText={props.errors.mValue}
      >

        <Select
          options={similarityMetricOptions}
          selectedOption={props.data["similarity_metric"] as SelectProps.Option}
          disabled={props.submitting}
          statusType="finished"
          placeholder={t("rag.page.create-workspace.form.common.vector-search-parameters.similarity-metric.placeholder")}
          selectedAriaLabel="Selected"
          onChange={({ detail: { selectedOption } }) => {
            props.data["similarity_metric"] = selectedOption;
            props.onChange({
              vectorSearchParameters: props.data
            });
          }}
        />
      </FormField>

      {/* m_value */}

      <FormField
        label={t("rag.page.create-workspace.form.common.vector-search-parameters.m.label")}
        description={t("rag.page.create-workspace.form.common.vector-search-parameters.m.description")}
        errorText={props.errors.mValue}
      >

        <Input
          type="number"
          value={props.data["m_value"] as string}
          disabled={props.submitting}
          onChange={({ detail: { value } }) => {
            props.data["m_value"] = value;
            props.onChange({
              vectorSearchParameters: props.data
            });
          }}
        />
      </FormField>

      {/* ef_construction */}

      <FormField
        label={t("rag.page.create-workspace.form.common.vector-search-parameters.ef-construction.label")}
        description={t("rag.page.create-workspace.form.common.vector-search-parameters.ef-construction.description")}
        errorText={props.errors.efConstruction}
      >
        <Input
          type="number"
          value={props.data["ef_construction"] as string}
          disabled={props.submitting}
          onChange={({ detail: { value } }) => {
            props.data["ef_construction"] = value;
            props.onChange({
              vectorSearchParameters: props.data
            });
          }}
        />
      </FormField>

      {/* ef_search */}

      { _selectedAossEngineOption.value !== "lucene" &&
        <FormField
          label={t("rag.page.create-workspace.form.common.vector-search-parameters.ef-search.label")}
          description={t("rag.page.create-workspace.form.common.vector-search-parameters.ef-search.description")}
          errorText={props.errors.efSearch}
        >
          <Input
            type="number"
            value={props.data["ef_search"] as string}
            disabled={props.submitting}
            onChange={({ detail: { value } }) => {
              props.data["ef_search"] = value;
              props.onChange({
                vectorSearchParameters: props.data
              });
            }}
          />
        </FormField>
      }
    </SpaceBetween>
  );
}
