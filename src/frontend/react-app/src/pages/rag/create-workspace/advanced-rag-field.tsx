import { FormField, Toggle } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";

interface AdvancedRagProps {
  submitting: boolean;
  disabled: boolean;
  onChange: (data: Partial<{ advancedRag: boolean }>) => void;
  checked: boolean;
  errors: Record<string, string | string[]>;
}

export function AdvancedRagField(props: AdvancedRagProps) {
  const { t } = useTranslation();
  return (
    <FormField
      label={t("rag.page.create-workspace.form.common.additional-settings.advanced-rag.label")}
      description={t("rag.page.create-workspace.form.common.additional-settings.advanced-rag.description")}
      errorText={props.errors.advancedRag}
    >
      <Toggle
        disabled={props.submitting || props.disabled}
        checked={props.checked}
        onChange={({ detail: { checked } }) =>
          props.onChange({ advancedRag: checked })
        }
      >
        {t("rag.page.create-workspace.form.common.additional-settings.advanced-rag-toggle")}
      </Toggle>
    </FormField>
  );
}
