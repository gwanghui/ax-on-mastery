# 모니터링
기본적으로 프로젝트는 [Amazon CloudWatch 대시보드](https://console.aws.amazon.com/cloudwatch)를 생성합니다. 이 대시보드는 [cdk-monitoring-constructs](https://github.com/cdklabs/cdk-monitoring-constructs) 라이브러리를 사용하여 생성되며, 프로젝트 요구사항에 따라 추적하는 지표를 업데이트하는 것이 권장됩니다.

대시보드는 `lib/monitoring/index.ts`에서 생성됩니다.

구성 설정 중에 고급 모니터링 설정을 활성화하면 다음과 같은 기능이 제공됩니다:
* [AWS X-Ray](https://docs.aws.amazon.com/xray/latest/devguide/aws-xray.html)는 CloudWatch 콘솔에서 [추적 맵](https://docs.aws.amazon.com/xray/latest/devguide/xray-console-servicemap.html)을 열어 볼 수 있는 추적을 수집합니다.
* 사용된 LLM 모델별로 사용자 지정 지표를 생성하여(Bedrock만 해당) 토큰 사용량을 추적할 수 있습니다. 이러한 지표는 대시보드에서 확인할 수 있으며 [Cloudwatch 필터](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/MonitoringLogData.html)를 사용하여 생성됩니다.
* 샘플 CloudWatch 경보를 생성합니다.

***비용***: 고급 모니터링을 활성화하면 [사용자 지정 지표, 경보](https://aws.amazon.com/cloudwatch/pricing/) 및 [AWS X-Ray 추적](https://aws.amazon.com/xray/pricing/)이 추가되므로 AWS 리소스와 관련된 비용에 주의하세요.

## 권장 변경 사항 (고급 모니터링)

### 경보 수신
기본 설정은 API의 오류율이나 데드 레터 큐(비어있지 않은 경우 LLM 요청 처리 실패)와 같은 주요 리소스를 모니터링합니다. 이러한 모든 경보는 Amazon CloudWatch 콘솔에서 확인할 수 있습니다.

경보는 [복합 경보](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Create_Composite_Alarm.html)의 일부이며, 활성화된 경보가 있을 경우 SNS 주제에 이벤트를 전송합니다.

알림을 받으려면 CloudFormation 출력 `CompositeAlarmTopicOutput`(배포 시)에 나열된 주제에 [구독](https://docs.aws.amazon.com/sns/latest/dg/sns-create-subscribe-endpoint-to-topic.html)을 추가하세요(수동으로 또는 `lib/monitoring/index.ts`에서).

### 경보 및 임계값 업데이트
`lib/monitoring/index.ts`에 나열된 경보는 예시이며 프로젝트 요구사항에 맞게 업데이트해야 합니다. 경보를 추가/업데이트하는 방법에 대해 설명하는 [프로젝트](https://github.com/cdklabs/cdk-monitoring-constructs)를 참조하세요.

### AWS X-Ray 샘플링 검토
기록되는 데이터의 양을 정의하기 위해 기본 [AWS X-Ray 샘플링 규칙](https://docs.aws.amazon.com/xray/latest/devguide/xray-console-sampling.html)을 업데이트하는 것을 고려하세요.
