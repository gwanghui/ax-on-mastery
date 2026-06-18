1. 이 모듈에 포함되 자원 중 OIDC (oidc.tf), SAML (saml.tf) 관련된 자원들은 `enable_cognito_federation=true` 이고 `custom_provider_type`이 각각 `OIDC`와 `SAML`로 설정되어 있어야 생성됩니다.
2. `lambda` 톨더는 프로젝트 루트 경로 `lib/authentication/lambda`의 심볼릭 링크로 연결되어 있으며, `AWS CDK`에서 사용되던 것을 재사용하는 위한 것입니다.
