"""
Registry for chunking strategies.
"""
import importlib
import inspect
import os
import pkgutil
from typing import Dict, List, Type, Any

from .base import ChunkingStrategy

class ChunkingStrategyRegistry:
    """
    Registry for all the available chunking strategies.
    Dynamically loads all chunking strategy classes from the package.
    """

    _strategies: Dict[str, Type[ChunkingStrategy]] = {}

    @classmethod
    def register_strategy(cls, strategy_class: Type[ChunkingStrategy]) -> None:
        """
        Register a chunking strategy class.

        Args:
            strategy_class: The class to register
        """
        strategy_name = strategy_class.get_strategy_name()
        cls._strategies[strategy_name] = strategy_class

    @classmethod
    def get_strategy(cls, strategy_name: str) -> Type[ChunkingStrategy]:
        """
        Get a registered chunking strategy class by name.

        Args:
            strategy_name: The name of the strategy to retrieve

        Returns:
            The chunking strategy class

        Raises:
            ValueError: If the strategy is not found
        """
        if strategy_name not in cls._strategies:
            raise ValueError(f"Chunking strategy '{strategy_name}' not supported or not found")
        return cls._strategies[strategy_name]

    @classmethod
    def get_all_strategies(cls) -> Dict[str, Type[ChunkingStrategy]]:
        """
        Get all registered strategies.

        Returns:
            Dictionary of strategy name to strategy class
        """
        return cls._strategies.copy()

    @classmethod
    def get_strategies_info(cls) -> List[Dict[str, Any]]:
        """
        Get information about all registered chunking strategies.

        Returns:
            List of strategy information, each containing:
            - name: Strategy name
            - description: Strategy description
            - parameters: Parameter specifications        """
        return [
            {
                "name": strategy.get_strategy_name(),
                "description": strategy.get_strategy_description(),
                "parameters": strategy.get_parameters_spec()
            }
            for strategy in cls._strategies.values()
        ]

def discover_strategies() -> None:
    """
    Discover and register all chunking strategy classes in the package.
    This function should be called at module initialization.
    """
    # Get the package directory
    package_dir = os.path.dirname(os.path.abspath(__file__))

    # Import all modules in the package
    for _, module_name, is_pkg in pkgutil.iter_modules([package_dir]):
        if is_pkg or module_name == "__init__" or module_name == "registry" or module_name == "base":
            continue

        module = importlib.import_module(f".{module_name}", __package__)

        # Find all classes that implement ChunkingStrategy
        for name, obj in inspect.getmembers(module):
            if (inspect.isclass(obj) and
                    issubclass(obj, ChunkingStrategy) and
                    obj is not ChunkingStrategy):
                ChunkingStrategyRegistry.register_strategy(obj)

# Discover and register all strategies at module initialization
discover_strategies()
