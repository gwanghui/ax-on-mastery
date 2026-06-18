# Keycloak과 Cognito SAML 통합

[Keycloak](https://github.com/keycloak/keycloak)에 대해서는 다음과 같이 설명되어 있습니다:

> 현대적인 애플리케이션과 서비스를 위한 오픈 소스 신원 및 접근 관리

이는 Cognito와 Keycloak 간의 OIDC 페더레이션을 구성하는 방법에 대한 간단한 가이드입니다. 이 가이드는 Keycloak을 추천하는 것이 아니며 이에 대한 일정 수준의 지식과 친숙도를 전제로 합니다.

이 가이드는 예시 용도로만 제공되며 보안/통합 요구사항을 충족하기 위해 추가 구성이 필요할 수 있습니다.

1. Keycloak 내에서 SAML 클라이언트를 생성하기 전에 구성을 완료한 후 챗봇을 배포해야 합니다.
2. 페더레이션을 위한 구성 옵션은 [Cognito 개요](./overview.md)를 참조하세요.
3. 하지만 설치 프로그램에 Keycloak의 SAML 메타데이터 엔드포인트를 제공해야 합니다. Keycloak에서는 클라이언트를 생성할 KeycLoak 영역의 영역 설정에서 이를 찾을 수 있습니다. 예: `https://<keycloak-domain>/realms/<realm-name>/protocol/saml/descriptor`
4. 챗봇이 성공적으로 배포되면 이제 Keycloak SAML 클라이언트를 생성할 수 있습니다.
5. Keycloak 내의 원하는 영역에서 클라이언트로 이동하여 `클라이언트 생성` 버튼을 사용하여 새 클라이언트를 생성하고 `SAML`을 선택합니다.
6. Cognito와의 기본 기능을 얻기 위해 필요한 필수 필드는 `클라이언트 ID`와 `유효한 리디렉션 URI` 두 가지뿐입니다.
7. `클라이언트 ID` 필드는 Cognito 사용자 풀 ID로 설정해야 합니다(예: `ap-southeast-2_5fB2IORep`). 그런 다음 `다음`을 클릭합니다.
8. `유효한 리디렉션 URI` 필드는 `/saml2/idresponse`가 포함된 Cognito 호스팅 UI 도메인 이름으로 설정해야 합니다(예시는 아래 그림 참조). 그런 다음 `저장`을 클릭합니다.
9. Keycloak과 Cognito 모두 상세한 구성 옵션을 제공하며 사용자 환경에 적합한 것이 무엇인지 고려해야 합니다.
10. 완료되면 아래와 같이 Keycloak 내에 생성된 클라이언트를 볼 수 있어야 합니다:

![sample](./assets/cognito-keycloak-saml.png "Keycloak Cognito SAML 클라이언트")

이메일, 이름, 성 등과 같은 메타데이터 속성을 매핑하고 싶을 수 있지만 이 가이드에서는 다루지 않습니다.
