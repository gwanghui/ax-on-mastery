# 비공개 챗봇

이 솔루션은 비공개 챗봇을 배포를 지원하고 있으며, 'npm run config' CLI를 통해 설정할 수 있습니다.

- S3 호스팅 웹사이트 앞에 애플리케이션 로드 밸런서가 있는 VPC 전용 접근 가능한 웹사이트
- 비공개 Appsync API 및 웹 소켓
- AWS 서비스를 위한 VPC 엔드포인트
- AWS Private CA 인증서 활용
- Amazon Route 53 비공개 호스팅 영역 및 도메인 활용

### 전제 조건: 비공개 챗봇 배포
1. 선택한 도메인에 대한 [AWS Private CA 발급 ACM 인증서](https://docs.aws.amazon.com/acm/latest/userguide/gs-acm-request-private.html) (예: chatbot.example.org)
2. Route 53 [비공개 호스팅 영역](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/hosted-zones-private.html) (예: example.org용)

### 'npm run config' 실행 중
```shellsession
$ ✔ 비공개 웹사이트를 배포하시겠습니까? 즉, VPC에서만 접근 가능 (Y/n) · 
true
$ ✔ ACM 인증서 ARN · 
arn:aws:acm:us-east-1:1234567890:certificate/12345678-1234-1234-1234-12345678
$ ✔ 비공개 웹사이트용 도메인 · 
chatbot.example.org
```

### 비공개 배포 후:
1. Route 53에서 [생성된 VPC를 비공개 호스팅 영역(PHZ)에 연결](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/hosted-zone-private-associate-vpcs.html)
2. PHZ에서 선택한 서브도메인(예: chatbot.example.org)으로 웹사이트 애플리케이션 로드 밸런서 별칭을 가리키는 ["A 레코드" 추가](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-elb-load-balancer.html)
