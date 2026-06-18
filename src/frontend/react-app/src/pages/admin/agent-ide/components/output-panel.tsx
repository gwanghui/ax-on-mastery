import { useRef, useEffect } from "react";
import { Box } from "@cloudscape-design/components";
import { useTranslation } from "react-i18next";

interface OutputPanelProps {
  logs: string[];
}

export default function OutputPanel({ logs }: OutputPanelProps) {
  const { t } = useTranslation();
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  return (
    <Box padding="xs">
      <div
        style={{
          fontFamily: "monospace",
          fontSize: "13px",
          lineHeight: "1.6",
          backgroundColor: "var(--color-background-container-content)",
          color: "var(--color-text-body-default)",
          border: "1px solid var(--color-border-divider-default)",
          padding: "8px 12px",
          borderRadius: "4px",
          height: "100%",
          overflow: "auto",
          whiteSpace: "pre-wrap",
          wordBreak: "break-word",
        }}
      >
        {logs.length === 0 ? (
          <span style={{ color: "var(--color-text-status-inactive)" }}>
            {t("agentIde.output.placeholder")}
          </span>
        ) : (
          logs.map((log, i) => (
            <div key={i}>
              <span style={{ color: "var(--color-text-status-inactive)", marginRight: "8px" }}>
                {String(i + 1).padStart(3)}
              </span>
              <span style={{
                color: log.startsWith("[ERROR]")
                  ? "var(--color-text-status-error)"
                  : log.startsWith("[WARN]")
                    ? "var(--color-text-status-warning)"
                    : log.startsWith("[OK]")
                      ? "var(--color-text-status-success)"
                      : "var(--color-text-body-default)",
              }}>
                {log}
              </span>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </Box>
  );
}
