**CloudWatch Logs Insights**    
region: ap-northeast-2    
log-group-names: /aws/batch/job    
data-sources:     
facets:     
start-time: 2026-01-03T15:07:25.232Z    
end-time: 2026-01-03T15:40:39.086Z    
query-string:
  ```
  fields @timestamp, @message
| filter @logStream = 'RagEnginesDataImportFile-pEloicgvxNiBjonJ/default/76877bd5de384238b8c51ff737bc48c2'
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
| 2026-01-03 15:14:59.667 | ============================================================ |
| 2026-01-03 15:14:59.667 | GPU Availability Check |
| 2026-01-03 15:14:59.667 | ============================================================ |
| 2026-01-03 15:14:59.707 | ✅ NVIDIA GPU detected: |
| 2026-01-03 15:14:59.707 | 0, NVIDIA A10G, 550.163.01, 23028 MiB |
| 2026-01-03 15:15:00.255 | ✅ PyTorch CUDA available: True |
| 2026-01-03 15:15:00.255 | CUDA version: 12.4 |
| 2026-01-03 15:15:00.267 | GPU count: 1 |
| 2026-01-03 15:15:00.276 | GPU 0: NVIDIA A10G |
| 2026-01-03 15:15:00.276 | ⚠️  TensorFlow not installed |
| 2026-01-03 15:15:00.276 | ============================================================ |
| 2026-01-03 15:15:00.276 | Starting file converter batch job... |
| 2026-01-03 15:15:00.276 | Workspace ID: 7e25bee7-dd4e-4e11-bd74-d11891fd1b68 |
| 2026-01-03 15:15:00.276 | Document ID: 711bff78-b476-4d2c-9330-d9fb0ec732b4 |
| 2026-01-03 15:15:00.276 | Input bucket name: axonmasterystack-ragenginesdataimportuploadbuck-yemu12div0bp |
| 2026-01-03 15:15:00.276 | Input object key: 7e25bee7-dd4e-4e11-bd74-d11891fd1b68&#x2f;wooricard-quarterly-report-2024-11-14.pdf |
| 2026-01-03 15:15:00.276 | Output bucket name: axonmasterystack-ragenginesdataimportprocessing-z7jzkgt8uedp |
| 2026-01-03 15:15:00.276 | Output object key: 7e25bee7-dd4e-4e11-bd74-d11891fd1b68&#x2f;711bff78-b476-4d2c-9330-d9fb0ec732b4&#x2f;content.txt |
| 2026-01-03 15:15:00.374 | 📌 Parsing strategy: ragx |
| 2026-01-03 15:15:00.886 | INFO: RAGAnything initialized with config: |
| 2026-01-03 15:15:00.886 | INFO:   Working directory: &#x2f;tmp&#x2f;tmptroh5fqb&#x2f;rag_storage |
| 2026-01-03 15:15:00.886 | INFO:   Parser: mineru |
| 2026-01-03 15:15:00.886 | INFO:   Parse method: ocr |
| 2026-01-03 15:15:00.886 | INFO:   Multimodal processing - Image: True, Table: True, Equation: True |
| 2026-01-03 15:15:00.886 | INFO:   Max concurrent files: 1 |
| 2026-01-03 15:15:00.886 | INFO: Starting document parsing: &#x2f;tmp&#x2f;tmptroh5fqb&#x2f;7e25bee7-dd4e-4e11-bd74-d11891fd1b68&#x2f;wooricard-quarterly-report-2024-11-14.pdf |
| 2026-01-03 15:15:00.886 | INFO: Using mineru parser with method: ocr |
| 2026-01-03 15:15:00.886 | INFO: Detected PDF file, using parser for PDF... |
| 2026-01-03 15:15:05.092 | WARNING:root:[MinerU] 2026-01-03 15:15:05.026 &#124; WARNING  #124; mineru.backend.vlm.predictor:&lt;module&gt;:35 - sglang is not installed. If you are not using sglang, you can ignore this warning. |
| 2026-01-03 15:20:03.141 | INFO: Parsing &#x2f;tmp&#x2f;tmptroh5fqb&#x2f;7e25bee7-dd4e-4e11-bd74-d11891fd1b68&#x2f;wooricard-quarterly-report-2024-11-14.pdf complete! Extracted 1404 content blocks |
| 2026-01-03 15:20:03.143 | INFO: |
| 2026-01-03 15:20:03.143 | Content Information: |
| 2026-01-03 15:20:03.143 | INFO: * Total blocks in content_list: 1404 |
| 2026-01-03 15:20:03.144 | INFO: * Content block types: |
| 2026-01-03 15:20:03.144 | INFO:   - text: 1001 |
| 2026-01-03 15:20:03.144 | INFO:   - table: 403 |
| 2026-01-03 15:20:06.680 | INFO: [] Created new empty graph file: &#x2f;tmp&#x2f;tmptroh5fqb&#x2f;graph_chunk_entity_relation.graphml |
| 2026-01-03 15:20:06.681 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:06.687 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:06.692 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:06.701 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:06.709 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:12.523 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:16.683 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:17.247 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:17.498 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:19.753 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:24.386 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:26.473 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:27.190 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:27.324 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:27.941 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:31.867 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:32.767 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:34.727 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:35.055 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:35.510 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:40.738 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:41.405 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:41.478 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:41.931 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:45.128 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:51.320 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:53.261 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:53.981 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:54.137 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:54.511 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:20:57.242 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:00.105 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:01.205 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:04.750 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:04.877 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:05.493 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:10.049 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:12.861 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:14.018 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:16.293 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:16.428 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:18.330 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:20.707 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:21.302 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:25.455 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:27.407 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:28.416 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:29.804 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:32.096 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:32.169 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:39.249 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:40.293 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:41.745 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:42.424 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:43.032 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:51.384 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:51.399 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:52.498 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:52.666 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:53.548 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:58.387 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:59.187 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:59.482 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:21:59.618 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:00.070 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:05.627 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:06.158 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:06.232 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:07.142 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:07.516 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:13.236 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:13.488 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:14.530 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:15.278 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:21.458 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:22.356 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:26.508 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:29.180 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:31.876 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:31.998 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:32.802 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:34.127 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:35.623 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:37.905 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:38.731 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:40.860 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:41.938 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:42.570 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:45.487 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:45.886 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:48.517 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:49.279 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:51.604 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:53.483 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:53.494 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:56.306 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:56.929 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:22:59.697 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:01.621 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:03.652 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:03.848 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:04.460 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:07.235 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:10.345 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:10.623 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:11.757 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:14.168 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:15.797 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:18.413 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:18.701 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:22.126 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:23.388 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:24.257 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:25.014 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:27.351 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:29.467 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:31.660 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:31.919 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:33.234 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:36.680 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:38.071 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:39.642 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:40.211 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:41.415 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:46.704 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:47.183 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:47.910 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:48.318 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:49.584 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:52.616 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:53.047 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:56.002 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:56.703 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:23:59.964 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:00.148 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:04.146 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:05.111 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:07.681 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:08.061 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:09.480 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:13.984 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:14.113 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:14.534 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:14.755 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:16.449 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:19.455 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:21.210 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:21.301 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:22.539 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:24.346 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:28.172 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:28.932 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:29.303 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:32.158 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:33.329 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:35.401 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:36.248 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:39.039 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:39.231 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:45.609 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:45.839 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:46.753 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:46.808 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:48.132 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:54.106 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:54.889 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:55.938 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:56.058 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:24:58.046 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:00.704 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:03.069 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:04.777 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:06.034 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:07.775 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:08.694 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:11.897 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:16.811 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:17.131 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:17.925 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:17.981 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:22.065 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:23.920 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:24.104 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:24.496 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:26.850 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:28.769 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:30.070 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:31.915 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:32.057 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:36.814 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:36.977 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:39.680 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:44.858 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:47.114 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:49.447 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:50.143 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:54.131 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:58.982 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:59.079 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:25:59.703 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:01.858 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:07.240 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:09.638 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:09.692 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:10.558 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:13.150 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:17.904 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:18.795 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:19.663 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:20.422 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:22.150 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:24.727 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:27.638 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:28.227 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:30.038 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:31.321 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:33.951 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:34.139 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:35.600 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:37.613 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:40.546 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:40.652 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:41.134 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:41.382 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:48.116 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:53.890 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:53.937 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:55.047 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:55.481 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:26:57.110 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:01.179 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:01.222 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:02.914 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:03.917 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:04.245 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:08.474 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:10.048 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:12.386 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:13.254 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:14.319 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:18.166 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:18.190 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:20.312 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:21.876 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:22.049 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:24.114 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:25.798 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:28.122 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:28.892 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:30.951 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:31.945 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:33.534 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:35.779 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:36.963 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:37.374 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:39.432 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:41.528 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:44.338 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:44.753 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:44.878 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:46.232 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:48.053 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:51.962 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:53.345 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:53.602 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:55.841 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:56.849 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:27:58.200 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:03.634 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:04.486 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:04.537 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:05.712 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:07.747 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:12.238 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:12.326 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:13.262 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:13.531 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:15.445 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:18.566 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:19.840 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:21.327 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:21.755 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:22.319 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:25.261 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:26.171 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:29.486 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:29.781 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:30.858 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:31.940 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:36.590 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:38.860 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:40.010 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:40.390 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:44.221 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:46.458 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:46.715 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:47.540 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:49.672 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:50.000 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:52.886 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:53.180 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:55.126 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:58.898 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:59.244 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:28:59.959 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:02.111 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:02.195 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:07.333 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:07.750 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:07.997 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:08.608 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:12.747 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:14.330 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:18.278 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:19.495 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:20.483 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:21.521 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:23.405 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:28.060 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:28.077 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:31.519 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:31.781 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:32.975 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:34.810 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:35.543 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:39.731 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:41.204 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:42.595 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:43.369 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:44.633 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:51.415 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:53.678 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:54.691 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:54.722 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:29:55.001 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:00.996 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:01.750 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:01.986 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:04.442 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:06.046 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:06.812 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:09.407 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:13.681 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:15.070 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:18.589 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:20.593 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:22.761 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:23.454 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:24.277 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:27.109 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:30.353 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:30.496 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:30.700 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:31.975 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:34.692 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:37.754 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:38.861 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:40.196 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:41.093 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:44.504 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:46.231 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:46.908 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:50.958 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:52.583 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:54.463 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:56.894 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:30:59.913 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:00.947 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:01.405 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:04.187 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:07.661 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:08.010 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:08.959 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:11.749 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:11.867 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:17.647 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:17.704 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:18.262 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:21.381 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:22.241 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:24.402 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:24.733 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:25.608 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:32.874 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:33.804 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:34.241 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:34.458 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:34.532 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:38.999 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:40.037 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:41.445 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:43.720 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:43.850 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:48.524 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:49.994 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:50.635 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:52.486 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:54.512 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:55.951 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:56.409 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:57.001 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:31:59.866 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:32:01.403 | INFO:genai_core.chunking.chunkers.ragx_bedrock:💬 llm_model_func() completed! |
| 2026-01-03 15:38:45.790 | {&quot;level&quot;:&quot;INFO&quot;,&quot;location&quot;:&quot;set_document_vectors:167&quot;,&quot;message&quot;:&quot;Response for set_document_vectors: workspace_id=7e25bee7-dd4e-4e11-bd74-d11891fd1b68, document_id=711bff78-b476-4d2c-9330-d9fb0ec732b4, vectors=645, replace=True, response={&#x27;ResponseMetadata&#x27;: {&#x27;RequestId&#x27;: &#x27;NPH6NR82C1KR5AE7NMF39BNG5FVV4KQNSO5AEMVJF66Q9ASUAAJG&#x27;, &#x27;HTTPStatusCode&#x27;: 200, &#x27;HTTPHeaders&#x27;: {&#x27;server&#x27;: &#x27;Server&#x27;, &#x27;date&#x27;: &#x27;Sat, 03 Jan 2026 15:38:45 GMT&#x27;, &#x27;content-type&#x27;: &#x27;application&#x2f;x-amz-json-1.0&#x27;, &#x27;content-length&#x27;: &#x27;2&#x27;, &#x27;connection&#x27;: &#x27;keep-alive&#x27;, &#x27;x-amzn-requestid&#x27;: &#x27;NPH6NR82C1KR5AE7NMF39BNG5FVV4KQNSO5AEMVJF66Q9ASUAAJG&#x27;, &#x27;x-amz-crc32&#x27;: &#x27;2745614147&#x27;}, &#x27;RetryAttempts&#x27;: 0}}&quot;,&quot;timestamp&quot;:&quot;2026-01-03 15:38:45,789+0000&quot;,&quot;service&quot;:&quot;genai_core.documents&quot;} |
| 2026-01-03 15:38:45.790 | INFO:genai_core.documents:Response for set_document_vectors: workspace_id=7e25bee7-dd4e-4e11-bd74-d11891fd1b68, document_id=711bff78-b476-4d2c-9330-d9fb0ec732b4, vectors=645, replace=True, response={&#x27;ResponseMetadata&#x27;: {&#x27;RequestId&#x27;: &#x27;NPH6NR82C1KR5AE7NMF39BNG5FVV4KQNSO5AEMVJF66Q9ASUAAJG&#x27;, &#x27;HTTPStatusCode&#x27;: 200, &#x27;HTTPHeaders&#x27;: {&#x27;server&#x27;: &#x27;Server&#x27;, &#x27;date&#x27;: &#x27;Sat, 03 Jan 2026 15:38:45 GMT&#x27;, &#x27;content-type&#x27;: &#x27;application&#x2f;x-amz-json-1.0&#x27;, &#x27;content-length&#x27;: &#x27;2&#x27;, &#x27;connection&#x27;: &#x27;keep-alive&#x27;, &#x27;x-amzn-requestid&#x27;: &#x27;NPH6NR82C1KR5AE7NMF39BNG5FVV4KQNSO5AEMVJF66Q9ASUAAJG&#x27;, &#x27;x-amz-crc32&#x27;: &#x27;2745614147&#x27;}, &#x27;RetryAttempts&#x27;: 0}} |
| 2026-01-03 15:38:45.801 | ============================================================ |
| 2026-01-03 15:38:45.801 | ✅ File import batch job completed successfully |
| 2026-01-03 15:38:45.801 | ============================================================ |
| 2026-01-03 15:38:45.802 | Exiting with code: 0 |
---