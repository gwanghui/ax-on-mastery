import re
import os
import uuid
import boto3
import requests
import magic
import genai_core.chunks
import genai_core.documents
import pdfplumber
import io
from typing import List
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from genai_core.parsing.parsers.pdf_loader import CustomPDFLoader
from langchain.docstore.document import Document


PROCESSING_BUCKET_NAME = os.environ["PROCESSING_BUCKET_NAME"]
s3 = boto3.resource("s3")


def crawl_urls(
    workspace: dict,
    document: dict,
    priority_queue: List[dict],
    processed_urls: List[str],
    follow_links: bool,
    limit: int,
    content_types: List[str],
    use_custom_loaders: bool = False
):
    workspace_id = workspace["workspace_id"]
    document_id = document["document_id"]
    batch_size = 20

    idx = 0
    while True:
        # 우선순위 큐가 비어있거나 처리된 URL 수가 제한에 도달하면 While 루프 중단
        if len(priority_queue) == 0 or len(processed_urls) == limit:
            break

        # 우선순위 큐 정렬
        priority_queue = sorted(priority_queue, key=lambda val: val["priority"])
        # 우선순위 큐에서 첫 번째 요소 추출
        current = priority_queue.pop(0)
        current_url = current["url"]
        current_priority = current["priority"]
        # 이미 처리된 URL인 경우 건너뜀
        if current_url in processed_urls:
            continue

        idx += 1
        # 고유 ID 생성
        document_sub_id = str(uuid.uuid4())
        # 처리된 URL 목록에 추가
        processed_urls.append(current_url)
        print(f"Processing url {document_sub_id}: {current_url}")

        try:
            # URL 파싱
            content, local_links, _ = parse_url(current_url, content_types, use_custom_loaders)
        except Exception as e:
            print(e)
            print(f"Failed to parse url: {current_url}")
            continue

        _store_content_on_s3(
            workspace_id,
            document_id,
            document_sub_id,
            current_url,
            content,
        )

        # 콘텐츠를 청크로 분할 후 추가
        chunks = genai_core.chunks.split_content(workspace, document, content)
        genai_core.chunks.store_chunks(
            replace=False,
            workspace=workspace,
            document=document,
            document_sub_id=document_sub_id,
            chunks=chunks,
            chunk_complements=None,
            path=current_url,
        )

        # 링크를 따라가며 처리하는 옵션이 활성화된 경우 링크 추가
        if follow_links:
            # local_links 리스트가 존재하고 처리되지 않은 링크가 있는 경우 우선순위 큐에 추가
            for link in local_links:
                if link not in processed_urls:
                    priority_queue.append(
                        {"url": link, "priority": current_priority + 1}
                    )

        # 20개의 링크 처리 시마다 상태 업데이트 (default batch size)
        if (
            idx == batch_size
            or len(priority_queue) == 0
            or len(processed_urls) == limit
        ):
            # 처리된 서브 문서 수 업데이트
            sub_documents = len(processed_urls)
            genai_core.documents.set_sub_documents(
                workspace_id, document_id, sub_documents
            )
            idx = 0

    return {
        "workspace_id": workspace_id,
        "document_id": document_id,
        "workspace": workspace,
        "document": document,
        "priority_queue": priority_queue,
        "processed_urls": processed_urls,
        "follow_links": follow_links,
        "limit": limit,
    }


def parse_url(url: str, content_types_supported: list, use_custom_loaders: bool = False):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        + "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
    }

    root_url_parse = urlparse(url)
    base_url = f"{root_url_parse.scheme}://{root_url_parse.netloc}"

    # url 호출
    response = requests.get(url, headers=headers, timeout=20)
    # python-magic 라이브러리를 사용하여 Content Type 확인
    content_type = magic.from_buffer(response.content, mime=True)

    links = []

    # 웹 페이지 형식인 경우
    if ("text/html" in content_type) and ("text/html" in content_types_supported):
        # BeautifulSoup 라이브러리를 사용하여 HTML 파싱
        soup = BeautifulSoup(response.content, "html.parser")
        # 텍스트 추출
        content = soup.get_text(separator=" ")
        # 공백 제거
        content = re.sub(r"[ \n]+", " ", content)
        # 링크 추출
        links = [a["href"] for a in soup.find_all("a", href=True)]

    # PDF 파일 형식인 경우
    elif ("application/pdf" in content_type) and (
        "application/pdf" in content_types_supported
    ):
        # PDF 파일 바이트 추출
        pdf_bytes = response.content
        # 바이트 스트림 생성
        pdf_stream = io.BytesIO(pdf_bytes)

        if use_custom_loaders:
            # 커스텀 로더
            documents = []
            loader = CustomPDFLoader("", "")
            print(f"Using custom loader in crawler")
            with pdfplumber.open(pdf_stream) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    # CustomPDFLoader의 _process_page 메서드로 개별 페이지 처리
                    text_content = loader._process_page(page)
                    # Langchain Document 객체 생성 후 리스트에 추가
                    documents.append(Document(
                        page_content=text_content,
                        metadata={
                            "source": f"{url}",
                            "file_type": "pdf",
                            "page": page_num,
                            "total_pages": len(pdf.pages)
                        }
                    ))
                # 텍스트 합치기
                content = "\n".join(doc.page_content for doc in documents)
        else:
            # 기본 로더
            print(f"Using default loader in crawler")
        with pdfplumber.open(pdf_stream) as pdf:
            content = []
            for page in pdf.pages:
                # 텍스트 추출
                if page.extract_text():
                    content.append(page.extract_text())

            # 텍스트 합치기
            content = " ".join(content)
    else:
        raise Exception(f"Unsupported content type {content_type} found at: {url}")

    # 로컬 링크와 외부 링크 분리
    local_links = []
    external_links = []

    for idx in range(len(links)):
        link = links[idx]
        lowercase_link = link.lower().strip()
        # 이메일 링크인 경우 건너뜀
        if lowercase_link.startswith("mailto:"):
            continue

        current = urlparse(link)
        # 로컬 링크인 경우 추가
        if not current.netloc:
            local_links.append(f"{base_url}{link}")
        # 외부 링크인 경우 추가
            if current.netloc == root_url_parse.netloc:
                local_links.append(link)
            else:
                external_links.append(link)

    local_links = list(set(local_links))
    external_links = list(set(external_links))

    return content, local_links, external_links


def _store_content_on_s3(
    workspace_id: str, document_id: str, document_sub_id: str, path: str, content: str
):
    # 링크를 path.txt 파일에 저장
    s3.Object(
        PROCESSING_BUCKET_NAME,
        f"{workspace_id}/{document_id}/{document_sub_id}/path.txt",
    ).put(Body=path)

    # 콘텐츠를 content.txt 파일에 저장
    s3.Object(
        PROCESSING_BUCKET_NAME,
        f"{workspace_id}/{document_id}/{document_sub_id}/content.txt",
    ).put(Body=content)

    print(f"Path stored on S3: {PROCESSING_BUCKET_NAME}/{workspace_id}/{document_id}/{document_sub_id}/path.txt")
    print(f"Content stored on S3: {PROCESSING_BUCKET_NAME}/{workspace_id}/{document_id}/{document_sub_id}/content.txt")
