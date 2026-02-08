"""
RCA Report Generator - Phase 5 of Robocop RCA Pipeline.

Generates formatted reports from both Heuristic and LLM RCA results.
Supports multiple output formats: JSON, Markdown, HTML.

Key Features:
1. Executive Summary - High-level incident overview
2. Evidence Collection - Formatted anomaly and alert details
3. Timeline Reconstruction - Chronological event sequence
4. Recommended Actions - Prioritized remediation steps
"""
import os
import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class ReportFormat(Enum):
    """Supported report output formats."""
    JSON = "json"
    MARKDOWN = "markdown"
    HTML = "html"


@dataclass
class ExecutiveSummary:
    """Executive summary section of the report."""
    incident_id: str
    app_id: str
    incident_time: str
    root_cause: str
    confidence: float
    confidence_level: str
    severity: str
    mode: str  # heuristic or llm
    summary_text: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "incident_id": self.incident_id,
            "app_id": self.app_id,
            "incident_time": self.incident_time,
            "root_cause": self.root_cause,
            "confidence": self.confidence,
            "confidence_level": self.confidence_level,
            "severity": self.severity,
            "analysis_mode": self.mode,
            "summary": self.summary_text
        }


@dataclass
class TimelineEvent:
    """Single event in the incident timeline."""
    timestamp: str
    event_type: str  # anomaly, alert, changepoint
    source: str
    description: str
    severity: str = "INFO"
    metric: str = ""
    value: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "type": self.event_type,
            "source": self.source,
            "description": self.description,
            "severity": self.severity,
            "metric": self.metric,
            "value": self.value
        }


@dataclass
class EvidenceItem:
    """Single piece of evidence supporting the RCA."""
    category: str  # metric, alert, correlation
    description: str
    source: str
    weight: float = 1.0
    details: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "description": self.description,
            "source": self.source,
            "weight": self.weight,
            "details": self.details
        }


@dataclass
class RecommendedAction:
    """Recommended remediation action."""
    priority: int
    action: str
    reason: str
    category: str = "general"  # immediate, short_term, long_term
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "priority": self.priority,
            "action": self.action,
            "reason": self.reason,
            "category": self.category
        }


@dataclass
class RCAReport:
    """Complete RCA Report structure."""
    executive_summary: ExecutiveSummary
    timeline: List[TimelineEvent] = field(default_factory=list)
    evidence: List[EvidenceItem] = field(default_factory=list)
    actions: List[RecommendedAction] = field(default_factory=list)
    alternative_causes: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "executive_summary": self.executive_summary.to_dict(),
            "timeline": [e.to_dict() for e in self.timeline],
            "evidence": [e.to_dict() for e in self.evidence],
            "recommended_actions": [a.to_dict() for a in self.actions],
            "alternative_causes": self.alternative_causes,
            "metadata": self.metadata
        }


