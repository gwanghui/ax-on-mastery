import {
  Alert,
  Container,
  ExpandableSection,
  FormField,
  Header,
  Input,
  Multiselect,
  Select,
  SelectProps,
  SpaceBetween,
  StatusIndicator,
  Textarea,
  Toggle,
} from "@cloudscape-design/components";

import { ApplicationManageInput, LoadingStatus } from "../../../common/types";
import { useContext, useEffect, useState } from "react";
import { Utils } from "../../../common/utils";
import { Model, Role, Workspace } from "../../../API";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { getSelectedModelMetadata } from "../../../components/chatbot/utils";
import { OptionsHelper } from "../../../common/helpers/options-helper";
import { useNavigate } from "react-router-dom";
import { ChabotOutputModality } from "../../../components/chatbot/types";
import { useTranslation } from "react-i18next";

const workspaceDefaultOptions: SelectProps.Option[] = [
  {
    label: "No workspace (RAG data source)",
    value: "",
    iconName: "close",
  },
  {
    label: "Create new workspace",
    value: "__create__",
    iconName: "add-plus",
  },
];

export interface ApplicationFormProps {
  data: ApplicationManageInput;
  onChange: (data: Partial<ApplicationManageInput>) => void;
  errors: Record<string, string | string[]>;
  submitting: boolean;
}

