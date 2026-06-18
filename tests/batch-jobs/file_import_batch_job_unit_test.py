import pytest
from unittest.mock import patch, MagicMock
import os
import sys


def test_main_function_basic():
    """Basic test that main function can be imported"""
    # Mock all dependencies before importing
    with patch.dict('sys.modules', {
        'genai_core': MagicMock(),
        'genai_core.types': MagicMock(),
        'genai_core.chunks': MagicMock(),
        'genai_core.documents': MagicMock(),
        'genai_core.workspaces': MagicMock(),
        'genai_core.aurora': MagicMock(),
        'genai_core.aurora.create': MagicMock(),
        'langchain_community': MagicMock(),
        'langchain_community.document_loaders': MagicMock(),
        'boto3': MagicMock(),
    }):
        # Set environment variables
        with patch.dict(os.environ, {
            'WORKSPACE_ID': 'test-workspace-id',
            'DOCUMENT_ID': 'test-document-id',
            'INPUT_BUCKET_NAME': 'test-input-bucket',
            'INPUT_OBJECT_KEY': 'test-input-key.txt',
            'PROCESSING_BUCKET_NAME': 'test-processing-bucket',
            'PROCESSING_OBJECT_KEY': 'test-processing-key.txt'
        }):
            # Add path and import
            sys.path.insert(0, os.path.join(os.path.dirname(__file__),
                                            '../../src/batch-jobs/file-import-batch-job'))
            import main

            # Test that main function exists and is callable
            assert hasattr(main, 'main')
            assert callable(main.main)


def test_main_function_execution():
    """Test main function execution with mocked dependencies"""
    with patch.dict('sys.modules', {
        'genai_core': MagicMock(),
        'genai_core.types': MagicMock(),
        'genai_core.chunks': MagicMock(),
        'genai_core.documents': MagicMock(),
        'genai_core.workspaces': MagicMock(),
        'genai_core.aurora': MagicMock(),
        'genai_core.aurora.create': MagicMock(),
        'langchain_community': MagicMock(),
        'langchain_community.document_loaders': MagicMock(),
        'boto3': MagicMock(),
    }):
        with patch.dict(os.environ, {
            'WORKSPACE_ID': 'test-workspace-id',
            'DOCUMENT_ID': 'test-document-id',
            'INPUT_BUCKET_NAME': 'test-input-bucket',
            'INPUT_OBJECT_KEY': 'test-input-key.txt',
            'PROCESSING_BUCKET_NAME': 'test-processing-bucket',
            'PROCESSING_OBJECT_KEY': 'test-processing-key.txt'
        }):
            sys.path.insert(0, os.path.join(os.path.dirname(__file__),
                                            '../../src/batch-jobs/file-import-batch-job'))
            import main

            # Setup successful execution mocks
            main.genai_core.workspaces.get_workspace.return_value = {'use_custom_loaders': False}
            main.genai_core.documents.get_document.return_value = {'id': 'test-document-id'}
            main.genai_core.chunks.split_content.return_value = ['chunk1', 'chunk2']

            mock_s3_client = MagicMock()
            main.s3_client = mock_s3_client
            mock_s3_client.get_object.return_value = {
                'Body': MagicMock(read=MagicMock(return_value=b'test content'))
            }

            # Execute main function
            main.main()

            # Verify key functions were called
            main.genai_core.workspaces.get_workspace.assert_called_once()
            main.genai_core.documents.get_document.assert_called_once()
            main.genai_core.chunks.split_content.assert_called_once()
            main.genai_core.chunks.store_chunks.assert_called_once()


def test_main_function_workspace_not_found():
    """Test main function when workspace is not found"""
    with patch.dict('sys.modules', {
        'genai_core': MagicMock(),
        'genai_core.types': MagicMock(),
        'genai_core.chunks': MagicMock(),
        'genai_core.documents': MagicMock(),
        'genai_core.workspaces': MagicMock(),
        'genai_core.aurora': MagicMock(),
        'genai_core.aurora.create': MagicMock(),
        'langchain_community': MagicMock(),
        'langchain_community.document_loaders': MagicMock(),
        'boto3': MagicMock(),
    }):
        with patch.dict(os.environ, {
            'WORKSPACE_ID': 'test-workspace-id',
            'DOCUMENT_ID': 'test-document-id',
            'INPUT_BUCKET_NAME': 'test-input-bucket',
            'INPUT_OBJECT_KEY': 'test-input-key.txt',
            'PROCESSING_BUCKET_NAME': 'test-processing-bucket',
            'PROCESSING_OBJECT_KEY': 'test-processing-key.txt'
        }):
            sys.path.insert(0, os.path.join(os.path.dirname(__file__),
                                            '../../src/batch-jobs/file-import-batch-job'))
            import main

            # Setup workspace not found
            main.genai_core.workspaces.get_workspace.return_value = None
            main.genai_core.types.CommonError = Exception

            # Execute and expect error
            with pytest.raises(Exception):
                main.main()

            main.genai_core.workspaces.get_workspace.assert_called_once()
