"""City Energy Demand Optimization Network (CEDON)."""

__version__ = "1.1.0"

from .engine import DispatchResult, EnergyInterval, optimize_city

__all__ = ["DispatchResult", "EnergyInterval", "__version__", "optimize_city"]
