import { useRef, useCallback, useState, useEffect } from "react";
import Editor, { OnMount, loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor";
import type { editor } from "monaco-editor";
import { Mode } from "@cloudscape-design/global-styles";
import { StorageHelper } from "../../../../common/helpers/storage-helper";

// Use the locally installed monaco-editor package instead of loading from CDN.
// This prevents "Loading..." stall when CDN is blocked by CSP or network restrictions.
loader.config({ monaco });

function useAppTheme(): "vs" | "vs-dark" {
  const [monacoTheme, setMonacoTheme] = useState<"vs" | "vs-dark">(
    StorageHelper.getTheme() === Mode.Dark ? "vs-dark" : "vs"
  );

  useEffect(() => {
    const observer = new MutationObserver(() => {
      const scheme = document.documentElement.style.getPropertyValue("--app-color-scheme").trim();
      setMonacoTheme(scheme === "dark" ? "vs-dark" : "vs");
    });
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["style"] });
    return () => observer.disconnect();
  }, []);

  return monacoTheme;
}

interface CodeEditorProps {
  value: string;
  language: string;
  onChange: (value: string) => void;
  readOnly?: boolean;
}

function getMonacoLanguage(language: string): string {
  switch (language) {
    case "py":
      return "python";
    case "txt":
      return "plaintext";
    case "yml":
    case "yaml":
      return "yaml";
    case "json":
      return "json";
    case "md":
      return "markdown";
    case "env":
      return "plaintext";
    default:
      return language;
  }
}

export default function CodeEditor({
  value,
  language,
  onChange,
  readOnly = false,
}: CodeEditorProps) {
  const theme = useAppTheme();
  const editorRef = useRef<editor.IStandaloneCodeEditor | null>(null);

  const handleMount: OnMount = useCallback((editor) => {
    editorRef.current = editor;
    editor.focus();
  }, []);

  const handleChange = useCallback(
    (val: string | undefined) => {
      if (val !== undefined) {
        onChange(val);
      }
    },
    [onChange]
  );

  return (
    <div style={{ height: "100%", width: "100%" }}>
      <Editor
        height="100%"
        language={getMonacoLanguage(language)}
        value={value}
        theme={theme}
        onChange={handleChange}
        onMount={handleMount}
        options={{
          readOnly,
          minimap: { enabled: true },
          fontSize: 14,
          lineNumbers: "on",
          wordWrap: "on",
          scrollBeyondLastLine: false,
          automaticLayout: true,
          tabSize: 4,
          insertSpaces: true,
          formatOnPaste: true,
          renderWhitespace: "selection",
          bracketPairColorization: { enabled: true },
        }}
      />
    </div>
  );
}
