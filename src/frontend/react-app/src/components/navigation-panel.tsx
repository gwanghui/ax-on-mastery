import {
  SideNavigation,
  SideNavigationProps,
} from "@cloudscape-design/components";
import useOnFollow from "../common/hooks/use-on-follow";
import { useNavigationPanelState } from "../common/hooks/use-navigation-panel-state";
import { AppContext } from "../common/app-context";
import { useContext, useMemo } from "react";
import { useTranslatedConstants } from "../common/constants";
import { useTranslation } from "react-i18next";
import { UserContext } from "../common/user-context";
import { UserRole } from "../common/types";
import { featureFlags } from "../config/features.tsx";

export default function NavigationPanel() {
  const appContext = useContext(AppContext);
  const userContext = useContext(UserContext);
  const onFollow = useOnFollow();
  const [navigationPanelState, setNavigationPanelState] =
    useNavigationPanelState();
  const { CHATBOT_NAME } = useTranslatedConstants();
  const { t, i18n } = useTranslation();

  // ✅ items를 useMemo로 관리, t 또는 i18n.language가 바뀌면 재계산
  const items = useMemo<SideNavigationProps.Item[]>(() => {
    const items: SideNavigationProps.Item[] = [];
    if (
      userContext.userRoles.includes(UserRole.ADMIN) ||
      userContext.userRoles.includes(UserRole.WORKSPACE_MANAGER) ||
      userContext.userRoles.includes(UserRole.DEVELOPER)
    ) {
      const commonItems: SideNavigationProps.Item[] = [
        {
          type: "link",
          text: `${t('navigation-panel.home')}`,
          href: "/",
        },
        {
          type: "section",
          text: `${t('navigation-panel.chatbot')}`,
          items: [
            ...((featureFlags.enableFullFeatures || featureFlags.enablePlayground) ? [
            {
              type: "link",
              text: `${t('navigation-panel.playground')}`,
              href: "/chatbot/playground"
            }] as SideNavigationProps.Item[] : []),
            ...((featureFlags.enableFullFeatures || featureFlags.enableMultichatPlayground) ? [
            {
              type: "link",
              text: `${t('navigation-panel.multichat-playground')}`,
              href: "/chatbot/multichat",
            }] as SideNavigationProps.Item[] : []),
            ...((featureFlags.enableFullFeatures || featureFlags.enableSessions) ? [
            {
              type: "link",
              text: `${t('navigation-panel.sessions')}`,
              href: "/chatbot/sessions",
            }] as SideNavigationProps.Item[] : []),
            ...((featureFlags.enableFullFeatures || featureFlags.enableModels) ? [
            {
              type: "link",
              text: `${t('navigation-panel.models')}`,
              href: "/chatbot/models",
            }] as SideNavigationProps.Item[] : []),
          ],
        },
      ];
      items.push(...commonItems);

      if (appContext?.config.rag_enabled) {
        const crossEncodersItems: SideNavigationProps.Item[] = appContext?.config
          .cross_encoders_enabled && (featureFlags.enableFullFeatures || featureFlags.enableCrossEncoders)
          ? [
            {
              type: "link",
              text: `${t('navigation-panel.cross-encoders')}`,
              href: "/rag/cross-encoders",
            },
          ]
          : [];

        items.push({
          type: "section",
          text: `${t('navigation-panel.rag')}`,
          items: [
            ...((featureFlags.enableFullFeatures || featureFlags.enableDashboard) ? [
            {
              type: "link",
              text: `${t('navigation-panel.dashboard')}`,
              href: "/rag"
            }] as SideNavigationProps.Item[] : []),
            ...((featureFlags.enableFullFeatures || featureFlags.enableSemanticSearch) ? [
            {
              type: "link",
              text: `${t('navigation-panel.semantic-search')}`,
              href: "/rag/semantic-search",
            }] as SideNavigationProps.Item[] : []),
            ...((featureFlags.enableFullFeatures || featureFlags.enableWorkspaces) ? [
            {
              type: "link",
              text: `${t('navigation-panel.workspaces')}`,
              href: "/rag/workspaces"
            }] as SideNavigationProps.Item[] : []),
            ...((featureFlags.enableFullFeatures || featureFlags.enableEmbeddings) ? [
            {
              type: "link",
              text: `${t('navigation-panel.embeddings')}`,
              href: "/rag/embeddings",
            }] as SideNavigationProps.Item[] : []),
            ...crossEncodersItems,
            ...((featureFlags.enableFullFeatures || featureFlags.enableEngines) ? [
            {
              type: "link",
              text: `${t('navigation-panel.engines')}`,
              href: "/rag/engines"
            }] as SideNavigationProps.Item[] : []),
          ],
        });
      }
    }

    // Agents section: ADMIN sees My Agents + Management, WORKSPACE_MANAGER/DEVELOPER sees My Agents only
    if (
      userContext.userRoles.includes(UserRole.ADMIN) ||
      userContext.userRoles.includes(UserRole.WORKSPACE_MANAGER) ||
      userContext.userRoles.includes(UserRole.DEVELOPER)
    ) {
      if (featureFlags.enableFullFeatures || featureFlags.enableAgents) {
        const isAdmin = userContext.userRoles.includes(UserRole.ADMIN);
        const agentItems: SideNavigationProps.Item[] = [
          {
            type: "link",
            text: t("navigation-panel.my-agents"),
            href: "/agents",
          },
          ...(isAdmin ? [{
            type: "link",
            text: t("navigation-panel.management"),
            href: "/agents/management",
          }] as SideNavigationProps.Item[] : []),
          ...((featureFlags.enableFullFeatures || featureFlags.enableAgentIDE) ? [{
            type: "link",
            text: t("navigation-panel.agent-ide"),
            href: "/agents/ide",
          }] as SideNavigationProps.Item[] : []),
        ];
        items.push({
          type: "section",
          text: t("navigation-panel.agents"),
          items: agentItems,
        });
      }
    }

    if (userContext.userRoles.includes(UserRole.ADMIN)) {
      items.push({
        type: "section",
        text: t("navigation-panel.admin"),
        items: [
          ...((featureFlags.enableFullFeatures || featureFlags.enableApplications) ? [
          {
            type: "link",
            text: t("navigation-panel.applications"),
            href: "/admin/applications",
          }] as SideNavigationProps.Item[] : []),
        ],
      });

      items.push(
        { type: "divider" },
        {
          type: "link",
          text: `${t("navigation-panel.documentations")}`,
          href: "https://github.com/shkim4u/ax-on-mastery/",
          external: true,
        }
      );
    }

    return items;
  }, [
    t,              // ✅ 언어 변경될 때 다시 계산되도록 t를 의존성에 추가
    i18n.language,  // ✅ 언어 변경될 때 다시 계산되도록 i18n.language를 의존성에 추가
    appContext?.config,
    userContext.userRoles
  ]);

  const onChange = ({
    detail,
  }: {
    detail: SideNavigationProps.ChangeDetail;
  }) => {
    const sectionIndex = items.indexOf(detail.item);
    setNavigationPanelState({
      collapsedSections: {
        ...navigationPanelState.collapsedSections,
        [sectionIndex]: !detail.expanded,
      },
    });
  };

  return (
    <SideNavigation
      onFollow={onFollow}
      onChange={onChange}
      header={{ href: "/", text: CHATBOT_NAME }}
      items={items.map((value, idx) => {
        if (value.type === "section") {
          const collapsed =
            navigationPanelState.collapsedSections?.[idx] === true;
          value.defaultExpanded = !collapsed;
        }

        return value;
      })}
    />
  );
}
