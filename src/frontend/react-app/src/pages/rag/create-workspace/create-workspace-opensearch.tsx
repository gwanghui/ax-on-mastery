import { SpaceBetween, Button, Form } from "@cloudscape-design/components";
import { useContext, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Utils } from "../../../common/utils";
import { useForm } from "../../../common/hooks/use-form";
import { useTranslatedConstants } from "../../../common/constants.ts";
import { EmbeddingsModelHelper } from "../../../common/helpers/embeddings-model-helper";
import { AppContext } from "../../../common/app-context";
import { OptionsHelper } from "../../../common/helpers/options-helper";
import { ApiClient } from "../../../common/api-client/api-client";
import RouterButton from "../../../components/wrappers/router-button";
import { OpenSearchForm } from "./opensearch-form";
import { useTranslation } from "react-i18next";
import { OpenSearchWorkspaceCreateInput } from "../../../common/types.ts";
import { ChunkingStrategy, ChunkingStrategyParameter, ParsingStrategy, ParsingStrategyParameter, Workspace } from "../../../API.ts";
import { WorkspaceDuplicationHelper } from "../../../common/helpers/workspace-duplication-helper";

// (2025-03-01) KSH: Expand to support Korean characters.
// const nameRegex = /^[\w+_-]+$/;
// const nameRegex = /^[가-힣a-zA-Z0-9]+$/;
// 유니코드 문자 전체 허용
const nameRegex = /^[\p{L}\p{N}+_-]+$/u;

const snakeToCamel = (str: string): string => str.replace(/_([a-z])/g, (_, letter) => letter.toUpperCase());
// const camelToSnake = (str: string): string => str.replace(/[A-Z]/g, letter => `_${letter.toLowerCase()}`);
// const snakeToLabel = (str: string): string => str.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
// const labelToSnake = (str: string): string => str.toLowerCase().replace(/\s+/g, '_');

