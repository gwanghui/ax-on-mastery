import { Box, SpaceBetween, Button, Icon } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";
import { AgentFile } from "../types";

interface FileExplorerProps {
  files: AgentFile[];
  activeFilePath: string | null;
  entrypointFile: string;
  onFileSelect: (path: string) => void;
  onFileCreate: () => void;
  onFileDelete: (path: string) => void;
}

export default function FileExplorer({
  files,
  activeFilePath,
  entrypointFile,
  onFileSelect,
  onFileCreate,
  onFileDelete,
}: FileExplorerProps) {
  const { t } = useTranslation();
  const sortedFiles = [...files].sort((a, b) => {
    if (a.path === "requirements.txt") return 1;
    if (b.path === "requirements.txt") return -1;
    return a.path.localeCompare(b.path);
  });

  return (
    <Box padding={{ vertical: "xs" }}>
      <SpaceBetween size="xxs">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "0 12px",
          }}
        >
          <Box variant="h4" padding={{ top: "xxs" }}>
            {t("agentIde.fileExplorer.title")}
          </Box>
          <Button
            iconName="add-plus"
            variant="icon"
            onClick={onFileCreate}
            ariaLabel={t("agentIde.fileExplorer.newFile")}
          />
        </div>
        {sortedFiles.map((file) => (
          <div
            key={file.path}
            onClick={() => onFileSelect(file.path)}
            style={{
              padding: "4px 12px",
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              backgroundColor:
                file.path === activeFilePath
                  ? "var(--color-background-item-selected)"
                  : "transparent",
              borderLeft:
                file.path === activeFilePath
                  ? "3px solid var(--color-text-accent)"
                  : "3px solid transparent",
            }}
          >
            <div style={{ display: "flex", alignItems: "center" }}>
              <Icon name="file" size="small" />
              <Box margin={{ left: "xs" }} fontSize="body-s">
                {file.path}
                {file.isModified && (
                  <span style={{ color: "var(--color-text-status-warning)" }}>
                    {" *"}
                  </span>
                )}
              </Box>
            </div>
            {file.path !== "requirements.txt" &&
              file.path !== entrypointFile && (
                <Button
                  iconName="close"
                  variant="icon"
                  onClick={(e) => {
                    e.stopPropagation();
                    onFileDelete(file.path);
                  }}
                  ariaLabel={`Delete ${file.path}`}
                />
              )}
          </div>
        ))}
      </SpaceBetween>
    </Box>
  );
}
