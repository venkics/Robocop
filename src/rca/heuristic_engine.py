"""
Heuristic Rule Engine - Phase 4 of Robocop RCA Pipeline.

Features:
1. YAML-based rule loading
2. Weighted condition evaluation
3. Partial match support (min 2 conditions / 0.5 weighted score)
4. Evidence boost calculation
5. Precursor pattern detection
6. Confidence scoring with explanations
"""
import os
import re
import yaml
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum


class MatchType(Enum):
    FULL = "full"
    PARTIAL = "partial"
    NONE = "none"


class ConfidenceLevel(Enum):
    HIGH = "HIGH"      # >= 0.80
    MEDIUM = "MEDIUM"  # >= 0.60
    LOW = "LOW"        # >= 0.40
    VERY_LOW = "VERY_LOW"  # < 0.40


@dataclass
class ConditionResult:
    """Result of evaluating a single condition."""
    condition_id: str
    field: str
    met: bool
    weight: float
    expected: str
    actual: str
    description: str


@dataclass
class EvidenceResult:
    """Result of evaluating evidence."""
    evidence_id: str
    found: bool
    boost: float
    description: str


@dataclass
class RuleMatch:
    """Result of matching a rule against data."""
    rule_id: str
    rule_name: str
    severity: str
    match_type: MatchType
    
    # Scoring
    weighted_score: float
    conditions_met: int
    total_conditions: int
    confidence: float
    confidence_level: ConfidenceLevel
    
    # Details
    condition_results: List[ConditionResult] = field(default_factory=list)
    evidence_results: List[EvidenceResult] = field(default_factory=list)
    evidence_boost: float = 0.0
    precursor_boost: float = 0.0
    
    # Output
    root_cause: Optional[Dict] = None
    actions: List[Dict] = field(default_factory=list)
    evidence_summary: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = asdict(self)
        result["match_type"] = self.match_type.value
        result["confidence_level"] = self.confidence_level.value
        result["condition_results"] = [asdict(c) for c in self.condition_results]
        result["evidence_results"] = [asdict(e) for e in self.evidence_results]
        return result


@dataclass
class HeuristicResult:
    """Complete result from heuristic engine evaluation."""
    app_id: str
    incident_time: str
    
    # Best match
    primary_match: Optional[RuleMatch] = None
    
    # All matches (including partial)
    all_matches: List[RuleMatch] = field(default_factory=list)
    
    # Summary
    rules_evaluated: int = 0
    full_matches: int = 0
    partial_matches: int = 0
    
    # Alert insights from Phase 3
    alert_insights: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "app_id": self.app_id,
            "incident_time": self.incident_time,
            "rules_evaluated": self.rules_evaluated,
            "full_matches": self.full_matches,
            "partial_matches": self.partial_matches,
            "alert_insights": self.alert_insights
        }
        if self.primary_match:
            result["primary_match"] = self.primary_match.to_dict()
        result["all_matches"] = [m.to_dict() for m in self.all_matches]
        return result


