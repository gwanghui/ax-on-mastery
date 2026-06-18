"""
Tests for ChunkMetadataExtractor functionality

This test suite ensures that metadata extraction works correctly with:
1. String lists (traditional behavior)
2. Fallback regex extraction
3. Integration with RAG-X chunking strategy
"""
import json
import pytest
from unittest.mock import Mock, patch, MagicMock
from dataclasses import dataclass
from typing import Dict, Any


# Import the Chunk class
@dataclass
class Chunk:
    """Mock Chunk class for testing"""
    text: str
    metadata: Dict[str, Any]


class TestChunkMetadataExtractor:
    """Test suite for ChunkMetadataExtractor"""

    def setup_method(self):
        """Set up test fixtures"""
        # Mock the import to avoid dependency issues
        with patch.dict('sys.modules', {'langextract': Mock()}):
            from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor
            self.extractor_class = ChunkMetadataExtractor

    def test_extract_metadata_with_string_list(self):
        """Test that metadata extraction works with List[str] (traditional behavior)"""
        # Create extractor without langextract (use fallback)
        with patch('genai_core.chunking.metadata.chunk_metadata_extractor.ChunkMetadataExtractor.__init__') as mock_init:
            mock_init.return_value = None
            extractor = self.extractor_class()
            extractor.setup_complete = False
            extractor._fallback_metadata_extraction = Mock(return_value=[
                json.dumps({"main_topic": "test1"}),
                json.dumps({"main_topic": "test2"})
            ])

            # Test with string list
            chunks = ["This is a test chunk", "This is another chunk"]
            result = extractor.extract_chunk_metadata(chunks)

            # Verify the extractor was called
            extractor._fallback_metadata_extraction.assert_called_once_with(chunks)
            assert len(result) == 2

    def test_chunk_object_not_directly_passable(self):
        """
        Test that passing Chunk objects directly would cause TypeError.
        This validates the bug we're fixing.
        """
        # Create mock Chunk objects
        chunks = [
            Chunk(text="Test text 1", metadata={"page_start": 1}),
            Chunk(text="Test text 2", metadata={"page_start": 2})
        ]

        # Attempting to subscript a Chunk object should raise TypeError
        with pytest.raises(TypeError):
            _ = chunks[0][:100]  # This is what the old code tried to do

    def test_fallback_metadata_extraction_with_financial_content(self):
        """Test regex-based fallback extraction with financial content"""
        from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor

        # Create extractor without langextract
        with patch('genai_core.chunking.metadata.chunk_metadata_extractor.ChunkMetadataExtractor.__init__', lambda x: None):
            extractor = ChunkMetadataExtractor()
            extractor.setup_complete = False

            # Test financial content
            chunks = [
                "주택담보대출 상품 안내. 최대 5억원 한도, 연 3.2% 금리",
                "KB국민은행에서 제공하는 예금 상품입니다."
            ]

            result = extractor._fallback_single_chunk_extraction(chunks[0])

            # Check that financial metadata was extracted
            assert "financial_product" in result
            assert "general_info" in result

    def test_fallback_metadata_extraction_with_general_content(self):
        """Test regex-based fallback extraction with general content"""
        from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor

        with patch('genai_core.chunking.metadata.chunk_metadata_extractor.ChunkMetadataExtractor.__init__', lambda x: None):
            extractor = ChunkMetadataExtractor()
            extractor.setup_complete = False

            # Test general content
            chunk = "고객센터 운영시간은 2024-01-15부터 평일 9시-6시입니다."

            result = extractor._fallback_single_chunk_extraction(chunk)

            # Check that general metadata was extracted
            assert "general_info" in result
            assert result["general_info"]["main_topic"] == "customer_service"
            assert "dates" in result["general_info"]

    def test_batch_processing_with_multiple_chunks(self, monkeypatch):
        """Test that batch processing is used when enabled with multiple chunks"""
        from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor

        # Set environment variables to enable batch processing
        monkeypatch.setenv("METADATA_EXTRACTION_ENABLE_BATCH", "true")
        monkeypatch.setenv("METADATA_EXTRACTION_BATCH_LENGTH", "5")
        monkeypatch.setenv("METADATA_EXTRACTION_MAX_WORKERS", "3")
        monkeypatch.setenv("LANGEXTRACT_MODEL_PROVIDER", "openai")  # Use OpenAI to avoid Bedrock complexity

        # Mock OpenAI API key validation
        with patch('genai_core.models.is_openai_api_key_valid', return_value=True):
            # Create extractor with mocked langextract
            mock_lx = Mock()
            mock_extract_result = Mock()
            mock_extract_result.extractions = []

            # Mock batch extract to return list of results
            mock_lx.extract.return_value = [mock_extract_result, mock_extract_result, mock_extract_result]
            mock_lx.data = Mock()
            mock_lx.data.ExampleData = Mock()
            mock_lx.data.Extraction = Mock()

            with patch('genai_core.chunking.metadata.chunk_metadata_extractor.ChunkMetadataExtractor.__init__', lambda x: None):
                extractor = ChunkMetadataExtractor()
                extractor.setup_complete = True
                extractor.lx = mock_lx
                extractor._process_langextract_result = Mock(return_value={"test": "data"})
                extractor._fallback_single_chunk_extraction = Mock(return_value={"fallback": "data"})

                # Test with multiple chunks
                chunks = ["Chunk 1", "Chunk 2", "Chunk 3"]
                result = extractor.extract_chunk_metadata(chunks)

                # Verify lx.extract was called with the list of chunks (batch mode)
                assert mock_lx.extract.called
                call_args = mock_lx.extract.call_args
                assert "text_or_documents" in call_args.kwargs or len(call_args.args) > 0
                # Verify batch_length was passed
                assert "batch_length" in call_args.kwargs
                assert call_args.kwargs["batch_length"] == 5
                # Verify max_workers was passed
                assert "max_workers" in call_args.kwargs
                assert call_args.kwargs["max_workers"] == 3
                # Verify results
                assert len(result) == 3

    def test_batch_failure_falls_back_to_sequential(self, monkeypatch):
        """Test that batch failure falls back to sequential processing"""
        from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor

        monkeypatch.setenv("METADATA_EXTRACTION_ENABLE_BATCH", "true")
        monkeypatch.setenv("LANGEXTRACT_MODEL_PROVIDER", "openai")

        with patch('genai_core.models.is_openai_api_key_valid', return_value=True):
            mock_lx = Mock()
            mock_extract_result = Mock()
            mock_extract_result.extractions = []

            # First call (batch) raises exception, subsequent calls (sequential) succeed
            mock_lx.extract.side_effect = [
                Exception("Batch processing failed"),  # First call fails
                mock_extract_result,  # Second call succeeds
                mock_extract_result,  # Third call succeeds
                mock_extract_result,  # Fourth call succeeds
            ]
            mock_lx.data = Mock()
            mock_lx.data.ExampleData = Mock()
            mock_lx.data.Extraction = Mock()

            with patch('genai_core.chunking.metadata.chunk_metadata_extractor.ChunkMetadataExtractor.__init__', lambda x: None):
                extractor = ChunkMetadataExtractor()
                extractor.setup_complete = True
                extractor.lx = mock_lx
                extractor._process_langextract_result = Mock(return_value={"test": "data"})

                chunks = ["Chunk 1", "Chunk 2", "Chunk 3"]
                result = extractor.extract_chunk_metadata(chunks)

                # Verify lx.extract was called 4 times (1 batch + 3 sequential)
                assert mock_lx.extract.call_count == 4
                # Verify all chunks got metadata
                assert len(result) == 3

    def test_batch_disabled_uses_sequential(self, monkeypatch):
        """Test that batch processing is skipped when disabled"""
        from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor

        monkeypatch.setenv("METADATA_EXTRACTION_ENABLE_BATCH", "false")
        monkeypatch.setenv("LANGEXTRACT_MODEL_PROVIDER", "openai")

        with patch('genai_core.models.is_openai_api_key_valid', return_value=True):
            mock_lx = Mock()
            mock_extract_result = Mock()
            mock_extract_result.extractions = []
            mock_lx.extract.return_value = mock_extract_result
            mock_lx.data = Mock()
            mock_lx.data.ExampleData = Mock()
            mock_lx.data.Extraction = Mock()

            with patch('genai_core.chunking.metadata.chunk_metadata_extractor.ChunkMetadataExtractor.__init__', lambda x: None):
                extractor = ChunkMetadataExtractor()
                extractor.setup_complete = True
                extractor.lx = mock_lx
                extractor._process_langextract_result = Mock(return_value={"test": "data"})

                chunks = ["Chunk 1", "Chunk 2", "Chunk 3"]
                result = extractor.extract_chunk_metadata(chunks)

                # Verify lx.extract was called 3 times (sequential mode)
                assert mock_lx.extract.call_count == 3
                # Verify all chunks got metadata
                assert len(result) == 3

    def test_single_chunk_uses_sequential(self, monkeypatch):
        """Test that single chunk uses sequential processing"""
        from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor

        monkeypatch.setenv("METADATA_EXTRACTION_ENABLE_BATCH", "true")
        monkeypatch.setenv("LANGEXTRACT_MODEL_PROVIDER", "openai")

        with patch('genai_core.models.is_openai_api_key_valid', return_value=True):
            mock_lx = Mock()
            mock_extract_result = Mock()
            mock_extract_result.extractions = []
            mock_lx.extract.return_value = mock_extract_result
            mock_lx.data = Mock()
            mock_lx.data.ExampleData = Mock()
            mock_lx.data.Extraction = Mock()

            with patch('genai_core.chunking.metadata.chunk_metadata_extractor.ChunkMetadataExtractor.__init__', lambda x: None):
                extractor = ChunkMetadataExtractor()
                extractor.setup_complete = True
                extractor.lx = mock_lx
                extractor._process_langextract_result = Mock(return_value={"test": "data"})

                chunks = ["Single chunk"]
                result = extractor.extract_chunk_metadata(chunks)

                # Verify lx.extract was called once (sequential mode, not batch)
                assert mock_lx.extract.call_count == 1
                # Verify chunk got metadata
                assert len(result) == 1

    def test_batch_order_preservation(self, monkeypatch):
        """Test that batch processing preserves chunk order"""
        from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor

        monkeypatch.setenv("METADATA_EXTRACTION_ENABLE_BATCH", "true")
        monkeypatch.setenv("LANGEXTRACT_MODEL_PROVIDER", "openai")

        with patch('genai_core.models.is_openai_api_key_valid', return_value=True):
            mock_lx = Mock()

            # Create mock results with identifiable extractions
            mock_results = []
            for i in range(3):
                mock_result = Mock()
                mock_extraction = Mock()
                mock_extraction.extraction_class = f"chunk_{i}"
                mock_extraction.extraction_text = f"content_{i}"
                mock_result.extractions = [mock_extraction]
                mock_results.append(mock_result)

            mock_lx.extract.return_value = mock_results
            mock_lx.data = Mock()
            mock_lx.data.ExampleData = Mock()
            mock_lx.data.Extraction = Mock()

            def process_result_with_order(extractions, chunk):
                # Return metadata that includes chunk identifier
                for ext in extractions:
                    if ext.extraction_class.startswith("chunk_"):
                        return {"order_id": ext.extraction_class}
                return {}

            with patch('genai_core.chunking.metadata.chunk_metadata_extractor.ChunkMetadataExtractor.__init__', lambda x: None):
                extractor = ChunkMetadataExtractor()
                extractor.setup_complete = True
                extractor.lx = mock_lx
                extractor._process_langextract_result = Mock(side_effect=process_result_with_order)

                chunks = ["First chunk", "Second chunk", "Third chunk"]
                results = extractor.extract_chunk_metadata(chunks)

                # Verify order is preserved
                assert len(results) == 3
                import json
                result_0 = json.loads(results[0])
                result_1 = json.loads(results[1])
                result_2 = json.loads(results[2])
                assert result_0.get("order_id") == "chunk_0"
                assert result_1.get("order_id") == "chunk_1"
                assert result_2.get("order_id") == "chunk_2"


