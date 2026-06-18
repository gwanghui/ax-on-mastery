import useOnFollow from "../../../common/hooks/use-on-follow";
import {
  BreadcrumbGroup,
  Button,
  Container,
  ContentLayout,
  Form,
  FormField,
  Header,
  SelectProps,
  SpaceBetween,
  StatusIndicator,
  ExpandableSection,
  Textarea,
  Multiselect,
  Toggle,
  Popover,
  HelpPanel,
  Link
} from "@cloudscape-design/components";
import BaseAppLayout from "../../../components/base-app-layout";
import React, { useContext, useEffect, useState } from "react";
import { ApiClient } from "../../../common/api-client/api-client";
import { AppContext } from "../../../common/app-context";
import { LoadingStatus } from "../../../common/types";
import { useForm } from "../../../common/hooks/use-form";
import { MetricsHelper } from "../../../common/helpers/metrics-helper";
import { MetricsMatrix } from "./metrics-matrix";
import { EmbeddingsModelHelper } from "../../../common/helpers/embeddings-model-helper";
import { Utils } from "../../../common/utils";
import { useTranslatedConstants } from "../../../common/constants";
import { Embedding, EmbeddingModel } from "../../../API";
import { Trans, useTranslation } from "react-i18next";

export default function Embeddings() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const onFollow = useOnFollow();
  const appContext = useContext(AppContext);
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);
  const [submitting, setSubmitting] = useState(false);
  const [pinFirstInput, setPinFirstInput] = useState(false);
  const [embeddingsModelStatus, setEmbeddingsModelsStatus] =
    useState<LoadingStatus>("loading");
  const [embeddingsModelsResults, setEmbeddingsModelsResults] = useState<
    EmbeddingModel[]
  >([]);
  const [embeddings, setEmbeddings] = useState<Embedding[] | null>(null);
  const [metricsMatrices, setMetricsMatrices] = useState<
    {
      embeddingsVector: number[][];
      embeddingModel: string;
      cosineSimilarity: number[][];
      cosineDistance: number[][];
      innerProduct: number[][];
      l2: number[][];
    }[]
  >([]);
  const [embeddingModels, setEmbeddingModels] = useState<string[]>([]);

  const { data, onChange, errors, validate } = useForm({
    initialValue: () => {
      const retValue: {
        embeddingsModel: SelectProps.Option | null;
        input: string[];
      } = {
        embeddingsModel: EmbeddingsModelHelper.getSelectOption(
          appContext?.config.default_embeddings_model
        ),
        input: [""],
      };

      return retValue;
    },
    validate: (form) => {
      const errors: Record<string, string | string[]> = {};

      for (let i = 0; i < form.input.length; i++) {
        const input = form.input[i];
        if (input.trim().length === 0) {
          errors.input = errors.input || [];
          if (Array.isArray(errors.input)) {
            errors.input[i] = "Input is required";
          }
        }

        if (input.trim().length > 10000) {
          errors.input = errors.input || [];
          if (Array.isArray(errors.input)) {
            errors.input[i] = "Max input length is 10000 characters";
          }
        }
      }

      return errors;
    },
  });

  useEffect(() => {
    if (!appContext?.config) return;

    (async () => {
      const apiClient = new ApiClient(appContext);
      try {
        const result = await apiClient.embeddings.getModels();

        setEmbeddingsModelsResults(result.data!.listEmbeddingModels!);
        setEmbeddingsModelsStatus("finished");
      } catch (error) {
        console.error(Utils.getErrorMessage(error));
        setGlobalError(Utils.getErrorMessage(error));
        setEmbeddingsModelsStatus("error");
      }
    })();
  }, [appContext]);

  const onLoadSampleData = () => {
    onChange({
      input: [
        "바이킹 1호는 화성에 성공적으로 착륙한 최초의 우주선입니다. 1975년 NASA가 발사한 바이킹 1호는 1976년 7월 20일 화성 표면에 성공적으로 도달했으며, 적색 행성의 표면에서 상세한 이미지를 전송한 최초의 우주선이 되었습니다.",
        "마스 사이언스 래버러토리(일명 큐리오시티 로버)는 2012년 화성에 착륙한 로봇 우주 탐사선입니다. 게일 크레이터를 탐사하며 화성의 기후와 지질을 분석하고 있으며, 게일 크레이터 내부의 선정된 현장에서 미생물이 살 수 있는 환경 조건이 있었는지를 평가하고 있습니다.",
        '화성 탐사는 수세기 동안 인류의 상상력을 사로잡아왔습니다. 적색 행성은 수많은 탐사 미션의 대상이 되어왔으며, 플라이바이와 궤도선부터 착륙선과 로버에 이르기까지 각각의 미션들이 화성의 지질, 대기, 생명체 존재 가능성에 대한 우리의 이해에 기여해왔습니다.',
        '바이킹 1호는 최초로 성공한 화성 착륙 미션이었습니다. 이는 NASA의 바이킹 프로그램의 일부였으며, 바이킹 1호와 2호 두 대의 우주선으로 구성되었고, 각각 궤도선과 착륙선을 포함하고 있었습니다.',
        "소련의 마스 2호 미션이 실제로는 1971년 최초로 화성 표면에 도달했지만, 착륙 과정에서 추락했으며 주요 임무 목표를 달성하지 못했습니다.",
      ],
    });
  };

  const onLoadSampleData2 = () => {
    onChange({
      input: [
        "The Eiffel Tower is in Paris. The Eiffel Tower is a wrought-iron lattice tower on the Champ de Mars in Paris, France. Constructed from 1887, it is named after the engineer Gustave Eiffel, whose company designed and built the tower.",
        "The Louvre, or the Louvre Museum, is a national art museum in Paris, France. A central landmark of the city, it is located on the Right Bank of the Seine in the city's 1st arrondissement and home to some of the most canonical works of Western art, including the Mona Lisa and the Venus de Milo.",
        'Paris, often referred to as "The City of Light" is renowned for its rich history, iconic landmarks like the Eiffel Tower, and contributions to art, fashion, and cuisine. The city serves as a cultural hub that attracts millions of tourists each year, offering world-class museums, romantic cobblestone streets, and a vibrant atmosphere that has inspired artists and writers for centuries.',
        'Paris is the capital of France. Situated on the Seine River, in the north of the country, it is in the centre of the Île-de-France region, also known as the region parisienne, "Paris Region".',
        "Brussels is the capital of Belgium. Belgium has borders with France, the Netherlands, and Luxembourg.",
      ],
    });
  };

  const addInput = () => {
    const newInput = [...data.input];
    newInput.push("");
    onChange({ input: newInput });
  };

  const removeInput = (index: number) => {
    const newInput = [...data.input];
    newInput.splice(index, 1);
    onChange({ input: newInput });
  };

  const submitForm = async () => {
    if (!validate()) return;
    if (!appContext) return;

    setGlobalError(undefined);
    setSubmitting(true);
    setEmbeddings(null);

    const apiClient = new ApiClient(appContext);
    const results = embeddingModels.map((model) => {
      const { provider, name } = EmbeddingsModelHelper.parseValue(model);
      return apiClient.embeddings.getEmbeddings(
        provider,
        name,
        data.input.map((input) => input.trim()),
        "store"
      );
    });

    const matricesResults = [];
    try {
      await Promise.all(results);
      for (let i = 0; i < results.length; i++) {
        console.log(`getting results for ${i}`);
        const result = await results[i];

        const matrices = MetricsHelper.matrices(
          result.data!.calculateEmbeddings.map((x) => x!.vector)
        );
        console.log(` results ${i} OK`);
        matricesResults.push({
          embeddingModel: embeddingModels[i],
          embeddingsVector: result.data!.calculateEmbeddings.map(
            (x) => x!.vector
          ),
          ...matrices,
        });
      }
    } catch (error) {
      const errorMessage = Utils.getErrorMessage(error);
      console.error(errorMessage);
      setGlobalError(errorMessage);
    }
    console.log(`setting matrices - ${matricesResults.length}`);
    setMetricsMatrices(matricesResults);
    setSubmitting(false);
  };

  const embeddingsModelOptions = EmbeddingsModelHelper.getSelectOptions(
    appContext,
    embeddingsModelsResults
  );

  if (Utils.isDevelopment()) {
    console.log("re-render");
  }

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
            {
              text: "RAG",
              href: "/rag",
            },
            {
              text: t("breadcrumb.embeddings"),
              href: "/rag/embeddings",
            },
          ]}
        />
      }
      content={
        <ContentLayout
          header={
            <Header
              variant="h1"
              description={t("rag.page.embeddings.description")}
            >
              {t("rag.page.embeddings.title")}
            </Header>
          }
        >
          <SpaceBetween size="l">
            <Form
              actions={
                <SpaceBetween
                  direction="horizontal"
                  size="l"
                  alignItems="center"
                >
                  {submitting && (
                    <StatusIndicator type="loading">{t("rag.page.embeddings.status.loading")}</StatusIndicator>
                  )}
                  <Button
                    data-testid="create"
                    data-locator="submit"
                    disabled={submitting || embeddingModels.length === 0}
                    variant="primary"
                    onClick={submitForm}
                  >
                    {t("rag.page.embeddings.button.generate")}
                  </Button>
                </SpaceBetween>
              }
              errorText={globalError}
            >
              <SpaceBetween size="l">
                <Container header={<Header variant="h1">{t("rag.page.embeddings.container.model.header")}</Header>}>
                  <SpaceBetween size="l">
                    <FormField
                      label={t("rag.page.embeddings.container.model.embeddings-models-label")}
                      errorText={errors.embeddingsModel}
                    >
                      <Multiselect
                        data-locator="select-model"
                        disabled={submitting}
                        statusType={embeddingsModelStatus}
                        selectedOptions={embeddingModels.map((em) => ({
                          label: EmbeddingsModelHelper.parseValue(em).name,
                          value: em,
                        }))}
                        loadingText={t("rag.page.embeddings.container.model.embeddings-models-loading")}
                        placeholder={t("rag.page.embeddings.container.model.embeddings-models-placeholder")}
                        options={embeddingsModelOptions}
                        onChange={({ detail }) => {
                          setEmbeddingModels(
                            detail.selectedOptions.map((s) => s.value!)
                          );
                        }}
                      />
                    </FormField>
                  </SpaceBetween>
                </Container>
                <Container header={<Header variant="h1">{t("rag.page.embeddings.container.inputs.header")}</Header>}>
                  <SpaceBetween size="l">
                    {data.input.map((input, index) => (
                      <FormField
                        key={index}
                        label={`${t("rag.page.embeddings.container.inputs.item-label.prefix")} ${index + 1}`}
                        errorText={errors.input?.[index]}
                        secondaryControl={
                          <Button
                            disabled={submitting || index === 0}
                            onClick={() => removeInput(index)}
                          >
                            {t("rag.page.embeddings.container.inputs.remove-input")}
                          </Button>
                        }
                        info={
                          index === 0 ? (
                            <React.Fragment>
                              <Link onFollow={onLoadSampleData}>
                                {t("rag.page.embeddings.container.inputs.load-sample-data")}
                              </Link>
                              <span style={{ marginLeft: '8px' }}></span>
                              <Link onFollow={onLoadSampleData2}>
                                {t("rag.page.embeddings.container.inputs.load-sample-data-2")}
                              </Link>
                            </React.Fragment>
                          ) : undefined
                        }
                      >
                        <Textarea
                          data-locator={`input-${index}`}
                          disabled={submitting}
                          value={input}
                          onChange={({ detail }) => {
                            const newInput = [...data.input];
                            newInput[index] = detail.value;
                            onChange({ input: newInput });
                          }}
                        />
                      </FormField>
                    ))}
                    <Button
                      data-locator="add"
                      disabled={submitting || data.input.length >= 5}
                      onClick={addInput}
                    >
                      {t("rag.page.embeddings.container.inputs.add-new-input")}
                    </Button>
                  </SpaceBetween>
                </Container>
              </SpaceBetween>
            </Form>
            {
              //embeddings &&
              //embeddings.length > 1 &&
              metricsMatrices.length > 0 && (
                <SpaceBetween size="m">
                  <Toggle
                    checked={pinFirstInput}
                    data-locator="result-toggle"
                    onChange={({ detail }) => setPinFirstInput(detail.checked)}
                  >
                    {t("rag.page.embeddings.result.relative-to-the-first-input")}
                  </Toggle>

                  {metricsMatrices.map((m) => (
                    <Container
                      key={m.embeddingModel}
                      header={
                        <Header variant="h2">
                          {
                            EmbeddingsModelHelper.parseValue(m.embeddingModel)
                              .name
                          }
                        </Header>
                      }
                    >
                      <SpaceBetween size="xl">
                        <SpaceBetween size="xl" direction="horizontal">
                          {/* <FormField label="Cosine Distance">
                          <MetricsMatrix
                            values={m.cosineDistance}
                            min={1}
                            max={0}
                          />
                        </FormField> */}
                          <FormField label="Cosine Similarity">
                            <MetricsMatrix
                              values={m.cosineSimilarity}
                              min={0}
                              max={1}
                              pinFirstInput={pinFirstInput}
                            />
                          </FormField>
                          {/* <FormField label="Inner Product">
                          <MetricsMatrix values={m.innerProduct} min={0} max={1} pinFirstInput={pinFirstInput} />
                        </FormField> */}
                          <FormField label="Euclidean Distance (L2 Norm)">
                            <MetricsMatrix
                              values={m.l2}
                              min={1.3}
                              max={0}
                              pinFirstInput={pinFirstInput}
                            />
                          </FormField>
                        </SpaceBetween>
                        <ExpandableSection headerText="Embeddings vector">
                          <SpaceBetween size="xl">
                            {m.embeddingsVector?.map((embedding, index) => (
                              <FormField
                                key={index}
                                label={
                                  <>
                                    <Popover
                                      size="medium"
                                      position="top"
                                      triggerType="custom"
                                      dismissButton={false}
                                      content={
                                        <StatusIndicator type="success">
                                          Vector copied to clipboard
                                        </StatusIndicator>
                                      }
                                    >
                                      <Button
                                        variant="inline-icon"
                                        iconName="copy"
                                        onClick={() => {
                                          navigator.clipboard.writeText(
                                            JSON.stringify(embedding)
                                          );
                                        }}
                                      />
                                    </Popover>
                                    {`Input ${index + 1} [dimensions: ${
                                      embedding.length
                                    }, magnitude ${MetricsHelper.magnitude(
                                      embedding
                                    ).toFixed(2)}]`}
                                  </>
                                }
                              >
                                <Textarea
                                  rows={5}
                                  value={JSON.stringify(embedding)}
                                  readOnly={true}
                                />
                              </FormField>
                            ))}
                          </SpaceBetween>
                        </ExpandableSection>
                      </SpaceBetween>
                    </Container>
                  ))}
                </SpaceBetween>
              )
            }
            {embeddings && (
              <Container
                header={<Header variant="h2">Results</Header>}
              ></Container>
            )}
          </SpaceBetween>
        </ContentLayout>
      }
      info={
        <HelpPanel header={<Header variant="h3">{t("rag.page.embeddings.info.title")}</Header>}>
          <p>
            {t("rag.page.embeddings.info.paragraph-1")}
          </p>
          <p>
            <Trans
              i18nKey="rag.page.embeddings.info.paragraph-2"
              components={{
                Link1: <Link external href="https://en.wikipedia.org/wiki/Cosine_similarity" />,
                Link2: <Link  external  href="https://en.wikipedia.org/wiki/Norm_(mathematics)#Euclidean_norm" />
              }}
            />
          </p>
          <p>
            {t("rag.page.embeddings.info.paragraph-3")}
          </p>
        </HelpPanel>
      }
    />
  );
}
