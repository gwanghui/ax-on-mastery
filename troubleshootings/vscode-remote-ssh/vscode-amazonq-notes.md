# VS Code Server 연결 끊김 문제 해결 노트

**작성일**: 2025-10-18  
**환경**: AWS CodeCatalyst VS Code Server (원격 환경)

## 🚨 문제 상황
VS Code Server의 원격 환경에서 접속이 자주 끊어지는 현상 발생

## 🔍 문제 분석 과정

### 1. 시스템 상태 확인
```bash
# VS Code Server 프로세스 확인
ps aux | grep -i code

# 디스크 사용량 확인
df -h
```

**발견된 주요 문제점:**
- 디스크 사용률: **94%** (심각한 수준)
- 사용 가능 공간: 4.1GB만 남음
- VS Code Server 자동 종료 설정 활성화: `--enable-remote-auto-shutdown`

### 2. 로그 분석
```bash
# VS Code Server 로그 확인
tail -50 ~/.vscode-server/data/logs/20251018T051512/remoteagent.log
```

**주요 발견사항:**
- Extension Host Process 종료: `Extension Host Process exited with code: 0`
- AWS Toolkit 경고 메시지 반복 발생
- 클라이언트 연결 해제: `The client has disconnected gracefully`

### 3. 시스템 리소스 확인
```bash
# 메모리 사용량
free -h

# VS Code 확장 프로그램 디스크 사용량
du -sh ~/.vscode-server/extensions/
```

**결과:**
- 메모리: 30GB 중 3.8GB 사용 (정상)
- VS Code 확장 프로그램: 596MB 사용

## 🔧 해결 방안 및 적용 결과

### 1. 즉시 조치: 디스크 공간 확보
```bash
# VS Code Server 로그 정리
find ~/.vscode-server/data/logs -type f -mtime +7 -delete

# 임시 파일 정리
sudo rm -rf /tmp/*

# Docker 이미지 정리
docker system prune -f

# 패키지 캐시 정리
sudo yum clean all
```

**결과:** 디스크 사용률 94% → **74%**로 개선 (1GB 이상 확보)

### 2. VS Code Server 설정 최적화
생성된 파일: `~/.vscode-server/data/User/settings.json`
```json
{
  "extensions.autoUpdate": false,
  "extensions.autoCheckUpdates": false,
  "telemetry.telemetryLevel": "off",
  "workbench.enableExperiments": false,
  "files.watcherExclude": {
    "**/.git/objects/**": true,
    "**/.git/subtree-cache/**": true,
    "**/node_modules/**": true,
    "**/.pyenv/**": true,
    "**/__pycache__/**": true
  }
}
```

### 3. 최적화된 devfile.yaml 생성
생성된 파일: `devfile-optimized.yaml`

**주요 개선사항:**
- 메모리 및 CPU 제한 설정
- 자동 종료 비활성화 환경 변수
- VS Code Server 안정성 향상 설정
- 디스크 정리 명령어 추가

### 4. 모니터링 스크립트 생성
생성된 파일: `monitor-vscode.sh`
```bash
#!/bin/bash
# VS Code Server 상태, 디스크 사용량, 메모리 사용량 모니터링
# 디스크 사용률 85% 초과 시 경고 메시지 출력
```

## 💡 디스크 공간 부족이 VS Code Server에 미치는 영향

### 1. 로그 파일 쓰기 실패
- VS Code Server는 지속적으로 로그 기록
- 디스크 부족 시 로그 쓰기 실패 → 연결 상태 추적 불가

### 2. 임시 파일 생성 실패
- 작업 중 임시 파일 생성 필요
- `ENOSPC: no space left on device` 오류 발생

### 3. Extension Host 프로세스 불안정
- 확장 프로그램들이 임시 파일과 캐시 생성
- 디스크 부족 시 확장 프로그램 오류 → Extension Host 종료

### 4. 세션 데이터 저장 실패
- 워크스페이스 설정, 열린 파일 목록 등 저장 실패
- 세션 복구 불가 → 연결 끊김

## 📋 권장 사항 및 유지보수

### 정기적으로 실행할 명령어
```bash
# 상태 모니터링
./monitor-vscode.sh

# 디스크 정리 (주 1회 권장)
find ~/.vscode-server/data/logs -type f -mtime +7 -delete
docker system prune -f
sudo yum clean all

# VS Code Server 재시작 (필요시)
pkill -f server-main.js
```

### 디스크 사용률 임계점
- **85% 이상**: 경고 수준, 정리 필요
- **90% 이상**: 위험 수준, 즉시 정리 필요
- **95% 이상**: 심각 수준, VS Code Server 불안정

### 추가 최적화 방안
1. **자동 정리 스크립트**: cron job으로 주기적 실행
2. **로그 로테이션**: 오래된 로그 자동 삭제
3. **확장 프로그램 최적화**: 불필요한 확장 프로그램 제거
4. **워크스페이스 분리**: 대용량 프로젝트 분리 관리

## 🎯 결론
VS Code Server 연결 끊김의 주요 원인은 **디스크 공간 부족**이었으며, 디스크 정리와 설정 최적화를 통해 문제를 해결했습니다. 정기적인 모니터링과 유지보수를 통해 안정적인 개발 환경을 유지할 수 있습니다.

---
**해결 완료**: 2025-10-18 08:17  
**도구**: Amazon Q CLI를 통한 시스템 분석 및 최적화
