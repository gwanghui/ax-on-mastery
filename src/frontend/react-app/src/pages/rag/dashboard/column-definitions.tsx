import { StatusIndicator, TableProps } from "@cloudscape-design/components";
import {
  PropertyFilterProperty,
  PropertyFilterOperator,
} from "@cloudscape-design/collection-hooks";
import { DateTime } from "luxon";
import RouterLink from "../../../components/wrappers/router-link";
import { Workspace } from "../../../API";
import { useTranslation } from "react-i18next";
import { useTranslatedConstants } from "../../../common/constants";

export const WorkspacesColumnDefinitions = (): TableProps.ColumnDefinition<Workspace>[] => {
  const { t } = useTranslation();
  const { Labels } = useTranslatedConstants();
  return [
    {
      id: "name",
      header: t("rag.page.dashboard.workspaces.table.header.name"),
      sortingField: "name",
      cell: (item: Workspace) => (
        <RouterLink href={`/rag/workspaces/${item.id}`}>{item.name}</RouterLink>
      ),
      isRowHeader: true,
    },
    {
      id: "id",
      header: "ID",
      sortingField: "id",
      cell: (item: Workspace) => item.id,
    },
    {
      id: "engine",
      header: t("rag.page.dashboard.workspaces.table.header.engine"),
      sortingField: "engine",
      cell: (item: Workspace) => Labels.engineMap[item.engine],
    },
    {
      id: "parsingStrategy",
      header: t("rag.page.dashboard.workspaces.table.header.parsing-strategy"),
      sortingField: "parsingStrategy",
      cell: (item: Workspace) => item.parsingStrategy ?? "N/A",
    },
    {
      id: "chunkingStrategy",
      header: t("rag.page.dashboard.workspaces.table.header.chunking-strategy"),
      sortingField: "chunkingStrategy",
      cell: (item: Workspace) => item.chunkingStrategy ?? "N/A",
    },
    {
      id: "status",
      header: t("rag.page.dashboard.workspaces.table.header.status"),
      sortingField: "status",
      cell: (item) => (
        <StatusIndicator type={Labels.statusTypeMap[item.status!]}>
          {Labels.statusMap[item.status!]}
        </StatusIndicator>
      ),
      minWidth: 120,
    },
    {
      id: "vectors",
      header: t("rag.page.dashboard.workspaces.table.header.vectors"),
      sortingField: "vectors",
      cell: (item: Workspace) => item.vectors,
    },
    {
      id: "documents",
      header: t("rag.page.dashboard.workspaces.table.header.documents"),
      sortingField: "documents",
      cell: (item: Workspace) => item.documents,
    },
    {
      id: "timestamp",
      header: t("rag.page.dashboard.workspaces.table.header.creation-date"),
      sortingField: "timestamp",
      cell: (item: Workspace) =>
        DateTime.fromISO(new Date(item.createdAt).toISOString()).toLocaleString(
          DateTime.DATETIME_SHORT
        ),
      sortingComparator(a, b) {
        return a.createdAt.localeCompare(b.createdAt);
      },
    },
  ];
}

export const WorkspaceColumnSortingProperties = (): PropertyFilterProperty[] => {
  const { t } = useTranslation();
  return [
    {
      propertyLabel: t("rag.page.dashboard.workspaces.table.header.name"),
      key: "name",
      groupValuesLabel: "Name values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t("rag.page.dashboard.workspaces.table.header.engine"),
      key: "engine",
      groupValuesLabel: "Engine values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t("rag.page.dashboard.workspaces.table.header.parsing-strategy"),
      key: "parsingStrategy",
      groupValuesLabel: "Parsing Strategy values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t("rag.page.dashboard.workspaces.table.header.chunking-strategy"),
      key: "chunkingStrategy",
      groupValuesLabel: "Chunking Strategy values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t("rag.page.dashboard.workspaces.table.header.status"),
      key: "status",
      groupValuesLabel: "Status values",
      operators: [":", "!:", "=", "!="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t("rag.page.dashboard.workspaces.table.header.vectors"),
      key: "vectors",
      groupValuesLabel: "Vectors",
      defaultOperator: ">" as PropertyFilterOperator,
      operators: ["<", "<=", ">", ">="] as PropertyFilterOperator[],
    },
    {
      propertyLabel: t("rag.page.dashboard.workspaces.table.header.documents"),
      key: "documents",
      groupValuesLabel: "Documents",
      defaultOperator: ">" as PropertyFilterOperator,
      operators: ["<", "<=", ">", ">="] as PropertyFilterOperator[],
    },
  ].sort((a, b) => a.propertyLabel.localeCompare(b.propertyLabel));
}
