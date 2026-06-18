import { useCallback, useEffect, useState } from "react";
import {
  Authenticator,
  Heading,
  ThemeProvider,
  defaultDarkModeOverride,
  useTheme,
  Button,
  Divider,
  View,
} from "@aws-amplify/ui-react";
import {
  getCurrentUser,
  fetchAuthSession,
  signInWithRedirect
} from "aws-amplify/auth";
import { Hub } from "aws-amplify/utils";
import { Amplify } from "aws-amplify";
import { I18n } from '@aws-amplify/core';
import App from "../app";
import { AppConfig } from "../common/types";
import { AppContext } from "../common/app-context";
import { Alert, StatusIndicator } from "@cloudscape-design/components";
import { StorageHelper } from "../common/helpers/storage-helper";
import { Mode } from "@cloudscape-design/global-styles";
import "@aws-amplify/ui-react/styles.css";
import { useTranslatedConstants } from "../common/constants";
import { UserContext, userContextDefault } from "../common/user-context";

export default function AppConfigured() {
  const { tokens } = useTheme();
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [error, setError] = useState<boolean | null>(null);
  const [theme, setTheme] = useState(StorageHelper.getTheme());

  const { CHATBOT_NAME } = useTranslatedConstants();

  const [userRoles, setUserRoles] = useState(userContextDefault.userRoles);
  const [userEmail, setUserEmail] = useState(userContextDefault.userEmail);

  const updateUserContext = useCallback(async (event?: string) => {
    console.log(`(updateUserContext) event: ${event}`);
    if (event == "signedOut") {
      setUserRoles([]);
      setUserEmail("");
      return;
    }

    if (event === "signedIn") {
      console.log("🔄 signedIn 이벤트 발생 -> 세션 준비 상태 Polling 시작");
      const maxRetries = 5; // 최대 5회 시도 (대략 2초 정도 대기)
      let retries = 0;
      let sessionReady = false;

      while (retries < maxRetries) {
        try {
          const session = await fetchAuthSession();
          if (session.tokens?.idToken) {
            console.log("✅ 세션 준비 완료 (idToken 감지)");
            sessionReady = true;
            break;
          }
        } catch (err) {
          console.warn(`(Polling) fetchAuthSession 실패, retry: ${retries + 1} (${err})`);
        }
        retries += 1;
        await new Promise(resolve => setTimeout(resolve, 400)); // 400ms 간격으로 다시 시도
      }

      if (!sessionReady) {
        console.error("❌ 세션 준비 실패. updateUserContext 종료");
        setUserRoles([]);
        setUserEmail("");
        // setIsLoading(false);
        return;
      }
    }

    try {
      const user = await getCurrentUser();
      console.log("✅ 사용자 로그인 정보: ", user);

      const session = await fetchAuthSession();
      console.log("✅ 세션 정보: ", session);

      const groups = session.tokens?.idToken?.payload["cognito:groups"] as string[] | undefined;
      console.log("✅ 그룹 정보: ",  groups);
      if (groups) setUserRoles(groups);
      if (user?.signInDetails?.loginId) setUserEmail(user.signInDetails.loginId);
    } catch (error) {
      console.log("❌ 로그인된 사용자 없음:", error);
      setUserRoles([]);
      setUserEmail("");
    }
  }, []);

  useEffect(() => {
    // // Amplify v6: Auth 모듈이 Lazy loading & on-Demand fetching 사용
    // // 1. 컴포넌트 마운트 시, 바로 사용자 세션 복원 직접 시도
    // updateUserContext();

    // 2. Hub "Auth" 이벤트 구독
    // ⚡ Hub "auth" 이벤트 리스너만 설정 (초기 updateUserContext 호출하지 않음)
    const unsubscribeAuth = Hub.listen("auth", async (authMessage) => {
      console.log("Auth Hub Event:", authMessage);
      updateUserContext(authMessage.payload.event);
    });

    return () => {
      // 3. Hub "Auth" 이벤트 구독 해제
      unsubscribeAuth();
    };
  }, [updateUserContext]);

  useEffect(() => {
    (async () => {
      try {
        const result = await fetch("/aws-exports.json");
        const awsExports = await result.json();
        Amplify.configure(awsExports); // ✅ Amplify.configure는 여기서만 1번

        // I18n 설정
        const dict = {
          ko: {
            'Sign In': '로그인',
            'Signing in': '로그인 중',
            'Sign Up': '회원가입',
            'Sign Out': '로그아웃',
            'Username': '사용자',
            'Password': '비밀번호',
            'Email': '이메일',
            'Forgot your password?': '비밀번호를 잊으셨나요?',
            'Reset password': '비밀번호 재설정',
            'Back to Sign In': '로그인으로 돌아가기',
            'Enter your Username': '사용자를 입력하세요',
            'Enter your Password': '암호를 입력하세요',
            'Enter your username': '사용자를 입력하세요',
            'Send code': '코드 전송',
            'Confirm Password': '비밀번호 확인',
            'Please confirm your Password': '비밀번호를 다시 입력해주세요',
            'Confirmation Code': '인증 코드',
            'Enter your code': '인증 코드를 입력하세요',
            'Submit': '제출',
            'Verify': '확인',
            'Verify Contact': '연락처 확인',
            'Code': '코드',
            'Confirmation code': '인증 코드',
            'Lost your code?': '코드를 잃어버리셨나요?',
            'Resend Code': '코드 재전송',
            'Create Account': '계정 생성',
            'Have an account?': '계정이 있으신가요?',
            'Sign in': '로그인',
            "Don't have an account?": '계정이 없으신가요?',
            'Create account': '계정 만들기',
            'Reset your password': '비밀번호 재설정',
            'New Password': '새 비밀번호',
            'Phone Number': '전화번호',
            'Confirm Sign Up': '가입 확인',
            'Confirm a Code': '코드 확인',
            'Reset Your Password': '비밀번호 재설정',
            'Please enter your email': '이메일을 입력해주세요',
            'Send Code': '코드 전송',
            'Invalid verification code provided, please try again.': '잘못된 인증 코드입니다. 다시 시도해주세요.',
            'User already exists': '이미 존재하는 사용자입니다',
            'Incorrect username or password': '잘못된 사용자명 또는 비밀번호입니다',
            'User does not exist': '존재하지 않는 사용자입니다',
          }
        };

        I18n.putVocabularies(dict);
        I18n.setLanguage('ko');

        const currentConfig = awsExports as AppConfig;

        // Federated provider 자동 리다이렉트 처리
        const queryString = window.location.search;
        const urlParams = new URLSearchParams(queryString);

        if (
          currentConfig?.config.auth_federated_provider?.auto_redirect &&
          urlParams.get("loginlocal") !== "true"
        ) {
          try {
            await getCurrentUser();
          } catch {
            const provider = currentConfig.config.auth_federated_provider;
            const providerParam = provider.custom
              ? { custom: provider.name }
              : provider.name;
            signInWithRedirect({ provider: providerParam });
            return;
          }
        }

        setConfig(currentConfig);

        // ✅ Amplify configure 끝나자마자 사용자 세션 복구 시도
        await updateUserContext();
      } catch (e) {
        console.error(e);
        setError(true);
      }
    })();
  }, [updateUserContext]);

  useEffect(() => {
    const observer = new MutationObserver((mutations) => {
      mutations.forEach((mutation) => {
        if (mutation.type === "attributes" && mutation.attributeName === "style") {
          const newValue = document.documentElement.style.getPropertyValue("--app-color-scheme");
          const mode = newValue === "dark" ? Mode.Dark : Mode.Light;
          if (mode !== theme) {
            setTheme(mode);
          }
        }
      });
    });

    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["style"],
    });

    return () => observer.disconnect();
  }, [theme]);

  if (!config) {
    if (error) {
      return (
        <div style={{ height: "100%", width: "100%", display: "flex", justifyContent: "center", alignItems: "center" }}>
          <Alert header="Configuration error" type="error">
            Error loading configuration from <a href="/aws-exports.json" style={{ fontWeight: "600" }}>/aws-exports.json</a>
          </Alert>
        </div>
      );
    }
    return (
      <div style={{ height: "100%", width: "100%", display: "flex", justifyContent: "center", alignItems: "center" }}>
        <StatusIndicator type="loading">Loading</StatusIndicator>
      </div>
    );
  }

  return (
    <AppContext.Provider value={config}>
      <UserContext.Provider value={{ setUserRoles, userRoles, setUserEmail, userEmail }}>
        <ThemeProvider
          theme={{ name: "default-theme", overrides: [defaultDarkModeOverride] }}
          colorMode={theme === Mode.Dark ? "dark" : "light"}
        >
          <Authenticator
            hideSignUp={true}
            components={{
              SignIn: {
                Header: () => {
                  if (config.config.auth_federated_provider) {
                    const signInWithCustomProvider = () => {
                      const provider = config.config.auth_federated_provider;
                      const providerParam = provider?.custom
                        ? { custom: provider.name }
                        : provider?.name;
                      signInWithRedirect({ provider: providerParam });
                    };
                    return (
                      <Heading padding={`${tokens.space.xl} 0 0 ${tokens.space.xl}`} level={3}>
                        {CHATBOT_NAME}
                        <View as="div" paddingTop="1rem" paddingBottom="1rem">
                          <Button onClick={signInWithCustomProvider} variation="primary">
                            Sign in with {config.config.auth_federated_provider?.name}
                          </Button>
                        </View>
                        <Divider label="OR" />
                      </Heading>
                    );
                  } else {
                    return (
                      <Heading padding={`${tokens.space.xl} 0 0 ${tokens.space.xl}`} level={3}>
                        {CHATBOT_NAME}
                      </Heading>
                    );
                  }
                },
              },
            }}
          >
            <App />
          </Authenticator>
        </ThemeProvider>
      </UserContext.Provider>
    </AppContext.Provider>
  );
}
