import {
  ButtonDropdownProps,
  TopNavigation,
  Modal,
  SpaceBetween,
  Button,
  Flashbar,
  FlashbarProps,
} from "@cloudscape-design/components";
import { Mode } from "@cloudscape-design/global-styles";
// import { Icon } from "@cloudscape-design/components";
import { useContext, useEffect, useState } from "react";
import { StorageHelper } from "../common/helpers/storage-helper";
import { getCurrentUser, fetchAuthSession, signOut } from "aws-amplify/auth";
import useOnFollow from "../common/hooks/use-on-follow";
import { useTranslatedConstants } from "../common/constants";
import { useTranslation } from "react-i18next";
import { LANGUAGES } from "../i18n/languages";
import { UserContext } from "../common/user-context";
import { UserRole } from "../common/types";
import LogoUploadModal from "./logo-upload-modal";

export default function GlobalHeader() {
  const onFollow = useOnFollow();
  const [userName, setUserName] = useState<string | null>(null);
  const [theme, setTheme] = useState<Mode>(StorageHelper.getTheme());
  const { CHATBOT_NAME } = useTranslatedConstants();
  const { i18n, t } = useTranslation();

  const userContext = useContext(UserContext);
  const isAdmin = userContext.userRoles.includes(UserRole.ADMIN);
  const [logoUrl, setLogoUrl] = useState("/images/default-logo.png");
  const [logoModalVisible, setLogoModalVisible] = useState(false);
  const [sessionModalVisible, setSessionModalVisible] = useState(false);
  const [sessionInfo, setSessionInfo] = useState<{ userId: string; groups: string[] }>({ userId: "", groups: [] });
  const [toasts, setToasts] = useState<FlashbarProps.MessageDefinition[]>([]);

  const changeLanguage = async (langCode: string) => {
    await i18n.changeLanguage(langCode);
    localStorage.setItem("preferredLanguage", langCode);
    // 아래 코멘트를 이력을 위해 남겨둠
    // I18next does not seem to support changing the language of the page after it has been initialized.
    // See: https://github.com/i18next/react-i18next/issues/1171#issuecomment-689234418
    // Refresh the page to apply the language change.
    // Workaround: https://stackblitz.com/edit/react-o6hwkc?file=src%2FApp.js

    // (2025-04-28) KSH: NavigationPanel 콤포넌트에 useMemo 적용 -> 화면 리플레스 필요없음!
    // window.location.reload();
  };

  useEffect(() => {
    (async () => {
      try {
        const user = await getCurrentUser();
        setUserName(user?.signInDetails?.loginId ?? null);
      } catch {
        await signOut();
      }
    })();
  }, []);

  // 커스텀 로고 로드 시도
  useEffect(() => {
    const customLogoUrl = `/branding/custom-logo.png?t=${Date.now()}`;

    // 이미지 로드 가능 여부 확인
    const img = new Image();
    img.onload = () => {
      setLogoUrl(customLogoUrl);
    };
    img.onerror = () => {
      // 커스텀 로고 로드 실패, 기본 로고 유지
      setLogoUrl("/images/default-logo.png");
    };
    img.src = customLogoUrl;
  }, []);

  const copyToClipboard = (text: string, label: string) => {
    const id = `copy-success-${Date.now()}`;
    navigator.clipboard.writeText(text).then(() => {
      console.log(`Copied ${label} to clipboard:`, text);
      setToasts((prev) => [
        ...prev,
        {
          type: "success",
          content: `${label} ${t("app.global-header.modal.session-info.toast-copied")}`,
          id: id,
          dismissible: true,
          // dismissAfter: 3000,
        },
      ]);
      setTimeout(() => {
        setToasts((prev) => prev.filter((item) => item.id !== id));
      }, 3000);
    }).catch((err) => {
      console.error("Failed to copy:", err);
    });
  };

  const onChangeThemeClick = () => {
    if (theme === Mode.Dark) {
      setTheme(StorageHelper.applyTheme(Mode.Light));
    } else {
      setTheme(StorageHelper.applyTheme(Mode.Dark));
    }
  };

  const onUserProfileClick = async ({
    detail,
  }: {
    detail: ButtonDropdownProps.ItemClickDetails;
  }) => {
    if (detail.id === "signout") {
      await signOut();
    } else if (detail.id === "session-info") {
      try {
        const user = await getCurrentUser();
        const session = await fetchAuthSession();
        const userId = user?.userId ?? "Unknown";
        const rawGroups = session.tokens?.idToken?.payload["cognito:groups"];
        let groups: string[] = [];
        if (Array.isArray(rawGroups)) {
          groups = rawGroups.filter((item): item is string => typeof item === "string");
        } else if (typeof rawGroups === "string") {
          groups = [rawGroups];
        }
        setSessionInfo({ userId, groups });
        setSessionModalVisible(true);
      } catch (error) {
        console.error("Failed to fetch session info:", error);
        window.alert("Unable to fetch session info. Please log in again.");
      }
    }
  };

  return (
    <div
      style={{ zIndex: 1002, top: 0, left: 0, right: 0, position: "fixed" }}
      id="awsui-top-navigation"
    >
      {isAdmin && (
        <button
          onClick={() => setLogoModalVisible(true)}
          aria-label="로고 변경"
          style={{
            position: "absolute",
            left: "8px",
            top: "50%",
            transform: "translateY(-50%)",
            zIndex: 1,
            background: "none",
            border: "1px solid #545b64",
            borderRadius: "4px",
            padding: "2px 6px",
            cursor: "pointer",
            color: "#aab7b8",
            fontSize: "12px",
            lineHeight: "1",
            opacity: 0.5,
            transition: "opacity 0.2s",
          }}
          onMouseOver={(e) => (e.currentTarget.style.opacity = "1")}
          onMouseOut={(e) => (e.currentTarget.style.opacity = "0.5")}
        >
          &#9998;
        </button>
      )}
      {logoModalVisible && (
        <LogoUploadModal
          visible={logoModalVisible}
          onDismiss={() => setLogoModalVisible(false)}
          onSuccess={() => {
            setLogoModalVisible(false);
            window.location.reload();
          }}
        />
      )}
      <TopNavigation
        identity={{
          href: "/",
          logo: { src: logoUrl, alt: { CHATBOT_NAME } + " Logo" },
        }}
        utilities={[
          {
            type: "menu-dropdown",
            text: LANGUAGES()[i18n.language].text,
            title: "Language",
            items: Object.entries(LANGUAGES()).map(([id, lang]: [string, { text: string; description: string }]) => ({
              id,
              text: lang.text,
              description: lang.description,
              disabled: i18n.language === id
            })),
            onItemClick: (e) => changeLanguage(e.detail.id),
          },
          {
            type: "button",
            text: theme === Mode.Dark ? `${t('app.theme.light-mode')}` : `${t('app.theme.dark-mode')}`,
            onClick: onChangeThemeClick,
          },
          {
            type: "button",
            text: "GitHub",
            href: "https://github.com/shkim4u/ax-on-mastery",
            external: true,
            externalIconAriaLabel: " (opens in a new tab)",
          },
          {
            type: "menu-dropdown",
            description: userName ?? "",
            iconName: "user-profile",
            onItemClick: onUserProfileClick,
            items: [
              {
                id: "session-info",
                text: t("app.global-header.menu.profile.session-info"),
              },
              {
                id: "signout",
                text: t("app.global-header.menu.profile.sign-out"),
              },
            ],
            onItemFollow: onFollow,
          },
        ]}
      />

      {/* Flashbar for Toast */}
      <Flashbar
        items={toasts.map((toast) => ({
          ...toast,
          onDismiss: () => {
            setToasts((prev) => prev.filter((item) => item.id !== toast.id));
          },
        }))}
      />

      {/* Session Info Modal */}
      {sessionModalVisible && (
        <Modal
          onDismiss={() => setSessionModalVisible(false)}
          visible={true}
          header={t("app.global-header.modal.session-info.header")}
          footer={
            <SpaceBetween direction="horizontal" size="xs">
              <Button variant="link" onClick={() => setSessionModalVisible(false)}>
                Close
              </Button>
            </SpaceBetween>
          }
        >
          <div style={{ marginBottom: "1rem" }}>
            <p><strong>{t("app.global-header.modal.session-info.item-title-user-id")}</strong></p>
            <div style={{ display: "flex", alignItems: "center", wordBreak: "break-all" }}>
              <span style={{ flex: 1 }}>{sessionInfo.userId}</span>
              <Button
                variant="icon"
                iconName="copy"
                onClick={() => copyToClipboard(sessionInfo.userId, "User ID")}
                ariaLabel={t("app.global-header.modal.aria-label-user-id")}
              />
            </div>
          </div>

          <div>
            <p><strong>{t("app.global-header.modal.session-info.item-title-groups")}</strong></p>
            {sessionInfo.groups.length > 0 ? (
              sessionInfo.groups.map((group) => (
                <div key={group} style={{ display: "flex", alignItems: "center", wordBreak: "break-word" }}>
                  <span style={{ flex: 1 }}>{group}</span>
                  <Button
                    variant="icon"
                    iconName="copy"
                    onClick={() => copyToClipboard(group, `Group (${group})`)}
                    ariaLabel={t("app.global-header.modal.aria-label-copy-group")}
                  />
                </div>
              ))
            ) : (
              <p>(No groups)</p>
            )}
          </div>
        </Modal>
      )}
    </div>
  );
}
