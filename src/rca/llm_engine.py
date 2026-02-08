"""
LLM-based RCA Engine - Phase 4 of Robocop RCA Pipeline.

Uses LLM to analyze anomalies and determine root cause.
Supports multiple providers: OpenAI, Azure OpenAI, Anthropic.

Output format matches HeuristicEngine for unified report generation.
"""
import os
import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime


class LLMProvider(Enum):
    """Supported LLM providers."""
    OPENAI = "openai"
    AZURE_OPENAI = "azure_openai"
    ANTHROPIC = "anthropic"


@dataclass
class LLMResult:
    """
    Result from LLM RCA analysis.
    
    Designed to match HeuristicResult interface for unified reporting.
    """
    app_id: str
    incident_time: str
    
    # Core RCA fields
    root_cause: str = ""
    confidence: float = 0.0
    confidence_level: str = "VERY_LOW"
    severity: str = "UNKNOWN"
    
    # Evidence and actions
    evidence: List[str] = field(default_factory=list)
    recommended_actions: List[Dict[str, Any]] = field(default_factory=list)
    
    # Alternative hypotheses
    alternative_causes: List[Dict[str, Any]] = field(default_factory=list)
    
    # LLM metadata
    provider: str = ""
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    raw_response: str = ""
    
    # For compatibility with heuristic engine
    match_type: str = "llm"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "app_id": self.app_id,
            "incident_time": self.incident_time,
            "root_cause": self.root_cause,
            "confidence": self.confidence,
            "confidence_level": self.confidence_level,
            "severity": self.severity,
            "match_type": self.match_type,
            "evidence": self.evidence,
            "recommended_actions": self.recommended_actions,
            "alternative_causes": self.alternative_causes,
            "llm_metadata": {
                "provider": self.provider,
                "model": self.model,
                "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens
            }
        }


class PromptBuilder:
    """Builds structured prompts for LLM RCA analysis."""
    
    SYSTEM_PROMPT = """You are an expert Site Reliability Engineer (SRE) analyzing production incidents.

Your task is to analyze observability data and determine the most probable root cause of an incident.

You will receive:
1. Incident context (app ID, time, description)
2. Detected anomalies with severity and deviation percentages
3. Alerts that fired during the incident
4. Cross-source correlations (e.g., noisy neighbor patterns)

Analyze the data and provide:
1. The most probable ROOT CAUSE (be specific, e.g., "Database connection pool exhaustion" not just "database issue")
2. Confidence score (0.0 to 1.0)
3. Severity (CRITICAL, HIGH, MEDIUM, LOW)
4. Supporting evidence (list the key anomalies/alerts that support your conclusion)
5. Recommended actions (specific, actionable steps)
6. Alternative hypotheses (other possible causes ranked by likelihood)

Respond ONLY in valid JSON format."""

    RESPONSE_SCHEMA = """{
  "root_cause": "Specific root cause description",
  "confidence": 0.85,
  "severity": "CRITICAL|HIGH|MEDIUM|LOW",
  "evidence": [
    "Key evidence point 1",
    "Key evidence point 2"
  ],
  "recommended_actions": [
    {"priority": 1, "action": "First action to take", "reason": "Why this helps"},
    {"priority": 2, "action": "Second action", "reason": "Why this helps"}
  ],
  "alternative_causes": [
    {"cause": "Alternative cause 1", "probability": 0.15, "why_less_likely": "Reason"},
    {"cause": "Alternative cause 2", "probability": 0.05, "why_less_likely": "Reason"}
  ],
  "reasoning": "Brief explanation of your analysis"
}"""

    @classmethod
    def build_prompt(
        cls,
        app_id: str,
        incident_time: str,
        incident_description: str,
        anomalies: List[Dict[str, Any]],
        alerts: List[Dict[str, Any]],
        cross_correlations: List[Dict[str, Any]] = None
    ) -> str:
        """Build the user prompt with incident data."""
        
        # Format anomalies
        anomaly_lines = []
        for i, a in enumerate(anomalies[:15], 1):  # Limit to top 15
            metric = a.get("metric", "unknown")
            severity = a.get("severity", "UNKNOWN")
            dev_pct = a.get("deviation_pct", a.get("avg_deviation_pct", 0))
            z_score = a.get("z_score_max", a.get("z_score", 0))
            source = a.get("source", "unknown")
            
            anomaly_lines.append(
                f"  {i}. [{severity}] {metric} (source: {source}): "
                f"deviation={dev_pct:.1f}%, z-score={z_score:.1f}"
            )
        
        anomalies_text = "\n".join(anomaly_lines) if anomaly_lines else "  No significant anomalies detected"
        
        # Format alerts
        alert_lines = []
        for i, alert in enumerate(alerts[:10], 1):  # Limit to 10
            rule = alert.get("alert_rule", "Unknown")
            desc = alert.get("alert_desc", "")[:100]
            status = alert.get("status", "firing")
            timestamp = alert.get("timestamp", "")[:19]
            
            alert_lines.append(f"  {i}. [{status}] {rule}: {desc} (at {timestamp})")
        
        alerts_text = "\n".join(alert_lines) if alert_lines else "  No alerts fired"
        
        # Format cross-correlations
        correlation_lines = []
        if cross_correlations:
            for i, corr in enumerate(cross_correlations[:5], 1):
                corr_type = corr.get("type", "unknown")
                description = corr.get("description", "")
                hosts = corr.get("affected_hosts", [])
                
                correlation_lines.append(
                    f"  {i}. [{corr_type}] {description} (hosts: {', '.join(hosts)})"
                )
        
        correlations_text = "\n".join(correlation_lines) if correlation_lines else "  No cross-source correlations detected"
        
        prompt = f"""## Incident Context
- App ID: {app_id}
- Incident Time: {incident_time}
- Description: {incident_description or "No description provided"}

## Detected Anomalies (ranked by severity)
{anomalies_text}

## Alerts Fired
{alerts_text}

## Cross-Source Correlations
{correlations_text}

## Task
Analyze the above data and determine the root cause. Respond in this JSON format:

{cls.RESPONSE_SCHEMA}"""
        
        return prompt