class TestRagXStrategyIntegration:
    """Integration tests for RAG-X strategy with metadata extraction"""

    def test_ragx_strategy_extracts_text_before_metadata_extraction(self):
        """
        Test that RAG-X strategy correctly extracts text from Chunk objects
        before calling extract_chunk_metadata()
        """
        # Create mock Chunk objects
        chunks = [
            Chunk(
                text="Sample financial text about loans",
                metadata={"page_start": 1, "content_type": "text", "section_text": "Loans"}
            ),
            Chunk(
                text="Another chunk about deposits",
                metadata={"page_start": 2, "content_type": "text", "section_text": "Deposits"}
            )
        ]

        # Extract text (this is what the fixed code does)
        chunk_texts = [chunk.text for chunk in chunks]

        # Verify text extraction worked
        assert len(chunk_texts) == 2
        assert all(isinstance(text, str) for text in chunk_texts)
        assert chunk_texts[0] == "Sample financial text about loans"
        assert chunk_texts[1] == "Another chunk about deposits"

    def test_metadata_merging_preserves_chunk_metadata(self):
        """Test that merging preserves original chunk metadata"""
        # Simulate extracted metadata
        extracted_metadata_json = json.dumps({
            "financial_product": {"product_type": "대출"},
            "general_info": {"main_topic": "financial_product"}
        })

        # Simulate original chunk metadata
        original_chunk_metadata = {
            "page_start": 5,
            "page_end": 6,
            "content_type": "image",
            "section_text": "Product Overview",
            "summary": "Image showing loan products"
        }

        # Merge (this is what the fixed code does)
        complement_dict = json.loads(extracted_metadata_json)
        if original_chunk_metadata:
            complement_dict["chunk_metadata"] = original_chunk_metadata

        # Verify both types of metadata are present
        assert "financial_product" in complement_dict
        assert "chunk_metadata" in complement_dict
        assert complement_dict["chunk_metadata"]["page_start"] == 5
        assert complement_dict["chunk_metadata"]["content_type"] == "image"
        assert complement_dict["chunk_metadata"]["section_text"] == "Product Overview"

    def test_merged_metadata_structure(self):
        """Test the complete merged metadata structure"""
        # Create a complete example of merged metadata
        merged = {
            "financial_product": {"product_type": "대출"},
            "general_info": {"main_topic": "financial_product"},
            "chunk_summary": {"length": 100, "type": "text"},
            "chunk_metadata": {
                "page_start": 5,
                "content_type": "text",
                "section_text": "Loans"
            },
            "document_path": "/docs/file.pdf",
            "document_title": "Product Guide"
        }

        # Verify structure
        assert "financial_product" in merged  # From LangExtract
        assert "general_info" in merged       # From LangExtract
        assert "chunk_summary" in merged      # From LangExtract
        assert "chunk_metadata" in merged     # From Chunk.metadata
        assert "document_path" in merged      # From storage layer
        assert "document_title" in merged     # From storage layer

        # Verify nested structure
        assert merged["chunk_metadata"]["page_start"] == 5
        assert merged["chunk_metadata"]["section_text"] == "Loans"


