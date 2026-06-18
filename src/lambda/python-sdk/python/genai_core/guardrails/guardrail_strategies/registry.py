"""
Registry for guardrail strategies.
"""
import importlib
import inspect
import os
import pkgutil
from typing import List, Dict, Type, Any

from .base import GuardrailStrategy


class GuardrailStrategyRegistry:
    """
    Registry for all the available guardrail strategies.
    Dynamically loads all guardrail strategy classes from the package.
    """

    _strategies: Dict[str, Type[GuardrailStrategy]] = {}

    @classmethod
    def register_strategy(cls, strategy_class: Type[GuardrailStrategy]) -> None:
        """
        Register a guardrail strategy class.

        Args:
            strategy_class: The class to register
        """
        strategy_name = strategy_class.get_strategy_name()
        cls._strategies[strategy_name] = strategy_class

    @classmethod
    def get_strategy(cls, strategy_name: str) -> Type[GuardrailStrategy]:
        """
        Get a registered guardrail strategy class by name.

        Args:
            strategy_name: The name of the strategy to retrieve
        Returns:
            The guardrail strategy class
        Raises:
            ValueError: If the strategy is not found
        """
        if strategy_name not in cls._strategies:
            raise ValueError(f"Guardrail strategy '{strategy_name}' not supported or not found")
        return cls._strategies[strategy_name]

    @classmethod
    def get_all_strategies(cls) -> Dict[str, Type[GuardrailStrategy]]:
        """
        Get all registered strategies.

        Returns:
            Dictionary of strategy name to strategy class
        """
        return cls._strategies.copy()

    @classmethod
    def get_strategies_info(cls) -> List[Dict[str, Any]]:
        """
        Get information about all registered guardrail strategies.

        Returns:
            List of strategy information, each containing:
            - name: The name of the strategy
            - description: The description of the strategy
            - priority: The display priority of the strategy (lower number = higher priority)
        """
        return [
            {
                "name": s.get_strategy_name(),
                "description": s.get_strategy_description(),
                "priority": s.get_priority()
            }
            for s in cls._strategies.values()
        ]

def discover_strategies() -> None:
    """
    Discover and register all guardrail strategies in the package.
    This function should be called at the module level to automatically register all strategies.
    """
    # Get the package directory.
    package_dir = os.path.dirname(os.path.abspath(__file__))

    # Import all modules in te package.
    for _, module_name, is_pkg in pkgutil.iter_modules([package_dir]):
        if is_pkg or module_name == "__init__" or module_name == "registry" or module_name == "base":
            continue

        module = importlib.import_module(f".{module_name}", __package__)

        # Find all classes that implement GuardrailStrategy
        for name, obj in inspect.getmembers(module):
            if (inspect.isclass(obj) and
                issubclass(obj, GuardrailStrategy) and
                obj is not GuardrailStrategy  # Exclude the base class itself
            ):
                # Register the strategy class
                GuardrailStrategyRegistry.register_strategy(obj)

# Discover and register all strategies at module initialization.
discover_strategies()
