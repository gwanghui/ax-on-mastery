# 애플리케이션

애플리케이션은 웹사이트에 임베드할 수 있는 사전 구성된 챗봇입니다. 관리자 사용자는 모델, 모델 설정, 워크스페이스 및 시스템 프롬프트를 선택하여 애플리케이션을 정의할 수 있습니다. 구성된 애플리케이션은 할당된 역할에 따라 일반 사용자가 사용할 수 있어, 사전 구성된 채팅 경험에 대한 제어된 접근을 허용합니다.

역할은 사용자가 접근할 수 있는 애플리케이션을 결정합니다 - 예를 들어, "고객 지원" 역할은 사용자의 지원 문의를 처리하기 위해 맞춤화된 애플리케이션만 사용할 수 있습니다. Admin과 workspace_manager 역할은 배포 중에 생성됩니다. 추가 역할은 [Cognito 그룹](https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools-user-groups.html)을 생성하여 만들 수 있습니다. 그런 다음 애플리케이션을 하나 이상의 역할에 할당하여 최종 사용자가 사용할 수 있는 모델과 워크스페이스를 제한할 수 있습니다.

## 애플리케이션 생성 및 사용
![sample](../about/assets/application.gif "AWS의 GenAI 챗봇")

## Iframe 통합
1. AWS에 GenAI 챗봇을 배포합니다.
2. 배포 출력에서 `AxOnMasteryStack.UserInterfaceUserInterfaceDomainName` 값을 복사합니다. `dxxxxxxxxxxxxx.cloudfront.net` 형식을 가집니다.
3. UI dxxxxxxxxxxxxx.cloudfront.net을 엽니다.
4. 애플리케이션을 생성하고 엽니다(URL은 다음 단계에서 사용됩니다).
5. 애플리케이션 URL을 소스로 하는 Iframe을 생성합니다.

```html
<!DOCTYPE html>
<html>
<head>
    <title>채팅 임베드 테스트</title>
</head>
<body>
    <iframe 
        src="https://dxxxxxxxxxxxxx.cloudfront.net/application/408a4758-018b-4147-ac76-ee9c169ba775"
        width="400"
        height="480"
        allow="microphone"
        style="border: 1px solid #ccc;"
    ></iframe>
</body>
</html>
```

### 예시
![애플리케이션](./assets/end-user-application.png "최종 사용자 챗봇")