class ReportGenerator:
    """
    Generates formatted RCA reports from pipeline output.
    
    Usage:
        generator = ReportGenerator()
        report = generator.generate(pipeline_result)
        
        # Export to different formats
        json_output = generator.to_json(report)
        md_output = generator.to_markdown(report)
        html_output = generator.to_html(report)
    """
    
    # Severity emoji mapping
    SEVERITY_ICONS = {
        "CRITICAL": "🔴",
        "HIGH": "🟠",
        "MEDIUM": "🟡",
        "LOW": "🟢",
        "UNKNOWN": "⚪"
    }
    
    # Confidence level descriptions
    CONFIDENCE_DESC = {
        "HIGH": "Strong evidence supports this conclusion",
        "MEDIUM": "Moderate evidence with some uncertainty",
        "LOW": "Limited evidence, further investigation recommended",
        "VERY_LOW": "Insufficient evidence, treat as hypothesis"
    }
    
    def generate(self, pipeline_result: Dict[str, Any]) -> RCAReport:
        """
        Generate RCA report from pipeline output.
        
        Args:
            pipeline_result: Output from RobocopPipeline.run()
            
        Returns:
            Structured RCAReport object
        """
        incident = pipeline_result.get("incident", {})
        rca = pipeline_result.get("rca", {})
        mode = pipeline_result.get("mode", "heuristic")
        
        # Build executive summary
        summary = self._build_executive_summary(incident, rca, mode)
        
        # Build timeline from evidence
        timeline = self._build_timeline(pipeline_result)
        
        # Build evidence list
        evidence = self._build_evidence(pipeline_result)
        
        # Build actions
        actions = self._build_actions(pipeline_result)
        
        # Get alternative causes (LLM mode only)
        alternatives = pipeline_result.get("alternative_causes", [])
        
        # Build metadata
        metadata = {
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "pipeline_version": "1.0.0",
            "mode": mode,
            "description_analysis": pipeline_result.get("description_analysis", {})
        }
        
        if mode == "llm":
            metadata["llm_metadata"] = pipeline_result.get("llm_metadata", {})
        
        return RCAReport(
            executive_summary=summary,
            timeline=timeline,
            evidence=evidence,
            actions=actions,
            alternative_causes=alternatives,
            metadata=metadata
        )
    
    def _build_executive_summary(
        self,
        incident: Dict,
        rca: Dict,
        mode: str
    ) -> ExecutiveSummary:
        """Build executive summary from RCA result."""
        
        confidence = rca.get("confidence", 0)
        confidence_level = rca.get("confidence_level", "VERY_LOW")
        severity = rca.get("severity", "UNKNOWN")
        root_cause = rca.get("root_cause", "Unable to determine")
        
        # Generate summary text
        summary_text = self._generate_summary_text(
            root_cause=root_cause,
            confidence=confidence,
            confidence_level=confidence_level,
            severity=severity,
            mode=mode
        )
        
        return ExecutiveSummary(
            incident_id=incident.get("itam_id", "unknown"),
            app_id=incident.get("app_id", incident.get("itam_id", "unknown")),
            incident_time=incident.get("incident_raised_time", ""),
            root_cause=root_cause,
            confidence=confidence,
            confidence_level=confidence_level,
            severity=severity,
            mode=mode,
            summary_text=summary_text
        )
    
    def _generate_summary_text(
        self,
        root_cause: str,
        confidence: float,
        confidence_level: str,
        severity: str,
        mode: str
    ) -> str:
        """Generate human-readable summary text."""
        
        conf_desc = self.CONFIDENCE_DESC.get(confidence_level, "")
        mode_desc = "rule-based heuristics" if mode == "heuristic" else "AI/LLM analysis"
        
        return (
            f"Analysis using {mode_desc} identified **{root_cause}** as the most probable "
            f"root cause with {confidence:.0%} confidence ({confidence_level}). "
            f"Severity: {severity}. {conf_desc}."
        )
    
    def _build_timeline(self, result: Dict) -> List[TimelineEvent]:
        """Build chronological timeline of events."""
        events = []
        
        evidence_items = result.get("evidence", [])
        for item in evidence_items:
            if isinstance(item, str):
                # Parse evidence string
                events.append(TimelineEvent(
                    timestamp="",  # Will be sorted later
                    event_type="evidence",
                    source="analysis",
                    description=item
                ))
            elif isinstance(item, dict):
                events.append(TimelineEvent(
                    timestamp=item.get("timestamp", ""),
                    event_type=item.get("type", "evidence"),
                    source=item.get("source", "unknown"),
                    description=item.get("description", str(item)),
                    severity=item.get("severity", "INFO"),
                    metric=item.get("metric", ""),
                    value=item.get("value", 0)
                ))
        
        # Sort by timestamp if available
        events.sort(key=lambda e: e.timestamp if e.timestamp else "zzz")
        
        return events
    
    def _build_evidence(self, result: Dict) -> List[EvidenceItem]:
        """Build formatted evidence list."""
        evidence = []
        
        evidence_items = result.get("evidence", [])
        for i, item in enumerate(evidence_items):
            if isinstance(item, str):
                # Categorize based on content
                category = "general"
                if any(kw in item.lower() for kw in ["latency", "cpu", "memory", "disk"]):
                    category = "metric"
                elif any(kw in item.lower() for kw in ["alert", "fired", "triggered"]):
                    category = "alert"
                elif any(kw in item.lower() for kw in ["correlation", "host", "neighbor"]):
                    category = "correlation"
                
                evidence.append(EvidenceItem(
                    category=category,
                    description=item,
                    source="analysis",
                    weight=1.0 - (i * 0.05)  # Decreasing weight
                ))
            elif isinstance(item, dict):
                evidence.append(EvidenceItem(
                    category=item.get("category", "general"),
                    description=item.get("description", str(item)),
                    source=item.get("source", "unknown"),
                    weight=item.get("weight", 1.0),
                    details=item.get("details", {})
                ))
        
        return evidence
    
    def _build_actions(self, result: Dict) -> List[RecommendedAction]:
        """Build recommended actions list."""
        actions = []
        
        action_items = result.get("actions", [])
        for i, item in enumerate(action_items):
            if isinstance(item, dict):
                # LLM format: {priority, action, reason}
                actions.append(RecommendedAction(
                    priority=item.get("priority", i + 1),
                    action=item.get("action", item.get("description", "")),
                    reason=item.get("reason", item.get("rationale", "")),
                    category=item.get("category", "immediate" if i < 2 else "short_term")
                ))
            elif isinstance(item, str):
                # Heuristic format: simple string
                actions.append(RecommendedAction(
                    priority=i + 1,
                    action=item,
                    reason="",
                    category="immediate" if i < 2 else "short_term"
                ))
        
        # Sort by priority
        actions.sort(key=lambda a: a.priority)
        
        return actions
    
    # ========== OUTPUT FORMATS ==========
    
    def to_json(self, report: RCAReport, pretty: bool = True) -> str:
        """Export report as JSON string."""
        if pretty:
            return json.dumps(report.to_dict(), indent=2)
        return json.dumps(report.to_dict())
    
    def to_markdown(self, report: RCAReport) -> str:
        """Export report as Markdown."""
        summary = report.executive_summary
        icon = self.SEVERITY_ICONS.get(summary.severity, "⚪")
        
        lines = [
            f"# RCA Report: {summary.app_id}",
            "",
            f"**Generated:** {report.metadata.get('generated_at', 'N/A')}  ",
            f"**Mode:** {summary.mode.upper()}",
            "",
            "---",
            "",
            "## Executive Summary",
            "",
            f"{icon} **Root Cause:** {summary.root_cause}",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Confidence | {summary.confidence:.0%} ({summary.confidence_level}) |",
            f"| Severity | {summary.severity} |",
            f"| Incident Time | {summary.incident_time} |",
            f"| App ID | {summary.app_id} |",
            "",
            f"> {summary.summary_text}",
            "",
        ]
        
        # Evidence section
        if report.evidence:
            lines.extend([
                "---",
                "",
                "## Supporting Evidence",
                "",
            ])
            for i, ev in enumerate(report.evidence, 1):
                weight_bar = "█" * int(ev.weight * 5) + "░" * (5 - int(ev.weight * 5))
                lines.append(f"{i}. **[{ev.category.upper()}]** {ev.description}")
                lines.append(f"   - Source: {ev.source} | Weight: {weight_bar}")
                lines.append("")
        
        # Actions section
        if report.actions:
            lines.extend([
                "---",
                "",
                "## Recommended Actions",
                "",
            ])
            for action in report.actions:
                priority_icon = "🚨" if action.priority <= 1 else "⚡" if action.priority <= 3 else "📋"
                lines.append(f"{priority_icon} **P{action.priority}:** {action.action}")
                if action.reason:
                    lines.append(f"   - *{action.reason}*")
                lines.append("")
        
        # Alternative causes (LLM mode)
        if report.alternative_causes:
            lines.extend([
                "---",
                "",
                "## Alternative Hypotheses",
                "",
            ])
            for alt in report.alternative_causes:
                prob = alt.get("probability", 0)
                cause = alt.get("cause", "Unknown")
                reason = alt.get("why_less_likely", "")
                lines.append(f"- **{cause}** ({prob:.0%} probability)")
                if reason:
                    lines.append(f"  - Less likely because: {reason}")
            lines.append("")
        
        # Timeline section
        if report.timeline:
            lines.extend([
                "---",
                "",
                "## Timeline",
                "",
                "| Time | Type | Description |",
                "|------|------|-------------|",
            ])
            for event in report.timeline[:10]:  # Limit to 10 events
                ts = event.timestamp[:19] if event.timestamp else "N/A"
                lines.append(f"| {ts} | {event.event_type} | {event.description[:50]}... |")
            lines.append("")
        
        return "\n".join(lines)
    
    def to_html(self, report: RCAReport) -> str:
        """Export report as HTML with inline CSS."""
        summary = report.executive_summary
        
        severity_colors = {
            "CRITICAL": "#dc3545",
            "HIGH": "#fd7e14",
            "MEDIUM": "#ffc107",
            "LOW": "#28a745",
            "UNKNOWN": "#6c757d"
        }
        severity_color = severity_colors.get(summary.severity, "#6c757d")
        
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>RCA Report - {summary.app_id}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ 
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f5f5;
            padding: 2rem;
        }}
        .container {{ max-width: 900px; margin: 0 auto; }}
        .card {{
            background: white;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            padding: 2rem;
            margin-bottom: 1.5rem;
        }}
        h1 {{ color: #1a1a2e; margin-bottom: 0.5rem; }}
        h2 {{ color: #16213e; margin-bottom: 1rem; border-bottom: 2px solid #eee; padding-bottom: 0.5rem; }}
        .badge {{
            display: inline-block;
            padding: 0.25rem 0.75rem;
            border-radius: 20px;
            font-size: 0.85rem;
            font-weight: 600;
        }}
        .severity {{ background: {severity_color}; color: white; }}
        .mode {{ background: #6f42c1; color: white; }}
        .confidence {{ background: #17a2b8; color: white; }}
        .root-cause {{
            font-size: 1.5rem;
            color: #1a1a2e;
            margin: 1rem 0;
            padding: 1rem;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-radius: 8px;
        }}
        .summary {{ background: #f8f9fa; padding: 1rem; border-radius: 8px; margin-top: 1rem; }}
        .evidence-item {{
            padding: 1rem;
            border-left: 4px solid #667eea;
            background: #f8f9fa;
            margin-bottom: 0.5rem;
            border-radius: 0 8px 8px 0;
        }}
        .action-item {{
            padding: 1rem;
            background: #fff3cd;
            border-radius: 8px;
            margin-bottom: 0.5rem;
        }}
        .action-item.priority-1 {{ background: #f8d7da; }}
        .action-item.priority-2 {{ background: #fff3cd; }}
        .action-item.priority-3 {{ background: #d4edda; }}
        .meta {{ color: #6c757d; font-size: 0.85rem; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 1rem; }}
        th, td {{ padding: 0.75rem; text-align: left; border-bottom: 1px solid #eee; }}
        th {{ background: #f8f9fa; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="card">
            <h1>🔍 RCA Report</h1>
            <p class="meta">
                App ID: <strong>{summary.app_id}</strong> | 
                Incident Time: <strong>{summary.incident_time}</strong> |
                Generated: {report.metadata.get('generated_at', 'N/A')}
            </p>
            <div style="margin-top: 1rem;">
                <span class="badge severity">{summary.severity}</span>
                <span class="badge mode">{summary.mode.upper()}</span>
                <span class="badge confidence">{summary.confidence:.0%} Confidence</span>
            </div>
            <div class="root-cause">
                <strong>Root Cause:</strong> {summary.root_cause}
            </div>
            <div class="summary">
                {summary.summary_text}
            </div>
        </div>
"""
        
        # Evidence section
        if report.evidence:
            html += """
        <div class="card">
            <h2>📊 Supporting Evidence</h2>
"""
            for ev in report.evidence:
                html += f"""
            <div class="evidence-item">
                <strong>[{ev.category.upper()}]</strong> {ev.description}
                <div class="meta">Source: {ev.source}</div>
            </div>
"""
            html += "        </div>\n"
        
        # Actions section
        if report.actions:
            html += """
        <div class="card">
            <h2>🎯 Recommended Actions</h2>
"""
            for action in report.actions:
                priority_class = f"priority-{min(action.priority, 3)}"
                html += f"""
            <div class="action-item {priority_class}">
                <strong>P{action.priority}:</strong> {action.action}
                {"<div class='meta'>" + action.reason + "</div>" if action.reason else ""}
            </div>
"""
            html += "        </div>\n"
        
        # Close HTML
        html += """
    </div>
</body>
</html>
"""
        return html
    
    def save(
        self,
        report: RCAReport,
        output_path: str,
        format: ReportFormat = ReportFormat.JSON
    ) -> str:
        """
        Save report to file.
        
        Args:
            report: RCAReport to save
            output_path: Path for output file (extension auto-added if needed)
            format: Output format
            
        Returns:
            Path to saved file
        """
        # Ensure correct extension
        ext_map = {
            ReportFormat.JSON: ".json",
            ReportFormat.MARKDOWN: ".md",
            ReportFormat.HTML: ".html"
        }
        
        expected_ext = ext_map[format]
        if not output_path.endswith(expected_ext):
            output_path = output_path.rsplit(".", 1)[0] + expected_ext
        
        # Generate content
        if format == ReportFormat.JSON:
            content = self.to_json(report)
        elif format == ReportFormat.MARKDOWN:
            content = self.to_markdown(report)
        elif format == ReportFormat.HTML:
            content = self.to_html(report)
        else:
            raise ValueError(f"Unsupported format: {format}")
        
        # Write to file
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "w") as f:
            f.write(content)
        
        return output_path
