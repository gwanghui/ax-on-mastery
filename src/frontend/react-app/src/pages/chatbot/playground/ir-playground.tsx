import Chat from "../../../components/chatbot/chat";

import { useParams } from "react-router-dom";
import {
  AppLayout,
  Box,
  Drawer,
  ExpandableSection,
  Header,
  Link,
  SpaceBetween,
} from "@cloudscape-design/components";

import { useTranslation } from "react-i18next";
import NavigationPanel from "../../../components/navigation-panel.tsx";
import { useNavigationPanelState } from "../../../common/hooks/use-navigation-panel-state.ts";
import { useRef } from "react";

interface ChatInputPanelRef {
  updateChatInputValue: (newValue: string) => void;
}

export default function IrPlayground() {
  const { t } = useTranslation();
  const { sessionId } = useParams();
  const [navigationPanelState, setNavigationPanelState] =
    useNavigationPanelState();
  const chatInputPanelRef = useRef<ChatInputPanelRef | null>(null);

  const promptsTable = [
    {
      category: "위협 탐지",
      prompts: [
        "현재 즉각적인 대응이 필요한 보안 사고나 경고가 있는가?",
        "AWS 로그(CloudTrail, GuardDuty, VPC Flow Logs 등)에서 새로운 이상 징후나 의심스러운 활동이 감지되었는가?",
        "IAM 계정에서 승인되지 않은 접근 시도나 비정상적인 로그인 활동이 있었는가?",
      ],
    },
    {
      category: "사고 조사",
      prompts: [
        "SOC 또는 SIEM에서 조사해야 할 보안 사고가 보고되었는가?",
        "내부 이동(lateral movement) 또는 데이터 유출 시도가 있었는가?",
        "AWS 자격 증명(AWS IAM 키, API 키 등)이 유출되거나 탈취된 흔적이 있는가?",
      ],
    },
    {
      category: "컴플라이언스",
      prompts: [
        "모든 보안 제어, 정책, 컴플라이언스 요구 사항(CIS 벤치마크, NIST, ISO 27001, GDPR 등)이 충족되고 있는가?",
        "AWS 서비스(S3 버킷 권한, IAM 정책, 보안 그룹 등)에 잘못된 설정이나 정책 위반이 있는가?",
        "AWS 내 워크로드(서버, 애플리케이션, 데이터베이스 등)에 필수 패치와 보안 업데이트가 적용되었는가?",
      ],
    },
  ];

  const expandableSections = promptsTable.map((promptsList) => (
    <ExpandableSection headerText={promptsList.category} defaultExpanded>
      <ul>
        {promptsList.prompts.map((prompt) => (
          <li>
            <div>{prompt}</div>
            <div>
              <Link
                onFollow={() =>
                  chatInputPanelRef.current?.updateChatInputValue(prompt)
                }
              >
                {t("chatbot.ir-chat.drawer.frequent-prompts-apply")}
              </Link>
            </div>
          </li>
        ))}
      </ul>
    </ExpandableSection>
  ));

  return (
    <AppLayout
      headerSelector="#awsui-top-navigation"
      navigation={<NavigationPanel />}
      navigationOpen={!navigationPanelState.collapsed}
      onNavigationChange={({ detail }) =>
        setNavigationPanelState({ collapsed: !detail.open })
      }
      toolsWidth={300}
      content={<Chat sessionId={sessionId} ref={chatInputPanelRef} />}
      drawers={[
        {
          id: "drawer",
          trigger: {},
          ariaLabels: { drawerName: "drawer" },
          content: (
            <Drawer header={<h2>{t("chatbot.ir-chat.drawer.header")}</h2>}>
              <Box margin={{ bottom: "l" }}>
                <SpaceBetween size="xxl">
                  <SpaceBetween size="xs">
                    <Header variant="h3">
                      {t("chatbot.ir-chat.drawer.frequent-prompts-header")}
                    </Header>
                    {expandableSections}
                  </SpaceBetween>
                </SpaceBetween>
              </Box>
            </Drawer>
          ),
        },
      ]}
    />
  );
}