class LLMEngine:
    """
    LLM-based RCA Engine.
    
    Usage:
        engine = LLMEngine(provider="openai", model="gpt-4")
        result = engine.analyze(correlation_result)
    """
    
    def __init__(
        self,
        provider: str = "openai",
        model: str = None,
        api_key: str = None,
        azure_endpoint: str = None,
        temperature: float = 0.2,
        max_tokens: int = 2000
    ):
        """
        Initialize LLM Engine.
        
        Args:
            provider: LLM provider (openai, azure_openai, anthropic)
            model: Model name (default varies by provider)
            api_key: API key (can also use env vars)
            azure_endpoint: Azure OpenAI endpoint (for azure_openai provider)
            temperature: Sampling temperature (lower = more deterministic)
            max_tokens: Max tokens in response
        """
        self.provider = provider.lower()
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        # Set defaults per provider
        if self.provider == "openai":
            self.model = model or "gpt-4"
            self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        elif self.provider == "azure_openai":
            self.model = model or "gpt-4"
            self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY", "")
            self.azure_endpoint = azure_endpoint or os.getenv("AZURE_OPENAI_ENDPOINT", "")
        elif self.provider == "anthropic":
            self.model = model or "claude-3-sonnet-20240229"
            self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        else:
            raise ValueError(f"Unsupported provider: {provider}")
        
        self._client = None
    
    def _get_client(self):
        """Lazy-load the LLM client."""
        if self._client is not None:
            return self._client
        
        if self.provider == "openai":
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key)
            except ImportError:
                raise ImportError("openai package not installed. Run: pip install openai")
        
        elif self.provider == "azure_openai":
            try:
                from openai import AzureOpenAI
                self._client = AzureOpenAI(
                    api_key=self.api_key,
                    azure_endpoint=self.azure_endpoint,
                    api_version="2024-02-15-preview"
                )
            except ImportError:
                raise ImportError("openai package not installed. Run: pip install openai")
        
        elif self.provider == "anthropic":
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self.api_key)
            except ImportError:
                raise ImportError("anthropic package not installed. Run: pip install anthropic")
        
        return self._client
    
    def analyze(
        self,
        correlation_result: Dict[str, Any],
        detection_result: Optional[Dict[str, Any]] = None,
        incident_description: str = ""
    ) -> LLMResult:
        """
        Analyze incident data and determine root cause using LLM.
        
        Args:
            correlation_result: Output from Phase 3 CorrelationEngine
            detection_result: Output from Phase 2 DetectionEngine (optional)
            incident_description: Incident description text
            
        Returns:
            LLMResult with root cause and recommendations
        """
        # Extract data
        app_id = correlation_result.get("app_id", "unknown")
        incident_time = correlation_result.get("incident_time", datetime.now().isoformat())
        
        # Get anomalies (from detection or correlation)
        if detection_result:
            anomalies = detection_result.get("unified_anomalies", [])
            cross_correlations = detection_result.get("cross_source_correlations", [])
        else:
            anomalies = correlation_result.get("anomalies", [])
            cross_correlations = correlation_result.get("cross_source_correlations", [])
        
        # Get alerts
        alert_analysis = correlation_result.get("alert_analysis", {})
        alerts = alert_analysis.get("all_alerts", [])
        if not alerts:
            alerts = correlation_result.get("alerts", [])
        
        # Build prompt
        user_prompt = PromptBuilder.build_prompt(
            app_id=app_id,
            incident_time=incident_time,
            incident_description=incident_description,
            anomalies=anomalies,
            alerts=alerts,
            cross_correlations=cross_correlations
        )
        
        # Call LLM
        try:
            response = self._call_llm(user_prompt)
            result = self._parse_response(response, app_id, incident_time)
            return result
        except Exception as e:
            # Return error result
            return LLMResult(
                app_id=app_id,
                incident_time=incident_time,
                root_cause=f"LLM analysis failed: {str(e)}",
                confidence=0.0,
                confidence_level="VERY_LOW",
                severity="UNKNOWN",
                provider=self.provider,
                model=self.model,
                raw_response=str(e)
            )
    
    def _call_llm(self, user_prompt: str) -> Dict[str, Any]:
        """Call the LLM API and return response."""
        client = self._get_client()
        
        if self.provider in ["openai", "azure_openai"]:
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": PromptBuilder.SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                response_format={"type": "json_object"}
            )
            
            return {
                "content": response.choices[0].message.content,
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens
            }
        
        elif self.provider == "anthropic":
            response = client.messages.create(
                model=self.model,
                system=PromptBuilder.SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            return {
                "content": response.content[0].text,
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens
            }
    
    def _parse_response(
        self,
        response: Dict[str, Any],
        app_id: str,
        incident_time: str
    ) -> LLMResult:
        """Parse LLM response into structured result."""
        content = response.get("content", "{}")
        
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            # Try to extract JSON from response
            import re
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
            else:
                data = {"root_cause": content, "confidence": 0.5}
        
        # Map confidence to level
        confidence = float(data.get("confidence", 0.5))
        if confidence >= 0.8:
            confidence_level = "HIGH"
        elif confidence >= 0.6:
            confidence_level = "MEDIUM"
        elif confidence >= 0.4:
            confidence_level = "LOW"
        else:
            confidence_level = "VERY_LOW"
        
        return LLMResult(
            app_id=app_id,
            incident_time=incident_time,
            root_cause=data.get("root_cause", "Unable to determine"),
            confidence=confidence,
            confidence_level=confidence_level,
            severity=data.get("severity", "UNKNOWN"),
            evidence=data.get("evidence", []),
            recommended_actions=data.get("recommended_actions", []),
            alternative_causes=data.get("alternative_causes", []),
            provider=self.provider,
            model=self.model,
            prompt_tokens=response.get("prompt_tokens", 0),
            completion_tokens=response.get("completion_tokens", 0),
            raw_response=content
        )


# Factory function for mode selection
def create_rca_engine(mode: str = "heuristic", **kwargs):
    """
    Factory to create RCA engine based on mode.
    
    Args:
        mode: "heuristic" or "llm"
        **kwargs: Additional args for engine initialization
        
    Returns:
        HeuristicEngine or LLMEngine
    """
    if mode.lower() == "heuristic":
        from src.rca.heuristic_engine import HeuristicEngine
        return HeuristicEngine(kwargs.get("rules_path"))
    elif mode.lower() == "llm":
        return LLMEngine(
            provider=kwargs.get("provider", "openai"),
            model=kwargs.get("model"),
            temperature=kwargs.get("temperature", 0.2)
        )
    else:
        raise ValueError(f"Unknown mode: {mode}. Use 'heuristic' or 'llm'")
