import { FormField, Toggle } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";

interface HybridSearchProps {
  submitting: boolean;
  disabled: boolean;
  onChange: (data: Partial<{ hybridSearch: boolean }>) => void;
  checked: boolean;
  errors: Record<string, string | string[]>;
}

export function HybridSearchField(props: HybridSearchProps) {
  const { t } = useTranslation();
  return (
    <FormField
      label={t("rag.page.create-workspace.form.common.additional-settings.hybrid-search.label")}
      description={t("rag.page.create-workspace.form.common.additional-settings.hybrid-search.description")}
      errorText={props.errors.hybridSearch}
    >
      <Toggle
        disabled={props.submitting || props.disabled}
        checked={props.checked}
        onChange={({ detail: { checked } }) =>
          props.onChange({ hybridSearch: checked })
        }
      >
        {t("rag.page.create-workspace.form.common.additional-settings.hybrid-search.use-hybrid-search-toggle")}
      </Toggle>
    </FormField>
  );
}
