import { Box } from "@cloudscape-design/components";
import { AgentToolUseStep } from "./types";
import styles from "../../styles/agent-tool-steps.module.scss";
import { useTranslation } from "react-i18next";

interface AgentToolStepsProps {
  steps: AgentToolUseStep[];
  isFinalized?: boolean;
}

export function AgentToolSteps({ steps, isFinalized }: AgentToolStepsProps) {
  const { t } = useTranslation();

  if (!steps || steps.length === 0) return null;

  // Group by tool: track call count and merge start/end pairs
  const toolMap = new Map<string, { status: "running" | "done" | "error"; elapsed?: number; calls: number }>();
  for (const step of steps) {
    if (step.status === "start") {
      const existing = toolMap.get(step.tool);
      toolMap.set(step.tool, { status: "running", calls: (existing?.calls || 0) + 1 });
    } else if (step.status === "end") {
      const existing = toolMap.get(step.tool);
      const startStep = steps.find((s) => s.tool === step.tool && s.status === "start");
      const elapsed = startStep ? step.timestamp - startStep.timestamp : undefined;
      const isError = step.resultStatus === "error";
      toolMap.set(step.tool, {
        status: isError ? "error" : "done",
        elapsed,
        calls: existing?.calls || 1,
      });
    }
  }

  // When message is finalized, mark all remaining "running" as "done"
  if (isFinalized) {
    for (const [tool, info] of toolMap) {
      if (info.status === "running") {
        toolMap.set(tool, { ...info, status: "done" });
      }
    }
  }

  if (toolMap.size === 0) return null;

  return (
    <Box margin={{ bottom: "xs" }} className={styles.container}>
      <div className={styles.header}>
        {t("chatbot.chat.agent.tools.header", "🤖 Specialist Agents")}
      </div>
      <div className={styles.steps}>
        {Array.from(toolMap.entries()).map(([tool, info]) => (
          <div key={tool} className={`${styles.step} ${styles[info.status]}`}>
            <span className={styles.icon}>
              {info.status === "running" ? "⏳" : info.status === "error" ? "❌" : "✅"}
            </span>
            <span className={styles.name}>{tool}</span>
            <span className={styles.calls}>×{info.calls}</span>
            <span className={styles.status}>
              {info.status === "running"
                ? t("chatbot.chat.agent.tools.running", "호출 중...")
                : info.status === "error"
                  ? "실패"
                  : info.elapsed !== undefined
                    ? `${(info.elapsed / 1000).toFixed(1)}s`
                    : "완료"
              }
            </span>
          </div>
        ))}
      </div>
    </Box>
  );
}
