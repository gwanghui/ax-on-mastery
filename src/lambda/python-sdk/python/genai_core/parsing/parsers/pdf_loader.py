from typing import List, Tuple, Optional
import boto3
import pdfplumber
import numpy as np
import cv2
from langchain.docstore.document import Document

class CustomPDFLoader:
    """PDF 파일을 처리하기 위한 커스텀 로더 클래스"""
    
    def __init__(self, bucket_name: str, object_key: str, use_image_based_extraction: bool = True):
        """
        Args:
            bucket_name (str): S3 버킷 이름
            object_key (str): S3 객체 키
            use_image_based_extraction (bool): 이미지 기반 텍스트 추출 사용 여부
        """
        self.bucket_name = bucket_name
        self.object_key = object_key
        self.use_image_based_extraction = use_image_based_extraction
        self.s3_client = boto3.client("s3")

    def _check_image_quality(self, img_array: np.ndarray) -> Tuple[bool, str]:
        """이미지 품질 검사"""
        h, w = img_array.shape[:2]
        gray = cv2.cvtColor(img_array, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 30, 100)
        
        # 에지 밀도 검사
        edge_density = np.sum(edges > 0) / (h * w)
        if edge_density < 0.01:
            return False, "이미지에 감지 가능한 경계나 내용이 충분하지 않습니다."
        
        # 대비 검사
        hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
        hist_normalized = hist / (h * w)
        non_zero_indices = np.where(hist_normalized > 0.001)[0]
        
        if len(non_zero_indices) > 0:
            contrast_range = non_zero_indices.max() - non_zero_indices.min()
            if contrast_range < 20:
                return False, "이미지 대비가 매우 낮습니다."
        
        return True, "이미지가 경계 상자 검출에 적합합니다."

    def _extract_boxes(self, img_array: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """이미지에서 텍스트 영역의 경계 상자 좌표 추출"""
        gray = cv2.cvtColor(img_array, cv2.COLOR_BGR2GRAY)
        img_binary = cv2.Canny(gray, 50, 200)
        
        # 인접 요소 병합을 위해 모폴로지 사용
        granularity = 20
        kernel_size = max(1, int(min(img_binary.shape) * granularity / 1000))
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_size, kernel_size))
        dilated = cv2.dilate(img_binary, kernel, iterations=1)
        
        # 윤곽선 찾기
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # 바운딩 박스 좌표 추출
        box_coordinates = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            box_coordinates.append((x, y, x+w, y+h))
        
        return box_coordinates

    def _detect_document_type(self, boxes: List[Tuple[int, int, int, int]]) -> int:
        """문서 유형 감지"""
        if not boxes:
            return 1  # 기본값: 단일 컬럼
        
        # 페이지 크기 계산
        x_values = [x for box in boxes for x in (box[0], box[2])]
        y_values = [y for box in boxes for y in (box[1], box[3])]
        
        x_min, x_max = min(x_values), max(x_values)
        y_min, y_max = min(y_values), max(y_values)
        
        page_width = x_max - x_min
        page_height = y_max - y_min
        
        # 박스 중심점 좌표 계산
        box_centers = [(box[0] + box[2]) / 2 for box in boxes]
        
        # X 좌표 히스토그램 생성
        num_bins = 20
        hist, _ = np.histogram(box_centers, bins=num_bins, range=(x_min, x_max))
        
        # 다단 여부 판단
        left_region = hist[:num_bins//3].sum()
        middle_region = hist[num_bins//3:2*num_bins//3].sum()
        right_region = hist[2*num_bins//3:].sum()
        
        is_multi_column = (left_region > middle_region * 1.5 and 
                          right_region > middle_region * 1.5)
        
        if not is_multi_column:
            return 1  # 단일 컬럼
        
        # 다단 레이아웃인 경우, 상단/하단 영역 존재 여부 확인
        header_threshold = y_min + page_height * 0.1
        footer_threshold = y_max - page_height * 0.1
        
        has_header = any(box[1] < header_threshold for box in boxes)
        has_footer = any(box[3] > footer_threshold for box in boxes)
        
        return 3 if has_header or has_footer else 2

    def _sort_boxes(self, boxes: List[Tuple[int, int, int, int]], doc_type: int, tolerance: int = 10) -> List[Tuple[int, int, int, int]]:
        """문서 유형에 따라 경계 상자를 읽기 순서로 정렬"""
        if not boxes:
            return []
        
        if doc_type == 1:  # 단일 컬럼
            return sorted(boxes, key=lambda box: (box[1], box[0]))
        else:  # 다단 레이아웃
            # 페이지 차원 계산
            x_values = [x for box in boxes for x in (box[0], box[2])]
            y_values = [y for box in boxes for y in (box[1], box[3])]
            
            x_min, x_max = min(x_values), max(x_values)
            y_min, y_max = min(y_values), max(y_values)
            
            page_width = x_max - x_min
            page_height = y_max - y_min
            
            # 영역 임계값
            header_threshold = y_min + page_height * 0.08
            footer_threshold = y_max - page_height * 0.1
            
            # 영역별 분류
            header_boxes = []
            main_boxes = []
            footer_boxes = []
            
            for box in boxes:
                if box[3] < header_threshold:
                    header_boxes.append(box)
                elif box[1] > footer_threshold:
                    footer_boxes.append(box)
                else:
                    main_boxes.append(box)
            
            # 본문 영역 칼럼 분리
            column_boundary = x_min + page_width / 2
            left_column = []
            right_column = []
            
            for box in main_boxes:
                box_center = (box[0] + box[2]) / 2
                if box_center < column_boundary:
                    left_column.append(box)
                else:
                    right_column.append(box)
            
            # 각 영역 정렬
            sorted_header = sorted(header_boxes, key=lambda box: (box[1], box[0]))
            sorted_left = sorted(left_column, key=lambda box: (box[1], box[0]))
            sorted_right = sorted(right_column, key=lambda box: (box[1], box[0]))
            sorted_footer = sorted(footer_boxes, key=lambda box: box[0])
            
            return sorted_header + sorted_left + sorted_right + sorted_footer

    def _process_page(self, page) -> str:
        """개별 페이지 처리"""
        try:
            if not self.use_image_based_extraction:
                return page.extract_text() or ""
            
            # 이미지 변환
            image = page.to_image()
            img_array = np.array(image.original)
            
            # 이미지 품질 검사
            suitable, _ = self._check_image_quality(img_array)
            if not suitable:
                return page.extract_text() or ""
            
            # 텍스트 영역 추출 및 정렬
            boxes = self._extract_boxes(img_array)
            doc_type = self._detect_document_type(boxes)
            sorted_boxes = self._sort_boxes(boxes, doc_type)
            
            # 텍스트 추출
            texts = []
            for box in sorted_boxes:
                text = page.within_bbox(box).extract_text()
                if text:
                    texts.append(text)
            
            return "\n".join(texts)
            
        except Exception as e:
            print(f"페이지 처리 중 오류 발생: {str(e)}")
            return page.extract_text() or ""

    def load(self) -> List[Document]:
        """
        S3에서 PDF 파일을 다운로드하고 텍스트를 추출합니다.
        각 페이지를 개별 Document 객체로 반환합니다.
        
        Returns:
            List[Document]: 각 페이지의 텍스트를 포함하는 Document 객체 리스트
        """
        # S3에서 PDF 파일 다운로드
        response = self.s3_client.get_object(
            Bucket=self.bucket_name,
            Key=self.object_key
        )
        
        # 임시 파일로 PDF 저장
        with open("/tmp/temp.pdf", "wb") as f:
            f.write(response["Body"].read())
        
        # PDF 처리
        documents = []
        with pdfplumber.open("/tmp/temp.pdf") as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                text_content = self._process_page(page)
                documents.append(Document(
                    page_content=text_content,
                    metadata={
                        "source": f"s3://{self.bucket_name}/{self.object_key}",
                        "file_type": "pdf",
                        "page": page_num,
                        "total_pages": len(pdf.pages)
                    }
                ))
        
        return documents 