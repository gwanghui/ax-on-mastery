**CloudWatch Logs Insights**    
region: ap-northeast-2    
log-group-names: /aws/batch/job    
data-sources:     
facets:     
start-time: -10800s    
end-time: 0s    
query-string:
  ```
  fields @timestamp, @message
| filter @logStream = 'RagEnginesDataImportFile-Fd9CJ2CxGlstrDZG/default/0c10eaf32bb94adf9dcb3ec0391cd0f9'
| sort @timestamp asc
  ```
---

* GPU 사용 우리카드 분기 보고서 파싱 결과 (총 232 페이지)

소요 시간: 23분 46초 (1,426초)
시작 시각 (UTC): 2026-01-03 15:14:59
종료 시각 (UTC): 2026-01-03 15:38:45

* CPU 사용 우리카드 분기 보고서 파싱 결과 (총 232 페이지) 

소요 시간: 1시간 5분 37초 (3,937초) => GPU 사용할 때에 비해 약 2.76배 더 걸림
시작 시각 (UTC): 2026-01-03 16:56:05
종료 시각 (UTC): 2026-01-03 18:01:42

---
| @timestamp | @message |
| --- | --- |
| 2026-01-03 16:56:05.224 | ============================================================ |
| 2026-01-03 16:56:05.224 | GPU Availability Check |
| 2026-01-03 16:56:05.224 | ============================================================ |
| 2026-01-03 16:56:05.225 | ❌ nvidia-smi check failed: FileNotFoundError |
| 2026-01-03 16:56:05.225 | ❌ PyTorch CUDA available: False |
| 2026-01-03 16:56:05.225 | ⚠️  TensorFlow not installed |
| 2026-01-03 16:56:05.225 | ============================================================ |
| 2026-01-03 16:56:05.225 | Starting file converter batch job... |
| 2026-01-03 16:56:05.225 | Workspace ID: a3398d45-0daf-43ee-b0cb-247a27bf59ff |
| 2026-01-03 16:56:05.225 | Document ID: b7f6c79b-8ad2-420a-a1c8-5d7132971d5a |
| 2026-01-03 16:56:05.225 | Input bucket name: axonmasterystack-ragenginesdataimportuploadbuck-yemu12div0bp |
| 2026-01-03 16:56:05.225 | Input object key: a3398d45-0daf-43ee-b0cb-247a27bf59ff&#x2f;wooricard-quarterly-report-2024-11-14.pdf |
| 2026-01-03 16:56:05.225 | Output bucket name: axonmasterystack-ragenginesdataimportprocessing-z7jzkgt8uedp |
| 2026-01-03 16:56:05.225 | Output object key: a3398d45-0daf-43ee-b0cb-247a27bf59ff&#x2f;b7f6c79b-8ad2-420a-a1c8-5d7132971d5a&#x2f;content.txt |
| 2026-01-03 16:56:05.321 | 📌 Parsing strategy: ragx |
| 2026-01-03 16:56:05.849 | INFO: RAGAnything initialized with config: |
| 2026-01-03 16:56:05.849 | INFO:   Working directory: &#x2f;tmp&#x2f;tmp9gqrmwjb&#x2f;rag_storage |
| 2026-01-03 16:56:05.849 | INFO:   Parser: mineru |
| 2026-01-03 16:56:05.849 | INFO:   Parse method: ocr |
| 2026-01-03 16:56:05.849 | INFO:   Multimodal processing - Image: True, Table: True, Equation: True |
| 2026-01-03 16:56:05.849 | INFO:   Max concurrent files: 1 |
| 2026-01-03 16:56:05.849 | INFO: Starting document parsing: &#x2f;tmp&#x2f;tmp9gqrmwjb&#x2f;a3398d45-0daf-43ee-b0cb-247a27bf59ff&#x2f;wooricard-quarterly-report-2024-11-14.pdf |
| 2026-01-03 16:56:05.850 | INFO: Using mineru parser with method: ocr |
| 2026-01-03 16:56:05.850 | INFO: Detected PDF file, using parser for PDF... |
| 2026-01-03 16:56:10.754 | WARNING:root:[MinerU] 2026-01-03 16:56:10.751 &#124; WARNING  #124; mineru.backend.vlm.predictor:&lt;module&gt;:35 - sglang is not installed. If you are not using sglang, you can ignore this warning. |
| 2026-01-03 17:42:46.206 | INFO: Parsing &#x2f;tmp&#x2f;tmp9gqrmwjb&#x2f;a3398d45-0daf-43ee-b0cb-247a27bf59ff&#x2f;wooricard-quarterly-report-2024-11-14.pdf complete! Extracted 1404 content blocks |
| 2026-01-03 17:42:46.209 | INFO: |
| 2026-01-03 17:42:46.209 | Content Information: |
| 2026-01-03 17:42:46.209 | INFO: * Total blocks in content_list: 1404 |
| 2026-01-03 17:42:46.209 | INFO: * Content block types: |
| 2026-01-03 17:42:46.209 | INFO:   - text: 1001 |
| 2026-01-03 17:42:46.209 | INFO:   - table: 403 |
| 2026-01-03 17:42:49.957 | INFO: [] Created new empty graph file: &#x2f;tmp&#x2f;tmp9gqrmwjb&#x2f;graph_chunk_entity_relation.graphml |
| 2026-01-03 17:42:49.959 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:42:49.965 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:42:49.972 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:42:49.980 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:42:49.988 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:42:57.031 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:42:58.381 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:42:59.341 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:01.478 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:02.787 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:07.165 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:08.975 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:11.573 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:12.174 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:12.517 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:15.143 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:16.170 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:18.396 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:18.757 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:20.041 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:25.657 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:25.865 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:26.136 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:26.220 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:29.714 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:34.556 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:36.517 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:36.651 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:36.883 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:40.169 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:43.028 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:45.576 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:46.062 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:46.741 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:50.921 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:51.745 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:52.629 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:43:58.477 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:00.147 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:00.232 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:04.850 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:05.026 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:05.843 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:08.306 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:09.911 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:14.651 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:15.824 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:17.132 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:17.897 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:20.237 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:25.704 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:26.696 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:27.099 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:28.238 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:33.044 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:35.870 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:36.576 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:37.043 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:37.086 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:41.883 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:43.642 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:43.843 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:43.937 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:44.414 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:50.603 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:50.725 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:51.446 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:51.645 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:51.933 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:57.777 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:58.377 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:44:58.496 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:00.057 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:01.082 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:08.118 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:10.019 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:10.690 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:12.822 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:15.177 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:15.410 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:17.934 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:18.903 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:19.897 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:20.901 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:23.464 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:25.098 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:26.506 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:26.962 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:27.322 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:30.502 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:31.370 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:33.070 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:35.083 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:35.259 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:37.428 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:38.422 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:39.653 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:43.806 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:44.373 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:45.048 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:46.159 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:46.543 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:52.290 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:52.414 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:52.662 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:54.350 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:55.013 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:45:59.315 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:01.407 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:01.486 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:02.099 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:03.215 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:08.266 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:09.250 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:09.440 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:10.121 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:10.769 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:16.344 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:16.794 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:18.127 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:18.614 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:18.733 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:22.639 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:23.982 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:25.128 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:27.908 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:28.478 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:29.563 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:32.061 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:32.501 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:34.104 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:37.014 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:37.026 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:38.570 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:41.256 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:45.450 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:46.629 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:46.964 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:47.012 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:50.554 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:54.353 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:55.513 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:55.979 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:57.672 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:46:59.651 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:00.937 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:01.840 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:05.002 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:06.329 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:07.877 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:08.396 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:09.270 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:14.518 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:15.680 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:16.100 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:18.044 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:18.119 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:20.552 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:22.709 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:25.928 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:27.724 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:28.028 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:29.292 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:33.123 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:35.176 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:35.227 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:37.574 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:38.584 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:41.897 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:43.259 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:44.385 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:45.299 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:48.249 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:50.142 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:52.366 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:56.051 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:57.208 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:47:57.505 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:00.493 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:03.188 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:04.923 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:06.085 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:06.407 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:07.113 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:09.837 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:09.864 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:11.008 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:15.018 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:15.235 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:17.984 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:18.328 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:21.948 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:24.512 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:27.598 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:28.675 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:30.166 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:30.762 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:36.306 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:37.730 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:38.315 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:38.692 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:41.529 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:46.091 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:47.552 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:47.734 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:50.461 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:52.463 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:54.387 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:54.663 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:56.514 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:57.229 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:48:59.707 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:03.125 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:04.748 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:05.133 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:05.208 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:08.425 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:11.360 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:11.652 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:11.811 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:15.080 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:16.507 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:17.011 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:18.650 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:19.257 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:25.889 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:26.574 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:27.922 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:29.424 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:33.771 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:34.075 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:34.831 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:35.797 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:36.081 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:40.673 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:42.679 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:43.054 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:44.819 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:45.603 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:50.775 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:50.804 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:51.071 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:52.537 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:53.625 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:57.999 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:59.005 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:59.307 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:49:59.737 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:04.300 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:04.541 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:06.064 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:09.390 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:11.004 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:11.577 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:13.287 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:14.243 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:17.889 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:20.498 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:20.796 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:22.897 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:23.564 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:26.501 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:29.344 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:29.525 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:30.380 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:30.636 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:34.973 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:38.010 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:38.272 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:38.472 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:39.050 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:40.989 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:44.177 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:45.951 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:46.708 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:49.613 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:50.129 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:51.213 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:55.707 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:56.706 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:57.257 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:58.200 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:50:58.594 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:01.580 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:02.853 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:06.016 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:06.065 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:06.968 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:08.302 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:12.616 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:15.208 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:15.570 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:16.353 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:18.237 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:22.391 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:23.321 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:23.641 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:25.433 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:26.338 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:30.737 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:30.899 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:31.185 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:33.597 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:33.642 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:38.730 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:38.846 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:40.587 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:43.280 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:43.602 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:45.313 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:47.115 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:47.904 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:50.769 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:55.093 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:55.232 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:55.564 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:51:56.060 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:00.628 | WARNING: Using regex fallback for JSON parsing |
| 2026-01-03 17:52:00.629 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:02.986 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:05.710 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:06.435 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:06.621 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:08.779 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:09.467 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:12.697 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:14.130 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:15.325 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:17.301 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:18.855 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:19.394 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:24.383 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:24.472 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:27.985 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:28.993 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:32.722 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:32.742 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:33.092 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:35.223 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:37.880 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:38.999 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:39.628 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:40.866 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:49.084 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:50.136 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:50.279 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:52.314 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:52.698 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:56.963 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:58.431 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:59.041 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:52:59.248 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:00.028 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:05.723 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:06.334 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:07.055 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:07.288 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:08.510 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:12.016 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:13.749 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:13.833 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:17.803 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:20.843 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:21.453 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:26.116 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:27.195 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:28.224 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:29.597 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:33.173 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:33.667 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:35.835 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:37.352 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:37.656 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:40.593 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:43.152 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:43.614 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:47.795 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:49.722 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:50.789 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:51.003 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:53.549 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:54.984 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:57.676 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:53:59.728 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:01.746 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:05.364 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:05.903 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:07.509 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:07.749 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:08.079 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:11.172 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:13.924 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:16.151 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:18.351 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:20.243 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:20.420 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:23.009 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:25.586 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:26.484 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:27.408 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:28.871 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:30.087 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:33.686 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 17:54:33.768 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
---