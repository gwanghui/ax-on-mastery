2025-09-24 12:14:43 +0000: User: Kubeflow의 KServe에서 LiteLLM을 통해 온프레미스 GPU 장비에서 동작하는 모델을 호출할 수 있는 방법을 알려주세요.
2025-09-24 12:14:43 +0000: Claude 3.5 Sonnet v2: KServe에서 LiteLLM을 사용하여 온프레미스 GPU 모델을 호출하는 방법을 단계별로 설명해드리겠습니다.

1. 먼저 Custom Serving Runtime을 위한 Dockerfile을 생성합니다:

```Dockerfile
FROM python:3.9

RUN pip install "kserve>=0.10.1"
RUN pip install litellm
RUN pip install transformers
RUN pip install torch

COPY model.py .
```

2. Custom Model Server 코드(model.py)를 작성합니다:

```python
import kserve
from typing import Dict
from litellm import completion

class LiteLLMModel(kserve.Model):
    def __init__(self, name: str):
        super().__init__(name)
        self.name = name
        self.ready = True

    def predict(self, request: Dict) -> Dict:
        inputs = request["instances"][0]
        
        # LiteLLM을 통한 로컬 모델 호출
        response = completion(
            model="local_model", # 설정된 모델 이름
            messages=[{"role": "user", "content": inputs}],
            api_base="http://your-local-model-endpoint:port" # 로컬 모델 엔드포인트
        )
        
        return {"predictions": [response.choices[0].message.content]}

if __name__ == "__main__":
    model = LiteLLMModel("litellm-model")
    kserve.ModelServer().start([model])
```

3. InferenceService YAML 파일을 생성합니다:

```yaml
apiVersion: "serving.kserve.io/v1beta1"
kind: "InferenceService"
metadata:
  name: "litellm-service"
spec:
  predictor:
    containers:
      - name: kserve-container
        image: your-registry/litellm-server:v1
        resources:
          limits:
            memory: "2Gi"
            cpu: "1"
```

4. LiteLLM 설정을 위한 ConfigMap을 생성합니다:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: litellm-config
data:
  config.yaml: |
    model_list:
      - model_name: local_model
        litellm_params:
          model_url: "http://your-local-model:8080"
```

5. 실행 단계:

```bash
# Docker 이미지 빌드
docker build -t your-registry/litellm-server:v1 .
docker push your-registry/litellm-server:v1

# ConfigMap 생성
kubectl apply -f litellm-config.yaml

# InferenceService 배포
kubectl apply -f inference-service.yaml
```

6. 모델 호출 예시:

```python
import requests

SERVICE_URL = "http://litellm-service.default.svc.cluster.local/v1/models/litellm-model:predict"

response = requests.post(
    SERVICE_URL,
    json={
        "instances": ["당신의 프롬프트를 여기에 입력하세요"]
    }
)

print(response.json())
```

주요 고려사항:

1. 보안:
- API 키나 인증 정보는 Kubernetes Secrets로 관리
- 네트워크 정책을 통한 접근 제어 설정

2. 리소스 관리:
```yaml
resources:
  limits:
    nvidia.com/gpu: 1
    memory: "8Gi"
    cpu: "2"
  requests:
    memory: "4Gi"
    cpu: "1"
```

3. 스케일링 설정:
```yaml
spec:
  predictor:
    minReplicas: 1
    maxReplicas: 3
    scaleTarget: 70
```

4. 모니터링:
- Prometheus 메트릭 수집
- Grafana 대시보드 구성

5. 로깅:
```python
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LiteLLMModel(kserve.Model):
    def predict(self, request: Dict) -> Dict:
        logger.info(f"Received request: {request}")
        # ... 처리 로직
```

이러한 설정을 통해 KServe에서 LiteLLM을 사용하여 온프레미스 GPU 모델을 안정적으로 서빙할 수 있습니다.
2025-09-24 12:14:43 +0000: User: 위에서 http://your-local-model-endpoint:port 와 ConfigMap의 http://your-local-model:8080가 동일한 것을 지칭하나요?
2025-09-24 12:14:43 +0000: Claude 3.5 Sonnet v2: 네, 맞습니다. 두 URL은 동일한 엔드포인트를 지칭합니다. 코드의 일관성을 위해 다음과 같이 통일하는 것이 좋습니다:

1. ConfigMap에서 설정:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: litellm-config
data:
  config.yaml: |
    model_list:
      - model_name: local_model
        litellm_params:
          model_url: "http://local-model-service:8080"  # 표준화된 서비스 이름과 포트
```

