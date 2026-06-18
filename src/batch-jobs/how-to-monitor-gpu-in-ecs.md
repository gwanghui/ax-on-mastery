## 🔧 GPU 모니터링 AWS CLI 명령어들

### 1. 실행 중인 태스크 확인
bash
aws ecs list-tasks \
  --cluster "AWSBatch-RagEnginesDataImportFile-fmkRrfdmVLkkMFEy-17a2ae89-8c1c-3934-a185-ce3d5448cc6d" \
  --region ap-northeast-2


### 2. 태스크 상세 정보 (GPU ID 포함)
bash
aws ecs describe-tasks \
  --cluster "AWSBatch-RagEnginesDataImportFile-fmkRrfdmVLkkMFEy-17a2ae89-8c1c-3934-a185-ce3d5448cc6d" \
  --tasks "arn:aws:ecs:ap-northeast-2:227798966478:task/AWSBatch-RagEnginesDataImportFile-fmkRrfdmVLkkMFEy-17a2ae89-8c1c-3934-a185-ce3d5448cc6d/76877bd5de384238b8c51ff737bc48c2" \
  --region ap-northeast-2


### 3. GPU 사용률 메트릭
bash
aws cloudwatch get-metric-statistics \
  --namespace "AWS/ECS" \
  --metric-name "GPUUtilization" \
  --dimensions Name=ClusterName,Value="AWSBatch-RagEnginesDataImportFile-fmkRrfdmVLkkMFEy-17a2ae89-8c1c-3934-a185-ce3d5448cc6d" Name=TaskId,Value="76877bd5de384238b8c51ff737bc48c2" \
  --start-time "2026-01-03T15:07:00Z" \
  --end-time "2026-01-03T15:17:00Z" \
  --period 60 \
  --statistics Average,Maximum \
  --region ap-northeast-2


### 4. GPU 메모리 사용률
bash
aws cloudwatch get-metric-statistics \
  --namespace "AWS/ECS" \
  --metric-name "GPUMemoryUtilization" \
  --dimensions Name=ClusterName,Value="AWSBatch-RagEnginesDataImportFile-fmkRrfdmVLkkMFEy-17a2ae89-8c1c-3934-a185-ce3d5448cc6d" Name=TaskId,Value="76877bd5de384238b8c51ff737bc48c2" \
  --start-time "2026-01-03T15:07:00Z" \
  --end-time "2026-01-03T15:17:00Z" \
  --period 60 \
  --statistics Average,Maximum \
  --region ap-northeast-2


### 5. 실시간 모니터링 스크립트
bash
# 5분마다 반복 체크
while true; do
  echo "=== $(date) ==="
  aws ecs list-tasks --cluster "AWSBatch-RagEnginesDataImportFile-fmkRrfdmVLkkMFEy-17a2ae89-8c1c-3934-a185-ce3d5448cc6d" --region ap-northeast-2
  sleep 300
done