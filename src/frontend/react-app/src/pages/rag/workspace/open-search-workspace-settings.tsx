import {
  ColumnLayout,
  SpaceBetween,
  Box,
  StatusIndicator,
  Container,
  Header,
} from "@cloudscape-design/components";
import { useTranslatedConstants } from "../../../common/constants";
import { ChunkingStrategy, ParsingStrategy, Workspace } from "../../../API";
import { useTranslation } from "react-i18next";
import { useContext, useEffect, useState } from "react";
import { ApiClient } from "../../../common/api-client/api-client.ts";
import { AppContext } from "../../../common/app-context.ts";
import { CopyWithPopoverButton } from "../../../components/chatbot/CopyButton.tsx";

// const snakeToCamel = (str: string): string => str.replace(/_([a-z])/g, (_, letter) => letter.toUpperCase());
const camelToSnake = (str: string): string => str.replace(/[A-Z]/g, letter => `_${letter.toLowerCase()}`);
// const snakeToLabel = (str: string): string => str.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
// const labelToSnake = (str: string): string => str.toLowerCase().replace(/\s+/g, '_');

/**
 * Convert string value from API to the appropriate type based on parameter spec
 */
const convertParamValue = (stringValue: string, paramSpec: any): any => {
  // Debug: Log the incoming value
  console.log(`[convertParamValue] param: ${paramSpec.name}, type: ${paramSpec.type}, value:`, stringValue, typeof stringValue);

  // Handle boolean type
  if (paramSpec.type === "boolean") {
    // Handle various boolean representations
    if (typeof stringValue === "boolean") {
      return stringValue;
    }
    return stringValue === "true" || stringValue === "True" || stringValue === "1";
  }

  // Handle numeric types
  if (paramSpec.type === "int") {
    return parseInt(stringValue, 10);
  }
  if (paramSpec.type === "float") {
    return parseFloat(stringValue);
  }

  // String type (including selectable options) - return as-is
  return stringValue;
};

/**
 * Format parameter value for display in the UI
 */
const formatParamValueForDisplay = (value: any, paramSpec: any): string => {
  // Handle boolean type
  if (paramSpec.type === "boolean") {
    return value ? "Yes" : "No";
  }

  // Handle null/undefined
  if (value === null || value === undefined) {
    return "None";
  }

  // For all other types, convert to string
  return value.toString();
};

export interface OpenSearchWorkspaceSettingsProps {
  workspace: Workspace;
}

