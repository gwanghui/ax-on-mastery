import {
  Alert,
  Box,
  Button,
  Form,
  FormField,
  Input,
  Modal,
  SpaceBetween,
  Toggle,
} from "@cloudscape-design/components";
import { useForm } from "../../common/hooks/use-form";
import { ChabotOutputModality, ChatBotConfiguration } from "./types";
import { ChatSession } from "./multi-chat";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

export interface LLMConfigDialogProps {
  session: ChatSession;
  //visible: boolean;
  setVisible: (visible: boolean) => void;
  onConfigurationChange: (config: ChatBotConfiguration) => void;
}

interface LLMConfigDialogData {
  streaming: boolean;
  showMetadata: boolean;
  useSemanticSearch: boolean;
  applyGuardrailsIfConfigured: boolean;
  expandContextIfSupported: boolean;
  expandContextMaxChars: number;
  contextDocumentLimit: number;
  maxTokens: number;
  temperature: number;
  topP: number;
  seed: number;
}

export default function LLMConfigDialog(props: LLMConfigDialogProps) {
  const { t } = useTranslation();
  const [outputModality, setOutputModality] = useState<ChabotOutputModality>();
  const { data, onChange, errors, validate } = useForm<LLMConfigDialogData>({
    initialValue: () => {
      const retValue = {
        streaming: props.session.configuration.streaming,
        showMetadata: props.session.configuration.showMetadata,
        useSemanticSearch: props.session.configuration.useSemanticSearch,
        applyGuardrailsIfConfigured: props.session.configuration.applyGuardrailsIfConfigured,
        expandContextIfSupported: props.session.configuration.expandContextIfSupported,
        expandContextMaxChars: props.session.configuration.expandContextMaxChars,
        contextDocumentLimit: props.session.configuration.contextDocumentLimit,
        maxTokens: props.session.configuration.maxTokens,
        temperature: props.session.configuration.temperature,
        topP: props.session.configuration.topP,
        seed: props.session.configuration.seed,
      };

      return retValue;
    },
    validate: (form) => {
      const errors: Record<string, string | string[]> = {};

      if (form.temperature < 0 || form.temperature > 1.0) {
        errors.temperature = t('chatbot.multichat.error.temperature-range');
      }

      return errors;
    },
  });

  useEffect(() => {
    const metadata = props.session.modelMetadata;

    if ((metadata?.outputModalities?.length || 0) > 0) {
      setOutputModality(metadata!.outputModalities[0] as ChabotOutputModality);
    }
  }, [props.session]);

  const saveConfig = () => {
    if (!validate()) return;

    props.onConfigurationChange({
      ...props.session.configuration,
      ...data,
    });

    props.setVisible(false);
  };

  const cancelChanges = () => {
    props.setVisible(false);
  };

  return (
    <Modal
      onDismiss={() => props.setVisible(false)}
      visible={true}
      footer={
        <Box float="right">
          <SpaceBetween direction="horizontal" size="xs" alignItems="center">
            <Button variant="link" onClick={cancelChanges}>
              Cancel
            </Button>
            <Button variant="primary" onClick={saveConfig}>
              Save changes
            </Button>
          </SpaceBetween>
        </Box>
      }
      header={t('chatbot.multichat.config.title')}
    >
      <Form>
        <SpaceBetween size="m">
          <FormField label={t('chatbot.multichat.config.session-id-label')}>{props.session.id}</FormField>
          <FormField label={t('chatbot.multichat.config.streaming-label')} errorText={errors.streaming}>
            <Toggle
              checked={data.streaming}
              onChange={({ detail: { checked } }) =>
                onChange({ streaming: checked })
              }
            >
              {t('chatbot.multichat.config.streaming-enabled')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.multichat.config.metadata-label')} errorText={errors.showMetadata}>
            <Toggle
              checked={data.showMetadata}
              onChange={({ detail: { checked } }) =>
                onChange({ showMetadata: checked })
              }
            >
              {t('chatbot.multichat.config.show-metadata')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.multichat.config.use-semantic-search-label')} errorText={errors.useSemanticSearch}>
            <Toggle
              checked={data.useSemanticSearch}
              onChange={({ detail: { checked } }) =>
                onChange({ useSemanticSearch: checked })
              }
            >
              {t('chatbot.multichat.config.use-semantic-search')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.multichat.config.apply-guardrails-if-configured-label')} errorText={errors.applyGuardrailsIfConfigured}>
            <Toggle
              checked={data.applyGuardrailsIfConfigured}
              onChange={({ detail: { checked } }) =>
                onChange({ applyGuardrailsIfConfigured: checked })
              }
            >
              {t('chatbot.multichat.config.apply-guardrails-if-configured')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.multichat.config.expand-context-if-supported-label')} errorText={errors.expandContextIfSupported}>
            <Toggle
              checked={data.expandContextIfSupported}
              onChange={({ detail: { checked } }) =>
                onChange({ expandContextIfSupported: checked })
              }
            >
              {t('chatbot.multichat.config.expand-context-if-supported')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.multichat.config.expand-context-max-chars-label')} errorText={errors.expandContextMaxChars}>
            <Input
              type="number"
              step={1000}
              value={data.expandContextMaxChars.toString()}
              disabled={!data.expandContextIfSupported}
              onChange={({ detail: { value } }) => {
                onChange({ expandContextMaxChars: parseInt(value) });
              }}
            />
          </FormField>
          <FormField label={t('chatbot.multichat.config.context-document-limit-label')} errorText={errors.contextDocumentLimit}>
            <Input
              type="number"
              step={1}
              value={data.contextDocumentLimit.toString()}
              onChange={({ detail: { value } }) => {
                onChange({ contextDocumentLimit: parseInt(value) });
              }}
            />
          </FormField>
          {!outputModality && (
            <Alert>Select a model to view extra configurations</Alert>
          )}
          {outputModality === ChabotOutputModality.Text && (
            <>
              <FormField
                label={t('chatbot.multichat.config.max-tokens-label')}
                errorText={errors.maxTokens}
                description={t('chatbot.multichat.config.max-tokens-description')}
              >
                <Input
                  type="number"
                  step={1}
                  value={data.maxTokens.toString()}
                  onChange={({ detail: { value } }) => {
                    onChange({ maxTokens: parseInt(value) });
                  }}
                />
              </FormField>
              <FormField
                label={t('chatbot.multichat.config.temperature-label')}
                errorText={errors.temperature}
                description={t('chatbot.multichat.config.temperature-description')}
              >
                <Input
                  type="number"
                  step={0.05}
                  value={data.temperature.toFixed(2)}
                  onChange={({ detail: { value } }) => {
                    let floatVal = parseFloat(value);
                    floatVal = Math.min(1.0, Math.max(0.0, floatVal));

                    onChange({ temperature: floatVal });
                  }}
                />
              </FormField>
              <FormField
                label={t('chatbot.multichat.config.top-p-label')}
                errorText={errors.topP}
                description={t('chatbot.multichat.config.top-p-description')}
              >
                <Input
                  type="number"
                  step={0.1}
                  value={data.topP.toFixed(2)}
                  onChange={({ detail: { value } }) => {
                    let floatVal = parseFloat(value);
                    floatVal = Math.min(1.0, Math.max(0.0, floatVal));

                    onChange({ topP: floatVal });
                  }}
                />
              </FormField>
            </>
          )}
          {outputModality &&
            [ChabotOutputModality.Image, ChabotOutputModality.Video].includes(
              outputModality
            ) && (
              <FormField
                label={t('chatbot.multichat.config.seed-label')}
                errorText={errors.seed}
                description={t('chatbot.multichat.config.seed-description')}
              >
                <Input
                  type="number"
                  step={1}
                  value={data.seed.toString()}
                  onChange={({ detail: { value } }) => {
                    onChange({ seed: parseInt(value) });
                  }}
                />
              </FormField>
            )}
        </SpaceBetween>
      </Form>
    </Modal>
  );
}
