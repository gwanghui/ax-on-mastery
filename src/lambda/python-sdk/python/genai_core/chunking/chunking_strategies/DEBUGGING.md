# 커스텀 청킹 전략 디버깅 가이드
2025년 8월

AWS 콘솔에 대한 접근권한이 필요합니다.

---

1. AWS 콘솔에서 "**Step Functions**" 서비스로 이동합니다.

![Navigate to the Step Functions service from AWS Console.](./images/debugging_1.png)

---

2. State machine 목록에서 "**RagEnginesDataImportFileImport**"를 포함하고 있는 항목을 클릭합니다.

![Select the state machine with the name Rag Engines Data Import File Import.](./images/debugging_2.png)

---

3. Executions 탭에서 실행 목록을 확인합니다.
   기본적으로 최신 실행순으로 표시되니, 가장 위에 있는 항목의 상태를 확인하면 됩니다.
   Failed Status인 경우, 해당 항목을 클릭하여 상세정보로 이동합니다.

![State machine executions tab](./images/debugging_3.png)

---

4. Execution 상세정보 페이지에서 에러 내용을 확인합니다.
   중간의 Graph view를 통해 어느 단계에서 에러가 발생했는지 확인할 수 있습니다.
   "**FileImportJob**"에서 에러가 발생하는 경우가 대부분이며, 이 경우에 자세한 내용은 "**AWS Batch**"에서 확인하여야 합니다.

![State machine execution detail page](./images/debugging_4.png)

---

5. AWS 콘솔에서 "**AWS Batch**" 서비스로 이동합니다.

![Navigate to the AWS Batch service from AWS Console.](./images/debugging_5.png)

---

6. AWS Batch 서비스의 대시보드 페이지가 표시됩니다.
   이 페이지 내 Job queue overview 섹션에서 AWS Batch job queue 목록을 확인할 수 있습니다.
   "**RagEnginesDataImportFileImport**"를 포함하고 있는 항목에서 **Failed에 해당하는 링크를 클릭**합니다.
   **주의!** Job queue 이름을 클릭하는 것이 아니라 Failed 열에 있는 숫자를 클릭하여야 합니다.

![Select the job queue with the name Rag Engines Data Import File from the AWS Batch service dashboard page](./images/debugging_6.png)

---

7. Job 목록이 표시됩니다.
   기본적으로 최신 실행순으로 표시되니, 가장 위에 있는 항목의 상태를 확인하면 됩니다.
   Failed Status인 경우, 해당 항목을 클릭하여 상세정보로 이동합니다.

![Job list in the AWS Batch service](./images/debugging_7.png)

---

8. "**Logging**" 탭에서 청킹 전략 코드가 남긴 로그를 확인할 수 있습니다.

![AWS Batch job logging tab](./images/debugging_8.png)
