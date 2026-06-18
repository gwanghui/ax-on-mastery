import { Checkbox, ColumnLayout, FormField, Input } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { ChunkingStrategy, ChunkingStrategyParameter } from "../../../API";
import { OpenSearchWorkspaceCreateInput } from "../../../common/types";

interface ChunkSelectorProps {
  data: OpenSearchWorkspaceCreateInput;
  chunkingStrategy: ChunkingStrategy;
  submitting: boolean;
  onChange: (data: Partial<OpenSearchWorkspaceCreateInput>) => void;
  errors: Record<string, string | string[]>;
}

export const chunkingStrategyImageMap: Record<string, string> = {
  recursive: "/images/recursive-chunking.webp",
  semantic: "/images/chunks-based-on-embedding-breakpoints.png",
  hierarchical: "/images/parent-child-chunking-800.png",
  ragx: "/images/ragx-parsing.png",
};

export const chunkingStrategyInformationMap: Record<string, {text: string; url: string}> = {
  recursive: {
    text: "https://blog.dailydoseofds.com/p/5-chunking-strategies-for-rag",
    url: "https://blog.dailydoseofds.com/p/5-chunking-strategies-for-rag"
  },
  semantic: {
    text: "https://python.langchain.com/docs/how_to/semantic-chunker",
    url: "https://python.langchain.com/docs/how_to/semantic-chunker"
  },
  hierarchical: {
    text: "https://dify.ai/blog/introducing-parent-child-retrieval-for-enhanced-knowledge",
    url: "https://dify.ai/blog/introducing-parent-child-retrieval-for-enhanced-knowledge"
  },
  ragx: {
    text: "(예시) Amazon Bedrock으로 Multi Modal 문서에 대해 RAG 적용 하기",
    url: "https://aws.amazon.com/ko/blogs/tech/amazon-bedrock-multi-modal-document-rag"
  },
}

export function
ChunkSelectorField(props: ChunkSelectorProps) {
  const { t } = useTranslation();

  const parameterSpecs: ChunkingStrategyParameter[] = props.chunkingStrategy?.parameters;
  if (!parameterSpecs) {
    return null;
  }

  // ---------------------------------------------------------------------------

  /**
   * 청킹 전략 파라미터에 대한 입력 필드를 렌더링합니다.
   *
   * @param paramSpec - 청킹 전략 파라미터 사양
   * @returns 파라미터 입력을 위한 FormField 컴포넌트
   */
  const renderField = (paramSpec: ChunkingStrategyParameter) => {
    if (!paramSpec.show) {
      return;
    }

    const selectedChunkingStrategy = props.data.selectedChunkingStrategy;

    // e.g. chunk_size -> chunkSize
    const paramName = snakeToCamel(paramSpec.name);
    // e.g. chunk_size -> Chunk Size
    const paramLabel = paramSpec.display_name;

    // _map: 현재 선택된 청킹 전략에 대한 파라미터 값들을 가지고 있음
    const _map = props.data.allChunkingStrategyParameters[selectedChunkingStrategy];

    // Defense: If _map is undefined, strategies are not loaded yet or duplication data is being applied
    if (!_map) {
      console.warn(`[ChunkSelectorField] Parameter map not found for strategy: ${selectedChunkingStrategy}`);
      return null;
    }

    const paramValue = _map[paramName] ?? paramSpec.default;

    if (paramSpec.type === "boolean") {
      const isChecked = paramValue === true || paramValue === "true";

      return (
        <FormField
          key={paramName}
          description={paramSpec.description}
          errorText={props.errors[paramName]}
        >
          <Checkbox
            disabled={props.submitting}
            checked={isChecked}
            onChange={({ detail: { checked } }) => {
              const allChunkingStrategyParameters =
                props.data.allChunkingStrategyParameters;
              // update the parameter value as boolean
              allChunkingStrategyParameters[selectedChunkingStrategy][
                paramName
              ] = checked;

              props.onChange({
                allChunkingStrategyParameters: allChunkingStrategyParameters,
              });
            }}
          >
            {paramLabel}
          </Checkbox>
        </FormField>
      );
    }

    return (
      <FormField
        key={paramName}
        label={paramLabel}
        description={paramSpec.description}
        errorText={props.errors[paramName]}
      >
        <Input
          type={
            paramSpec.type === "int" || paramSpec.type === "float"
              ? "number"
              : "text"
          }
          disabled={props.submitting}
          value={paramValue?.toString() || ""}
          onChange={({ detail: { value } }) => {
            const parsedValue =
              paramSpec.type === "int"
                ? parseInt(value)
                : paramSpec.type === "float"
                  ? parseFloat(value)
                  : value;

            console.log(
              "props.data.allChunkingStrategyParameters: ",
              props.data.allChunkingStrategyParameters
            );

            const allChunkingStrategyParameters =
              props.data.allChunkingStrategyParameters;
            // update the parameter value
            allChunkingStrategyParameters[selectedChunkingStrategy][
              paramName
            ] = parsedValue;

            props.onChange({
              [paramName]: parsedValue, // TODO 제거
              allChunkingStrategyParameters: allChunkingStrategyParameters,
            });
          }}
        />
      </FormField>
    );
  };

  // ---------------------------------------------------------------------------

  return (
    <FormField
      label={t("rag.page.create-workspace.form.common.additional-settings.text-splitter.label")}
      stretch={true}
      description={t("rag.page.create-workspace.form.common.additional-settings.text-splitter.description")}
    >
      <ColumnLayout columns={2}>
        {parameterSpecs.map(renderField)}
      </ColumnLayout>
    </FormField>
  );
}

const snakeToCamel = (str: string): string => str.replace(/_([a-z])/g, (_, letter) => letter.toUpperCase());
// const camelToSnake = (str: string): string => str.replace(/[A-Z]/g, letter => `_${letter.toLowerCase()}`);
// const snakeToLabel = (str: string): string => str.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
// const labelToSnake = (str: string): string => str.toLowerCase().replace(/\s+/g, '_');
