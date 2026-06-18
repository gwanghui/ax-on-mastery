import {
  BreadcrumbGroup,
  Button,
  Container,
  ContentLayout,
  Form,
  FormField,
  Header,
  HelpPanel,
  Link,
  Select,
  SelectProps,
  SpaceBetween,
  StatusIndicator,
  Textarea,
} from "@cloudscape-design/components";
import BaseAppLayout from "../../../components/base-app-layout";
import useOnFollow from "../../../common/hooks/use-on-follow";
import React, { useContext, useEffect, useState } from "react";
import { AppContext } from "../../../common/app-context";
import { useForm } from "../../../common/hooks/use-form";
import { LoadingStatus } from "../../../common/types";
import { ApiClient } from "../../../common/api-client/api-client";
import { OptionsHelper } from "../../../common/helpers/options-helper";
import { Utils } from "../../../common/utils";
import { useTranslatedConstants } from "../../../common/constants";
import { CrossEncoderData } from "../../../API";
import { useTranslation } from "react-i18next";

export default function CrossEncoders() {
  const { t } = useTranslation();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const onFollow = useOnFollow();
  const appContext = useContext(AppContext);
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);
  const [submitting, setSubmitting] = useState(false);
  const [crossEncoderModelsStatus, setCrossEncoderModelsStatus] =
    useState<LoadingStatus>("loading");
  const [crossEncoderModels, setCrossEncoderModels] = useState<
    CrossEncoderData[]
  >([]);
  const [ranking, setRanking] = useState<
    | {
        index: number;
        passage: string;
        score: number;
      }[]
    | null
  >(null);

  const { data, onChange, errors, validate } = useForm({
    initialValue: () => {
      const retValue: {
        crossEncoderModel: SelectProps.Option | null;
        input: string;
        passages: string[];
      } = {
        crossEncoderModel: OptionsHelper.getSelectOption(
          appContext?.config.default_cross_encoder_model
        ),
        input: "",
        passages: [""],
      };

      return retValue;
    },
    validate: (form) => {
      const errors: Record<string, string | string[]> = {};

      if (!form.crossEncoderModel) {
        errors.crossEncoderModel = "Cross-encoder model is required";
      }

      if (!form.input || form.input.trim().length === 0) {
        errors.input = "Input is required";
      } else if (form.input.trim().length > 10000) {
        errors.input = "Max input length is 10000 characters";
      }

      for (let i = 0; i < form.passages.length; i++) {
        const passage = form.passages[i];
        if (passage.trim().length === 0) {
          errors.passages = errors.passages || [];
          if (Array.isArray(errors.passages)) {
            errors.passages[i] = "Passage is required";
          }
        }

        if (passage.trim().length > 10000) {
          errors.passages = errors.passages || [];
          if (Array.isArray(errors.passages)) {
            errors.passages[i] = "Max passage length is 10000 characters";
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
        const result = await apiClient.crossEncoders.getModels();

        console.log(result?.data?.listCrossEncoders);
        /* eslint-disable-next-line  @typescript-eslint/no-non-null-asserted-optional-chain */
        setCrossEncoderModels(result?.data?.listCrossEncoders!);
        setCrossEncoderModelsStatus("finished");
      } catch (error) {
        console.error(Utils.getErrorMessage(error));
        setGlobalError(Utils.getErrorMessage(error));
        setCrossEncoderModelsStatus("error");
      }
    })();
  }, [appContext]);

  const addPassage = () => {
    const newPassages = [...data.passages];
    newPassages.push("");
    onChange({ passages: newPassages });
  };

  const removePassage = (index: number) => {
    const newPassages = [...data.passages];
    newPassages.splice(index, 1);
    onChange({ passages: newPassages });
  };

  const onLoadSampleData2 = () => {
    onChange({
      input: "What is the capital of France?",
      passages: [
        "The Eiffel Tower is in Paris. The Eiffel Tower is a wrought-iron lattice tower on the Champ de Mars in Paris, France. Constructed from 1887, it is named after the engineer Gustave Eiffel, whose company designed and built the tower.",
        "The Louvre, or the Louvre Museum, is a national art museum in Paris, France. A central landmark of the city, it is located on the Right Bank of the Seine in the city's 1st arrondissement and home to some of the most canonical works of Western art, including the Mona Lisa and the Venus de Milo.",
        'Paris, often referred to as "The City of Light" is renowned for its rich history, iconic landmarks like the Eiffel Tower, and contributions to art, fashion, and cuisine. The city serves as a cultural hub that attracts millions of tourists each year, offering world-class museums, romantic cobblestone streets, and a vibrant atmosphere that has inspired artists and writers for centuries.',
        'Paris is the capital of France. Situated on the Seine River, in the north of the country, it is in the centre of the Île-de-France region, also known as the region parisienne, "Paris Region".',
        "Brussels is the capital of Belgium. Belgium has borders with France, the Netherlands, and Luxembourg.",
      ],
    });
  };

  const onLoadSampleData = () => {
    onChange({
      input: "화성에 처음으로 착륙한 우주선은 무엇인가요?",
      passages: [
        "바이킹 1호는 화성에 성공적으로 착륙한 최초의 우주선입니다. 1975년 NASA가 발사한 바이킹 1호는 1976년 7월 20일 화성 표면에 성공적으로 도달했으며, 적색 행성의 표면에서 상세한 이미지를 전송한 최초의 우주선이 되었습니다.",
        "마스 사이언스 래버러토리(일명 큐리오시티 로버)는 2012년 화성에 착륙한 로봇 우주 탐사선입니다. 게일 크레이터를 탐사하며 화성의 기후와 지질을 분석하고 있으며, 게일 크레이터 내부의 선정된 현장에서 미생물이 살 수 있는 환경 조건이 있었는지를 평가하고 있습니다.",
        '화성 탐사는 수세기 동안 인류의 상상력을 사로잡아왔습니다. 적색 행성은 수많은 탐사 미션의 대상이 되어왔으며, 플라이바이와 궤도선부터 착륙선과 로버에 이르기까지 각각의 미션들이 화성의 지질, 대기, 생명체 존재 가능성에 대한 우리의 이해에 기여해왔습니다.',
        '바이킹 1호는 최초로 성공한 화성 착륙 미션이었습니다. 이는 NASA의 바이킹 프로그램의 일부였으며, 바이킹 1호와 2호 두 대의 우주선으로 구성되었고, 각각 궤도선과 착륙선을 포함하고 있었습니다.',
        "소련의 마스 2호 미션이 실제로는 1971년 최초로 화성 표면에 도달했지만, 착륙 과정에서 추락했으며 주요 임무 목표를 달성하지 못했습니다.",
      ],
    });
  };

  const submitForm = async () => {
    if (!validate()) return;
    if (!appContext) return;

    setGlobalError(undefined);
    setSubmitting(true);
    setRanking(null);

    const { provider, name } = OptionsHelper.parseValue(
      data.crossEncoderModel?.value
    );

    const apiClient = new ApiClient(appContext);
    const result = await apiClient.crossEncoders.getRanking(
      provider,
      name,
      data.input.trim(),
      data.passages.map((p) => p.trim())
    );

    console.log(result);
    if (result.errors === undefined) {
      const passages = result
        .data!.rankPassages!.map((rank, index) => ({
          index,
          passage: rank.passage,
          score: rank.score,
        }))
        .sort((a, b) => b.score - a.score);

      setRanking(passages);
    } else {
      setGlobalError(result.errors.map((x) => x.message).join(","));
    }

    setSubmitting(false);
  };

  const crossEncoderModelOptions =
    OptionsHelper.getSelectOptionGroups(crossEncoderModels);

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
              text: t("breadcrumb.cross-encoders"),
              href: "/rag/cross-encoders",
            },
          ]}
        />
      }
      content={
        <ContentLayout
          header={
            <Header
              variant="h1"
              description={t("rag.page.cross-encoders.description")}
            >
              {t("rag.page.cross-encoders.title")}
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
                    <StatusIndicator type="loading">Loading</StatusIndicator>
                  )}
                  <Button
                    data-testid="create"
                    data-locator="submit"
                    disabled={submitting}
                    variant="primary"
                    onClick={submitForm}
                  >
                    {t("rag.page.cross-encoders.button.rank-passages")}
                  </Button>
                </SpaceBetween>
              }
              errorText={globalError}
            >
              <SpaceBetween size="l">
                <Container header={<Header variant="h1">{t("rag.page.cross-encoders.container.model.header")}</Header>}>
                  <SpaceBetween size="l">
                    <FormField
                      label={t("rag.page.cross-encoders.container.model.cross-encoder-model-label")}
                      errorText={errors.crossEncoderModel}
                    >
                      <Select
                        data-locator="select-model"
                        disabled={submitting}
                        selectedAriaLabel="Selected"
                        placeholder={t("rag.page.cross-encoders.container.model.cross-encoder-model-placeholder")}
                        statusType={crossEncoderModelsStatus}
                        loadingText={t("rag.page.cross-encoders.container.model.cross-encoder-model-loading")}
                        selectedOption={data.crossEncoderModel}
                        options={crossEncoderModelOptions}
                        onChange={({ detail: { selectedOption } }) =>
                          onChange({ crossEncoderModel: selectedOption })
                        }
                        empty={<div>No cross-encoder models found</div>}
                      />
                    </FormField>
                  </SpaceBetween>
                </Container>
                <Container header={<Header variant="h1">{t("rag.page.cross-encoders.container.inputs.header")}</Header>}>
                  <SpaceBetween size="l">
                    <FormField
                      label={t("rag.page.cross-encoders.container.inputs.item-label")}
                      errorText={errors.input}
                      info={
                        <React.Fragment>
                          <Link onFollow={onLoadSampleData}>
                            {t("rag.page.cross-encoders.container.inputs.load-sample-data")}
                          </Link>
                          <span style={{ marginLeft: '8px' }}></span>
                          <Link onFollow={onLoadSampleData2}>
                            {t("rag.page.cross-encoders.container.inputs.load-sample-data-2")}
                          </Link>
                        </React.Fragment>
                      }
                    >
                      <Textarea
                        disabled={submitting}
                        data-locator="query"
                        value={data.input}
                        onChange={({ detail }) => {
                          onChange({ input: detail.value });
                        }}
                      />
                    </FormField>
                  </SpaceBetween>
                </Container>
                <Container header={<Header variant="h1">{t("rag.page.cross-encoders.container.passages.header")}</Header>}>
                  <SpaceBetween size="l">
                    {data.passages.map((passage, index) => (
                      <FormField
                        key={index}
                        label={`${t("rag.page.cross-encoders.container.passages.item-label.prefix")} ${index + 1}`}
                        errorText={errors.passages?.[index]}
                        secondaryControl={
                          <Button
                            disabled={submitting || index === 0}
                            onClick={() => removePassage(index)}
                          >
                            {t("rag.page.cross-encoders.container.passages.remove-passage")}
                          </Button>
                        }
                      >
                        <Textarea
                          disabled={submitting}
                          value={passage}
                          data-locator={`passage-${index}`}
                          onChange={({ detail }) => {
                            const newPassages = [...data.passages];
                            newPassages[index] = detail.value;
                            onChange({ passages: newPassages });
                          }}
                        />
                      </FormField>
                    ))}
                    <Button
                      disabled={submitting || data.passages.length >= 5}
                      data-locator="add-passage"
                      onClick={addPassage}
                    >
                      {t("rag.page.cross-encoders.container.passages.add-new-passage")}
                    </Button>
                  </SpaceBetween>
                </Container>
              </SpaceBetween>
            </Form>
            {ranking && (
              <Container
                header={
                  <Header variant="h1">
                    Results&nbsp;(
                    {ranking.map((val, index) => (
                      <React.Fragment key={index}>
                        {index < ranking.length - 1 ? (
                          <>{val.index + 1},&nbsp;</>
                        ) : (
                          <>{val.index + 1}</>
                        )}
                      </React.Fragment>
                    ))}
                    )
                  </Header>
                }
              >
                <SpaceBetween size="l">
                  {ranking.map((item, index) => (
                    <FormField
                      data-locator={`passage-result-${index}`}
                      key={item.index}
                      label={`Passage ${
                        item.index + 1
                      } (score: ${item.score.toFixed(4)})`}
                    >
                      <Textarea
                        data-locator={`passage-result-${index}`}
                        rows={5}
                        value={item.passage}
                        readOnly={true}
                      />
                    </FormField>
                  ))}
                </SpaceBetween>
              </Container>
            )}
          </SpaceBetween>
        </ContentLayout>
      }
      info={
        <HelpPanel header={<Header variant="h3">{t("rag.page.cross-encoders.info.title")}</Header>}>
          <p>{t("rag.page.cross-encoders.info.paragraph-1")}</p>
        </HelpPanel>
      }
    />
  );
}
