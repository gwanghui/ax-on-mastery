import { useMemo, useCallback } from "react";
import {
  ReactFlow,
  Node,
  Edge,
  Position,
  MarkerType,
  Background,
  BackgroundVariant,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { AgentTeam } from "../../../API";

interface TeamFlowDiagramProps {
  team: AgentTeam;
}

const nodeStyle = {
  padding: "10px 16px",
  borderRadius: "8px",
  fontSize: "13px",
  fontFamily: "Amazon Ember, Helvetica Neue, Roboto, Arial, sans-serif",
  border: "1px solid",
  minWidth: "140px",
  textAlign: "center" as const,
};

const userNodeStyle = {
  ...nodeStyle,
  background: "#f2f8fd",
  borderColor: "#0972d3",
  color: "#0972d3",
  fontWeight: 600,
};

const supervisorNodeStyle = {
  ...nodeStyle,
  background: "#0972d3",
  borderColor: "#0972d3",
  color: "white",
  fontWeight: 600,
  minWidth: "180px",
};

const specialistNodeStyle = {
  ...nodeStyle,
  background: "#ffffff",
  borderColor: "#7d8998",
  color: "#16191f",
};

function extractAgentName(arn: string): string {
  if (!arn || !arn.includes("/")) return arn;
  const fullName = arn.split("/").pop() || arn;
  // Remove runtime ID suffix (e.g., -AleUV3BNno)
  if (fullName.includes("-")) {
    const parts = fullName.split("-");
    if (parts.length >= 2 && parts[parts.length - 1].length <= 12) {
      return parts.slice(0, -1).join("-");
    }
  }
  return fullName;
}

export default function TeamFlowDiagram({ team }: TeamFlowDiagramProps) {
  const { nodes, edges } = useMemo(() => {
    const agentCount = team.agentArns?.length || 0;
    const totalHeight = Math.max(agentCount * 80, 200);
    const specialistStartY = -(totalHeight / 2) + 40;

    const n: Node[] = [
      {
        id: "user",
        data: { label: "👤 User" },
        position: { x: 0, y: totalHeight / 2 - 20 },
        style: userNodeStyle,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
      },
      {
        id: "supervisor",
        data: {
          label: `🤖 Supervisor\n${team.supervisorRuntimeArn ? "READY" : "CREATING..."}`,
        },
        position: { x: 250, y: totalHeight / 2 - 25 },
        style: supervisorNodeStyle,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
      },
    ];

    const e: Edge[] = [
      {
        id: "user-supervisor",
        source: "user",
        target: "supervisor",
        animated: true,
        style: { stroke: "#0972d3", strokeWidth: 2 },
        markerEnd: { type: MarkerType.ArrowClosed, color: "#0972d3" },
        label: "query",
        labelStyle: { fontSize: 11, fill: "#7d8998" },
      },
    ];

    (team.agentArns || []).forEach((arn, i) => {
      const agentName = extractAgentName(arn);
      const yPos = specialistStartY + i * 80 + totalHeight / 2 - 20;
      const nodeId = `agent-${i}`;

      n.push({
        id: nodeId,
        data: { label: `🔧 ${agentName}` },
        position: { x: 530, y: yPos },
        style: specialistNodeStyle,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
      });

      e.push({
        id: `supervisor-${nodeId}`,
        source: "supervisor",
        target: nodeId,
        style: { stroke: "#7d8998", strokeWidth: 1.5 },
        markerEnd: { type: MarkerType.ArrowClosed, color: "#7d8998" },
      });
    });

    return { nodes: n, edges: e };
  }, [team]);

  const onInit = useCallback((instance: any) => {
    setTimeout(() => instance.fitView({ padding: 0.3 }), 100);
  }, []);

  return (
    <div style={{ height: Math.max((team.agentArns?.length || 2) * 80 + 80, 250), border: "1px solid #e9ebed", borderRadius: "8px" }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onInit={onInit}
        fitView
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        panOnDrag={false}
        zoomOnScroll={false}
        zoomOnPinch={false}
        zoomOnDoubleClick={false}
        proOptions={{ hideAttribution: true }}
      >
        <Background variant={BackgroundVariant.Dots} gap={16} size={1} color="#e9ebed" />
      </ReactFlow>
    </div>
  );
}
