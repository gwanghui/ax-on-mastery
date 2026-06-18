import { Checkbox, TableProps } from "@cloudscape-design/components";
import RouterLink from "../../../components/wrappers/router-link";
import { DateTime } from "luxon";
import { Application } from "../../../API";
import { useTranslation } from "react-i18next";

export const ApplicationColumnDefinitions = (): TableProps.ColumnDefinition<Application>[] => {
  const { t } = useTranslation();
  return [
    {
      id: "name",
      header: t("admin.page.applications.table.header.name"),
      sortingField: "name",
      cell: (item: Application) => (
        <RouterLink href={`/application/${item.id}`}>{item.name}</RouterLink>
      ),
      isRowHeader: true,
    },
    {
      id: "model",
      header: t("admin.page.applications.table.header.model"),
      sortingField: "model",
      cell: (item: Application) => item.model,
    },
    {
      id: "workspace",
      header: t("admin.page.applications.table.header.workspace"),
      sortingField: "workspace",
      cell: (item: Application) => item.workspace?.split("::")[0],
    },
    {
      id: "roles",
      header: t("admin.page.applications.table.header.roles"),
      sortingField: "roles",
      cell: (item: Application) => (
        <div>
          {(item.roles ?? []).map((role, index) => (
            <div key={index}>{role}</div>
          ))}
        </div>
      ),
    },
    {
      id: "image-input",
      header: t("admin.page.applications.table.header.image-input"),
      sortingField: "image-input",
      cell: (item: Application) => (
        <Checkbox checked={item.allowImageInput ?? false} />
      ),
    },
    {
      id: "video-input",
      header: t("admin.page.applications.table.header.video-input"),
      sortingField: "video-input",
      cell: (item: Application) => (
        <Checkbox checked={item.allowVideoInput ?? false} />
      ),
    },
    {
      id: "document-input",
      header: t("admin.page.applications.table.header.document-input"),
      sortingField: "document-input",
      cell: (item: Application) => (
        <Checkbox checked={item.allowDocumentInput ?? false} />
      ),
    },
    {
      id: "created-date",
      header: t("admin.page.applications.table.header.creation-date"),
      sortingField: "created-date",
      cell: (item: Application) => {
        if (!item.createTime) return "-";
        return DateTime.fromISO(
          new Date(item.createTime).toISOString()
        ).toLocaleString(DateTime.DATETIME_SHORT);
      },
      sortingComparator(a: Application, b: Application) {
        return (a.createTime || "").localeCompare(b.createTime || "");
      },
    },
  ];
};
