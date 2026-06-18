import { OpenSearchWorkspaceCreateInput } from "../../../common/types";
import {
  Container,
  Header,
  SpaceBetween,
  FormField,
  Input,
  ExpandableSection,
  Toggle, Tiles,
} from "@cloudscape-design/components";
import EmbeddingSelector from "./embeddings-selector-field";
import { CrossEncoderSelectorField } from "./cross-encoder-selector-field";
import {
  chunkingStrategyImageMap, chunkingStrategyInformationMap,
  ChunkSelectorField,
} from "./chunks-selector";
import { ParsingSelectorField } from "./parsing-selector";
import { HybridSearchField } from "./hybrid-search-field";
import { LanguageSelectorField } from "./language-selector-field";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { AdvancedRagField } from "./advanced-rag-field.tsx";
import { ChunkingStrategy, ParsingStrategy } from "../../../API.ts";
import { VectorSearchParametersField } from "./vector-search-parameters-field.tsx";

export interface OpenSearchFormProps {
  data: OpenSearchWorkspaceCreateInput;
  availableChunkingStrategies: ChunkingStrategy[];
  availableParsingStrategies: ParsingStrategy[];
  crossEncodingEnabled: boolean;
  onChange: (data: Partial<OpenSearchWorkspaceCreateInput>) => void;
  errors: Record<string, string | string[]>;
  submitting: boolean;
}

export function OpenSearchForm(props: OpenSearchFormProps) {
  const { t } = useTranslation();
  return (
    <Container
      header={
        <Header variant="h2">
          {t("rag.page.create-workspace.form.opensearch.header")}
        </Header>
      }
      footer={
        <OpenSearchFooter
          data={props.data}
          availableChunkingStrategies={props.availableChunkingStrategies}
          availableParsingStrategies={props.availableParsingStrategies}
          crossEncodingEnabled={props.crossEncodingEnabled}
          onChange={props.onChange}
          errors={props.errors}
          submitting={props.submitting}
        />
      }
    >
      <SpaceBetween size="l">

        {/* 워크스페이스 이름 */}

        <FormField
          label={t(
            "rag.page.create-workspace.form.common.workspace-name.label"
          )}
          errorText={props.errors.name}
        >
          <Input
            placeholder={t(
              "rag.page.create-workspace.form.common.workspace-name.placeholder"
            )}
            disabled={props.submitting}
            value={props.data.name}
            onChange={({ detail: { value } }) =>
              props.onChange({ name: value })
            }
          />
        </FormField>

        {/* 임베딩 모델 */}

        <EmbeddingSelector
          submitting={props.submitting}
          selectedModel={props.data.embeddingsModel}
          onChange={props.onChange}
          errors={props.errors}
        />

        {/* 데이터 언어 */}

        <LanguageSelectorField
          errors={props.errors}
          onChange={props.onChange}
          submitting={props.submitting}
          selectedLanguages={props.data.languages}
        />

        {/* 벡터 검색 파라미터 목록 */}

        <VectorSearchParametersField
          data={props.data.vectorSearchParameters}
          onChange={props.onChange}
          submitting={props.submitting}
          errors={props.errors}
        />
      </SpaceBetween>
    </Container>
  );
}