class HeuristicEngine:
    """
    Heuristic Rule Engine for Phase 4 RCA.
    
    Takes output from Phase 3 (CorrelationResult) and evaluates
    against YAML-defined rules to determine root cause.
    """
    
    # Default paths
    DEFAULT_RULES_PATH = "config/rules/heuristic_rules.yaml"
    
    def __init__(self, rules_path: Optional[str] = None):
        """
        Initialize Heuristic Engine.
        
        Args:
            rules_path: Path to YAML rules file. Defaults to config/rules/heuristic_rules.yaml
        """
        self.rules_path = rules_path or self.DEFAULT_RULES_PATH
        self.rules_config = self._load_rules()
        self.global_settings = self.rules_config.get("global_settings", {})
        self.rules = [r for r in self.rules_config.get("rules", []) if r.get("enabled", True)]
        self.precursor_patterns = self.rules_config.get("precursor_patterns", [])
    
    def _load_rules(self) -> Dict[str, Any]:
        """Load rules from YAML file."""
        # Try absolute path first
        if os.path.isabs(self.rules_path) and os.path.exists(self.rules_path):
            with open(self.rules_path, "r") as f:
                return yaml.safe_load(f)
        
        # Try relative to project root
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        full_path = os.path.join(project_root, self.rules_path)
        
        if os.path.exists(full_path):
            with open(full_path, "r") as f:
                return yaml.safe_load(f)
        
        raise FileNotFoundError(f"Rules file not found: {self.rules_path} or {full_path}")
    
    def evaluate(
        self,
        correlation_result: Dict[str, Any],
        detection_result: Optional[Dict[str, Any]] = None
    ) -> HeuristicResult:
        """
        Evaluate all rules against correlation and detection data.
        
        Args:
            correlation_result: Output from Phase 3 CorrelationEngine
            detection_result: Output from Phase 2 DetectionEngine (optional, used for baseline)
            
        Returns:
            HeuristicResult with matched rules and root cause
        """
        result = HeuristicResult(
            app_id=correlation_result.get("app_id", ""),
            incident_time=correlation_result.get("incident_time", "")
        )
        
        # Extract data for evaluation
        # Check both 'anomalies' and 'unified_anomalies' keys for compatibility
        anomalies = correlation_result.get("anomalies", [])
        if not anomalies:
            anomalies = correlation_result.get("unified_anomalies", [])
        alert_analysis = correlation_result.get("alert_analysis", {})
        alerts = alert_analysis.get("window_alerts", []) + alert_analysis.get("precursor_alerts", [])
        
        # Build anomaly lookup by metric
        anomaly_map = {}
        for anomaly in anomalies:
            metric = anomaly.get("metric")
            anomaly_map[metric] = anomaly
        
        # Add alert insights from Phase 3
        if alert_analysis:
            result.alert_insights = alert_analysis.get("insights", [])
        
        # Evaluate each rule
        all_matches = []
        for rule in self.rules:
            match = self._evaluate_rule(
                rule=rule,
                anomaly_map=anomaly_map,
                alerts=alerts,
                alert_analysis=alert_analysis
            )
            
            if match.match_type != MatchType.NONE:
                # Check precursor boost
                precursor_boost = self._evaluate_precursors(
                    rule=rule,
                    precursor_alerts=alert_analysis.get("precursor_alerts", [])
                )
                if precursor_boost > 0:
                    match.precursor_boost = precursor_boost
                    match.confidence = min(1.0, match.confidence + precursor_boost)
                    match.evidence_summary.append(
                        f"Precursor alert activity detected (+{precursor_boost:.0%} confidence)"
                    )
                
                all_matches.append(match)
                
                if match.match_type == MatchType.FULL:
                    result.full_matches += 1
                else:
                    result.partial_matches += 1
        
        result.rules_evaluated = len(self.rules)
        result.all_matches = sorted(all_matches, key=lambda m: m.confidence, reverse=True)
        
        # Select primary match (highest confidence)
        if result.all_matches:
            result.primary_match = result.all_matches[0]
        
        return result
    
    def _evaluate_rule(
        self,
        rule: Dict[str, Any],
        anomaly_map: Dict[str, Dict],
        alerts: List[Dict],
        alert_analysis: Dict[str, Any]
    ) -> RuleMatch:
        """Evaluate a single rule against the data."""
        rule_id = rule.get("id", "unknown")
        
        match = RuleMatch(
            rule_id=rule_id,
            rule_name=rule.get("name", "Unknown Rule"),
            severity=rule.get("severity", "MEDIUM"),
            match_type=MatchType.NONE,
            weighted_score=0.0,
            conditions_met=0,
            total_conditions=0,
            confidence=0.0,
            confidence_level=ConfidenceLevel.VERY_LOW,
            root_cause=rule.get("root_cause"),
            actions=rule.get("actions", [])
        )
        
        # Evaluate conditions
        conditions = rule.get("conditions", [])
        match.total_conditions = len(conditions)
        total_weight = 0.0
        weighted_score = 0.0
        
        for condition in conditions:
            result = self._evaluate_condition(condition, anomaly_map, alerts, alert_analysis)
            match.condition_results.append(result)
            total_weight += result.weight
            
            if result.met:
                match.conditions_met += 1
                weighted_score += result.weight
                match.evidence_summary.append(
                    f"{result.field}: {result.actual} ({result.description})"
                )
        
        match.weighted_score = round(weighted_score, 3)
        
        # Determine match type
        partial_settings = self.global_settings.get("partial_match", {})
        min_conditions = partial_settings.get("min_conditions_met", 2)
        min_weighted_score = partial_settings.get("min_weighted_score", 0.5)
        
        if match.conditions_met == match.total_conditions and match.total_conditions > 0:
            match.match_type = MatchType.FULL
            base_confidence = self.global_settings.get("confidence", {}).get("full_match_base", 0.90)
        elif (match.conditions_met >= min_conditions and 
              match.weighted_score >= min_weighted_score):
            match.match_type = MatchType.PARTIAL
            base_confidence = self.global_settings.get("confidence", {}).get("partial_match_base", 0.65)
            # Scale by weighted score
            base_confidence = base_confidence * (match.weighted_score / total_weight) if total_weight > 0 else base_confidence
        else:
            return match  # No match
        
        # Evaluate evidence
        evidence_list = rule.get("evidence", [])
        evidence_boost_total = 0.0
        evidence_boost_cap = self.global_settings.get("confidence", {}).get("evidence_boost_cap", 0.15)
        
        for evidence in evidence_list:
            result = self._evaluate_evidence(evidence, anomaly_map, alerts)
            match.evidence_results.append(result)
            
            if result.found:
                evidence_boost_total += result.boost
                match.evidence_summary.append(f"[Evidence] {result.description}")
        
        match.evidence_boost = min(evidence_boost_total, evidence_boost_cap)
        match.confidence = min(1.0, base_confidence + match.evidence_boost)
        
        # Determine confidence level
        if match.confidence >= 0.80:
            match.confidence_level = ConfidenceLevel.HIGH
        elif match.confidence >= 0.60:
            match.confidence_level = ConfidenceLevel.MEDIUM
        elif match.confidence >= 0.40:
            match.confidence_level = ConfidenceLevel.LOW
        else:
            match.confidence_level = ConfidenceLevel.VERY_LOW
        
        return match
    
    def _evaluate_condition(
        self,
        condition: Dict[str, Any],
        anomaly_map: Dict[str, Dict],
        alerts: List[Dict],
        alert_analysis: Dict[str, Any]
    ) -> ConditionResult:
        """Evaluate a single condition."""
        condition_id = condition.get("id", "unknown")
        field = condition.get("field", "")
        operator = condition.get("operator", "")
        threshold = condition.get("threshold", 0)
        weight = condition.get("weight", 0.0)
        description = condition.get("description", "")
        
        result = ConditionResult(
            condition_id=condition_id,
            field=field,
            met=False,
            weight=weight,
            expected=f"{operator} {threshold}",
            actual="N/A",
            description=description
        )
        
        # Handle special conditions
        special = condition.get("special")
        if special == "no_anomalies_detected":
            result.met = len(anomaly_map) == 0
            result.actual = f"{len(anomaly_map)} anomalies"
            return result
        
        # Handle Grafana alert conditions
        source = condition.get("source")
        if source == "grafana_alerts":
            if operator == "count_gte":
                count = alert_analysis.get("total_alerts", 0)
                result.met = count >= threshold
                result.actual = f"{count} alerts"
            return result
        
        # Get anomaly data for the field
        anomaly = anomaly_map.get(field)
        if not anomaly:
            result.actual = "No anomaly detected"
            return result
        
        # Extract values from anomaly
        deviation_pct = anomaly.get("deviation_pct", 0)
        observed_avg = anomaly.get("observed", {}).get("avg", 0)
        baseline_mean = anomaly.get("baseline", {}).get("mean", 0)
        
        # Evaluate based on operator
        if operator == ">":
            # Compare observed value against threshold
            if baseline_mean > 0:
                result.actual = f"{observed_avg:.1f}"
                result.met = observed_avg > threshold
            else:
                result.actual = f"{deviation_pct:.1f}%"
                result.met = deviation_pct > threshold
        
        elif operator == "<":
            result.actual = f"{observed_avg:.1f}"
            result.met = observed_avg < threshold
        
        elif operator == "spike_ratio":
            # Check if deviation exceeds threshold ratio
            if baseline_mean > 0:
                ratio = observed_avg / baseline_mean
                result.actual = f"{ratio:.1f}x baseline"
                result.met = ratio >= threshold
            else:
                result.actual = "No baseline"
                result.met = False
        
        elif operator == "drop_ratio":
            # Check if value dropped below threshold ratio
            if baseline_mean > 0:
                ratio = observed_avg / baseline_mean
                result.actual = f"{ratio:.2f}x baseline"
                result.met = ratio <= threshold
            else:
                result.actual = "No baseline"
                result.met = False
        
        return result
    
    def _evaluate_evidence(
        self,
        evidence: Dict[str, Any],
        anomaly_map: Dict[str, Dict],
        alerts: List[Dict]
    ) -> EvidenceResult:
        """Evaluate evidence for confidence boost."""
        evidence_id = evidence.get("id", "unknown")
        boost = evidence.get("boost", 0.0)
        description = evidence.get("description", "")
        source = evidence.get("source")
        
        result = EvidenceResult(
            evidence_id=evidence_id,
            found=False,
            boost=boost,
            description=description
        )
        
        # Check Grafana alerts for pattern match
        if source == "grafana_alerts":
            pattern = evidence.get("pattern", "")
            if pattern:
                regex = re.compile(pattern, re.IGNORECASE)
                for alert in alerts:
                    alert_rule = alert.get("alert_rule", "")
                    alert_desc = alert.get("alert_desc", "")
                    if regex.search(alert_rule) or regex.search(alert_desc):
                        result.found = True
                        break
        
        # Check field-based evidence
        field = evidence.get("field")
        operator = evidence.get("operator")
        threshold = evidence.get("threshold")
        
        if field and operator and threshold is not None:
            anomaly = anomaly_map.get(field)
            if anomaly:
                observed_avg = anomaly.get("observed", {}).get("avg", 0)
                baseline_mean = anomaly.get("baseline", {}).get("mean", 0)
                
                if operator == "drop_ratio" and baseline_mean > 0:
                    ratio = observed_avg / baseline_mean
                    result.found = ratio <= threshold
        
        return result
    
    def _evaluate_precursors(
        self,
        rule: Dict[str, Any],
        precursor_alerts: List[Dict]
    ) -> float:
        """Evaluate precursor patterns for additional confidence boost."""
        if not precursor_alerts:
            return 0.0
        
        total_boost = 0.0
        rule_id = rule.get("id", "")
        
        for pattern in self.precursor_patterns:
            # Check if pattern is relevant to this rule
            alert_patterns = pattern.get("alert_patterns", [])
            
            for precursor in precursor_alerts:
                alert_rule = precursor.get("alert_rule", "").lower()
                for ap in alert_patterns:
                    if re.search(ap, alert_rule, re.IGNORECASE):
                        total_boost += pattern.get("boost", 0.05)
                        break
        
        return min(total_boost, 0.10)  # Cap precursor boost at 10%
