# SageMaker 스케줄

설치 설정 중에 설정되는 이 기능은 사용자가 활성화한 SageMaker 호스팅 모델을 시작하고 중지하기 위한 cron 스케줄을 설정할 수 있게 합니다.

설정 중에 지정된 대로 사용자는 Simple과 CRON 형식 중에서 선택할 수 있습니다.

Cron은 스케줄링 기능 면에서 더 강력하지만 Simple 형식이 대부분의 사용자에게 충분할 것입니다.

스케줄이 활성화되고 설정 중에 설정되면 Amazon EventBridge Scheduler를 활용하여 주어진 스케줄에 따라 모델의 시작과 중지를 조정합니다.

Amazon EventBridge Scheduler는 특정 cron 형식을 활용하며 [EventBridge 문서](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-cron-expressions.html)에서 이에 대해 자세히 알아볼 수 있습니다.

### 제한사항

추가 CDK 배포를 실행할 때 SageMaker 엔드포인트가 활성 상태여야 합니다. 그렇지 않으면 일부 종속성이 SageMaker 엔드포인트를 열거하려고 시도할 때 실패할 수 있습니다.

이런 일이 발생하고 배포를 실행해야 하는 경우, AWS 콘솔을 사용하여 SageMaker 엔드포인트를 다시 생성한 다음 CDK 배포를 계속하세요.
