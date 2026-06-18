import os
import sys

here = os.path.dirname(__file__)
sys.path.append(here + "/../../src/lambda/python-sdk/python")
sys.path.append(here + "/../../src/lambda/model-interfaces/langchain/functions/request-handler")
sys.path.append(here + "/../../src/lambda/chatbot-api/functions/api-handler")

sys.path.append(here + "/../../book/notebooks")

import dotenv
dotenv.load_dotenv()

import json
import boto3
from pydantic import HttpUrl
import genai_core.types
import genai_core.documents
import genai_core.utils.json
import genai_core.websites.crawler
from routes.documents import (
    WebsiteDocumentRequest,
    _is_ip_address,
    _is_hostname_internal
)
from urllib.parse import urlparse

PROCESSING_BUCKET_NAME = os.environ["INPUT_BUCKET_NAME"]

s3_client = boto3.client("s3")

def perform_crawl_website(
    workspace_id: str,
    website_url: str = "https://www.example.com",
    follow_links: bool = True,
    limit: int = 250,
    contents_types: list = ["text/html", "application/pdf"]
):
    ########################################################################
    # Step 1: src/lambda/chatbot-api/functions/api-handler/routes/documents.py
    # 1. 워크스페이스 내 없던 Document라면 새로운 Document 생성 (document_id 채번 = uuid.uuid4()
    #   - 기존의 Document라면 해당 Document 객체 사용
    # 2. _process_document() 함수 호출
    #   - 크롤링할 정보, 예를 들어 웹 사이트 URL, 링크 추적, 최대 문서, 콘텐츠 타입 등을 설정하여 S3의 특정 위치에 JSON으로 저장
    #   - 해당 JSON 파일을 알 수 있도록 아래 환경 변수를 설정하고 웹 사이트 크롤링 Step Function 호출
    #       * WORKSPACE_ID: workspace_id
    #       * DOCUMENT_ID: document_id
    #       * INPUT_BUCKET_NAME: (코드 내에서 설정) PROCESSING_BUCKET_NAME
    #       * INPUT_OBJECT_KEY: (코드 내에서 설정) iteration_object_key
    # 3. Step Function은 마지막으로 웹 사이트 크롤링 AWS Batch 작업 호출
    # 4. AWS Batch 작업은 ECS Fargate 컨테이너 호출
    #   - 컨테이너 엔트리포인트 소스: src/batch-jobs/web-crawler-batch-job/index.py
    ########################################################################

    # website_url로부터 scheme, host 추출
    website_parsed = urlparse(website_url)

    request = WebsiteDocumentRequest(
        workspaceId=workspace_id,
        sitemap=False,
        address=HttpUrl.build(
            scheme=website_parsed.scheme,
            host=website_parsed.hostname,
            path=website_parsed.path,
            query=website_parsed.query
        ),
        followLinks=follow_links,
        limit=limit,
        contentTypes=contents_types
    )

    if _is_ip_address(request.address.host):
        raise genai_core.types.CommonError("URLs containing IPs are not allowed.")
    if _is_hostname_internal(request.address.host):
        raise genai_core.types.CommonError("Invalid URL.")

    path = str(request.address)
    document_sub_type = None
    limit = min(max(request.limit, 1), 10000)

    # 내부적으로 아래 함수는 웹 사이트를 어떻게 크롤할지에 대한 정보를 S3에 JSON 파일로 저장한 후 Step Functions를 호출함
    # 소스 위치: src/lambda/python-sdk/python/genai_core/documents.py, 553줄, _process_document() 함수
    # (2025-03-22) KSH: 선택적으로 Step Functions를 호출하도록 변경 -> 기존 코드에 영향이 없도록 **kwargs에 플래그 값 지정
    # skip_batch_workflow=True or False
    result = genai_core.documents.create_document(
        workspace_id=request.workspaceId,
        document_type="website",
        document_sub_type=document_sub_type,
        path=path,
        crawler_properties={
            "follow_links": request.followLinks,
            "limit": limit,
            "content_types": request.contentTypes,
        },
        skip_website_crawling_workflow=True
    )
    # Document ID 획득
    document_id = result.get("document_id")
    if not document_id:
        raise Exception("document_id를 얻을 수 없습니다.")

    ########################################################################
    # Step 2: 위에서 생성한 Document 정보를 사용하여 웹 크롤링 배치 컨테이너 엔트리포인트 스크립트 직접 호출
    # 컨테이너 엔트리포인 스크립트 소스: src/batch-jobs/web-crawler-batch-job/index.py
    ########################################################################
    # 필요한 환경 변수를 설정해 준다.
    # 이 정보는 실제 AWS 환경에서는 AppSync AWS Lambda (src/lambda/chatbot-api/functions/api-handler/routes/documents.py)
    # -> Step Functions -> AWS Batch -> Amazon ECS Fargate 순으로 전달되지만
    # 우리는 여기서 Step Functions와 AWS Batch를 거칠 필요가 없이 바로 AppSync 람다 함수라 Amazon ECS Fargate의 스크립트를
    # 호출해 주는 것으로 작성한다.
    # 관련 소스: src/lambda/chatbot-api/functions/api-handler/routes/documents.py, L349

    # 우리는 genai_core.documents.create_document() 함수 호출을 통해 필요한 제반 사항은 이미 설정하였음
    # 이러한 정보를 src/batch-jobs/web-crawler-batch-job/index.py의 main() 함수가 사용하도록 호출
    # src/batch-jobs/web-crawler-batch-job/index.py -> src/lambda/python-sdk/python/genai_core/websites/crawler.py 의존성
    # 필요 정보
    #   - workspace_id
    #   - document_id
    #   - 환경 변수 PROCESSING_BUCKET_NAME
    #   - "cralwer_job_id"와 "iteration" -> 아래 object_key를 완성
    #   - object_key: 크롤링 정보를 담고 있는 JSON 파일 경로
    # 아래 환경 변수로 설정
    #   - PROCESSING_BUCKET_NAME = os.environ["INPUT_BUCKET_NAME"]
    #   - WORKSPACE_ID = os.environ["WORKSPACE_ID"]
    #   - DOCUMENT_ID = os.environ["DOCUMENT_ID"]
    #   - OBJECT_KEY = os.environ["INPUT_OBJECT_KEY"]
    processing_bucket_name = os.environ.get("PROCESSING_BUCKET_NAME")
    if not processing_bucket_name:
        raise Exception("환경 변수 PROCESSING_BUCKET_NAME를 설정해 주세요.")

    crawler_job_id = result.get("crawler_job_id")
    if not crawler_job_id:
        raise Exception("crawler_job_id를 얻을 수 없습니다.")

    iteration = result.get("iteration", 1)

    object_key = (
        f"{workspace_id}/{document_id}/crawler/{crawler_job_id}/{iteration}.json"
    )

    # src/batch-jobs/web-crawler-batch-job/index.py 파일 추종
    response = s3_client.get_object(Bucket=processing_bucket_name, Key=object_key)
    file_content = response["Body"].read().decode("utf-8")
    data = json.loads(file_content)
    print(data)

    workspace = data["workspace"]
    document = data["document"]
    priority_queue = data["priority_queue"]
    processed_urls = data["processed_urls"]
    follow_links = data["follow_links"]
    limit = data["limit"]
    content_types = data["content_types"]

    return genai_core.websites.crawler.crawl_urls(
        workspace=workspace,
        document=document,
        priority_queue=priority_queue,
        processed_urls=processed_urls,
        follow_links=follow_links,
        limit=limit,
        content_types=content_types,
        use_custom_loaders=workspace.get("use_custom_loaders", False)
    )

if __name__ == "__main__":
    perform_crawl_website(
        workspace_id="dc51d520-b5fd-4ea2-a1a7-83d63974eb84",
        # website_url="https://spot.wooribank.com/pot/Dream?withyou=CQFNT0034",
        # octet-stream 형태 pdf url
        website_url="https://spot.wooribank.com/pot/pib/dream/termsGuide/download.jsp?PLM_BIZ_DSCD=01&PLM_ANX_SAVE_FILE_NM=PLM_P010002556_DF003_20250325101355000350.pdf&PLM_PDCD=P010002556&PLM_PAPS_CD=DF003&PLM_BIZ_DSCD=01&VIEW_SUM=6&VIEW_SUM=6&PLM_ATFL_NM=%E3%80%8CCJ%20PAY%20%EC%9A%B0%EB%A6%AC%20%ED%86%B5%EC%9E%A5%E3%80%8D%20%ED%8A%B9%EC%95%BD",
        follow_links=True,
        limit=10,
        contents_types=["text/html", "application/pdf"]
    )
