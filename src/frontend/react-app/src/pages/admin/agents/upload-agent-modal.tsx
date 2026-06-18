import {
  Alert,
  Box,
  Button,
  FileUpload,
  FormField,
  Input,
  Modal,
  RadioGroup,
  SpaceBetween,
  Textarea,
  ProgressBar,
} from "@cloudscape-design/components";
import { useContext, useEffect, useState } from "react";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { Utils } from "../../../common/utils";
import { useTranslation } from "react-i18next";

interface UploadAgentModalProps {
  visible: boolean;
  onDismiss: () => void;
  onSuccess: (agentName: string) => void;
  existingAgent?: {
    agentName?: string | null;
    description?: string | null;
    deploymentType?: string | null;
  } | null;
}

export default function UploadAgentModal({
  visible,
  onDismiss,
  onSuccess,
  existingAgent,
}: UploadAgentModalProps) {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const isUpdateMode = !!existingAgent;
  const [agentName, setAgentName] = useState(existingAgent?.agentName || "");
  const [description, setDescription] = useState(existingAgent?.description || "");
  const [file, setFile] = useState<File[]>([]);
  const [deploymentType, setDeploymentType] = useState<string>(existingAgent?.deploymentType || "container");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | undefined>(undefined);
  const [nameError, setNameError] = useState<string | undefined>(undefined);

  // Reset form when modal visibility or existingAgent changes
  useEffect(() => {
    if (visible) {
      setAgentName(existingAgent?.agentName || "");
      setDescription(existingAgent?.description || "");
      setDeploymentType(existingAgent?.deploymentType || "container");
      setFile([]);
      setError(undefined);
      setNameError(undefined);
      setUploadProgress(0);
    }
  }, [visible, existingAgent]);

  // AgentCore Runtime name validation: [a-zA-Z][a-zA-Z0-9_]{0,47}
  const validateAgentName = (name: string): string | undefined => {
    if (!name) {
      return undefined; // Empty is handled separately
    }
    if (name.length > 48) {
      return t("admin.page.agents.upload-modal.field.agent-name.error-max-length");
    }
    if (!/^[a-zA-Z]/.test(name)) {
      return t("admin.page.agents.upload-modal.field.agent-name.error-start-letter");
    }
    if (!/^[a-zA-Z][a-zA-Z0-9_]*$/.test(name)) {
      return t("admin.page.agents.upload-modal.field.agent-name.error-invalid-chars");
    }
    return undefined;
  };

  const handleNameChange = (value: string) => {
    setAgentName(value);
    setNameError(validateAgentName(value));
  };

  const handleUpload = async () => {
    if (!appContext) {
      setError(t("admin.page.agents.upload-modal.error.context-unavailable"));
      return;
    }
    
    // Validation
    if (!agentName.trim()) {
      setError(t("admin.page.agents.upload-modal.error.name-required"));
      return;
    }

    const nameValidationError = validateAgentName(agentName.trim());
    if (nameValidationError) {
      setError(nameValidationError);
      return;
    }
    
    if (file.length === 0) {
      setError(t("admin.page.agents.upload-modal.error.file-required"));
      return;
    }

    const selectedFile = file[0];
    
    // File type validation
    if (!selectedFile.name.endsWith(".zip")) {
      setError(t("admin.page.agents.upload-modal.error.file-type"));
      return;
    }

    // File size validation (200MB)
    const maxSize = 200 * 1024 * 1024;
    if (selectedFile.size > maxSize) {
      setError(t("admin.page.agents.upload-modal.error.file-size", { 
        size: (selectedFile.size / 1024 / 1024).toFixed(2) 
      }));
      return;
    }

    setUploading(true);
    setError(undefined);
    setUploadProgress(10);

    const apiClient = new ApiClient(appContext);

    try {
      // Generate unique agent ID and S3 key
      const agentId = `agent-${Date.now()}-${Math.random().toString(36).substring(7)}`;
      const userId = "current-user"; // Will be replaced by backend with actual Cognito user ID
      const s3Bucket = "agent-artifacts"; // Backend will use actual bucket name from CDK
      const s3Key = `agents/${userId}/${agentId}/source.zip`;
      
      console.log("Starting upload process...");
      setUploadProgress(20);

      // Call uploadAgent mutation to get presigned URL
      console.log("Calling uploadAgent mutation...");
      const uploadResult = await apiClient.agents.uploadAgent({
        agentName: agentName.trim(),
        description: description.trim() || undefined,
        s3Bucket: s3Bucket,
        s3Key: s3Key,
        deploymentType: deploymentType,
      });

      console.log("uploadAgent response:", uploadResult);
      setUploadProgress(30);

      const uploadData = uploadResult.data?.uploadAgent;
      console.log("uploadData:", uploadData);
      
      if (!uploadData?.success) {
        console.error("Upload initialization failed:", uploadData?.message);
        throw new Error(uploadData?.message || t("admin.page.agents.upload-modal.error.upload-init-failed"));
      }
      
      if (!uploadData.uploadUrl) {
        console.error("No upload URL in response");
        throw new Error(t("admin.page.agents.upload-modal.error.no-upload-url"));
      }
      
      console.log("Upload URL received:", uploadData.uploadUrl.substring(0, 100) + "...");

      setUploadProgress(40);

      // Parse presigned POST data
      let presignedPost;
      try {
        presignedPost = JSON.parse(uploadData.uploadUrl);
        console.log("Presigned POST data:", presignedPost);
      } catch (parseError) {
        throw new Error(t("admin.page.agents.upload-modal.error.parse-failed", { 
          error: parseError 
        }));
      }
      
      // Upload file to S3 using presigned POST
      const formData = new FormData();
      
      // Add all fields from presigned POST
      Object.entries(presignedPost.fields).forEach(([key, value]) => {
        formData.append(key, value as string);
        console.log(`FormData field: ${key} = ${value}`);
      });
      
      // Add the file last
      formData.append("file", selectedFile);
      console.log("Uploading to S3:", presignedPost.url);

      const uploadResponse = await fetch(presignedPost.url, {
        method: "POST",
        body: formData,
      });

      console.log("S3 upload response status:", uploadResponse.status);
      
      if (!uploadResponse.ok) {
        const errorText = await uploadResponse.text().catch(() => uploadResponse.statusText);
        console.error("S3 upload error:", errorText);
        throw new Error(t("admin.page.agents.upload-modal.error.s3-upload-failed", {
          status: uploadResponse.status,
          error: errorText
        }));
      }

      setUploadProgress(100);

      // Success - the Step Function will handle the rest
      setTimeout(() => {
        onSuccess(agentName.trim());
      }, 500);
    } catch (err) {
      console.error("Upload error (full):", err);
      console.error("Error type:", typeof err);
      console.error("Error constructor:", err?.constructor?.name);
      if (err instanceof Error) {
        console.error("Error message:", err.message);
        console.error("Error stack:", err.stack);
      }
      const errorMessage = Utils.getErrorMessage(err);
      console.error("Formatted error message:", errorMessage);
      setError(errorMessage);
      setUploadProgress(0);
    } finally {
      setUploading(false);
    }
  };

  return (
    <Modal
      visible={visible}
      onDismiss={onDismiss}
      header={isUpdateMode ? t("admin.page.agents.upload-modal.header-update") : t("admin.page.agents.upload-modal.header-upload")}
      size="medium"
      footer={
        <Box float="right">
          <SpaceBetween direction="horizontal" size="xs">
            <Button variant="link" onClick={onDismiss} disabled={uploading}>
              {t("admin.page.agents.upload-modal.button-cancel")}
            </Button>
            <Button
              variant="primary"
              onClick={handleUpload}
              disabled={uploading || !agentName.trim() || !!nameError || file.length === 0}
              loading={uploading}
            >
              {isUpdateMode ? t("admin.page.agents.upload-modal.button-update") : t("admin.page.agents.upload-modal.button-upload")}
            </Button>
          </SpaceBetween>
        </Box>
      }
    >
      <SpaceBetween size="l">
        {error && (
          <Alert type="error" dismissible onDismiss={() => setError(undefined)}>
            {error}
          </Alert>
        )}

        <FormField 
          label={t("admin.page.agents.upload-modal.field.agent-name.label")}
          constraintText={isUpdateMode ? t("admin.page.agents.upload-modal.field.agent-name.constraint-text-readonly") : t("admin.page.agents.upload-modal.field.agent-name.constraint-text")}
          errorText={nameError}
        >
          <Input
            value={agentName}
            onChange={({ detail }) => handleNameChange(detail.value)}
            placeholder={t("admin.page.agents.upload-modal.field.agent-name.placeholder")}
            disabled={uploading || isUpdateMode}
            invalid={!!nameError}
            readOnly={isUpdateMode}
          />
        </FormField>

        <FormField 
          label={t("admin.page.agents.upload-modal.field.description.label")} 
          constraintText={t("admin.page.agents.upload-modal.field.description.constraint-text")}
        >
          <Textarea
            value={description}
            onChange={({ detail }) => setDescription(detail.value)}
            placeholder={t("admin.page.agents.upload-modal.field.description.placeholder")}
            rows={3}
            disabled={uploading}
          />
        </FormField>

        <FormField 
          label={t("admin.page.agents.upload-modal.field.deployment-type.label")}
          constraintText={isUpdateMode ? t("admin.page.agents.upload-modal.field.deployment-type.constraint-text-readonly") : undefined}
        >
          <RadioGroup
            value={deploymentType}
            onChange={({ detail }) => setDeploymentType(detail.value)}
            items={[
              {
                value: "direct_code",
                label: t("admin.page.agents.upload-modal.field.deployment-type.direct-code.label"),
                description: t("admin.page.agents.upload-modal.field.deployment-type.direct-code.description"),
                disabled: isUpdateMode
              },
              {
                value: "container",
                label: t("admin.page.agents.upload-modal.field.deployment-type.container.label"),
                description: t("admin.page.agents.upload-modal.field.deployment-type.container.description"),
                disabled: isUpdateMode
              }
            ]}
          />
        </FormField>

        <FormField
          label={isUpdateMode ? t("admin.page.agents.upload-modal.field.agent-code.label-update") : t("admin.page.agents.upload-modal.field.agent-code.label")}
          constraintText={t("admin.page.agents.upload-modal.field.agent-code.constraint-text")}
          description={
            <Box variant="small">
              <SpaceBetween size="xxs">
                <div>{isUpdateMode ? t("admin.page.agents.upload-modal.field.agent-code.description-update") : t("admin.page.agents.upload-modal.field.agent-code.description-required")}</div>
                <ul style={{ marginTop: 4, marginBottom: 0, paddingLeft: 20 }}>
                  <li>{t("admin.page.agents.upload-modal.field.agent-code.required-files.python")}</li>
                  <li>{t("admin.page.agents.upload-modal.field.agent-code.required-files.requirements")}</li>
                  {deploymentType === "container" && (
                    <li>{t("admin.page.agents.upload-modal.field.agent-code.required-files.dockerfile")}</li>
                  )}
                </ul>
              </SpaceBetween>
            </Box>
          }
        >
          <FileUpload
            value={file}
            onChange={({ detail }) => setFile(detail.value)}
            accept=".zip"
            showFileSize
            showFileLastModified
            i18nStrings={{
              uploadButtonText: (e) => (e ? t("admin.page.agents.upload-modal.field.agent-code.file-upload.upload-button-multiple") : t("admin.page.agents.upload-modal.field.agent-code.file-upload.upload-button-single")),
              dropzoneText: (e) =>
                e ? t("admin.page.agents.upload-modal.field.agent-code.file-upload.dropzone-multiple") : t("admin.page.agents.upload-modal.field.agent-code.file-upload.dropzone-single"),
              removeFileAriaLabel: (e) => t("admin.page.agents.upload-modal.field.agent-code.file-upload.remove-file", { index: e + 1 }),
              limitShowFewer: t("admin.page.agents.upload-modal.field.agent-code.file-upload.show-fewer"),
              limitShowMore: t("admin.page.agents.upload-modal.field.agent-code.file-upload.show-more"),
              errorIconAriaLabel: t("admin.page.agents.upload-modal.field.agent-code.file-upload.error-icon"),
            }}
            constraintText={t("admin.page.agents.upload-modal.field.agent-code.constraint-text-zip")}
          />
        </FormField>

        {uploading && uploadProgress > 0 && (
          <FormField label={t("admin.page.agents.upload-modal.field.upload-progress.label")}>
            <ProgressBar
              value={uploadProgress}
              label={t("admin.page.agents.upload-modal.field.upload-progress.uploading")}
              description={
                uploadProgress < 100
                  ? t("admin.page.agents.upload-modal.field.upload-progress.description-uploading")
                  : t("admin.page.agents.upload-modal.field.upload-progress.description-complete")
              }
            />
          </FormField>
        )}
      </SpaceBetween>
    </Modal>
  );
}
