import { Toggle, ColumnLayout, FormField, Input, Select } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { ParsingStrategy, ParsingStrategyParameter } from "../../../API";
import { OpenSearchWorkspaceCreateInput } from "../../../common/types";

interface ParsingSelectorProps {
  data: OpenSearchWorkspaceCreateInput;
  parsingStrategy: ParsingStrategy;
  submitting: boolean;
  onChange: (data: Partial<OpenSearchWorkspaceCreateInput>) => void;
  errors: Record<string, string | string[]>;
}

export function ParsingSelectorField(props: ParsingSelectorProps) {
  const { t } = useTranslation();

  const parameterSpecs: ParsingStrategyParameter[] = props.parsingStrategy?.parameters;
  if (!parameterSpecs || parameterSpecs.length === 0) {
    return null;
  }

  /**
   * 파싱 전략 파라미터에 대한 입력 필드를 렌더링합니다.
   *
   * @param paramSpec - 파싱 전략 파라미터 사양
   * @returns 파라미터 입력을 위한 FormField 컴포넌트
   */
  const renderField = (paramSpec: ParsingStrategyParameter) => {
    if (!paramSpec.show) {
      return;
    }

    const selectedParsingStrategy = props.data.selectedParsingStrategy;

    // e.g. chunk_size -> chunkSize
    const paramName = snakeToCamel(paramSpec.name);
    // e.g. chunk_size -> Chunk Size
    const paramLabel = paramSpec.display_name;

    // _map: 현재 선택된 파싱 전략에 대한 파라미터 값들을 가지고 있음
    const _map = props.data.allParsingStrategyParameters[selectedParsingStrategy];

    // Defense: If _map is undefined, strategies are not loaded yet or duplication data is being applied
    if (!_map) {
      console.warn(`[ParsingSelectorField] Parameter map not found for strategy: ${selectedParsingStrategy}`);
      return null;
    }

    const paramValue = _map[paramName] ?? paramSpec.default;

    // selectable_options가 있는 경우 Select 드롭다운으로 표시
    if (paramSpec.selectable_options && paramSpec.selectable_options.length > 0) {
      const options = paramSpec.selectable_options.map((option) => ({
        label: option,
        value: option,
      }));

      // paramValue가 SelectProps.Option 형태인지 확인
      const selectedOption = typeof paramValue === 'object' && paramValue !== null && 'value' in paramValue
        ? paramValue
        : options.find((opt) => opt.value === paramValue) || null;

      return (
        <FormField
          key={paramName}
          label={paramLabel}
          description={paramSpec.description}
          errorText={props.errors[paramName]}
        >
          <Select
            disabled={props.submitting}
            selectedOption={selectedOption}
            options={options}
            onChange={({ detail: { selectedOption } }) => {
              const allParsingStrategyParameters =
                props.data.allParsingStrategyParameters;
              // update the parameter value as SelectProps.Option
              allParsingStrategyParameters[selectedParsingStrategy][
                paramName
              ] = selectedOption;

              props.onChange({
                allParsingStrategyParameters: allParsingStrategyParameters,
              });
            }}
            placeholder={t("rag.page.create-workspace.form.common.select-placeholder")}
          />
        </FormField>
      );
    }

    if (paramSpec.type === "boolean") {
      const isChecked = paramValue === true || paramValue === "true";

      return (
        <FormField
          key={paramName}
          description={paramSpec.description}
          errorText={props.errors[paramName]}
        >
          <Toggle
            disabled={props.submitting}
            checked={isChecked}
            onChange={({ detail: { checked } }) => {
              const allParsingStrategyParameters =
                props.data.allParsingStrategyParameters;
              // update the parameter value as boolean
              allParsingStrategyParameters[selectedParsingStrategy][
                paramName
              ] = checked;

              props.onChange({
                allParsingStrategyParameters: allParsingStrategyParameters,
              });
            }}
          >
            {paramLabel}
          </Toggle>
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

            const allParsingStrategyParameters =
              props.data.allParsingStrategyParameters;
            // update the parameter value
            allParsingStrategyParameters[selectedParsingStrategy][
              paramName
            ] = parsedValue;

            props.onChange({
              allParsingStrategyParameters: allParsingStrategyParameters,
            });
          }}
        />
      </FormField>
    );
  };

  return (
    <FormField
      label={t("rag.page.create-workspace.form.common.additional-settings.parsing-strategy.label")}
      stretch={true}
      description={t("rag.page.create-workspace.form.common.additional-settings.parsing-strategy.description")}
    >
      <ColumnLayout columns={2}>
        {parameterSpecs.map(renderField)}
      </ColumnLayout>
    </FormField>
  );
}

const snakeToCamel = (str: string): string => str.replace(/_([a-z])/g, (_, letter) => letter.toUpperCase());
