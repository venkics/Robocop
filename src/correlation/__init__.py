# Correlation package - Phase 3 of Robocop RCA Pipeline
# Single responsibility: Time-based correlation and timeline building

from .correlation_engine import (
    CorrelationEngine,
    CorrelationResult,
    CorrelatedWindow,
    TimelineEvent
)

__all__ = [
    "CorrelationEngine",
    "CorrelationResult",
    "CorrelatedWindow",
    "TimelineEvent"
]