2. Model Server 코드(model.py)에서:
```python
response = completion(
    model="local_model",
    messages=[{"role": "user", "content": inputs}],
    api_base="http://local-model-service:8080"  # ConfigMap과 동일한 URL 사용
)
```

여기서 'local-model-service'는:
1. 같은 Kubernetes 클러스터 내의 다른 Service 이름
2. DNS를 통해 해석 가능한 호스트 이름
3. 실제 모델 서버의 엔드포인트

가 될 수 있습니다.

더 나은 실무 구현을 위해서는 다음과 같이 환경 변수를 통해 설정하는 것을 추천합니다:

```python
import os

MODEL_ENDPOINT = os.getenv('MODEL_ENDPOINT', 'http://local-model-service:8080')

class LiteLLMModel(kserve.Model):
    def predict(self, request: Dict) -> Dict:
        response = completion(
            model="local_model",
            messages=[{"role": "user", "content": inputs}],
            api_base=MODEL_ENDPOINT
        )
```

그리고 Deployment나 InferenceService에서:

```yaml
spec:
  predictor:
    containers:
      - name: kserve-container
        image: your-registry/litellm-server:v1
        env:
          - name: MODEL_ENDPOINT
            valueFrom:
              configMapKeyRef:
                name: litellm-config
                key: model_url
```

이렇게 구성하면 환경에 따라 유연하게 엔드포인트를 변경할 수 있습니다.
2025-09-24 12:14:43 +0000: User: LiteLLM 서버는 실제로 추론을 하는 것이 아닌 추론을 담당하는 엔드포인트로 중계해 주는 역할을 하는 것인가요?
그렇다면 리소스 설정의 gpu가 필요로 하는 부분은 LiteLLM Pod가 아닌 추론을 위한 것이 아닌가요?
2025-09-24 12:14:43 +0000: Claude 3.5 Sonnet v2: 네, 정확히 말씀하셨습니다. LiteLLM은 여러 LLM 서비스에 대한 통합 인터페이스를 제공하는 프록시/중계 역할을 합니다.

따라서 리소스 설정을 다음과 같이 구분해야 합니다:

1. LiteLLM 서버 (프록시 역할):
```yaml
apiVersion: "serving.kserve.io/v1beta1"
kind: "InferenceService"
metadata:
  name: "litellm-service"
spec:
  predictor:
    containers:
      - name: kserve-container
        image: your-registry/litellm-server:v1
        resources:
          limits:
            memory: "1Gi"    # 더 적은 메모리
            cpu: "500m"      # 더 적은 CPU
          requests:
            memory: "512Mi"
            cpu: "250m"
        # GPU 리소스 불필요
```

2. 실제 추론 서버:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inference-server
spec:
  template:
    spec:
      containers:
      - name: model-server
        image: your-registry/model-server:v1
        resources:
          limits:
            nvidia.com/gpu: 1   # GPU 리소스 필요
            memory: "8Gi"       # 더 많은 메모리
            cpu: "2"            # 더 많은 CPU
          requests:
            memory: "4Gi"
            cpu: "1"
```

아키텍처 구성은 다음과 같습니다:

```
Client Request
     ↓
KServe InferenceService (LiteLLM)
     ↓
Actual Model Server (GPU 필요)
```

이러한 구조에서:
1. LiteLLM 서버는 경량의 프록시 역할만 수행
2. 실제 GPU 연산은 별도의 모델 서버에서 수행
3. LiteLLM은 요청을 적절한 모델 서버로 라우팅하고 응답을 클라이언트에게 반환
2025-09-24 12:14:43 +0000: User: 모델 서버에서 추론 코드는 예시도 들어 주세요. 예를 들어 Meta Llama 모델을 가정하면 어떻게 추론 코드를 구성하는지 궁금합니다.
2025-09-24 12:14:43 +0000: User: 모델 서버에서 추론 코드는 예시도 들어 주세요. 예를 들어 Meta Llama 모델을 가정하면 어떻게 추론 코드를 구성하는지 궁금합니다.
2025-09-24 12:14:43 +0000: Claude 3.5 Sonnet v2: Meta Llama 모델을 사용하는 추론 서버 구현 예시를 보여드리겠습니다.

1. 먼저 추론 서버용 Dockerfile:

```Dockerfile
FROM nvidia/cuda:11.8.0-runtime-ubuntu22.04

RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip3 install -r requirements.txt

COPY . .

EXPOSE 8080

CMD ["python3", "model_server.py"]
```

2. requirements.txt:
```text
torch
transformers
accelerate
fastapi
uvicorn
pydantic
```

3. 추론 서버 코드 (model_server.py):
```python
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import uvicorn

class ChatRequest(BaseModel):
    messages: List[dict]
    max_tokens: Optional[int] = 1024
    temperature: Optional[float] = 0.7

class ChatResponse(BaseModel):
    text: str

app = FastAPI()

class LlamaInference:
    def __init__(self):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model_name = "meta-llama/Llama-2-7b-chat-hf"
        
        print(f"Loading model on {self.device}...")
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_name,
            torch_dtype=torch.float16,
            device_map="auto"
        )
        print("Model loaded successfully")

    def generate(self, messages, max_tokens=1024, temperature=0.7):
        # 메시지를 Llama 형식으로 변환
        prompt = ""
        for msg in messages:
            if msg["role"] == "system":
                prompt += f"<s>[INST] <<SYS>>\n{msg['content']}\n<</SYS>>\n\n"
            elif msg["role"] == "user":
                prompt += f"{msg['content']} [/INST]"
            elif msg["role"] == "assistant":
                prompt += f"{msg['content']} </s><s>[INST] "

        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        
        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=max_tokens,
                temperature=temperature,
                do_sample=True,
                pad_token_id=self.tokenizer.eos_token_id
            )
        
        response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
        # 프롬프트 이후의 응답만 추출
        response = response[len(prompt):]
        
        return response.strip()

# 모델 인스턴스 생성
llm = LlamaInference()

