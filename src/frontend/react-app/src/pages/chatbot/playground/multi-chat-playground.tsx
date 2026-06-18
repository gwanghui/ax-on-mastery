import BaseAppLayout from "../../../components/base-app-layout";
import MultiChat from "../../../components/chatbot/multi-chat";
import { Container, Header, HelpPanel } from "@cloudscape-design/components";
import { Link } from "react-router-dom";
import { Trans, useTranslation } from "react-i18next";

export default function MultiChatPlayground() {
  const { t } = useTranslation();
  return (
    <BaseAppLayout
      info={
        <HelpPanel header={<Header variant="h3">{t("chatbot.multichat.info-title")}</Header>}>
          <p>
            <Trans
              i18nKey="chatbot.multichat.info-description"
              components={{
                Link: <Link to="/rag/workspaces" />,
              }}
            />
          </p>
          <h3>{t("chatbot.multichat.info-settings-title")}</h3>
          <p>{t("chatbot.multichat.info-settings-description")}</p>
          <h3>{t("chatbot.multichat.info-session-history-title")}</h3>
          <p>
            <Trans
              i18nKey="chatbot.multichat.info-session-history-description"
              components={{
                Link: <Link to="/chatbot/sessions" />,
              }}
            />
          </p>
        </HelpPanel>
      }
      content={
        <Container>
          <MultiChat />
        </Container>
      }
    />
  );
}
