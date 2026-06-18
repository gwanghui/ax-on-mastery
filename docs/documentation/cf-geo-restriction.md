# CloudFront의 GEO 제한을 통한 접근 제한

가능한 경우 공격 표면을 줄이는 것이 중요합니다.

이 솔루션의 모든 사용자가 하나 또는 소수의 국가 내에 있을 경우, 배포에 추가적인 보안 계층을 더하는 좋은 옵션이 될 수 있습니다.

이 솔루션은 메인 웹사이트를 호스팅하기 위해 CloudFront를 사용합니다(비공개로 설정되지 않은 경우). CloudFront는 국가 허용 목록을 설정할 수 있는 기능을 제공하며, 설치 프로그램 중에 이 기능을 활성화하면 [ISO 3166-1-alpha-2](https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.aws_cloudfront.CfnDistribution.GeoRestrictionProperty.html#locations) 세트의 국가 코드 목록이 표시됩니다.

이 기능을 활성화하고 활성화할 원하는 국가를 선택하면 CloudFront는 해당 지정된 목록으로 뷰어 접근을 제한합니다.

## 제한사항

- 이 솔루션은 CloudFront에서 제공하는 GEO IP 데이터베이스에 의존하며, 드문 경우에 이는 부정확할 수 있습니다. [문서](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/georestrictions.html)에 따르면 99.8%의 정확도를 가집니다.
- CloudFront에 이 제한이 적용되더라도, 공격자는 CloudFront를 우회하여 이 설정이 적용되지 않는 AppSync에 직접 접근할 수 있습니다.
