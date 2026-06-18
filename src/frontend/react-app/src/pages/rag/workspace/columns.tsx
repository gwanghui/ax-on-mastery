import { Button, ButtonDropdown, Link, StatusIndicator } from "@cloudscape-design/components";
import { RagDocumentType } from "../../../common/types";
import { useTranslatedConstants } from "../../../common/constants";
import { DateTime } from "luxon";
import { Utils } from "../../../common/utils";
import "../../../styles/app.scss";
import { Document } from "../../../API";
import { useTranslation } from "react-i18next";
import { useContext, useState } from "react";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";

function ProcessingFilesCell({ item }: { item: Document }) {
  // const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [loading, setLoading] = useState(false);

  const isProcessed = item.status === "processed";

  const fileName = item.path ?? "";
  const lastDot = fileName.lastIndexOf(".");
  const baseName = lastDot > 0 ? fileName.substring(0, lastDot) : fileName;
  const ext = lastDot > 0 ? fileName.substring(lastDot + 1) : "";

  const openProcessingFile = async (suffix: string) => {
    if (!appContext) return;
    setLoading(true);
    try {
      const targetFileName = ext
        ? `${baseName}_${suffix}.${ext}`
        : `${baseName}_${suffix}`;
      const apiClient = new ApiClient(appContext);
      const result = await apiClient.documents.getProcessingFileURL(
        item.workspaceId,
        item.id,
        targetFileName
      );
      const url = result.data?.getProcessingFileURL;
      if (url) {
        window.open(url, "_blank", "noopener,noreferrer");
      }
    } catch (error) {
      console.error("Failed to get processing file URL:", error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <ButtonDropdown
      variant="inline-icon"
      expandToViewport
      loading={loading}
      disabled={!isProcessed}
      items={[
        {
          id: "layout",
          text: `${baseName}_layout.${ext}`,
        },
        {
          id: "span",
          text: `${baseName}_span.${ext}`,
        },
      ]}
      onItemClick={({ detail }) => {
        openProcessingFile(detail.id);
      }}
    />
  );
}

const FILES_COLUMN_DEFINITIONS = (parsingStrategy?: string) => {
  const { Labels } = useTranslatedConstants();
  const { t } = useTranslation();
  const isRagx = parsingStrategy === "ragx";

  const columns = [
    {
      id: "name",
      header: t("rag.page.workspaces.tab.files.columns.header.name"),
      cell: (item: Document) => item.path,
      isRowHeader: true,
    },
    {
      id: "status",
      header: t("rag.page.workspaces.tab.files.columns.header.status"),
      cell: (item: Document) => (
        <StatusIndicator type={Labels.statusTypeMap[item.status!]}>
          {Labels.statusMap[item.status!]}
        </StatusIndicator>
      ),
    },
    {
      id: "createdAt",
      header: t("rag.page.workspaces.tab.files.columns.header.upload-date"),
      cell: (item: Document) =>
        DateTime.fromISO(new Date(item.createdAt).toISOString()).toLocaleString(
          DateTime.DATETIME_SHORT
        ),
    },
    {
      id: "size",
      header: t("rag.page.workspaces.tab.files.columns.header.size"),
      cell: (item: Document) => Utils.bytesToSize(item.sizeInBytes!),
    },
    {
      id: "processingTime",
      header: t("rag.page.workspaces.tab.files.columns.header.processing-time"),
      cell: (item: Document) => item.processingTime ? item.processingTime : "-",
    },
  ];

  if (isRagx) {
    columns.push({
      id: "analysisResult",
      header: t("rag.page.workspaces.tab.files.columns.header.analysis-result"),
      cell: (item: Document) => <ProcessingFilesCell item={item} />,
    });
  }

  return columns;
}

const TEXTS_COLUMN_DEFINITIONS = () => {
  const { Labels } = useTranslatedConstants();
  const { t } = useTranslation();
  return [
    {
      id: "title",
      header: t("rag.page.workspaces.tab.texts.columns.header.title"),
      cell: (item: Document) => <>{Utils.textEllipsis(item.title ?? "", 100)}</>,
      isRowHeader: true,
    },
    {
      id: "status",
      header: t("rag.page.workspaces.tab.texts.columns.header.status"),
      cell: (item: Document) => (
        <StatusIndicator type={Labels.statusTypeMap[item.status!]}>
          {Labels.statusMap[item.status!]}
        </StatusIndicator>
      ),
    },
    {
      id: "createdAt",
      header: t("rag.page.workspaces.tab.texts.columns.header.upload-date"),
      cell: (item: Document) =>
        DateTime.fromISO(new Date(item.createdAt).toISOString()).toLocaleString(
          DateTime.DATETIME_SHORT
        ),
    },
  ];
}

const RSS_COLUMN_DEFINITIONS   = () => {
  const { Labels } = useTranslatedConstants();
  const { t } = useTranslation();
  return [
    {
      id: "title",
      header: t("rag.page.workspaces.tab.rss-feeds.columns.header.title"),
      cell: (item: Document) => (
        <Link href={item.workspaceId + "/rss/" + item.id + "/"}>
          {Utils.textEllipsis(item.title ?? "", 100)}
        </Link>
      ),
      isRowHeader: true,
    },
    {
      id: "path",
      header: t("rag.page.workspaces.tab.rss-feeds.columns.header.rss-feed-url"),
      cell: (item: Document) => <>{Utils.textEllipsis(item.path ?? "", 100)}</>,
      isRowHeader: true,
    },
    {
      id: "status",
      header: t("rag.page.workspaces.tab.rss-feeds.columns.header.rss-subscription-status"),
      cell: (item: Document) => (
        <StatusIndicator type={Labels.statusTypeMap[item.status!]}>
          {Labels.statusMap[item.status!]}
        </StatusIndicator>
      ),
    },
  ];
}

const QNA_COLUMN_DEFINITIONS = () => {
  const { Labels } = useTranslatedConstants();
  const { t } = useTranslation();
  return [
    {
      id: "title",
      header: t("rag.page.workspaces.tab.qnas.columns.header.title"),
      cell: (item: Document) => <>{Utils.textEllipsis(item.title ?? "", 100)}</>,
      isRowHeader: true,
    },
    {
      id: "status",
      header: t("rag.page.workspaces.tab.qnas.columns.header.status"),
      cell: (item: Document) => (
        <StatusIndicator type={Labels.statusTypeMap[item.status!]}>
          {Labels.statusMap[item.status!]}
        </StatusIndicator>
      ),
      isRowHeader: true,
    },
    {
      id: "createdAt",
      header: t("rag.page.workspaces.tab.qnas.columns.header.upload-date"),
      cell: (item: Document) =>
        DateTime.fromISO(new Date(item.createdAt).toISOString()).toLocaleString(
          DateTime.DATETIME_SHORT
        ),
      isRowHeader: true,
    },
  ];
}

const WEBSITES_COLUMN_DEFINITIONS = () => {
  const { Labels } = useTranslatedConstants();
  const { t } = useTranslation();
  return [
    {
      id: "name",
      header: t("rag.page.workspaces.tab.websites.columns.header.name"),
      cell: (item: Document) =>
        item.path!.length > 100
          ? item.path!.substring(0, 100) + "..."
          : item.path,
      isRowHeader: true,
    },
    {
      id: "status",
      header: t("rag.page.workspaces.tab.websites.columns.header.status"),
      cell: (item: Document) => (
        <StatusIndicator type={Labels.statusTypeMap[item.status!]}>
          {Labels.statusMap[item.status!]}
        </StatusIndicator>
      ),
    },
    {
      id: "subType",
      header: t("rag.page.workspaces.tab.websites.columns.header.type"),
      cell: (item: Document) => (
        <>{item.subType == "sitemap" ? "sitemap" : "website"}</>
      ),
      isRowHeader: true,
    },
    {
      id: "subDocuments",
      header: t("rag.page.workspaces.tab.websites.columns.header.pages"),
      cell: (item: Document) => item.subDocuments,
      isRowHeader: true,
    },
    {
      id: "createdAt",
      header: t("rag.page.workspaces.tab.websites.columns.header.upload-date"),
      cell: (item: Document) =>
        DateTime.fromISO(new Date(item.createdAt).toISOString()).toLocaleString(
          DateTime.DATETIME_SHORT
        ),
    },
  ];
}

export function getColumnDefinition(
  documentType: RagDocumentType,
  handleDelete: (document: Document) => Promise<void>,
  parsingStrategy?: string
) {
  // eslint-disable-next-line react-hooks/rules-of-hooks
  const { t } = useTranslation();
  const commonColumns = [
    {
      id: "deleteButton",
      header: t("rag.page.workspaces.tab.common.columns.header.delete"),
      cell: (item: Document) => (
        <Button
          iconName="delete-marker"
          variant="icon"
          onClick={() => handleDelete(item)}
        />
      ),
    },
  ];
  switch (documentType) {
    case "file":
      return [...FILES_COLUMN_DEFINITIONS(parsingStrategy), ...commonColumns];
    case "text":
      return [...TEXTS_COLUMN_DEFINITIONS(), ...commonColumns];
    case "qna":
      return [...QNA_COLUMN_DEFINITIONS(), ...commonColumns];
    case "website":
      return [...WEBSITES_COLUMN_DEFINITIONS(), ...commonColumns];
    case "rssfeed":
      return [...RSS_COLUMN_DEFINITIONS(), ...commonColumns];
    default:
      return [];
  }
}