export default function OpenSearchWorkspaceSettings(
  props: OpenSearchWorkspaceSettingsProps
) {
  const { t } = useTranslation();
  const { Labels } = useTranslatedConstants();
  const appContext = useContext(AppContext);
  const [parsingStrategySpec, setParsingStrategySpec] = useState<ParsingStrategy>();
  const [parsingStrategyParams, setParsingStrategyParams] = useState<Record<string, any>>();
  const [chunkingStrategySpec, setChunkingStrategySpec] = useState<ChunkingStrategy>();
  const [chunkingStrategyParams, setChunkingStrategyParams] = useState<Record<string, any>>();

  // ---------------------------------------------------------------------------

  useEffect(() => {
    // 백엔드로부터 파싱 전략 목록을 가져오는 함수 정의
    const fetchParsingStrategies = async () => {
      if (!appContext) {
        return null;
      }
      const apiClient = new ApiClient(appContext);
      try {
        const result = await apiClient.chunks.listParsingStrategies();
        if (result.data?.listParsingStrategies) {
          return result.data.listParsingStrategies;
        }
      } catch (error) {
        console.error("Failed to fetch parsing strategies: ", error);
      }
      return null;
    };

    fetchParsingStrategies().then((allStrategies) => {
      if (allStrategies) {
        for (const strategy of allStrategies) {
          // `props.workspace`에 저장되어 있는 파싱 전략 이름을 통해 파싱 전략 스펙을 세팅합니다.
          if (props.workspace.parsingStrategy === strategy.name) {
            setParsingStrategySpec(strategy);

            console.log('[Parsing Strategy] Loading parameters...');
            console.log('[Parsing Strategy] Spec parameters:', strategy.parameters);
            console.log('[Parsing Strategy] Workspace parameters:', props.workspace.parsingStrategyParameters);

            const r: Record<string, any> = {};
            for (const specParam of strategy.parameters) {
              if (props.workspace.parsingStrategyParameters) {
                for (const actualParam of props.workspace.parsingStrategyParameters) {
                  // specParam - snake_case
                  // actualParam - camelCase
                  if (actualParam && specParam.name === camelToSnake(actualParam.key)) {
                    console.log(`[Parsing Strategy] Matching param: ${specParam.name} = ${actualParam.key}`);
                    console.log(`[Parsing Strategy] Raw value:`, actualParam.value, typeof actualParam.value);
                    // Convert string value to proper type based on parameter spec
                    r[specParam.name] = convertParamValue(actualParam.value, specParam);
                  }
                }
              }
            }
            console.log('[Parsing Strategy] Final params:', r);
            setParsingStrategyParams(r);
          }
        }
      }
    });
  }, [
    appContext,
    props.workspace.parsingStrategy,
    props.workspace.parsingStrategyParameters
  ]);

  useEffect(() => {
    // 백엔드로부터 청킹 전략 목록을 가져오는 함수 정의
    const fetchChunkingStrategies = async () => {
      if (!appContext) {
        return null;
      }
      const apiClient = new ApiClient(appContext);
      try {
        const result = await apiClient.chunks.listChunkingStrategies();
        if (result.data?.listChunkingStrategies) {
          return result.data.listChunkingStrategies;
        }
      } catch (error) {
        console.error("Failed to fetch chunking strategies: ", error);
      }
      return null;
    };

    fetchChunkingStrategies().then((allStrategies) => {
      if (allStrategies) {
        for (const strategy of allStrategies) {
          // `props.workspace`에 저장되어 있는 청킹 전략 이름을 통해 청킹 전략 스펙을 세팅합니다.
          if (props.workspace.chunkingStrategy === strategy.name) {
            setChunkingStrategySpec(strategy);

            const r: Record<string, any> = {};
            for (const specParam of strategy.parameters) {
              if (props.workspace.chunkingStrategyParameters) {
                for (const actualParam of props.workspace.chunkingStrategyParameters) {
                  // specParam - snake_case
                  // actualParam - camelCase
                  if (actualParam && specParam.name === camelToSnake(actualParam.key)) {
                    // Convert string value to proper type based on parameter spec
                    r[specParam.name] = convertParamValue(actualParam.value, specParam);
                  }
                }
              }
            }
            setChunkingStrategyParams(r);
          }
        }
      }
    });
  }, [
    appContext,
    props.workspace.chunkingStrategy,
    props.workspace.chunkingStrategyParameters
  ]);

  // ---------------------------------------------------------------------------

  return (
    <Container
      header={<Header variant="h2">{t("rag.page.workspace-settings.opensearch.header")}</Header>}
    >
      <ColumnLayout columns={4} variant="text-grid">
        <SpaceBetween size="l">
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.workspace-id.label")}</Box>
            <SpaceBetween direction="horizontal" size="xs" alignItems="center">
              <div>{props.workspace.id}</div>
              <CopyWithPopoverButton
                onCopy={() => navigator.clipboard.writeText(props.workspace.id)}
              />
            </SpaceBetween>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.engine.label")}</Box>
            <div>{Labels.engineMap[props.workspace.engine]}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.name.label")}</Box>
            <div>{props.workspace.name}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.languages.label")}</Box>
            <div>
              {(props.workspace.languages ?? [])
                .map((c) => Labels.languageMap.get(c!) || c || "")
                .filter((l) => l)
                .join(", ")}
            </div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.status.label")}</Box>
            <div>
              <StatusIndicator
                type={Labels.statusTypeMap[props.workspace.status!]}
              >
                {Labels.statusMap[props.workspace.status!]}
              </StatusIndicator>
            </div>
          </div>
        </SpaceBetween>
        <SpaceBetween size="l">
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.embeddings-provider.label")}</Box>
            <div>{props.workspace.embeddingsModelProvider}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.embeddings-model.label")}</Box>
            <div>{props.workspace.embeddingsModelName}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.embeddings-dimension.label")}</Box>
            <div>{props.workspace.embeddingsModelDimensions}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.advanced-rag.label")}</Box>
            <div>{props.workspace.advancedRag ? "Yes" : "No"}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.hybrid-search.label")}</Box>
            <div>{props.workspace.hybridSearch ? "Yes" : "No"}</div>
          </div>
        </SpaceBetween>
        <SpaceBetween size="l">
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.cross-encoder-provider.label")}</Box>
            <div>{props.workspace.crossEncoderModelProvider ?? "None"}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.cross-encoder-model.label")}</Box>
            <div>{props.workspace.crossEncoderModelName ?? "None"}</div>
          </div>
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.metric.label")}</Box>
            <div>
              {
                Labels.distanceFunctionScoreMapOpenSearch[
                  props.workspace.metric ?? ""
                ]
              }
            </div>
          </div>
        </SpaceBetween>
        <SpaceBetween size="l">
          {/* (2025-11-11) KSH: 커스텀 로더는 더 이상 사용되지 않고 아래 파싱 전략 (Parsing Strategy) 로 대체됨 */}
          {/*<div>*/}
          {/*  <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.custom-loaders.label")}</Box>*/}
          {/*  <div>{props.workspace.useCustomLoaders ? "Yes" : "No"}</div>*/}
          {/*</div>*/}
          {/* 파싱 전략 */}
          {parsingStrategySpec && parsingStrategyParams && (
            <>
              <div>
                <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.parsing-strategy.label")}</Box>
                <div>{parsingStrategySpec.display_name}</div>
              </div>
              {parsingStrategySpec.parameters
                .filter((parameter) => parameter.show)
                .map((parameter) => (
                  <div key={parameter.name}>
                    <Box variant="awsui-key-label">{parameter.display_name}</Box>
                    <div>{formatParamValueForDisplay(parsingStrategyParams[parameter.name], parameter)}</div>
                  </div>
                ))}
            </>
          )}
          {/* 기존 커스텀 로더로 정의된 워크스페이스를 위한 Backward 호환성 코드*/}
          {!parsingStrategySpec && (
            <div>
              <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.custom-loaders.label")}</Box>
              <div>{props.workspace.useCustomLoaders ? "Yes" : "No"}</div>
            </div>
          )}

          {/* 청킹 전략 */}
          {chunkingStrategySpec && chunkingStrategyParams && (
            <>
              <div>
                <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.additional-settings.chunking-strategy.label")}</Box>
                <div>{chunkingStrategySpec.display_name}</div>
              </div>
              {chunkingStrategySpec.parameters
                .filter((parameter) => parameter.show)
                .map((parameter) => (
                  <div key={parameter.name}>
                    <Box variant="awsui-key-label">{parameter.display_name}</Box>
                    <div>{formatParamValueForDisplay(chunkingStrategyParams[parameter.name], parameter)}</div>
                  </div>
                ))}
            </>
          )}

          {/*메타데이터 추출*/}
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.load-and-store-settings.extract-metadata.label")}</Box>
            <div>{props.workspace.extractMetadata ? "Yes" : "No"}</div>
          </div>

          {/* 통계 정보 (벡터 갯수) */}
          <div>
            <Box variant="awsui-key-label">{t("rag.page.workspace-settings.common.statistics.vectors.label")}</Box>
            <div>{props.workspace.vectors}</div>
          </div>
        </SpaceBetween>
      </ColumnLayout>
    </Container>
  );
}