export default function CreateWorkspaceOpenSearch(props: {
  workspaceToDuplicate?: Workspace | null;
}) {
  const { workspaceToDuplicate } = props;
  const { t, i18n } = useTranslation();
  const { openSearchWorkspaceDefaultInput, languageList } = useTranslatedConstants();
  const appContext = useContext(AppContext);
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);
  const [availableChunkingStrategies, setAvailableChunkingStrategies] = useState<ChunkingStrategy[]>([]);
  const [isChunkingStrategiesLoaded, setIsChunkingStrategiesLoaded] = useState(false);
  const [availableParsingStrategies, setAvailableParsingStrategies] = useState<ParsingStrategy[]>([]);
  const [isParsingStrategiesLoaded, setIsParsingStrategiesLoaded] = useState(false);

  // Track the ID of the workspace that has been duplicated to prevent multiple applications
  const [duplicatedWorkspaceId, setDuplicatedWorkspaceId] = useState<string | null>(null);

  const { data, onChange, errors, validate } = useForm<OpenSearchWorkspaceCreateInput>({
    initialValue: () => {
      const defaultValue: OpenSearchWorkspaceCreateInput = {
        name: openSearchWorkspaceDefaultInput.name,
        selectedChunkingStrategy: 'recursive',
        allChunkingStrategyParameters: {},  // fetchChunkingStrategies() 함수가 디폴트 값을 가지고 여기를 채움
        selectedParsingStrategy: 'default',
        allParsingStrategyParameters: {},  // fetchParsingStrategies() 함수가 디폴트 값을 가지고 여기를 채움
        embeddingsModel: EmbeddingsModelHelper.getSelectOption(
          appContext?.config.default_embeddings_model
        ),
        languages: openSearchWorkspaceDefaultInput.languages,
        crossEncoderModel: OptionsHelper.getSelectOption(
          appContext?.config.default_cross_encoder_model
        ),
        // DynamoDB에 그대로 저장될 필드이기 때문에 편의를 위해서 DynamoDB 컨벤션인 snake_case를 사용함
        vectorSearchParameters: {
          aoss_engine: {
            label: "FAISS",
            value: "faiss",
          },
          similarity_metric: {
            label: "L2",
            value: "l2",
          },
          m_value: 16,
          ef_construction: 100,
          ef_search: 100,
        },
        advancedRag: false,
        hybridSearch: appContext?.config.cross_encoders_enabled || false,
        useCustomLoaders: false,
        extractMetadata: false
      };

      console.log("📝 오픈서치 워크스페이스 생성 폼 기본값: ", defaultValue);

      // If duplicating, merge transformed data
      if (workspaceToDuplicate) {
        const duplicatedData = WorkspaceDuplicationHelper.transformWorkspaceToOpenSearchInput(
          workspaceToDuplicate,
          i18n.language
        );
        console.log("📝 워크스페이스 복제 데이터: ", duplicatedData);
        return { ...defaultValue, ...duplicatedData };
      }

      return defaultValue;
    },
    validate: (form: OpenSearchWorkspaceCreateInput) => {
      const errors: Record<string, string | string[]> = {};
      const name = form.name.trim();

      // 기본 검증
      if (name.length === 0) {
        errors.name = "Workspace name is required";
      } else if (name.length > 100) {
        errors.name = "Workspace name must be less than 100 characters";
      } else if (!nameRegex.test(name)) {
        errors.name = t("app.global.messages.invalid-characters-in-workspace-name");
      }

      if (!form.embeddingsModel) {
        errors.embeddingsModel = "Embeddings model is required";
      }

      if (form.languages.length === 0) {
        errors.languages = "At least one language is required";
      } else if (form.languages.length > 3) {
        errors.languages = "You can select up to 3 languages";
      }

      return errors;
    },
  });

  // Apply duplicated workspace data when it becomes available
  useEffect(() => {
    // Only apply once per workspace ID to prevent infinite loops
    if (!workspaceToDuplicate || !i18n) return;
    if (duplicatedWorkspaceId === workspaceToDuplicate.id) {
      // Already applied for this workspace
      return;
    }

    console.log("[CreateWorkspaceOpenSearch] Applying duplication for workspace:", workspaceToDuplicate.id);

    // Transform and apply duplicated data with languageList for proper label mapping
    const duplicatedData = WorkspaceDuplicationHelper.transformWorkspaceToOpenSearchInput(
      workspaceToDuplicate,
      i18n.language,
      languageList
    );

    console.log("[CreateWorkspaceOpenSearch] Duplicated data prepared, applying...");
    onChange(duplicatedData);
    setDuplicatedWorkspaceId(workspaceToDuplicate.id);
    console.log("[CreateWorkspaceOpenSearch] Duplication applied successfully");
  }, [workspaceToDuplicate, i18n, duplicatedWorkspaceId, languageList, onChange]);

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
          setAvailableChunkingStrategies(result.data.listChunkingStrategies);
          return result.data.listChunkingStrategies;
        }
      } catch (error) {
        console.error("Failed to fetch chunking strategies: ", error);
      } finally {
        setIsChunkingStrategiesLoaded(true);
      }
    };

    // 백엔드로부터 파싱 전략 목록을 가져오는 함수 정의
    const fetchParsingStrategies = async () => {
      if (!appContext) {
        return null;
      }
      const apiClient = new ApiClient(appContext);
      try {
        const result = await apiClient.chunks.listParsingStrategies();
        if (result.data?.listParsingStrategies) {
          setAvailableParsingStrategies(result.data.listParsingStrategies);
          return result.data.listParsingStrategies;
        }
      } catch (error) {
        console.error("Failed to fetch parsing strategies: ", error);
      } finally {
        setIsParsingStrategiesLoaded(true);
      }
    };

    // 전략들을 병렬로 가져오고 폼 업데이트
    Promise.all([fetchChunkingStrategies(), fetchParsingStrategies()]).then(([chunkingStrategies, parsingStrategies]) => {
      const updates: Partial<OpenSearchWorkspaceCreateInput> = {};

      if (chunkingStrategies) {
        const allChunkingStrategyParameters: {
          [strategyName: string]: {
            [paramName: string]: string | number
          }
        } = {};

        for (const strategy of chunkingStrategies) {
          const paramList: ChunkingStrategyParameter[] = strategy.parameters;
          const paramMap: { [paramName: string]: string | number } = {};

          for (const param of paramList) {
            paramMap[snakeToCamel(param.name)] = param.default ?? "";
          }

          allChunkingStrategyParameters[strategy.name] = paramMap;
        }

        // If duplicating, preserve duplicated strategy parameters
        if (workspaceToDuplicate?.chunkingStrategy) {
          const duplicatedParams = WorkspaceDuplicationHelper.keyValueArrayToObject(
            workspaceToDuplicate.chunkingStrategyParameters
          );
          allChunkingStrategyParameters[workspaceToDuplicate.chunkingStrategy] = {
            ...allChunkingStrategyParameters[workspaceToDuplicate.chunkingStrategy],
            ...duplicatedParams
          };
        }

        updates.allChunkingStrategyParameters = allChunkingStrategyParameters;
      }

      if (parsingStrategies) {
        const allParsingStrategyParameters: {
          [strategyName: string]: {
            [paramName: string]: string | number
          }
        } = {};

        for (const strategy of parsingStrategies) {
          const paramList: ParsingStrategyParameter[] = strategy.parameters;
          const paramMap: { [paramName: string]: string | number } = {};

          for (const param of paramList) {
            paramMap[snakeToCamel(param.name)] = param.default ?? "";
          }

          allParsingStrategyParameters[strategy.name] = paramMap;
        }

        // If duplicating, preserve duplicated strategy parameters
        if (workspaceToDuplicate?.parsingStrategy) {
          const duplicatedParams = WorkspaceDuplicationHelper.keyValueArrayToObject(
            workspaceToDuplicate.parsingStrategyParameters
          );
          allParsingStrategyParameters[workspaceToDuplicate.parsingStrategy] = {
            ...allParsingStrategyParameters[workspaceToDuplicate.parsingStrategy],
            ...duplicatedParams
          };
        }

        updates.allParsingStrategyParameters = allParsingStrategyParameters;
      }

      if (Object.keys(updates).length > 0) {
        if (Utils.isDevelopment()) {
          console.log("Strategy parameters: ", updates);
        }
        onChange(updates);
      }
    });
  }, [appContext, onChange, workspaceToDuplicate]);

  // --------------------------------------------------------------------------------
  // submitForm()
  //

  const submitForm = async () => {
    if (!validate()) return;
    if (!appContext) return;

    setGlobalError(undefined);
    setSubmitting(true);

    // embedding model

    const embeddingsModel = EmbeddingsModelHelper.parseValue(
      data.embeddingsModel?.value
    );

    // cross-encoder model

    let crossEncoderModel;
    const crossEncoderSelected =
      data.crossEncoderModel?.value !== "__none__" &&
      appContext?.config.cross_encoders_enabled;
    if (crossEncoderSelected) {
      crossEncoderModel = OptionsHelper.parseValue(
        data.crossEncoderModel?.value
      );
    }

    // chunking strategy parameters

    // from dict from to list form
    const d = data.allChunkingStrategyParameters[data.selectedChunkingStrategy] || {};
    const chunkingStrategyParameters = Object.entries(d).map(([key, value]) => ({ key, value: String(value) }));

    // parsing strategy parameters

    // from dict from to list form
    // SelectProps.Option 타입인 경우 .value 속성을 추출함
    const p = data.allParsingStrategyParameters[data.selectedParsingStrategy] || {};
    const parsingStrategyParameters = Object.entries(p).map(([key, value]) => ({
      key,
      value: typeof value === 'object' && value !== null && 'value' in value
        ? String(value.value)
        : String(value)
    }));

    // vector search parameters

    // `value`의 타입이:
    //     * `string`이거나 `number`일 경우는 그대로 복사함
    //     * `SelectProps.Option`일 경우에는 레이블 제외하고 순수 값만 발췌하여 복사함
    const vectorSearchParameters = Object.fromEntries(
      Object.entries(data.vectorSearchParameters || {}).map(([key, value]) => [
        key,
        typeof value === 'string' || typeof value === 'number'
          ? value
          : String(value.value)
      ])
    );

    const apiClient = new ApiClient(appContext);
    try {
      const createParams: any = {
        name: data.name.trim(),
        chunkingStrategy: data.selectedChunkingStrategy,
        chunkingStrategyParameters: chunkingStrategyParameters,
        parsingStrategy: data.selectedParsingStrategy,
        parsingStrategyParameters: parsingStrategyParameters,
        embeddingsModelProvider: embeddingsModel.provider,
        embeddingsModelName: embeddingsModel.name,
        languages: data.languages.map((x) => x.value ?? ""),
        vectorSearchParameters: vectorSearchParameters,
        advancedRag: data.advancedRag,
        // (2025-03-18) KSH: 하이브리드 검색과 크로스인코더 옵션 분리
        // hybridSearch: data.hybridSearch && crossEncoderSelected,
        hybridSearch: data.hybridSearch,
        useCustomLoaders: data.useCustomLoaders || false,
        extractMetadata: data.extractMetadata || false
      };

      // Only include cross-encoder fields if a model is selected
      if (crossEncoderModel && crossEncoderModel.provider && crossEncoderModel.name) {
        console.log("📝 크로스인코더 모델 선택됨:", crossEncoderModel);
        createParams.crossEncoderModelProvider = crossEncoderModel.provider;
        createParams.crossEncoderModelName = crossEncoderModel.name;
      }

      await apiClient.workspaces.createOpenSearchWorkspace(createParams);

      navigate("/rag/workspaces");
      return;
    } catch (e) {
      console.error("Failed to create OpenSearch workspace:", e);
      setSubmitting(false);
      setGlobalError(t("app.global.messages.general-error"));
    }
  };

  return (
    <form onSubmit={(event) => event.preventDefault()}>
      <Form
        actions={
          <SpaceBetween direction="horizontal" size="xs">
            <RouterButton variant="link" href="/rag" disabled={submitting}>
              Cancel
            </RouterButton>
            <Button
              data-testid="create"
              variant="primary"
              onClick={submitForm}
              disabled={submitting}
            >
              {t("rag.page.create-workspace.button.create-workspace")}
            </Button>
          </SpaceBetween>
        }
        errorText={globalError}
      >
        {isChunkingStrategiesLoaded && isParsingStrategiesLoaded && (
          <OpenSearchForm
            data={data}
            availableChunkingStrategies={availableChunkingStrategies}
            availableParsingStrategies={availableParsingStrategies}
            crossEncodingEnabled={
              appContext?.config.cross_encoders_enabled || false
            }
            onChange={onChange}
            errors={errors}
            submitting={submitting}
          />
        )}
      </Form>
    </form>
  );
}
