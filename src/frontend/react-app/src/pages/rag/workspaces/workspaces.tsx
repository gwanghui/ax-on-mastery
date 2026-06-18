import {
  BreadcrumbGroup,
  Header,
  HelpPanel,
} from "@cloudscape-design/components";
import useOnFollow from "../../../common/hooks/use-on-follow";
import WorkspacesTable from "./workspaces-table";
import BaseAppLayout from "../../../components/base-app-layout";
import { useTranslatedConstants } from "../../../common/constants";
import { Trans, useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

export default function Workspaces() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const onFollow = useOnFollow();

  return (
    <BaseAppLayout
      contentType="table"
      breadcrumbs={
        <BreadcrumbGroup
          onFollow={onFollow}
          items={[
            {
              text: CHATBOT_NAME,
              href: "/",
            },
            {
              text: "RAG",
              href: "/rag",
            },
            {
              text: t("breadcrumb.workspaces"),
              href: "/rag/workspaces",
            },
          ]}
        />
      }
      content={<WorkspacesTable />}
      info={
        <HelpPanel header={<Header variant="h3">{t("rag.page.workspaces.info.title")}</Header>}>
          <p>
            <Trans i18nKey="rag.page.workspaces.info.paragraph-1"
              components={{
                Link: <Link to="/rag/engines" />,
              }}
            />
          </p>
          <p>
            {" "}
            {t("rag.page.workspaces.info.paragraph-2")}{" "}
            <code
              style={{
                background: "#EEE",
                padding: "3px",
                fontSize: "1em",
                borderRadius: "5px",
              }}
            >
              npm&nbsp;run&nbsp;config
            </code>
            .
          </p>
        </HelpPanel>
      }
    />
  );
}