@app.post("/v1/chat/completions", response_model=ChatResponse)
async def chat_completion(request: ChatRequest):
    try:
        response = llm.generate(
            messages=request.messages,
            max_tokens=request.max_tokens,
            temperature=request.temperature
        )
        return ChatResponse(text=response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
```

4. Kubernetes Deployment 및 Service:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: llama-inference
spec:
  replicas: 1
  selector:
    matchLabels:
      app: llama-inference
  template:
    metadata:
      labels:
        app: llama-inference
    spec:
      containers:
      - name: llama-inference
        image: your-registry/llama-inference:v1
        ports:
        - containerPort: 8080
        resources:
          limits:
            nvidia.com/gpu: 1
            memory: "32Gi"
            cpu: "8"
          requests:
            memory: "16Gi"
            cpu: "4"
        env:
        - name: HUGGING_FACE_HUB_TOKEN
          valueFrom:
            secretKeyRef:
              name: hf-token
              key: token
---
apiVersion: v1
kind: Service
metadata:
  name: llama-inference
spec:
  selector:
    app: llama-inference
  ports:
  - port: 8080
    targetPort: 8080
  type: ClusterIP
```

5. 사용 예시:
```python
import requests

# LiteLLM을 통한 호출
response = requests.post(
    "http://litellm-service:8080/v1/chat/completions",
    json={
        "messages": [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "What is Python?"}
        ],
        "max_tokens": 1024,
        "temperature": 0.7
    }
)

print(response.json())
```

주요 특징:
1. GPU 가속을 위해 CUDA 기반 이미지 사용
2. 모델은 시작 시 한 번만 로드되어 메모리에 유지
3. 반정밀도(float16)를 사용하여 메모리 사용량 최적화
4. FastAPI를 사용하여 RESTful API 제공
5. 비동기 처리를 통한 성능 최적화

추가 고려사항:
1. 모델 캐싱
2. 배치 처리
3. 로드 밸런싱
4. 헬스 체크
5. 모니터링 메트릭스 추가

이러한 구성으로 Llama 모델을 효율적으로 서빙할 수 있습니다.

---

# `Perplexity` 설명

## Kubeflow의 KServe는 추론 서버 구성을 위한 라이브러리인가요? 그리고 이는 Kubeflow의 Operator와 상호 작용하나요?

Kubeflow의 KServe는 추론 서버를 구성하고 관리하기 위한 라이브러리 겸 프레임워크로서, 주로 Kubernetes 환경에서 머신러닝 모델 서빙(Serving)을 목적으로 사용됩니다[5][4]. KServe를 통해 다양한 ML 프레임워크로 학습한 모델을 API 방식으로 배포하여 확장성과 자동화된 추론 제공이 가능합니다[1][5].

### KServe의 역할과 구조

- KServe는 **모델 서빙(Serving) 컨트롤 플레인 및 데이터 플레인**을 제공하며[4], 주요 컴포넌트로는 Endpoint, Predictor, Transformer, Explainer가 있습니다[5].
- Predictor는 실제 추론을 담당하는 서빙 컨테이너 역할을 하며, Transformer와 Explainer는 입력 전처리·후처리와 결과 설명 기능 등을 제공합니다[5].
- 다양한 모델 런타임(TensorFlow, PyTorch, SKLearn 등)을 지원하고, 모델 자산을 도커 컨테이너 방식으로 패키징해 Kubernetes 위에서 관리합니다[1].

### Kubeflow Operator와의 상호작용

- KServe 자체는 **Kubernetes Operator 패턴**을 따르며, Kubeflow 내부의 다른 Operator들과도 함께 동작합니다[6].
- Kubeflow에서 Notebooks, Pipelines, Training Operators 등과 KServe Operator가 각 리소스(CR: Custom Resource)를 관리하며, InferenceService와 같은 CRD 객체를 통해 추론 서버의 생명주기와 상태를 제어합니다[4][7][6].
- 실제 운영 환경에서는 KServe Operator가 InferenceService 리소스의 생성·수정·삭제 요청을 감시하고, 이에 따라 추론 서버 컨테이너 배포, 자동 확장, 인증(예: Istio), 로그 및 모니터링 제어 등 다양한 작업을 자동으로 처리합니다[4][2].

### 요약

- KServe는 Kubeflow에서 제공하는 **추론 서버 관리 및 배포 라이브러리**(=Model Serving 프레임워크)이며[5][1], Kubernetes 기반 Operator 패턴에 따라 추론 서비스의 상태와 생명주기를 조절합니다[4][6].
- Kubeflow의 여러 Operator들과 상호작용하며, 추론 인프라 구성에 필수적인 역할을 수행합니다[6][4][7].

Kubeflow 환경에서 ML 모델 운영과 추론 자동화를 원한다면 KServe와 Operator들의 역할 및 연동 방식을 이해하는 것이 필수적입니다[4][5][6].

Sources
[1] KServe, Seldon Core, BentoML 비교 - Kubernetes 이야기 https://kmaster.tistory.com/166
[2] 020. [Kubeflow][KServe] 인증문제 해결하기 (Istio-Dex) https://bongjasee.tistory.com/22
[3] [KUBEFLOW] pvc에 있는 모델 inference하기 - Ju Factory https://yujuwon.tistory.com/entry/kubeflow-pvc%EC%97%90-%EC%9E%88%EB%8A%94-%EB%AA%A8%EB%8D%B8-inference%ED%95%98%EA%B8%B0
[4] Serving — 정리하며 배우는 MLOps 1.0.0 문서 https://pseudo-lab.github.io/mlops-docs/Kubeflow/Serving.html
[5] 쿠버네티스 기반의 AI 플랫폼: 쿠브플로우 Kubeflow https://www.samsungsds.com/kr/insights/kubeflow.html
[6] 머신러닝 워크플로우를 위한 kubeflow 설치 및 CR,CRD 분석 https://sogkyc.tistory.com/18
[7] Kubeflow KServe https://www.kubeflow.org/docs/components/kserve/
[8] MLOps 쉽게 구현하는 ML Model Serving A to Z https://2022.openinfradays.kr/media/slides/20221101_MLOps_%E1%84%89%E1%85%B1%E1%86%B8%E1%84%80%E1%85%A6_%E1%84%80%E1%85%AE%E1%84%92%E1%85%A7%E1%86%AB%E1%84%92%E1%85%A1%E1%84%82%E1%85%B3%E1%86%AB_ML_Model_Serving_A_to_Z_v1.3.pdf
[9] Kserve-1.3 - sncap Style - 티스토리 https://sncap.tistory.com/1119

## 다양한 모델 런타임(TensorFlow, PyTorch, SKLearn 등)을 지원하고, 모델 자산을 도커 컨테이너 방식으로 패키징해 Kubernetes 위에서 관리합니다. -> KServe 의존성을 설치하면 자동 설치되는 것인가요?

KServe의 기본 런타임(TensorFlow, PyTorch, SKLearn 등)은 KServe 자체 설치만으로 ‌**자동으로 모두 설치**되지는 않습니다[1][2]. KServe를 설치하면 모델 서빙 컨트롤러와 기본 리소스(CRD 등)가 배포되지만, **각 ML 프레임워크별 ServingRuntime(서빙 런타임) 이미지**는 별도로 관리되거나 추가 설치가 필요할 수 있습니다[1][3].

### KServe 런타임 의존성 관리 방식

- KServe의 Helm 차트 또는 매니페스트에는 공식적으로 제공되는 기본 모델 런타임(TensorFlow, PyTorch, SKLearn 등)용 컨테이너 이미지 레퍼런스가 포함되지만, 실제로 해당 이미지는 모델 호출 시 또는 사용자가 InferenceService 리소스에 지정했을 때 필요에 따라 **Kubernetes가 런타임 이미지를 자동으로 풀링(pulling) 및 배포**합니다[4][3].
- KServe 프레임워크 자체가 예를 들어 `kserve-controller-manager` 등 서버리스 기반 컨트롤러로 구성되고, 사용자가 InferenceService API에서 원하는 프레임워크를 선택하면 해당 모델 런타임 이미지가 자동으로 사용됩니다[4][1].
- 만약 공식 지원 대상이 아닌 커스텀 프레임워크나 특수 환경이 필요하다면, **커스텀 Docker 이미지를 직접 빌드**해서 InferenceService에 지정하는 방식이 권장됩니다[5][6].
- Kubeflow를 통해 KServe를 설치하는 경우, 일부 배포 환경(Kubeflow manifest, 최신 Helm chart)을 이용하면 주요 런타임이 미리 레퍼런스되어 적재적소에 배포되지만, 이는 클러스터 환경 및 네트워크 정책에 따라 실제 컨테이너 다운로드는 런타임 시점에 이루어집니다[2].

### 결론

- KServe 기본 설치만으로 **런타임이 컨트롤러 쪽에 기본적으로 참조되지만, 실제 Docker 이미지 자체가 모두 자동으로 미리 클러스터에 풀링되거나 설치되는 것은 아닙니다**[1][4].
- 설치 후, 사용자가 추론 서비스를 선언하면 KServe가 해당 이미지(런타임)를 자동으로 가져와 Kubernetes에 배포합니다[1][6][4].
- 따라서 종종 모델 프레임워크별 Docker 이미지는 별도 저장소에서 자동으로 다운로드되어 사용된다는 점에 유의해야 합니다[3][1].

특별한 네트워크 정책이나 자체 커스텀 런타임 요구사항이 없다면, KServe 설치 및 InferenceService 생성만으로 대부분의 기본 프레임워크 런타임이 **자동으로 배치**된다고 볼 수 있습니다[1][4][3].KServe를 설치하면 추론 서비스를 위한 핵심 컨트롤러와 리소스(CRD 등)는 자동 배포되지만, TensorFlow, PyTorch, SKLearn 등 각각의 모델 런타임 컨테이너 이미지는 사용자가 InferenceService에 해당 프레임워크를 지정할 때마다 Kubernetes가 외부 저장소에서 자동으로 이미지를 다운로드(pull)해서 배포하는 구조입니다[1][4][3]. 즉, KServe만 설치한다고 해서 모든 런타임 바이너리가 클러스터에 미리 설치되는 것은 아니며, 공식 지원 표준 모델 런타임은 선언만으로 “자동으로 내려받아 사용”하는 방식으로 동작합니다.

추가로, 커스텀 프레임워크를 사용할 경우에는 직접 도커 이미지를 빌드해서 InferenceService에 직접 명시해야 하며, 이때 역시 Kubernetes가 해당 이미지를 지정 저장소에서 자동으로 pull해 실행합니다[5][6].

종합하면, KServe 기본 의존성을 설치하면 관련 프레임워크 런타임 이미지는 별도 설치 없이 필요할 때마다 자동으로 배치됩니다. 다만, 실제 이미지 자체는 인스턴스 생성 또는 서비스 선언 시점에 다운로드·배포된다는 점을 참고해야 합니다[1][4][3].

Sources
[1] KServe 이 보다 더 쉬운 ML Model Serving 은 없다 https://ahnseungkyu.com/302
[2] kserve 사용 및 설정 가이드 https://kyeongseo.tistory.com/entry/kserve-%EC%82%AC%EC%9A%A9-%EB%B0%8F-%EC%84%A4%EC%A0%95-%EA%B0%80%EC%9D%B4%EB%93%9C
[3] [MLOps] 쿠브플로우 KServe 설치 및 알아보기 - Study ML https://seokii.tistory.com/211
[4] [Kubeflow] Kserve로 pytorch 모델 서빙하기 https://yangoos57.github.io/blog/DeepLearning/mlops/kubeflow/Serving_torch_model_using_kserve
[5] KServe Custom Model - Incredible.AI http://incredible.ai/kubernetes/2022/01/01/KServe-Custom-Model/
[6] KServe + Docker + PyTorch로 Model serving 하기 - 개발내발 https://with1015.tistory.com/7
[7] 5.2. KServe 자동 설치 구성 https://docs.redhat.com/ko/documentation/red_hat_openshift_ai_self-managed/2.22/html/installing_and_uninstalling_openshift_ai_self-managed/configuring-automated-installation-of-kserve_component-install
[8] 재미있는 그림으로 살펴보는 케이서브의 ML 모델 서비스 알렉사 ... https://revf.tistory.com/297
[9] 1. LLM 모델 서빙 Endpoint 생성 https://docs.kakaocloud.com/tutorial/machine-learning-ai/llm-endpoint
[10] [MLOPS] 실습 1. GKE-GCE-ISTIO-KSERVE-ArgoCD-Kafka https://velog.io/@paradeigma/MLOPS-%EC%8B%A4%EC%8A%B5-1.-GKE-GCE-ISTIO-KSERVE-ArgoCD-Kafka
[11] [Docker] 멀티 스테이지와 애플리케이션 빌드 - 강해질거임 https://joyerim.tistory.com/93
[12] 5.3. 수동으로 KServe 설치 | OpenShift AI 자체 관리 설치 및 ... https://docs.redhat.com/ko/documentation/red_hat_openshift_ai_self-managed/2.16/html/installing_and_uninstalling_openshift_ai_self-managed/manually-installing-kserve_component-install
[13] [MLOps] 2. KServe-Torchserve 를 위한 TorchServe 사용법 https://cresilience.tistory.com/entry/MLOps-2-KServe-Torchserve-%EB%A5%BC-%EC%9C%84%ED%95%9C-TorchServe-%EC%82%AC%EC%9A%A9%EB%B2%95
[14] KServe, Seldon Core, BentoML 비교 - Kubernetes 이야기 https://kmaster.tistory.com/166
[15] Red Hat OpenShift AI Cloud Service 1 RAG 작업 https://docs.redhat.com/ko/documentation/red_hat_openshift_ai_cloud_service/1/pdf/working_with_rag/Red_Hat_OpenShift_AI_Cloud_Service-1-Working_with_RAG-ko-KR.pdf
[16] MLflow와 KServe를 이용한 모델 배포 가이드 - kyeongseo.oh https://kyeongseo.tistory.com/entry/MLflow%EC%99%80-KServe%EB%A5%BC-%EC%9D%B4%EC%9A%A9%ED%95%9C-%EB%AA%A8%EB%8D%B8-%EB%B0%B0%ED%8F%AC-%EA%B0%80%EC%9D%B4%EB%93%9C
[17] 추론용 커스텀 컨테이너 요구사항 | Vertex AI https://cloud.google.com/vertex-ai/docs/predictions/custom-container-requirements?hl=ko
[18] [MLOps] 3. KServe-Torchserve 드디어 KServe 사용법! https://cresilience.tistory.com/entry/MLOps-3-KServe-Torchserve-%EC%82%AC%EC%9A%A9%EB%B2%95
[19] 국내 클라우드 보안 인증(CSAP)의 Kubernetes 보안 기준 ... https://koreascience.kr/article/JAKO202521164803183.page
[20] MLOps Interview 준비 https://velog.io/@min0731/MLOps-Interview-%EC%A4%80%EB%B9%84

