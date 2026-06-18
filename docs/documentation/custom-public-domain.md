# 사용자 정의 공개 도메인

'npm run config' CLI 설정을 통해 사용자 정의 도메인 이름을 지정할 수 있습니다.
- AWS 공개 인증서 활용
- Amazon Route 53 공개 호스팅 영역 및 도메인 활용

### 전제 조건:
1. 선택한 도메인(예: chatbot.example.org)에 대해 us-east-1에서 발급되고 검증된 AWS 인증서 (https://docs.aws.amazon.com/acm/latest/userguide/dns-validation.html)
2. Route 53 공개 호스팅 영역(예: example.org용)

### 'npm run config' 실행 중
```shellsession
$ ✔ 비공개 웹사이트를 배포하시겠습니까? 즉, VPC에서만 접근 가능 (y/N) · 
false
$ ✔ 공개 웹사이트에 대한 사용자 정의 도메인 이름과 해당하는 인증서 ARN을 제공하시겠습니까? (y/N) ·
true
$ ✔ 공개 웹사이트용 사용자 정의 도메인이 포함된 ACM 인증서 ARN. 인증서는 반드시 us-east-1에 있어야 합니다 · 
arn:aws:acm:us-east-1:1234567890:certificate/12345678-1234-1234-1234-12345678
$ ✔ 공개 웹사이트용 사용자 정의 도메인 · 
chatbot.example.org
```

### 배포 후:
1. Route53 호스팅 영역에서 Cloudfront 별칭을 가리키는 "A 레코드"를 추가하세요 (https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-cloudfront-distribution.html)
