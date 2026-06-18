# 빠른 배포 과정 (GitHub Actions)

1. 피처 브랜치 등으로 작업한 후 `main` 브랜치로 병합합니다.

2. `main` 브랜치에서 아래와 같은 순서로 푸시하면 GitHub Actions를 통해 배포가 진행됩니다.

```bash
# 1. 커밋
git add .
git commit -m "feat: Add new feature"

# 2. 푸시
git push origin main

# 3. 태그 생성
# 우선 리모트로부터 최신 태그를 가져옵니다.
git fetch --tags

# 가져온 태그 중 가장 최신 태그를 확인합니다.
git describe --tags `git rev-list --tags --max-count=1`

# 위에서 가져온 태그에 버전을 하나 높여 새로운 태그를 생성합니다.
git tag <새로운 버전 태그>

# 새로 생성한 태그를 리모트로 푸시합니다.
git push origin <새로운 버전 태그>
```
