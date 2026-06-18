import {
  Modal,
  Box,
  SpaceBetween,
  Cards,
  Button,
  Badge,
} from "@cloudscape-design/components";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { AGENT_TEMPLATES } from "../agent-templates";
import { AgentFramework } from "../types";

interface TemplateSelectorProps {
  visible: boolean;
  onDismiss: () => void;
  onSelect: (framework: AgentFramework) => void;
}

export default function TemplateSelector({
  visible,
  onDismiss,
  onSelect,
}: TemplateSelectorProps) {
  const { t } = useTranslation();
  const [selected, setSelected] = useState<AgentFramework | null>(null);

  return (
    <Modal
      visible={visible}
      onDismiss={onDismiss}
      header={t("agentIde.template.header")}
      size="large"
      footer={
        <Box float="right">
          <SpaceBetween direction="horizontal" size="xs">
            <Button variant="link" onClick={onDismiss}>
              {t("agentIde.template.cancel")}
            </Button>
            <Button
              variant="primary"
              disabled={!selected}
              onClick={() => {
                if (selected) {
                  onSelect(selected);
                  onDismiss();
                }
              }}
            >
              {t("agentIde.template.create")}
            </Button>
          </SpaceBetween>
        </Box>
      }
    >
      <Cards
        cardDefinition={{
          header: (item) => (
            <SpaceBetween direction="horizontal" size="xs">
              <span>{t(`agentIde.template.${item.id}.name`)}</span>
              {item.id === "strands" && <Badge color="green">{t("agentIde.template.recommended")}</Badge>}
            </SpaceBetween>
          ),
          sections: [
            {
              id: "description",
              content: (item) => t(`agentIde.template.${item.id}.description`),
            },
            {
              id: "files",
              header: t("agentIde.template.files"),
              content: (item) => (
                <Box color="text-body-secondary" fontSize="body-s">
                  {item.files.map((f) => f.path).join(", ")}
                </Box>
              ),
            },
          ],
        }}
        items={AGENT_TEMPLATES}
        selectionType="single"
        selectedItems={
          selected
            ? AGENT_TEMPLATES.filter((t) => t.id === selected)
            : []
        }
        onSelectionChange={({ detail }) => {
          const item = detail.selectedItems[0];
          if (item) {
            setSelected(item.id);
          }
        }}
        trackBy="id"
      />
    </Modal>
  );
}
