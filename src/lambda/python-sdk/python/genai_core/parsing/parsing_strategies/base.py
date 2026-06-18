"""
Base interface for parsing strategies.
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Union

class ParsingStrategy(ABC):
    """Base parsing strategy interface that all strategies must implement."""

    @classmethod
    @abstractmethod
    def get_strategy_name(cls) -> str:
        """Return the name of the strategy."""
        pass

    @classmethod
    @abstractmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        """Return the display name of the strategy."""
        pass

    @classmethod
    @abstractmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        """Return the description of the strategy."""
        pass

    @classmethod
    @abstractmethod
    def get_priority(cls) -> int:
        """Return the display priority of the strategy (lower number = higher priority)."""
        pass

    @classmethod
    @abstractmethod
    def get_parameters_spec(cls, locale: str = "ko") -> List[Dict[str, Any]]:
        """
        Return the specification of parameters that this strategy accepts.

        Returns:
            List of parameter specifications, each containing:
            - name: Parameter name
            - display_name: Parameter display name
            - type: Parameter type (int, float, string, boolean)
            - description: Parameter description
            - required: Whether the parameter is required
            - show: Whether to show in UI
            - default: Default value (if any)
            - min: Minimum value (for numeric types)
            - max: Maximum value (for numeric types)
        """
        pass

    @staticmethod
    @abstractmethod
    def parse_document(s3_bucket_name: str, s3_object_key: str, **kwargs) -> Union[str, Any]:
        """
        Parse document content using this parsing strategy.

        Args:
            s3_bucket_name: Name of the S3 bucket containing the document
            s3_object_key: S3 object key of the document
            **kwargs: Strategy-specific parameters

        Returns:
            Union[str, Any]: Parsed content. Most strategies return str,
                           but some (like ragx) may return custom result objects.
                           Downstream code should handle both cases appropriately.
        """
        pass

    @staticmethod
    def save_intermediate_documents(
        workspace: Dict[str, Any],
        document: Dict[str, Any],
        processing_bucket_name: str,
        document_sub_id: Any
    ) -> None:
        """
        Save intermediate parsing documents to S3.

        This method is called after parsing to save intermediate files
        that may be useful for debugging or further processing.

        Args:
            workspace: Workspace configuration
            document: Document metadata containing workspace_id and document_id
            processing_bucket_name: S3 bucket name for storing intermediate files
            document_sub_id: Optional sub-document identifier

        Note:
            Default implementation does nothing. Subclasses can override
            to save strategy-specific intermediate files.
        """
        pass
