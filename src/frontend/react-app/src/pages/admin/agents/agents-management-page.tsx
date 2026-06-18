import { BreadcrumbGroup } from "@cloudscape-design/components";
import useOnFollow from "../../../common/hooks/use-on-follow";
import BaseAppLayout from "../../../components/base-app-layout";
import { useTranslatedConstants } from "../../../common/constants";
import ManagementTable from "./management-table";
import { useTranslation } from "react-i18next";
import { useContext, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { UserContext } from "../../../common/user-context";
import { UserRole } from "../../../common/types";

export default function AgentsManagementPage() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const onFollow = useOnFollow();
  const userContext = useContext(UserContext);
  const navigate = useNavigate();

  useEffect(() => {
    if (!userContext.userRoles.includes(UserRole.ADMIN)) {
      navigate("/agents", { replace: true });
    }
  }, [userContext.userRoles, navigate]);

  if (!userContext.userRoles.includes(UserRole.ADMIN)) {
    return null;
  }

  return (
    <BaseAppLayout
      contentType="table"
      breadcrumbs={
        <BreadcrumbGroup
          onFollow={onFollow}
          items={[
            { text: CHATBOT_NAME, href: "/" },
            { text: t("breadcrumb.agents", "Agents"), href: "/agents" },
            { text: t("breadcrumb.management", "Management"), href: "/agents/management" },
          ]}
        />
      }
      content={<ManagementTable />}
    />
  );
}
