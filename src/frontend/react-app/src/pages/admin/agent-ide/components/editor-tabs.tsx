import { Tabs } from "@cloudscape-design/components";
import { AgentFile } from "../types";

interface EditorTabsProps {
  openFilePaths: string[];
  files: AgentFile[];
  activeFilePath: string | null;
  onTabChange: (path: string) => void;
  onTabClose: (path: string) => void;
}

export default function EditorTabs({
  openFilePaths,
  files,
  activeFilePath,
  onTabChange,
  onTabClose,
}: EditorTabsProps) {
  const openFiles = openFilePaths
    .map((path) => files.find((f) => f.path === path))
    .filter((f): f is AgentFile => f !== undefined);

  if (openFiles.length === 0) return null;

  return (
    <Tabs
      activeTabId={activeFilePath ?? undefined}
      onChange={({ detail }) => onTabChange(detail.activeTabId)}
      tabs={openFiles.map((file) => ({
        id: file.path,
        label: file.path + (file.isModified ? " *" : ""),
        dismissible: true,
        dismissLabel: `Close ${file.path}`,
        onDismiss: () => onTabClose(file.path),
      }))}
      variant="container"
    />
  );
}
