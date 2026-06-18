import { StatusIndicatorProps } from "@cloudscape-design/components";
import { SemanticSearchResult } from "../API";
import { useTranslation } from "react-i18next";
import { AuroraWorkspaceCreateInput, OpenSearchWorkspaceCreateInput } from "./types";

export const useTranslatedConstants = () => {
  const { t } = useTranslation();

  const languageList = [
    { value: "simple", label: t("rag.languages.simple") },
    { value: "arabic", label: t("rag.languages.arabic") },
    { value: "armenian", label: t("rag.languages.armenian") },
    { value: "basque", label: t("rag.languages.basque") },
    { value: "catalan", label: t("rag.languages.catalan") },
    { value: "danish", label: t("rag.languages.danish") },
    { value: "dutch", label: t("rag.languages.dutch") },
    { value: "english", label: t("rag.languages.english") },
    { value: "finnish", label: t("rag.languages.finnish") },
    { value: "french", label: t("rag.languages.french") },
    { value: "german", label: t("rag.languages.german") },
    { value: "greek", label: t("rag.languages.greek") },
    { value: "hindi", label: t("rag.languages.hindi") },
    { value: "hungarian", label: t("rag.languages.hungarian") },
    { value: "indonesian", label: t("rag.languages.indonesian") },
    { value: "irish", label: t("rag.languages.irish") },
    { value: "italian", label: t("rag.languages.italian") },
    { value: "korean", label: t("rag.languages.korean") },
    { value: "lithuanian", label: t("rag.languages.lithuanian") },
    { value: "nepali", label: t("rag.languages.nepali") },
    { value: "norwegian", label: t("rag.languages.norwegian") },
    { value: "portuguese", label: t("rag.languages.portuguese") },
    { value: "romanian", label: t("rag.languages.romanian") },
    { value: "russian", label: t("rag.languages.russian") },
    { value: "serbian", label: t("rag.languages.serbian") },
    { value: "spanish", label: t("rag.languages.spanish") },
    { value: "swedish", label: t("rag.languages.swedish") },
  ];

  abstract class Labels {
    static languageMap = new Map(languageList.map((l) => [l.value, l.label]));

    static engineMap: Record<string, string> = {
      aurora: t("workspace.engineMap.aurora"),
      opensearch: t("workspace.engineMap.opensearch"),
      kendra: t("workspace.engineMap.kendra"),
      bedrock_kb: t("workspace.engineMap.bedrock_kb"),
    };

    static statusTypeMap: Record<string, StatusIndicatorProps.Type> = {
      unknown: t("workspace.statusTypeMap.unknown") as StatusIndicatorProps.Type,
      pending: t("workspace.statusTypeMap.pending") as StatusIndicatorProps.Type,
      submitted: t("workspace.statusTypeMap.submitted") as StatusIndicatorProps.Type,
      creating: t("workspace.statusTypeMap.creating") as StatusIndicatorProps.Type,
      ready: t("workspace.statusTypeMap.ready") as StatusIndicatorProps.Type,
      created: t("workspace.statusTypeMap.created") as StatusIndicatorProps.Type,
      processing: t("workspace.statusTypeMap.processing") as StatusIndicatorProps.Type,
      processed: t("workspace.statusTypeMap.processed") as StatusIndicatorProps.Type,
      deleting: t("workspace.statusTypeMap.deleting") as StatusIndicatorProps.Type,
      error: t("workspace.statusTypeMap.error") as StatusIndicatorProps.Type,
      disabled: t("workspace.statusTypeMap.disabled") as StatusIndicatorProps.Type,
      enabled: t("workspace.statusTypeMap.enabled") as StatusIndicatorProps.Type,
    };

    static statusMap: Record<string, string> = {
      unknown: t("workspace.statusMap.unknown"),
      pending: t("workspace.statusMap.pending"),
      submitted: t("workspace.statusMap.submitted"),
      creating: t("workspace.statusMap.creating"),
      ready: t("workspace.statusMap.ready"),
      created: t("workspace.statusMap.created"),
      processing: t("workspace.statusMap.processing"),
      processed: t("workspace.statusMap.processed"),
      deleting: t("workspace.statusMap.deleting"),
      error: t("workspace.statusMap.error"),
      disabled: t("workspace.statusMap.disabled"),
      enabled: t("workspace.statusMap.enabled"),
    };

    static distanceFunctionScoreMapAurora: Record<string, string> = {
      inner: t("workspace.distanceFunctionScoreMapAurora.inner"),
      cosine: t("workspace.distanceFunctionScoreMapAurora.cosine"),
      l2: t("workspace.distanceFunctionScoreMapAurora.l2"),
    };

    static distanceFunctionScoreMapOpenSearch: Record<string, string> = {
      l2: t("workspace.distanceFunctionScoreMapOpenSearch.l2"),
    };

    static sourceTypeMap: Record<string, string> = {
      vector_search: t("workspace.sourceTypeMap.vector_search"),
      keyword_search: t("workspace.sourceTypeMap.keyword_search"),
      kendra: t("workspace.sourceTypeMap.kendra"),
    };

    static documentTypeMap: Record<string, string> = {
      file: t("workspace.documentTypeMap.file"),
      text: t("workspace.documentTypeMap.text"),
      website: t("workspace.documentTypeMap.website"),
      qna: t("workspace.documentTypeMap.qna"),
      rss: t("workspace.documentTypeMap.rss"),
    };

    static getDistanceFunctionScoreName(result: SemanticSearchResult) {
      if (result.engine === "aurora") {
        return Labels.distanceFunctionScoreMapAurora[result.vectorSearchMetric!];
      } else if (result.engine === "opensearch") {
        return Labels.distanceFunctionScoreMapOpenSearch[
          result.vectorSearchMetric!
          ];
      }

      return null;
    }
  }

  // TODO 이 객체가 계속 필요한 지?
  const openSearchWorkspaceDefaultInput: OpenSearchWorkspaceCreateInput = {
    name: "",
    selectedChunkingStrategy: "recursive",
    allChunkingStrategyParameters: {},
    selectedParsingStrategy: "default",
    allParsingStrategyParameters: {},
    embeddingsModel: null,
    crossEncoderModel: null,
    languages: [
      { value: "korean", label: t("rag.languages.korean") },
      { value: "english", label: t("rag.languages.english") }
    ],
    vectorSearchParameters: {},
    advancedRag: false,
    hybridSearch: false,
    useCustomLoaders: false,
    extractMetadata: false
  };

  const similarityMetrics = [
    {
      value: "inner",
      label: t("rag.similarityMetrics.inner"),
    },
    {
      value: "cosine",
      label: t("rag.similarityMetrics.cosine"),
    },
    {
      value: "l2",
      label: t("rag.similarityMetrics.l2"),
    },
  ];

  const auroraWorkspaceDefaultInput: AuroraWorkspaceCreateInput = {
    name: "",
    embeddingsModel: null,
    crossEncoderModel: null,
    languages: [
      // Aurora pgvector는 한국어를 지원하지 않음
      // { value: "korean", label: t("rag.languages.korean") },
      { value: "english", label: t("rag.languages.english") }
    ],
    metric: similarityMetrics[0].value,
    index: true,
    hybridSearch: false,
    chunkSize: 1000,
    chunkOverlap: 200,
    useCustomLoaders: false,
  };

  return {
    CHATBOT_NAME: t('app.name'),
    languageList,
    Labels,
    openSearchWorkspaceDefaultInput,
    similarityMetrics,
    auroraWorkspaceDefaultInput,
  };
};
