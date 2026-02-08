"""
RCA (Root Cause Analysis) Package - Phase 4 of Robocop Pipeline.

This package provides the RCA extraction engines:
- HeuristicEngine: YAML-based rule matching with weighted scoring
- LLMEngine: LLM-based extraction (future)
"""

from src.rca.heuristic_engine import (
    HeuristicEngine,
    HeuristicResult,
    RuleMatch,
    ConditionResult,
    EvidenceResult,
    MatchType,
    ConfidenceLevel
)

__all__ = [
    # Engine
    "HeuristicEngine",
    
    # Result classes
    "HeuristicResult",
    "RuleMatch",
    "ConditionResult",
    "EvidenceResult",
    
    # Enums
    "MatchType",
    "ConfidenceLevel"
]
