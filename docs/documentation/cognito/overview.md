# Cognito 페더레이션 개요

이 기능을 활성화하면 사용자 정의 OIDC 또는 SAML 공급자를 통한 Cognito 페더레이션 로그인을 활성화할 수 있습니다.

예를 들어 ADFS 서버에서 SAML을 통한 로그인, Entra ID, Keycloak, Okta, Auth0 등과의 OIDC/SAML을 통한 로그인을 활성화하고자 할 때 사용할 수 있습니다.

전체적인 아키텍처는 다음과 같습니다:

![sample](./assets/scenario-authentication-cup.png "아키텍처 다이어그램")

Amazon Cognito 사용자 풀에서 페더레이션 로그인이 작동하는 방식에 대해 자세히 알아보려면 [여기](https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools-identity-federation.html)에서 AWS 문서를 참조하세요.

## 구성 옵션

이 기능으로 설치 프로그램에서 사용할 수 있는 구성 옵션은 다음과 같습니다:

1. "Cognito로 페더레이션(SSO) 로그인을 활성화하시겠습니까?" => `true/false`

> Cognito 페더레이션을 켜거나 끕니다. false일 경우 솔루션은 로컬 Cognito 사용자 풀에서 관리되는 사용자로 돌아갑니다.

2. "Cognito에 설정되어 있거나 설정될 SAML/OIDC 페더레이션 ID 공급자의 이름을 입력하세요" => `문자열`

> 생성된 페더레이션 공급자의 이름이며 사용자가 로그온 페이지에서 볼 버튼의 이름이기도 합니다.

3. "SAML 또는 OIDC 공급자를 설정하시겠습니까? 아니면 설치 후 나중에 하시겠습니까?" => `[SAML, OIDC, Later]`

> 여기서 SAML 또는 OIDC 공급자 설정을 선택하거나, 배포 후 Cognito 내에서 직접 공급자를 구성할 수 있습니다. 이는 설치 프로그램에서 지원하지 않는 특정 요구사항이 있거나 아직 세부 정보가 없을 때 유용합니다. 이렇게 하면 페더레이션이 활성화된 상태로 챗봇이 설정되며, Cognito에서 설정할 때 위에서 제공한 것과 동일한 이름으로 설정하기만 하면 됩니다.

4. [SAML] "SAML 메타데이터 문서의 URL을 제공하세요. 이 문서는 SAML 공급자가 발행합니다." => `URL`

> 여기서 SAML 공급자의 메타데이터 문서 링크를 제공합니다. Keycloak 공급자의 경우 URL은 *https://\<keycloak-server\>/realms/\<realm-name\>/protocol/saml/descriptor*와 같고, Entra ID의 경우 *https://login.microsoftonline.com/\<TenantDomainName\>/FederationMetadata/2007-06/FederationMetadata.xml*와 같습니다.

5. [OIDC] "OpenID Connect ID 공급자가 제공한 클라이언트 ID를 입력하세요." => `문자열`

> 사용할 OIDC 클라이언트 ID를 제공합니다

6. [OIDC] "사용할 OIDC 클라이언트 시크릿이 포함된 시크릿 매니저 ARN을 입력하세요(자세한 정보는 문서 참조)" => `Secrets Manager ARN`

> 사용할 OIDC 클라이언트 시크릿의 일반 텍스트 값만 포함하는 시크릿 매니저 내 시크릿의 ARN을 제공합니다. 시크릿 매니저 내에 설정함으로써 시크릿이 일반 텍스트 구성 파일이나 CloudFormation 내에 저장되지 않도록 합니다. ARN 예시: *arn:aws:secretsmanager:ap-southeast-2:111504783555:secret:cb-llm-cognito-federation-oidc-gr67hN*

![example](./assets/cognito-example-secret.png "OIDC 시크릿 예시")

7. [OIDC] "OIDC 공급자로부터 받은 발급자 URL을 입력하세요." => `문자열`

> 발급자 URL을 입력합니다. 예를 들어 Keycloak의 경우 https://\<keycloak-server\>/realms/\<realm-name\>/와 같습니다.

8. "사용자를 이 ID 공급자로 자동 리디렉션하시겠습니까?" => `true/false`

> 사용자가 페더레이션된 공급자를 통해서만 로그인하기를 기대하고 로컬 Cognito 로그인도 필요하지 않은 경우, 이를 true로 설정하여 웹페이지 방문 시 사용자를 자동으로 페더레이션된 공급자를 통한 로그인으로 리디렉션할 수 있습니다. 이렇게 하면 사용자가 로그온 페이지에서 로그인을 클릭할 필요가 없습니다.

9. 각 사용자는 챗봇을 사용하기 위해 다음과 같은 사용자 속성이 있어야 합니다: 이메일과 예상 역할이 포함된 custom:chatbot_role. 속성 값은 Cognito 사용자 그룹 이름과 일치해야 합니다.

## 추가 구성

현재는 페더레이션된 공급자와 Cognito 간의 속성 매핑 지정을 내장하지 않았습니다. 이는 여전히 가능하지만 배포 후 Cognito 콘솔 내에서 설정해야 합니다.

## 제한사항

- 현재는 Cognito 로그인과 함께 1개의 페더레이션 공급자만 지원합니다. 여러 페더레이션 공급자를 사용할 수 없습니다.
- OIDC 발급자 URL만 지원하며 OIDC 워크플로우의 각 구성 요소에 대한 개별 URL 제공은 지원하지 않습니다.
- SAML 메타데이터는 URL을 통한 검색만 지원하며 파일을 통한 SAML 메타데이터 제공은 지원하지 않습니다.

## 공급자 가이드

페더레이션 구성의 공급자 측 설정 방법을 보여주는 몇 가지 가이드를 제공합니다.

- [Keycloak OIDC 설정](./keycloak-oidc.md)
- [Keycloak SAML 설정](./keycloak-saml.md)

## Secrets Manager를 통한 OIDC 클라이언트 시크릿 설정
