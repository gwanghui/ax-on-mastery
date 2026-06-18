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
import { Dispatch, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

export interface ConfigDialogProps {
  sessionId: string;
  visible: boolean;
  setVisible: (visible: boolean) => void;
  configuration: ChatBotConfiguration;
  setConfiguration: Dispatch<React.SetStateAction<ChatBotConfiguration>>;
  outputModality: ChabotOutputModality;
}

interface ChatConfigDialogData {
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

export default function ConfigDialog(props: ConfigDialogProps) {
  const { t } = useTranslation();
  const [outputModality, setOutputModality] = useState<ChabotOutputModality>(
    props.outputModality
  );
  const { data, onChange, errors, validate } = useForm<ChatConfigDialogData>({
    initialValue: () => {
      const retValue = {
        streaming: props.configuration.streaming,
        showMetadata: props.configuration.showMetadata,
        useSemanticSearch: props.configuration.useSemanticSearch,
        applyGuardrailsIfConfigured: props.configuration.applyGuardrailsIfConfigured,
        expandContextIfSupported: props.configuration.expandContextIfSupported,
        expandContextMaxChars: props.configuration.expandContextMaxChars,
        contextDocumentLimit: props.configuration.contextDocumentLimit,
        maxTokens: props.configuration.maxTokens,
        temperature: props.configuration.temperature,
        topP: props.configuration.topP,
        seed: props.configuration.seed,
      };

      return retValue;
    },
    validate: (form) => {
      const errors: Record<string, string | string[]> = {};

      if (form.temperature < 0 || form.temperature > 1.0) {
        errors.temperature = "Temperature must be between 0 and 1.0";
      }

      return errors;
    },
  });

  useEffect(() => {
    setOutputModality(props.outputModality);
  }, [props.outputModality]);

  useEffect(() => {
    console.log('설정값이 변경됨:', JSON.stringify(props.configuration, null, 2));
  }, [props.configuration]);

  const saveConfig = () => {
    if (!validate()) return;

    // props.setConfiguration({
    //   ...props.configuration,
    //   ...data,
    // });

    const newConfiguration = {
      ...props.configuration,
      ...data,
    };

    props.setConfiguration(newConfiguration);

    // 설정값 콘솔에 출력
    console.log('저장된 설정값:', JSON.stringify(newConfiguration, null, 2));

    // Local storage에 저장
    localStorage.setItem('showMetadata', data.showMetadata.toString());
    localStorage.setItem('maxTokens', data.maxTokens.toString());
    localStorage.setItem('useSemanticSearch', data.useSemanticSearch.toString());
    localStorage.setItem('applyGuardrailsIfConfigured', data.applyGuardrailsIfConfigured.toString());
    localStorage.setItem('expandContextIfSupported', data.expandContextIfSupported.toString());
    localStorage.setItem('expandContextMaxChars', data.expandContextMaxChars.toString());
    localStorage.setItem('contextDocumentLimit', data.contextDocumentLimit.toString());

    // (2025-09-10) KSH
    // 📌 TODO: (참고) 적절한 시점에 위 코드는 아래로 대체할 것
    // Local storage 저장도 새로운 값 사용
    // Object.entries(newConfiguration).forEach(([key, value]) => {
    //   if (typeof value === 'boolean' || typeof value === 'number') {
    //     localStorage.setItem(key, value.toString());
    //   }
    // });

    props.setVisible(false);
  };

  const cancelChanges = () => {
    onChange({
      ...props.configuration,
      streaming: props.configuration.streaming,
      showMetadata: props.configuration.showMetadata,
      temperature: props.configuration.temperature,
      maxTokens: props.configuration.maxTokens,
      topP: props.configuration.topP,
      seed: props.configuration.seed,
    });

    props.setVisible(false);
  };

  return (
    <Modal
      onDismiss={() => props.setVisible(false)}
      visible={props.visible}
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
      header={t('chatbot.chat.config.title')}
    >
      <Form>
        <SpaceBetween size="m">
          <FormField label={t('chatbot.chat.config.session-id-label')}>{props.sessionId}</FormField>
          <FormField label={t('chatbot.chat.config.streaming-label')} errorText={errors.streaming}>
            <Toggle
              checked={data.streaming}
              onChange={({ detail: { checked } }) =>
                onChange({ streaming: checked })
              }
            >
              {t('chatbot.chat.config.streaming-enabled')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.chat.config.metadata-label')} errorText={errors.showMetadata}>
            <Toggle
              checked={data.showMetadata}
              onChange={({ detail: { checked } }) =>
                onChange({ showMetadata: checked })
              }
            >
              {t('chatbot.chat.config.show-metadata')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.chat.config.use-semantic-search-label')} errorText={errors.useSemanticSearch}>
            <Toggle
              checked={data.useSemanticSearch}
              onChange={({ detail: { checked } }) =>
                onChange({ useSemanticSearch: checked })
              }
            >
              {t('chatbot.chat.config.use-semantic-search')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.chat.config.apply-guardrails-if-configured-label')} errorText={errors.applyGuardrailsIfConfigured}>
            <Toggle
              checked={data.applyGuardrailsIfConfigured}
              onChange={({ detail: { checked } }) =>
                onChange({ applyGuardrailsIfConfigured: checked })
              }
            >
              {t('chatbot.chat.config.apply-guardrails-if-configured')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.chat.config.expand-context-if-supported-label')} errorText={errors.expandContextIfSupported}>
            <Toggle
              checked={data.expandContextIfSupported}
              onChange={({ detail: { checked } }) =>
                onChange({ expandContextIfSupported: checked })
              }
            >
              {t('chatbot.chat.config.expand-context-if-supported')}
            </Toggle>
          </FormField>
          <FormField label={t('chatbot.chat.config.expand-context-max-chars-label')} errorText={errors.expandContextMaxChars}>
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
          <FormField label={t('chatbot.chat.config.context-document-limit-label')} errorText={errors.contextDocumentLimit}>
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
                label={t('chatbot.chat.config.max-tokens-label')}
                errorText={errors.maxTokens}
                description={t('chatbot.chat.config.max-tokens-description')}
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
                label={t('chatbot.chat.config.temperature-label')}
                errorText={errors.temperature}
                description={t('chatbot.chat.config.temperature-description')}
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
                label={t('chatbot.chat.config.top-p-label')}
                errorText={errors.topP}
                description={t('chatbot.chat.config.top-p-description')}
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
          {[ChabotOutputModality.Image, ChabotOutputModality.Video].includes(
            outputModality
          ) && (
            <FormField
              label={t('chatbot.chat.config.seed-label')}
              errorText={errors.seed}
              description={t('chatbot.chat.config.seed-description')}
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
