import BaseAppLayout from "../../../components/base-app-layout";
import Chat from "../../../components/chatbot/chat";

import { Link, useParams } from "react-router-dom";
import { Container, Header, HelpPanel } from "@cloudscape-design/components";

import { Trans, useTranslation } from "react-i18next";

export default function Playground() {
  const { t } = useTranslation();
  const { sessionId } = useParams();

  return (
    <BaseAppLayout
      info={
        <HelpPanel
          header={<Header variant="h3">{t("chatbot.chat.info-title")}</Header>}
        >
          <p>
            <Trans
              i18nKey="chatbot.chat.info-description"
              components={{
                Link: <Link to="/rag/workspaces" />,
              }}
            />
          </p>
          <h3>{t("chatbot.chat.info-settings-title")}</h3>
          <p>{t("chatbot.chat.info-settings-description")}</p>
          <h3>{t("chatbot.chat.info-multimodal-chat-title")}</h3>
          <p>{t("chatbot.chat.info-multimodal-chat-description")}</p>
          <h3>{t("chatbot.chat.info-session-history-title")}</h3>
          <p>
            <Trans
              i18nKey="chatbot.chat.info-session-history-description"
              components={{
                Link: <Link to="/chatbot/sessions" />,
              }}
            />
          </p>
        </HelpPanel>
      }
      toolsWidth={300}
      content={
        <Container data-locator="chatbot-ai-container">
          <Chat sessionId={sessionId} />
        </Container>
      }
    />
  );
}
