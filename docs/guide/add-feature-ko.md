# 새로운 기능 추가

이 가이드는 새로운 기능을 추가하는 방법을 설명합니다.

## 1. Feature 브랜치 생성

새로운 기능을 추가하기 위해 새로운 브랜치를 생성합니다.

```bash
git checkout -b feature/my-new-feature
``` 

## 2. 코드 작성

새로운 기능을 추가하기 위한 코드를 작성합니다.

## 3. (옵션) 테스트

작성한 코드에 대한 테스트를 작성합니다.

## 4. 커밋

작성한 코드를 커밋합니다.

```bash
git add .
git commit -m "Add my new feature"
```

## 5. 푸시

작성한 코드를 원격 저장소에 푸시합니다.

```bash
git push origin feature/my-new-feature
```

## 6. (옵션) 자신의 AWS 계정에서 테스트

`Cloud9` 등을 이용하여 자신의 AWS 계정에서 테스트합니다.

## 7. Pull Request 생성

GitHub에서 Pull Request를 생성합니다.

## 8. 리뷰 및 머지

Pull Request를 리뷰하고 머지합니다.

## 9. 배포

Tag를 생성하여 배포합니다.

```bash
# Tag 확인
git fecth --tags
git describe --tags `git rev-list --tags --max-count=1`

# 위에서 확인한 Tag에 +1을 하여 새로운 Tag를 생성   
git tag -a v0.1.0 -m "Release v0.1.0"

# Tag를 푸시
git push origin v0.1.0
``` 
