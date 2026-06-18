import { useContext, useEffect, useState } from "react";
import { ApiClient } from "../../../common/api-client/api-client";
import { LoadingStatus } from "../../../common/types";
import { AppContext } from "../../../common/app-context";
import { OptionsHelper } from "../../../common/helpers/options-helper";
import { FormField, Select, SelectProps } from "@cloudscape-design/components";
import { CrossEncoderData } from "../../../API";
import { Utils } from "../../../common/utils";
import { useTranslation } from "react-i18next";

interface CrossEncoderSelectorProps {
  submitting: boolean;
  disabled: boolean;
  onChange: (data: Partial<{ crossEncoderModel: SelectProps.Option }>) => void;
  selectedModel: SelectProps.Option | null;
  errors: Record<string, string | string[]>;
}

export function CrossEncoderSelectorField(props: CrossEncoderSelectorProps) {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const [crossEncoderModelsStatus, setCrossEncoderModelsStatus] =
    useState<LoadingStatus>("loading");
  const [crossEncoderModels, setCrossEncoderModels] = useState<
    CrossEncoderData[]
  >([]);

  useEffect(() => {
    if (!appContext) return;

    (async () => {
      const apiClient = new ApiClient(appContext);
      try {
        const result = await apiClient.crossEncoders.getModels();

        /* eslint-disable-next-line  @typescript-eslint/no-non-null-asserted-optional-chain */
        setCrossEncoderModels(result.data?.listCrossEncoders!);
        setCrossEncoderModelsStatus("finished");
      } catch (error) {
        console.error(Utils.getErrorMessage(error));
        setCrossEncoderModels([]);
        setCrossEncoderModelsStatus("error");
      }
    })();
  }, [appContext]);

  const crossEncoderModelOptions = OptionsHelper.getSelectOptionGroups(
    crossEncoderModels,
    true
  );

  return (
    <FormField
      label={t("rag.page.create-workspace.form.common.additional-settings.cross-encoder.label")}
      description={t("rag.page.create-workspace.form.common.additional-settings.cross-encoder.description")}
      errorText={props.errors.hybridSearch}
    >
      <Select
        disabled={props.submitting || props.disabled}
        selectedAriaLabel="Selected"
        placeholder={t("rag.page.create-workspace.form.common.additional-settings.cross-encoder.placeholder")}
        statusType={crossEncoderModelsStatus}
        loadingText={t("rag.page.create-workspace.form.common.additional-settings.cross-encoder.loading")}
        selectedOption={props.selectedModel}
        options={crossEncoderModelOptions}
        onChange={({ detail: { selectedOption } }) =>
          props.onChange({ crossEncoderModel: selectedOption })
        }
      />
    </FormField>
  );
}