export default function ApplicationForm(props: ApplicationFormProps) {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [modelsStatus, setModelsStatus] = useState<LoadingStatus>("loading");
  const [models, setModels] = useState<Model[]>([]);
  const [selectedModel, setSelectedModel] = useState<SelectProps.Option | null>(
    null
  );
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [workspacesStatus, setWorkspacesStatus] =
    useState<LoadingStatus>("loading");
  const [selectedWorkspace, setSelectedWorkspace] =
    useState<SelectProps.Option | null>(null);
  const [selectedModelMetadata, setSelectedModelMetadata] =
    useState<Model | null>();
  const [rolesStatus, setRolesStatus] = useState<LoadingStatus>("loading");
  const [roles, setRoles] = useState<Role[]>([]);
  const [initialLoad, setInitialLoad] = useState(true);
  const [outputModality, setOutputModality] = useState<ChabotOutputModality>();

  useEffect(() => {
    if (!appContext?.config) return;

    (async () => {
      const apiClient = new ApiClient(appContext);
      try {
        const [modelsResult, workspacesResult, rolesResult] = await Promise.all(
          [
            apiClient.models.getModels(),
            apiClient.workspaces.getWorkspaces(),
            apiClient.roles.getRoles(),
          ]
        );

        const models = modelsResult.data ? modelsResult.data.listModels : [];
        setModels(models);
        setModelsStatus("finished");

        const workspaces = workspacesResult.data?.listWorkspaces || [];
        setWorkspaces(workspaces);
        setWorkspacesStatus(
          workspacesResult.errors === undefined ? "finished" : "error"
        );

        const roles = rolesResult.data ? rolesResult.data.listRoles : [];
        setRoles(roles);
        setRolesStatus("finished");

        setLoading(false);
      } catch (error) {
        console.error(Utils.getErrorMessage(error));
        setModelsStatus("error");
        setWorkspacesStatus("error");
        setRolesStatus("error");
      }
    })();
  }, [appContext]);

  useEffect(() => {
    if (!selectedModel || !models) return;
    const metadata = getSelectedModelMetadata(models, selectedModel);
    setSelectedModelMetadata(metadata);
    if ((metadata?.outputModalities?.length || 0) > 0) {
      setOutputModality(metadata!.outputModalities[0] as ChabotOutputModality);
    }
  }, [selectedModel, models]);

  useEffect(() => {
    if (!appContext?.config) return;
    const fetchApplication = async () => {
      if (props.data && props.data.id && initialLoad) {
        const apiClient = new ApiClient(appContext);
        try {
          const result = await apiClient.applications.getApplication(
            props.data.id
          );
          if (!result.data?.getApplication?.model) {
            setModelsStatus("error");
          } else {
            const selectedModelOption = {
              label: result.data?.getApplication?.model.split("::")[1],
              value: result.data?.getApplication?.model,
            };
            setSelectedModel(selectedModelOption);
          }

          if (result.data?.getApplication?.workspace) {
            const selectedWorkspace = {
              label: result.data?.getApplication?.workspace?.split("::")[0],
              value: result.data?.getApplication.workspace,
            };
            setSelectedWorkspace(selectedWorkspace);
          }
        } catch (error) {
          console.error("Error fetching application:", error);
        } finally {
          setInitialLoad(false);
        }
      }
    };

    fetchApplication();
  }, [appContext, props.data, initialLoad]);

  const langchainModels = models.filter((m) => m.interface === "langchain");
  const modelsOptions = OptionsHelper.getSelectOptionGroups(langchainModels);
  const workspaceOptions = [
    ...workspaceDefaultOptions,
    ...OptionsHelper.getSelectOptions(workspaces ?? []),
  ];
  const rolesOptions = OptionsHelper.getSelectOptions(roles);
  // When not using a bedrock models, the guardrails (Bedrock ApplyGuardrail API) is called after the full response
  // This prevents streaming capabilities.
  // For bedrock models, streaming is possible but delayed
  const isStreamingPossible =
    selectedModelMetadata?.streaming === true &&
    (selectedModelMetadata?.provider === "bedrock" ||
      !props.data.enableGuardrails);

  return (
    <Container
      header={
        <Header variant="h2">
          {t("admin.page.applications.configuration.header")}
        </Header>
      }
    >
      <SpaceBetween size="l">
        {loading && <StatusIndicator type="loading">Loading</StatusIndicator>}
        {!loading && (
          <>
            <FormField
              label={t("admin.page.applications.configuration.form.name-label")}
              description={t(
                "admin.page.applications.configuration.form.name-description"
              )}
              errorText={props.errors.name}
            >
              <Input
                placeholder={t(
                  "admin.page.applications.configuration.form.name-placeholder"
                )}
                data-locator="name"
                disabled={props.submitting}
                value={props.data.name}
                onChange={({ detail: { value } }) =>
                  props.onChange({ name: value })
                }
              />
            </FormField>

            <FormField label={t("admin.page.applications.configuration.form.model-label")} errorText={props.errors.model}>
              <Select
                disabled={props.submitting}
                data-locator="select-model"
                selectedAriaLabel="Selected"
                placeholder={t("admin.page.applications.configuration.form.model-placeholder")}
                statusType={modelsStatus}
                loadingText="Loading models (might take few seconds)..."
                selectedOption={selectedModel}
                options={modelsOptions}
                onChange={({ detail: { selectedOption } }) => {
                  setSelectedModel(selectedOption);
                  props.onChange({ selectedModel: selectedOption });
                }}
              />
            </FormField>

            {appContext?.config.rag_enabled && (
              <FormField label={t("admin.page.applications.configuration.form.workspace-label")} errorText={props.errors.workspace}>
                <Select
                  disabled={!selectedModelMetadata?.ragSupported}
                  loadingText="Loading workspaces (might take few seconds)..."
                  statusType={workspacesStatus}
                  placeholder={t("admin.page.applications.configuration.form.workspace-placeholder")}
                  filteringType="auto"
                  selectedOption={selectedWorkspace}
                  options={workspaceOptions}
                  onChange={({ detail }) => {
                    if (detail.selectedOption?.value === "__create__") {
                      navigate("/rag/workspaces/create");
                    } else {
                      setSelectedWorkspace(detail.selectedOption);
                      props.onChange({
                        selectedWorkspace: detail.selectedOption,
                      });
                    }
                  }}
                  empty={t("admin.page.applications.configuration.form.workspace-empty")}
                />
              </FormField>
            )}

            <FormField label={t("admin.page.applications.configuration.form.roles-label")} errorText={props.errors.roles}>
              <Multiselect
                disabled={props.submitting}
                options={rolesOptions}
                data-locator="select-role"
                selectedOptions={props.data.selectedRoles}
                placeholder={t("admin.page.applications.configuration.form.roles-placeholder")}
                statusType={rolesStatus}
                empty={"We can't find a match"}
                filteringType="auto"
                onChange={({ detail: { selectedOptions } }) =>
                  props.onChange({ selectedRoles: selectedOptions })
                }
              />
            </FormField>

            <ExpandableSection headerText={t("admin.page.applications.configuration.form.model-settings.header")} variant="footer">
              <SpaceBetween size="l">
                <FormField
                  label={t("admin.page.applications.configuration.form.model-settings.system-prompt-label")}
                  description={t("admin.page.applications.configuration.form.model-settings.system-prompt-description")}
                  errorText={props.errors.systemPrompt}
                >
                  <Textarea
                    placeholder={t("admin.page.applications.configuration.form.model-settings.system-prompt-placeholder")}
                    disabled={
                      !!selectedWorkspace &&
                      selectedWorkspace.label !==
                        "No workspace (RAG data source)"
                    }
                    value={props.data.systemPrompt}
                    onChange={({ detail: { value } }) =>
                      props.onChange({ systemPrompt: value })
                    }
                  />
                </FormField>

                <FormField
                  label={t("admin.page.applications.configuration.form.model-settings.workspace-system-prompt-label")}
                  description={t("admin.page.applications.configuration.form.model-settings.workspace-system-prompt-description")}
                  errorText={props.errors.systemPromptRag}
                >
                  <Textarea
                    placeholder={t("admin.page.applications.configuration.form.model-settings.workspace-system-prompt-placeholder")}
                    disabled={
                      !selectedWorkspace ||
                      selectedWorkspace.label ===
                        "No workspace (RAG data source)"
                    }
                    value={props.data.systemPromptRag}
                    onChange={({ detail: { value } }) =>
                      props.onChange({ systemPromptRag: value })
                    }
                  />
                </FormField>

                <FormField
                  label={t("admin.page.applications.configuration.form.model-settings.condense-system-prompt-label")}
                  description={t("admin.page.applications.configuration.form.model-settings.condense-system-prompt-description")}
                  errorText={props.errors.condenseSystemPrompt}
                >
                  <Textarea
                    placeholder={t("admin.page.applications.configuration.form.model-settings.condense-system-prompt-placeholder")}
                    disabled={
                      !selectedWorkspace ||
                      selectedWorkspace.label ===
                        "No workspace (RAG data source)"
                    }
                    value={props.data.condenseSystemPrompt}
                    onChange={({ detail: { value } }) =>
                      props.onChange({ condenseSystemPrompt: value })
                    }
                  />
                </FormField>
                <FormField
                  label={t("admin.page.applications.configuration.form.model-settings.image-input-label")}
                  description={t("admin.page.applications.configuration.form.model-settings.image-input-description")}
                  errorText={props.errors.allowImageInput}
                >
                  <Toggle
                    disabled={
                      props.submitting ||
                      !selectedModelMetadata?.inputModalities.includes("IMAGE")
                    }
                    checked={
                      props.data.allowImageInput &&
                      !!selectedModelMetadata?.inputModalities.includes("IMAGE")
                    }
                    onChange={({ detail: { checked } }) =>
                      props.onChange({ allowImageInput: checked })
                    }
                  >
                    {t("admin.page.applications.configuration.form.model-settings.image-input-toggle")}
                  </Toggle>
                </FormField>
                <FormField
                  label={t("admin.page.applications.configuration.form.model-settings.video-input-label")}
                  description={t("admin.page.applications.configuration.form.model-settings.video-input-description")}
                  errorText={props.errors.allowVideoInput}
                >
                  <Toggle
                    disabled={
                      props.submitting ||
                      !selectedModelMetadata?.inputModalities.includes("VIDEO")
                    }
                    checked={
                      props.data.allowVideoInput &&
                      !!selectedModelMetadata?.inputModalities.includes("VIDEO")
                    }
                    onChange={({ detail: { checked } }) =>
                      props.onChange({ allowVideoInput: checked })
                    }
                  >
                    {t("admin.page.applications.configuration.form.model-settings.video-input-toggle")}
                  </Toggle>
                </FormField>

                <FormField
                  label={t("admin.page.applications.configuration.form.model-settings.document-input-label")}
                  description={t("admin.page.applications.configuration.form.model-settings.document-input-description")}
                  errorText={props.errors.allowDocumentInput}
                >
                  <Toggle
                    disabled={
                      props.submitting ||
                      !selectedModelMetadata?.inputModalities.includes(
                        "DOCUMENT"
                      )
                    }
                    checked={
                      props.data.allowDocumentInput &&
                      !!selectedModelMetadata?.inputModalities.includes(
                        "DOCUMENT"
                      )
                    }
                    onChange={({ detail: { checked } }) =>
                      props.onChange({ allowDocumentInput: checked })
                    }
                  >
                    {t("admin.page.applications.configuration.form.model-settings.document-input-toggle")}
                  </Toggle>
                </FormField>

                <FormField
                  label={t("admin.page.applications.configuration.form.model-settings.streaming-label")}
                  description={t("admin.page.applications.configuration.form.model-settings.streaming-description")}
                  errorText={props.errors.streaming}
                >
                  <Toggle
                    disabled={props.submitting || !isStreamingPossible}
                    checked={props.data.streaming && isStreamingPossible}
                    onChange={({ detail: { checked } }) =>
                      props.onChange({ streaming: checked })
                    }
                  >
                    {t("admin.page.applications.configuration.form.model-settings.streaming-toggle")}
                  </Toggle>
                </FormField>
                {!outputModality && (
                  <Alert>Select a model to view extra configurations</Alert>
                )}
                {outputModality === ChabotOutputModality.Text && (
                  <>
                    <FormField
                      label={t("admin.page.applications.configuration.form.model-settings.max-token-label")}
                      errorText={props.errors.maxTokens}
                      description={t("admin.page.applications.configuration.form.model-settings.max-token-description")}
                    >
                      <Input
                        type="number"
                        step={1}
                        value={props.data.maxTokens.toString()}
                        onChange={({ detail: { value } }) => {
                          props.onChange({ maxTokens: parseInt(value) });
                        }}
                      />
                    </FormField>

                    <FormField
                      label={t("admin.page.applications.configuration.form.model-settings.temperature-label")}
                      errorText={props.errors.temperature}
                      description={t("admin.page.applications.configuration.form.model-settings.temperature-description")}
                    >
                      <Input
                        type="number"
                        step={0.05}
                        value={props.data.temperature.toFixed(2)}
                        onChange={({ detail: { value } }) => {
                          let floatVal = parseFloat(value);
                          floatVal = Math.min(1.0, Math.max(0.0, floatVal));

                          props.onChange({ temperature: floatVal });
                        }}
                      />
                    </FormField>

                    <FormField
                      label={t("admin.page.applications.configuration.form.model-settings.top-p-label")}
                      errorText={props.errors.topP}
                      description={t("admin.page.applications.configuration.form.model-settings.top-p-description")}
                    >
                      <Input
                        type="number"
                        step={0.1}
                        value={props.data.topP.toFixed(2)}
                        onChange={({ detail: { value } }) => {
                          let floatVal = parseFloat(value);
                          floatVal = Math.min(1.0, Math.max(0.0, floatVal));

                          props.onChange({ topP: floatVal });
                        }}
                      />
                    </FormField>
                  </>
                )}
                {outputModality &&
                  [
                    ChabotOutputModality.Image,
                    ChabotOutputModality.Video,
                  ].includes(outputModality) && (
                    <FormField
                      label="Seed"
                      errorText={props.errors.seed}
                      description="For video and image generation, a seed value can be used to generate the same output multiple times. Using a different seed value guarantees to get different generations."
                    >
                      <Input
                        type="number"
                        step={1}
                        value={props.data.seed.toString()}
                        onChange={({ detail: { value } }) => {
                          props.onChange({ seed: parseInt(value) });
                        }}
                      />
                    </FormField>
                  )}
              </SpaceBetween>
            </ExpandableSection>
          </>
        )}
      </SpaceBetween>
    </Container>
  );
}
