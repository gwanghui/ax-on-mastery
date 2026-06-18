import {
  Button,
  Checkbox,
  Container,
  FileUpload,
  Flashbar,
  FlashbarProps,
  Form,
  FormField,
  Header,
  ProgressBar,
  ProgressBarProps,
  SpaceBetween,
  Table,
} from "@cloudscape-design/components";
import { useContext, useState } from "react";
import { AddDataData } from "./types";
import { AppContext } from "../../../common/app-context";
import { ApiClient } from "../../../common/api-client/api-client";
import { Utils } from "../../../common/utils";
import { FileUploader } from "../../../common/file-uploader";
import { useNavigate } from "react-router-dom";
import { Workspace } from "../../../API";
import { useTranslation } from "react-i18next";

export interface DataFileUploadProps {
  data: AddDataData;
  validate: () => boolean;
  selectedWorkspace?: Workspace;
}

const fileExtensions = new Set([
  ".csv",
  ".doc",
  ".docx",
  ".epub",
  ".odt",
  ".pdf",
  ".ppt",
  ".pptx",
  ".tsv",
  ".xlsx",
  ".eml",
  ".html",
  ".json",
  ".md",
  ".msg",
  ".rst",
  ".rtf",
  ".txt",
  ".xml",
]);

export default function DataFileUpload(props: DataFileUploadProps) {
  const { t } = useTranslation();
  const appContext = useContext(AppContext);
  const navigate = useNavigate();
  const [files, setFiles] = useState<File[]>([]);
  const [filesToUpload, setFilesToUpload] = useState<File[]>([]);
  const [fileErrors, setFileErrors] = useState<string[]>([]);
  const [globalError, setGlobalError] = useState<string | undefined>(undefined);
  const [uploadError, setUploadError] = useState<string | undefined>(undefined);
  const [uploadingStatus, setUploadingStatus] =
    useState<FlashbarProps.Type>("info");
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [uploadingIndex, setUploadingIndex] = useState<number>(0);
  const [currentFileName, setCurrentFileName] = useState<string>("");
  const [uploadPanelDismissed, setUploadPanelDismissed] =
    useState<boolean>(false);
  const [fileGpuOverrides, setFileGpuOverrides] = useState<Map<string, boolean>>(
    new Map()
  );

  const onSetFiles = (files: File[]) => {
    const errors: string[] = [];
    const filesToUpload: File[] = [];
    setUploadError(undefined);

    if (files.length > 100) {
      setUploadError("Max 100 files allowed");
      files = files.slice(0, 100);
    }

    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      const fileExtension = file.name.split(".").pop()?.toLowerCase();
      const fileName = file.name;
      if (fileName.includes(",")) {
        errors[i] = "File name cannot contain a comma";
      } else if (!fileExtensions.has(`.${fileExtension}`)) {
        errors[i] = "Format not supported";
      } else if (file.size > 1000 * 1000 * 100) {
        errors[i] = "File size is too large, max 100MB";
      } else {
        filesToUpload.push(file);
      }
    }

    // Reset GPU overrides (workspace default will be used for unchecked files)
    setFileGpuOverrides(new Map());

    setFiles(files);
    setFileErrors(errors);
    setFilesToUpload(filesToUpload);
  };

  const onUpload = async () => {
    if (!props.validate()) return;
    if (!appContext) return;
    if (!props.data.workspace?.value) return;
    setUploadingStatus("in-progress");
    setUploadProgress(0);
    setUploadingIndex(1);
    setUploadPanelDismissed(false);

    const uploader = new FileUploader();
    const apiClient = new ApiClient(appContext);
    const totalSize = filesToUpload.reduce((acc, file) => acc + file.size, 0);
    let accumulator = 0;
    let hasError = false;

    for (let i = 0; i < filesToUpload.length; i++) {
      const file = filesToUpload[i];
      setCurrentFileName(file.name);
      let fileUploaded = 0;

      try {
        // Create pending document with GPU override if specified
        const overrideUseGpu = fileGpuOverrides.get(file.name);
        if (overrideUseGpu !== undefined) {
          await apiClient.documents.createPendingDocument(
            props.data.workspace.value,
            file.name,
            file.size,
            overrideUseGpu
          );
        }

        const result = await apiClient.documents.presignedFileUploadPost(
          props.data.workspace?.value,
          file.name
        );

        try {
          await uploader.upload(
            file,
            result.data!.getUploadFileURL!,
            (uploaded: number) => {
              fileUploaded = uploaded;
              const totalUploaded = fileUploaded + accumulator;
              const percent = Math.round((totalUploaded / totalSize) * 100);
              setUploadProgress(percent);
            }
          );

          accumulator += file.size;
          setUploadingIndex(Math.min(filesToUpload.length, i + 2));
        } catch (error) {
          console.error(error);
          setUploadingStatus("error");
          hasError = true;
          break;
        }
        /* eslint-disable-next-line  @typescript-eslint/no-explicit-any */
      } catch (error: any) {
        setGlobalError(Utils.getErrorMessage(error));
        console.error(Utils.getErrorMessage(error));
        setUploadingStatus("error");
        hasError = true;
        break;
      }
    }

    if (!hasError) {
      setUploadingStatus("success");
      setFilesToUpload([]);
      setFiles([]);
    }
  };

  const getProgressbarStatus = (): ProgressBarProps.Status => {
    if (uploadingStatus === "error") return "error";
    if (uploadingStatus === "success") return "success";
    return "in-progress";
  };

  const hasReadyWorkspace =
    typeof props.data.workspace?.value !== "undefined" &&
    typeof props.selectedWorkspace !== "undefined" &&
    props.selectedWorkspace.status === "ready";

  return (
    <Form
      actions={
        <SpaceBetween direction="horizontal" size="xs">
          <Button
            data-testid="create"
            variant="primary"
            disabled={
              filesToUpload.length === 0 ||
              uploadingStatus === "in-progress" ||
              !hasReadyWorkspace
            }
            onClick={onUpload}
          >
            Upload files
          </Button>
        </SpaceBetween>
      }
      errorText={globalError}
    >
      <SpaceBetween size="l">
        <Container>
          <SpaceBetween size="l">
            <FormField>
              <FileUpload
                onChange={({ detail }) => onSetFiles(detail.value)}
                value={files}
                i18nStrings={{
                  uploadButtonText: (e) => (e ? t("rag.page.workspaces.button.choose-files") : t("rag.page.workspaces.button.choose-file")),
                  dropzoneText: (e) =>
                    e ? "Drop files to upload" : "Drop file to upload",
                  removeFileAriaLabel: (e) => `Remove file ${e + 1}`,
                  limitShowFewer: "Show fewer files",
                  limitShowMore: "Show more files",
                  errorIconAriaLabel: "Error",
                }}
                multiple
                showFileLastModified
                showFileSize
                showFileThumbnail
                tokenLimit={3}
                constraintText={`${t("rag.page.workspaces.add-data.upload-file.constraint-text")} (${Array.from(
                  fileExtensions.values()
                ).join(", ")})`}
                fileErrors={fileErrors}
                errorText={uploadError}
              />
            </FormField>
          </SpaceBetween>
        </Container>
        {props.selectedWorkspace?.parsingStrategy === "ragx" &&
          files.length > 0 && (
          <Container header={<Header>{t("rag.page.workspaces.add-data.upload-file.gpu-settings-per-file.header")}</Header>}>
              <Table
                columnDefinitions={[
                  {
                    id: "fileName",
                    header: t("rag.page.workspaces.add-data.upload-file.gpu-settings-per-file.column-header-file-name"),
                    cell: (item) => item.name,
                  },
                  {
                    id: "overrideGpu",
                    header: t("rag.page.workspaces.add-data.upload-file.gpu-settings-per-file.column-header-override-use-gpu"),
                    cell: (item) => {
                      const workspaceDefault = props.selectedWorkspace?.ragxUseGpu ?? false;
                      const checked = fileGpuOverrides.get(item.name) ?? workspaceDefault;

                      return (
                        <Checkbox
                          checked={checked}
                          onChange={({ detail }) => {
                            const newMap = new Map(fileGpuOverrides);
                            // Only store if different from workspace default
                            if (detail.checked !== workspaceDefault) {
                              newMap.set(item.name, detail.checked);
                            } else {
                              newMap.delete(item.name);
                            }
                            setFileGpuOverrides(newMap);
                          }}
                        >
                          {t("rag.page.workspaces.add-data.upload-file.gpu-settings-per-file.use-gpu-for-this-file")}
                        </Checkbox>
                      );
                    },
                  },
                ]}
                items={files}
                variant="embedded"
              />
            </Container>
          )}
        {uploadingStatus !== "info" && !uploadPanelDismissed && (
          <Flashbar
            items={[
              {
                content: (
                  <ProgressBar
                    value={uploadProgress}
                    variant="flash"
                    description={
                      uploadingStatus === "success" ||
                      uploadingStatus === "error"
                        ? null
                        : currentFileName
                    }
                    label={
                      uploadingStatus === "success" ||
                      uploadingStatus === "error"
                        ? "Uploading files"
                        : `Uploading files ${uploadingIndex} of ${filesToUpload.length}`
                    }
                    status={getProgressbarStatus()}
                    resultText={
                      uploadingStatus === "success"
                        ? "Upload complete"
                        : "Upload failed"
                    }
                  />
                ),
                type: uploadingStatus,
                dismissible:
                  uploadingStatus === "success" || uploadingStatus === "error",
                onDismiss: () => setUploadPanelDismissed(true),
                buttonText:
                  uploadingStatus === "success" ? "View files" : undefined,
                onButtonClick: () =>
                  navigate(
                    `/rag/workspaces/${props.data.workspace?.value}?tab=file`
                  ),
              },
            ]}
          />
        )}
      </SpaceBetween>
    </Form>
  );
}
