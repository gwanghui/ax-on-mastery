import {
  BreadcrumbGroup,
  Cards,
  StatusIndicator,
  Header,
  Alert,
} from "@cloudscape-design/components";
import { EnginesPageHeader } from "./engines-page-header";
import { ApiClient } from "../../../common/api-client/api-client";
import { AppContext } from "../../../common/app-context";
import { useContext, useEffect, useState } from "react";
import useOnFollow from "../../../common/hooks/use-on-follow";
import BaseAppLayout from "../../../components/base-app-layout";
import { useTranslatedConstants } from "../../../common/constants";
import { RagEngine } from "../../../API";
import { Utils } from "../../../common/utils";
import { useTranslation } from "react-i18next";

const CARD_DEFINITIONS = () => {
  const { t } = useTranslation();
  return {
    header: (item: RagEngine) => (
      <div>
        <Header>{item.name}</Header>
      </div>
    ),
    sections: [
      {
        id: "id",
        header: t("rag.page.engines.cards.engine-id"),
        content: (item: RagEngine) => item.id,
      },
      {
        id: "state",
        header: t("rag.page.engines.cards.state"),
        content: (item: RagEngine) => (
          <StatusIndicator type={item.enabled ? "success" : "stopped"}>
            {item.enabled ? t("rag.page.engines.state.enabled") : t("rag.page.engines.state.disabled")}
          </StatusIndicator>
        ),
      },
    ],
  };
}

export default function Engines() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const onFollow = useOnFollow();
  const appContext = useContext(AppContext);
  const [data, setData] = useState<RagEngine[]>([]);
  const [loading, setLoading] = useState(true);
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);

  useEffect(() => {
    if (!appContext?.config) return;

    (async () => {
      const apiClient = new ApiClient(appContext);
      try {
        setGlobalError(undefined);
        const result = await apiClient.ragEngines.getRagEngines();

        /* eslint-disable-next-line  @typescript-eslint/no-non-null-asserted-optional-chain */
        setData(result.data?.listRagEngines!);
      } catch (error) {
        console.error(Utils.getErrorMessage(error));
        setGlobalError(Utils.getErrorMessage(error));
      }

      setLoading(false);
    })();
  }, [appContext]);

  return (
    <BaseAppLayout
      contentType="cards"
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
              text: t("breadcrumb.engines"),
              href: "/rag/engines",
            },
          ]}
        />
      }
      content={
        <>
          {globalError && (
            <Alert
              statusIconAriaLabel="Error"
              type="error"
              header="Unable to load the engines."
            >
              {globalError}
            </Alert>
          )}
          <Cards
            stickyHeader={true}
            cardDefinition={CARD_DEFINITIONS()}
            loading={loading}
            loadingText={t("rag.page.engines.loading-text")}
            items={data || []}
            variant="full-page"
            header={<EnginesPageHeader />}
          />
        </>
      }
    />
  );
}
