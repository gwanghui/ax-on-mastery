import {
  FormField,
  Multiselect,
  SelectProps,
} from "@cloudscape-design/components";
import { useTranslatedConstants } from "../../../common/constants";
import { useTranslation } from "react-i18next";

interface LanguageSelectorProps {
  selectedLanguages: SelectProps.Options;
  onChange: (data: Partial<{ languages: SelectProps.Options }>) => void;
  submitting: boolean;
  errors: Record<string, string | string[]>;
}

export function LanguageSelectorField(props: LanguageSelectorProps) {
  const { t } = useTranslation();
  props.selectedLanguages.map((lang) => console.log(`Selected language: ${lang.label}`));
  const { languageList } = useTranslatedConstants();
  return (
    <FormField label={t("rag.page.create-workspace.form.common.data-languages.label")} errorText={props.errors.languages}>
      <Multiselect
        disabled={props.submitting}
        options={languageList}
        selectedOptions={props.selectedLanguages}
        placeholder={t("rag.page.create-workspace.form.common.data-languages.placeholder")}
        empty={t("rag.page.create-workspace.form.common.data-languages.empty")}
        filteringType="auto"
        onChange={({ detail: { selectedOptions } }) =>
          props.onChange({ languages: selectedOptions })
        }
      />
    </FormField>
  );
}
