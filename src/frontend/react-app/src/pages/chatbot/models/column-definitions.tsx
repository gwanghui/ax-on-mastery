import { TableProps } from "@cloudscape-design/components";
import {
  PropertyFilterProperty,
  PropertyFilterOperator,
} from "@cloudscape-design/collection-hooks";
import { Model } from "../../../API";
import { useTranslation } from "react-i18next";

export const ModelsColumnDefinitions = (): TableProps.ColumnDefinition<Model>[] => {
  const { t } = useTranslation();
  return [
    {
      id: "provider",
      header: t('models.page.table.header.provider'),
      sortingField: "provider",
      cell: (item: Model) => item.provider,
    },
    {
      id: "name",
      header: t('models.page.table.header.name'),
      sortingField: "name",
      cell: (item: Model) => item.name,
      isRowHeader: true,
    },
    {
      id: "ragSupported",
      header: t('models.page.table.header.rag-supported'),
      sortingField: "ragSupported",
      cell: (item: Model) => (item.ragSupported ? "Yes" : "No"),
    },
    {
      id: "inputModalities",
      header: t('models.page.table.header.input-modalities'),
      sortingField: "inputModalities",
      cell: (item: Model) => item.inputModalities.join(", "),
    },
    {
      id: "outputModalities",
      header: t('models.page.table.header.output-modalities'),
      sortingField: "outputModalities",
      cell: (item: Model) => item.outputModalities.join(", "),
    },
    {
      id: "streaming",
      header: t('models.page.table.header.streaming'),
      sortingField: "streaming",
      cell: (item: Model) => (item.streaming ? "Yes" : "No"),
    },
  ];
}

export const ModelsColumnFilteringProperties = (): PropertyFilterProperty[] => {
  const { t } = useTranslation();
  return [
    {
      propertyLabel: t('models.page.table.header.provider'),
      key: "provider",
      groupValuesLabel: "Provider values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t('models.page.table.header.name'),
      key: "name",
      groupValuesLabel: "Name values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t('models.page.table.header.rag-supported'),
      key: "ragSupported",
      groupValuesLabel: "RAG Supported values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t('models.page.table.header.input-modalities'),
      key: "inputModalities",
      groupValuesLabel: "Input modalities values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t('models.page.table.header.output-modalities'),
      key: "outputModalities",
      groupValuesLabel: "Output modalities values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t('models.page.table.header.streaming'),
      key: "streaming",
      groupValuesLabel: "Streaming values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
  ].sort((a, b) => a.propertyLabel.localeCompare(b.propertyLabel));
}