function OpenSearchFooter(props: {
  data: OpenSearchWorkspaceCreateInput;
  availableChunkingStrategies: ChunkingStrategy[];
  availableParsingStrategies: ParsingStrategy[];
  crossEncodingEnabled: boolean;
  onChange: (data: Partial<OpenSearchWorkspaceCreateInput>) => void;
  errors: Record<string, string | string[]>;
  submitting: boolean;
}) {
  const { t } = useTranslation();
  const [noEncodingSelected, setNoEncodingSelected] = useState(
    !props.crossEncodingEnabled
  );
  return (
    <SpaceBetween size="l">
      <ExpandableSection headerText={t("rag.page.create-workspace.form.common.load-and-store-settings.header")} variant="footer">
        <SpaceBetween size="l">
          {/* 파싱 전략 (기본, 커스텀, 확장) - 기본과 커스텀은 텍스트 위주, 확장 파싱 전략은 멀티 모달 지원 */}
          <FormField
            label={t(
              "rag.page.create-workspace.form.common.additional-settings.parsing-strategy.label"
            )}
            description={t(
              "rag.page.create-workspace.form.common.additional-settings.parsing-strategy.description"
            )}
          >
            <Tiles
              items={props.availableParsingStrategies.map(strategy => ({
                value: strategy.name,
                label: strategy.display_name,
                description: strategy.description,
              }))}
              value={props.data.selectedParsingStrategy}
              onChange={({ detail: { value } }) => {
                // 선택된 Parsing 전략에 맞는 Chunking 전략 필터링
                const compatibleChunkingStrategies = props.availableChunkingStrategies.filter(
                  strategy => strategy.target_parsing_strategies.includes(value)
                );
                
                // 현재 선택된 Chunking 전략이 호환되는지 확인
                const isCurrentChunkingCompatible = compatibleChunkingStrategies.some(
                  strategy => strategy.name === props.data.selectedChunkingStrategy
                );
                
                // 호환되지 않으면 첫 번째 Chunking 전략 선택
                if (!isCurrentChunkingCompatible && compatibleChunkingStrategies.length > 0) {
                  props.onChange({ 
                    selectedParsingStrategy: value,
                    selectedChunkingStrategy: compatibleChunkingStrategies[0].name,
                  });
                } else {
                  props.onChange({ selectedParsingStrategy: value });
                }
              }}
            />
          </FormField>

          {/* 파싱 전략 파라미터 목록 (가변): 파라미터가 없을 경우 ParsingSelectorField가 null로 반환되고 렌더링되지 않음 */}
          {props.data.selectedParsingStrategy && (
            <ParsingSelectorField
              data={props.data}
              parsingStrategy={props.availableParsingStrategies.find(strategy => strategy.name === props.data.selectedParsingStrategy)!}
              submitting={props.submitting}
              onChange={props.onChange}
              errors={props.errors}
            />
          )}

          {/* 청크 분할 전략 */}
          <FormField
            label={t(
              "rag.page.create-workspace.form.common.additional-settings.chunking-strategy.label"
            )}
            description={t(
              "rag.page.create-workspace.form.common.additional-settings.chunking-strategy.description"
            )}
          >
            <Tiles
              items={props.availableChunkingStrategies
                .filter(strategy => 
                  strategy.target_parsing_strategies.includes(props.data.selectedParsingStrategy)
                )
                .map(strategy => ({
                  value: strategy.name,
                  label: strategy.display_name,
                  description: strategy.description,
                }))
              }
              value={props.data.selectedChunkingStrategy}
              onChange={({ detail: { value } }) => {
                props.onChange({ selectedChunkingStrategy: value, });
              }}
            />
          </FormField>

          {/* 청크 분할 전략 파라미터 목록 (가변) */}

          {props.data.selectedChunkingStrategy && (
            <>
              <div style={{ width: "fit-content", marginBottom: "1rem" }}>
                {chunkingStrategyImageMap[props.data.selectedChunkingStrategy] && (
                  <>
                    <img
                      src={chunkingStrategyImageMap[props.data.selectedChunkingStrategy]}
                      alt={`${props.data.selectedChunkingStrategy} chunking strategy`}
                      style={{ maxWidth: "100%" }}
                    />
                    <div style={{
                      fontSize: "0.8rem",
                      color: "#666",
                      marginTop: "8px",
                      textAlign: "left",
                    }}>
                      Image Source: <a
                      href={chunkingStrategyInformationMap[props.data.selectedChunkingStrategy].url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {chunkingStrategyInformationMap[props.data.selectedChunkingStrategy].text}
                    </a>
                    </div>
                  </>
                )}
              </div>
              <ChunkSelectorField
                data={props.data}
                chunkingStrategy={props.availableChunkingStrategies.find(strategy => strategy.name === props.data.selectedChunkingStrategy)!}
                submitting={props.submitting}
                onChange={props.onChange}
                errors={props.errors}
              />
            </>
          )}

          {/* 메타데이터 추출 */}
          <FormField
            label={t(
              "rag.page.create-workspace.form.common.load-and-store-settings.extract-metadata.label"
            )}
            description={t(
              "rag.page.create-workspace.form.common.load-and-store-settings.extract-metadata.description"
            )}
          >
            <Toggle
              disabled={props.submitting}
              checked={props.data.extractMetadata || false}
              onChange={({ detail: { checked } }) =>
                props.onChange({ extractMetadata: checked })
              }
            >
              {t(
                "rag.page.create-workspace.form.common.load-and-store-settings.extract-metadata.toggle"
              )}
            </Toggle>
          </FormField>
        </SpaceBetween>
      </ExpandableSection>
      <div style={{ height: '1px', backgroundColor: '#879596', margin: '8px 0' }} />
      <ExpandableSection headerText={t("rag.page.create-workspace.form.common.retrieval-settings.header")} variant="footer">
        <SpaceBetween size="l">

          {/* 고급 RAG */}

          <AdvancedRagField
            submitting={props.submitting}
            disabled={false}
            errors={props.errors}
            checked={props.data.advancedRag}
            onChange={props.onChange}
          />

          {/* 크로스 인코더 */}

          <CrossEncoderSelectorField
            errors={props.errors}
            submitting={props.submitting}
            disabled={!props.crossEncodingEnabled}
            selectedModel={props.data.crossEncoderModel}
            onChange={(data) => {
              setNoEncodingSelected(data.crossEncoderModel?.value === "__none__");
              props.onChange(data);
            }}
          />

          {/* 하이브리드 검색 */}
          {/*(2025-03-18) KSH: 하이브리드 검색이 크로스인코더에 종속될 필요는 없어서 조건 분리*/}

          <HybridSearchField
            submitting={props.submitting}
            // disabled={!props.crossEncodingEnabled || noEncodingSelected}
            disabled={noEncodingSelected && false}
            // disabled={false}
            errors={props.errors}
            // (2025-04-13) KSH: 하이브리드 검색과 크로스인코더 옵션 분리
            // checked={props.data.hybridSearch && props.crossEncodingEnabled}
            checked={props.data.hybridSearch}
            onChange={props.onChange}
          />
        </SpaceBetween>
      </ExpandableSection>
    </SpaceBetween>
  );
}