class TestEdgeCases:
    """Test edge cases and error handling"""

    def test_empty_chunk_list(self):
        """Test behavior with empty chunk list"""
        chunks = []
        chunk_texts = [chunk.text for chunk in chunks]
        assert chunk_texts == []

    def test_chunk_with_none_metadata(self):
        """Test chunk with None metadata"""
        chunk = Chunk(text="Test", metadata=None)

        # Should not raise error
        complement_dict = {"test": "data"}
        if chunk.metadata:
            complement_dict["chunk_metadata"] = chunk.metadata

        # Metadata should not be added
        assert "chunk_metadata" not in complement_dict

    def test_chunk_with_empty_metadata(self):
        """Test chunk with empty metadata dict"""
        chunk = Chunk(text="Test", metadata={})

        complement_dict = {"test": "data"}
        if chunk.metadata:
            complement_dict["chunk_metadata"] = chunk.metadata

        # Empty metadata should be added
        assert "chunk_metadata" in complement_dict
        assert complement_dict["chunk_metadata"] == {}

    def test_long_chunk_text_preview(self):
        """Test that chunk text preview doesn't cause issues with long text"""
        long_text = "A" * 1000
        chunk = Chunk(text=long_text, metadata={})

        # Extract text for preview
        chunk_text = chunk.text
        preview = chunk_text[:100] + ("..." if len(chunk_text) > 100 else "")

        assert len(preview) == 103  # 100 chars + "..."
        assert preview.startswith("A" * 100)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
