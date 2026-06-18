import {
  ContentLayout,
  Header,
  Cards,
  Container,
  SpaceBetween,
  Link,
  BreadcrumbGroup,
} from "@cloudscape-design/components";
import BaseAppLayout from "../components/base-app-layout";
import RouterButton from "../components/wrappers/router-button";
import useOnFollow from "../common/hooks/use-on-follow";
import { useTranslatedConstants } from "../common/constants";
import { Trans, useTranslation } from "react-i18next";

export default function Welcome() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const onFollow = useOnFollow();

  return (
    <BaseAppLayout
      breadcrumbs={
        <BreadcrumbGroup
          onFollow={onFollow}
          items={[
            {
              text: CHATBOT_NAME,
              href: "/",
            },
          ]}
        />
      }
      content={
        <ContentLayout
          header={
            <Header
              variant="h1"
              data-locator="welcome-header"
              description={t("app.home.description")}
              actions={
                <RouterButton
                  iconAlign="right"
                  iconName="contact"
                  variant="primary"
                  href="/chatbot/playground"
                >
                  {t("app.home.button.get-started")}
                </RouterButton>
              }
            >
              {t("app.home.title")}
            </Header>
          }
        >
          <SpaceBetween size="l">
            <Cards
              cardDefinition={{
                header: (item) => (
                  <Link
                    external={item.external}
                    href={item.href}
                    fontSize="heading-m"
                  >
                    {item.name}
                  </Link>
                ),
                sections: [
                  {
                    content: (item) => (
                      <div>
                        <img
                          src={item.img}
                          alt="Placeholder"
                          style={{ width: "100%" }}
                        />
                      </div>
                    ),
                  },
                  {
                    content: (item) => (
                      <div>
                        <div>{item.description}</div>
                      </div>
                    ),
                  },
                  {
                    id: "type",
                    header: t("app.home.cards.type.label"),
                    content: (item) => item.type,
                  },
                ],
              }}
              cardsPerRow={[{ cards: 1 }, { minWidth: 700, cards: 3 }]}
              items={[
                {
                  name: "Amazon Bedrock",
                  external: true,
                  type: t("app.home.cards.type.aws-fully-managed"),
                  href: "https://aws.amazon.com/bedrock/",
                  img: "/images/welcome/amazon-bedrock.png",
                  description: t("app.home.cards.amazon-bedrock.description"),
                },
                {
                  name: "Amazon SageMaker",
                  external: true,
                  type: t("app.home.cards.type.aws-self-hosted"),
                  href: "https://aws.amazon.com/sagemaker/",
                  img: "/images/welcome/self-hosted.jpg",
                  description: t("app.home.cards.amazon-sagemaker.description"),
                },
                {
                  name: "3P Models",
                  type: t("app.home.cards.type.external-api"),
                  href: "#",
                  img: "/images/welcome/3p.png",
                  description: t("app.home.cards.3p-models.description"),
                },
              ]}
            />
            <Container
              media={{
                content: (
                  <img src="/images/welcome/ui-dark.png" alt="placeholder" />
                ),
                width: 300,
                position: "side",
              }}
            >
              <Header
                variant="h1"
                description={t("app.home.container.full-fledged-user-interface.description")}
              >
                {t("app.home.container.full-fledged-user-interface.header")}
              </Header>
              <p>
                <Trans i18nKey="app.home.container.full-fledged-user-interface.paragraph-1"
                  components={{
                    Link1: <Link external href="https://aws.amazon.com/s3/" />,
                    Link2: <Link external href="https://aws.amazon.com/cloudfront/" />,
                    Link3: <Link external href="https://aws.amazon.com/cognito/" />
                  }}
                />
              </p>
              <p>
                <Trans i18nKey="app.home.container.full-fledged-user-interface.paragraph-2"
                  components={{
                   Link1: <Link external href="https://docs.aws.amazon.com/appsync/latest/devguide/aws-appsync-real-time-data.html" />
                  }}
                />
              </p>
              <p>
                <Trans i18nKey="app.home.container.full-fledged-user-interface.paragraph-3"
                  components={{
                   Link1: <Link external href="https://cloudscape.design/" />
                  }}
                />
              </p>
            </Container>
            <Container
              media={{
                content: (
                  <img src="/images/welcome/chat-modes.png" alt="placeholder" />
                ),
                width: 300,
                position: "side",
              }}
            >
              <Header variant="h1">{t("app.home.container.capabilities.header")}</Header>
              <Header variant="h3">{t("app.home.container.capabilities.multi-modal-chat.header")}</Header>
              <p>
                <Trans i18nKey="app.home.container.capabilities.multi-modal-chat.paragraph"
                  components={{
                    Link1: <Link href="/chatbot/playground" />
                  }}
                />
              </p>
              <h3>{t("app.home.container.capabilities.compare-llms-and-rag-sources.header")}</h3>
              <p>
                <Trans i18nKey="app.home.container.capabilities.compare-llms-and-rag-sources.paragraph"
                  components={{
                    Link1: <Link href="/chatbot/multichat" />
                  }}
                />
              </p>
              <h3>{t("app.home.container.capabilities.test-rag-sources-embedding-and-cross-encoders.header")}</h3>
              <p>
                {t("app.home.container.capabilities.test-rag-sources-embedding-and-cross-encoders.paragraph")}
              </p>
            </Container>
            <Header
              variant="h1"
              description={t("app.home.rag.description")}
            >
              {t("app.home.rag.header")}
            </Header>
            <Cards
              cardDefinition={{
                header: (item) => (
                  <Link
                    href={item.href}
                    external={item.external}
                    fontSize="heading-m"
                  >
                    {item.name}
                  </Link>
                ),
                sections: [
                  {
                    content: (item) => <div>{item.description}</div>,
                  },
                  {
                    id: "type",
                    header: t("app.home.cards.type.label"),
                    content: (item) => item.type,
                  },
                ],
              }}
              cardsPerRow={[{ cards: 1 }, { minWidth: 700, cards: 3 }]}
              items={[
                {
                  name: t("app.home.cards.rag.sources.amazon-aurora.name"),
                  type: t("rag.source.type.vector-database"),
                  external: true,
                  href: "https://aws.amazon.com/about-aws/whats-new/2023/07/amazon-aurora-postgresql-pgvector-vector-storage-similarity-search/",
                  description: t("app.home.cards.rag.sources.amazon-aurora.description"),
                  tags: ["Fully managed"],
                },
                {
                  name: t("app.home.cards.rag.sources.amazon-opensearch.name"),
                  type: t("rag.source.type.vector-database"),
                  external: true,
                  href: "https://aws.amazon.com/blogs/big-data/amazon-opensearch-services-vector-database-capabilities-explained/",
                  description: t("app.home.cards.rag.sources.amazon-opensearch.description"),
                },

                {
                  name: t("app.home.cards.rag.sources.amazon-bedrock-knowledge-base.name"),
                  external: true,
                  type: t("rag.source.type.search-engine"),
                  href: "https://aws.amazon.com/bedrock/knowledge-bases/",
                  description: t("app.home.cards.rag.sources.amazon-bedrock-knowledge-base.description"),
                },
                {
                  name: t("app.home.cards.rag.sources.amazon-kendra.name"),
                  external: true,
                  type: t("rag.source.type.search-engine"),
                  href: "https://aws.amazon.com/kendra/",
                  description: t("app.home.cards.rag.sources.amazon-kendra.description"),
                },
              ]}
            />
            <Header
              variant="h1"
              description={t("app.home.architecture.description")}
            >
              {t("app.home.architecture.header")}
            </Header>
            <Container
              media={{
                content: (
                  <img src="/images/AX-on-Mastery-System-Architecture.png" alt="placeholder" />
                ),
                width: 300,
                position: "top",
              }}
            />
          </SpaceBetween>
        </ContentLayout>
      }
    ></BaseAppLayout>
  );
}
