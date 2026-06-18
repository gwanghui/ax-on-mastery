import pytest
from unittest.mock import Mock, patch, MagicMock, mock_open
import numpy as np

from genai_core.parsing.parsers.pdf_loader import CustomPDFLoader


class TestCustomPDFLoader:
    
    @pytest.fixture
    def loader(self):
        return CustomPDFLoader("test-bucket", "test-key.pdf")
    
    @pytest.fixture
    def mock_s3_response(self):
        mock_response = {}
        mock_body = Mock()
        mock_body.read.return_value = b"fake pdf content"
        mock_response["Body"] = mock_body
        return mock_response
    
    @pytest.fixture
    def mock_image_array(self):
        return np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
    
    def test_init(self):
        loader = CustomPDFLoader("bucket", "key", False)
        assert loader.bucket_name == "bucket"
        assert loader.object_key == "key"
        assert loader.use_image_based_extraction is False
    
    @patch('genai_core.document_parsers.pdf_loader.cv2.cvtColor')
    @patch('genai_core.document_parsers.pdf_loader.cv2.Canny')
    @patch('genai_core.document_parsers.pdf_loader.cv2.calcHist')
    def test_check_image_quality_good(self, mock_hist, mock_canny, mock_cvtcolor, loader, mock_image_array):
        mock_cvtcolor.return_value = np.ones((100, 100), dtype=np.uint8) * 128
        mock_canny.return_value = np.ones((100, 100), dtype=np.uint8) * 255  # High edge density
        
        # Good contrast histogram
        hist = np.zeros((256, 1))
        hist[50:200] = 100  # Wide range distribution
        mock_hist.return_value = hist
        
        suitable, message = loader._check_image_quality(mock_image_array)
        assert suitable is True
        assert "적합합니다" in message
    
    @patch('genai_core.document_parsers.pdf_loader.cv2.cvtColor')
    @patch('genai_core.document_parsers.pdf_loader.cv2.Canny')
    def test_check_image_quality_low_edge_density(self, mock_canny, mock_cvtcolor, loader, mock_image_array):
        mock_cvtcolor.return_value = np.ones((100, 100), dtype=np.uint8) * 128
        mock_canny.return_value = np.zeros((100, 100), dtype=np.uint8)
        
        suitable, message = loader._check_image_quality(mock_image_array)
        assert suitable is False
        assert "충분하지 않습니다" in message
    
    @patch('genai_core.document_parsers.pdf_loader.cv2.cvtColor')
    @patch('genai_core.document_parsers.pdf_loader.cv2.Canny')
    @patch('genai_core.document_parsers.pdf_loader.cv2.calcHist')
    def test_check_image_quality_low_contrast(self, mock_hist, mock_canny, mock_cvtcolor, loader, mock_image_array):
        mock_cvtcolor.return_value = np.ones((100, 100), dtype=np.uint8) * 128
        mock_canny.return_value = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        
        # 낮은 대비 히스토그램 시뮬레이션
        hist = np.zeros((256, 1))
        hist[120:140] = 1000  # 좁은 범위에만 값 집중
        mock_hist.return_value = hist
        
        suitable, message = loader._check_image_quality(mock_image_array)
        assert suitable is False
        assert "대비가 매우 낮습니다" in message
    
    @patch('genai_core.document_parsers.pdf_loader.cv2.cvtColor')
    @patch('genai_core.document_parsers.pdf_loader.cv2.Canny')
    @patch('genai_core.document_parsers.pdf_loader.cv2.getStructuringElement')
    @patch('genai_core.document_parsers.pdf_loader.cv2.dilate')
    @patch('genai_core.document_parsers.pdf_loader.cv2.findContours')
    @patch('genai_core.document_parsers.pdf_loader.cv2.boundingRect')
    def test_extract_boxes(self, mock_bounding_rect, mock_find_contours, mock_dilate, 
                          mock_get_structuring_element, mock_canny, mock_cvtcolor, 
                          loader, mock_image_array):
        mock_cvtcolor.return_value = np.ones((100, 100), dtype=np.uint8)
        mock_canny.return_value = np.ones((100, 100), dtype=np.uint8)
        mock_get_structuring_element.return_value = np.ones((3, 3), dtype=np.uint8)
        mock_dilate.return_value = np.ones((100, 100), dtype=np.uint8)
        
        # 가짜 윤곽선 생성
        mock_contours = [np.array([[10, 10], [20, 10], [20, 20], [10, 20]])]
        mock_find_contours.return_value = (mock_contours, None)
        mock_bounding_rect.return_value = (10, 10, 10, 10)
        
        boxes = loader._extract_boxes(mock_image_array)
        assert boxes == [(10, 10, 20, 20)]
    
    def test_detect_document_type_empty_boxes(self, loader):
        doc_type = loader._detect_document_type([])
        assert doc_type == 1
    
    def test_detect_document_type_single_column(self, loader):
        boxes = [(10, 10, 50, 30), (10, 40, 50, 60)]
        doc_type = loader._detect_document_type(boxes)
        assert doc_type == 1
    
    def test_detect_document_type_multi_column_with_header(self, loader):
        boxes = [
            (0, 0, 100, 8),     # 헤더 (상단 10% 내)
            (5, 20, 35, 80),    # 왼쪽 컬럼 (더 많은 박스)
            (5, 85, 35, 95),    # 왼쪽 컬럼 추가
            (65, 20, 95, 80),   # 오른쪽 컬럼 (더 많은 박스)
            (65, 85, 95, 95)    # 오른쪽 컬럼 추가
        ]
        doc_type = loader._detect_document_type(boxes)
        assert doc_type == 3
    
    def test_sort_boxes_single_column(self, loader):
        boxes = [(10, 40, 50, 60), (10, 10, 50, 30)]
        sorted_boxes = loader._sort_boxes(boxes, 1)
        assert sorted_boxes == [(10, 10, 50, 30), (10, 40, 50, 60)]
    
    def test_sort_boxes_multi_column(self, loader):
        boxes = [
            (0, 0, 100, 5),     # 헤더 (상단 8% 내)
            (60, 20, 100, 40),  # 오른쪽 컬럼 상단
            (0, 20, 40, 40),    # 왼쪽 컬럼 상단
            (0, 95, 100, 100)   # 푸터 (하단 10% 내)
        ]
        sorted_boxes = loader._sort_boxes(boxes, 3)
        expected = [
            (0, 0, 100, 5),     # 헤더
            (0, 20, 40, 40),    # 왼쪽 컬럼
            (60, 20, 100, 40),  # 오른쪽 컬럼
            (0, 95, 100, 100)   # 푸터
        ]
        assert sorted_boxes == expected
    
    def test_sort_boxes_empty(self, loader):
        result = loader._sort_boxes([], 1)
        assert result == []
    
    @patch('genai_core.document_parsers.pdf_loader.CustomPDFLoader._check_image_quality')
    @patch('genai_core.document_parsers.pdf_loader.CustomPDFLoader._extract_boxes')
    @patch('genai_core.document_parsers.pdf_loader.CustomPDFLoader._detect_document_type')
    @patch('genai_core.document_parsers.pdf_loader.CustomPDFLoader._sort_boxes')
    def test_process_page_image_based(self, mock_sort_boxes, mock_detect_doc_type, 
                                     mock_extract_boxes, mock_check_quality, loader):
        mock_page = Mock()
        mock_page.extract_text.return_value = "fallback text"
        
        mock_image = Mock()
        mock_image.original = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        mock_page.to_image.return_value = mock_image
        
        mock_check_quality.return_value = (True, "good quality")
        mock_extract_boxes.return_value = [(10, 10, 50, 30)]
        mock_detect_doc_type.return_value = 1
        mock_sort_boxes.return_value = [(10, 10, 50, 30)]
        
        mock_page.within_bbox.return_value.extract_text.return_value = "extracted text"
        
        result = loader._process_page(mock_page)
        assert result == "extracted text"
    
    def test_process_page_text_based(self, loader):
        loader.use_image_based_extraction = False
        mock_page = Mock()
        mock_page.extract_text.return_value = "simple text"
        
        result = loader._process_page(mock_page)
        assert result == "simple text"
    
    @patch('genai_core.document_parsers.pdf_loader.CustomPDFLoader._check_image_quality')
    def test_process_page_fallback_on_poor_quality(self, mock_check_quality, loader):
        mock_page = Mock()
        mock_page.extract_text.return_value = "fallback text"
        
        mock_image = Mock()
        mock_image.original = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        mock_page.to_image.return_value = mock_image
        
        mock_check_quality.return_value = (False, "poor quality")
        
        result = loader._process_page(mock_page)
        assert result == "fallback text"
    
    def test_process_page_exception_handling(self, loader):
        mock_page = Mock()
        mock_page.extract_text.return_value = "fallback text"
        mock_page.to_image.side_effect = Exception("Image conversion failed")
        
        with patch('builtins.print') as mock_print:
            result = loader._process_page(mock_page)
            assert result == "fallback text"
            mock_print.assert_called_once()
    
    @patch('genai_core.document_parsers.pdf_loader.boto3.client')
    @patch('genai_core.document_parsers.pdf_loader.pdfplumber.open')
    @patch('builtins.open', new_callable=mock_open)
    @patch('genai_core.document_parsers.pdf_loader.CustomPDFLoader._process_page')
    def test_load_success(self, mock_process_page, mock_file_open, mock_pdf_open, 
                         mock_boto3_client, loader, mock_s3_response):
        # S3 클라이언트 모킹
        mock_s3_client = Mock()
        mock_s3_client.get_object.return_value = mock_s3_response
        mock_boto3_client.return_value = mock_s3_client
        
        # PDF 페이지 모킹
        mock_page1 = Mock()
        mock_page2 = Mock()
        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page1, mock_page2]
        mock_pdf.__enter__.return_value = mock_pdf
        mock_pdf.__exit__.return_value = None
        mock_pdf_open.return_value = mock_pdf
        
        # 페이지 처리 결과 모킹
        mock_process_page.side_effect = ["Page 1 content", "Page 2 content"]
        
        # 로더 재초기화 (boto3 클라이언트 모킹 적용)
        loader = CustomPDFLoader("test-bucket", "test-key.pdf")
        
        documents = loader.load()
        
        assert len(documents) == 2
        assert documents[0].page_content == "Page 1 content"
        assert documents[1].page_content == "Page 2 content"
        assert documents[0].metadata["page"] == 1
        assert documents[1].metadata["page"] == 2
        assert documents[0].metadata["total_pages"] == 2
        assert documents[0].metadata["source"] == "s3://test-bucket/test-key.pdf"
        assert documents[0].metadata["file_type"] == "pdf"
    
    @patch('genai_core.document_parsers.pdf_loader.boto3.client')
    def test_load_s3_error(self, mock_boto3_client, loader):
        mock_s3_client = Mock()
        mock_s3_client.get_object.side_effect = Exception("S3 error")
        mock_boto3_client.return_value = mock_s3_client
        
        loader = CustomPDFLoader("test-bucket", "test-key.pdf")
        
        with pytest.raises(Exception, match="S3 error"):
            loader.load()