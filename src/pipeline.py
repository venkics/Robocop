"""
Robocop RCA Pipeline - Main Entrypoint.

Input:
  1. itam_id (= app_id)
  2. incident_description
  3. incident_raised_time

The pipeline:
  1. Collects data from Elastic + Grafana for the time window
  2. Runs hybrid detection (per-source + cross-source)
  3. Correlates alerts and anomalies
  4. Evaluates heuristic rules (with incident description hints)
  5. Generates RCA report
"""
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Any, Optional
import json
import os
import re


@dataclass
class IncidentInput:
    """Pipeline input - the only 3 things needed."""
    itam_id: str                          # = app_id
    incident_raised_time: datetime        # When incident was raised
    incident_description: str = ""        # Optional description text
    
    # Configurable window
    lookback_hours: int = 24
    aftermath_hours: int = 1
    timezone: str = "UTC"
    
    @property
    def app_id(self) -> str:
        """ITAM ID is the App ID."""
        return self.itam_id
    
    @property
    def window_start(self) -> datetime:
        """Start of data collection window."""
        return self.incident_raised_time - timedelta(hours=self.lookback_hours)
    
    @property
    def window_end(self) -> datetime:
        """End of data collection window."""
        return self.incident_raised_time + timedelta(hours=self.aftermath_hours)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "itam_id": self.itam_id,
            "app_id": self.app_id,
            "incident_raised_time": self.incident_raised_time.isoformat(),
            "incident_description": self.incident_description,
            "lookback_hours": self.lookback_hours,
            "window_start": self.window_start.isoformat(),
            "window_end": self.window_end.isoformat()
        }


@dataclass
class DescriptionHints:
    """Hints extracted from incident description for rule prioritization."""
    keywords: List[str] = field(default_factory=list)
    suggested_categories: List[str] = field(default_factory=list)
    priority_rules: List[str] = field(default_factory=list)
    raw_description: str = ""


class DescriptionAnalyzer:
    """
    Analyzes incident description to extract hints for heuristic matching.
    
    Uses pattern matching to identify:
    - Keywords suggesting specific rule categories
    - Priority rules to evaluate first
    """
    
    # Keyword → Categories/Rules mapping
    KEYWORD_PATTERNS = {
        # Database patterns
        r"(?i)\b(database|db|sql|query|connection\s*pool|jdbc|postgres|mysql|oracle)\b": {
            "categories": ["database", "application"],
            "rules": ["db_connection_exhaustion", "db_p95_latency_degradation"]
        },
        # Memory patterns
        r"(?i)\b(memory|oom|out\s*of\s*memory|heap|gc|garbage\s*collection)\b": {
            "categories": ["memory", "infrastructure"],
            "rules": ["memory_exhaustion", "swap_thrashing"]
        },
        # CPU patterns
        r"(?i)\b(cpu|processor|high\s*cpu|cpu\s*spike|cpu\s*100)\b": {
            "categories": ["cpu", "infrastructure"],
            "rules": ["cpu_saturation"]
        },
        # Timeout/Latency patterns
        r"(?i)\b(timeout|slow|latency|response\s*time|delay|hanging)\b": {
            "categories": ["latency", "application"],
            "rules": ["downstream_timeout", "latency_spike", "external_p99_timeout"]
        },
        # Error patterns
        r"(?i)\b(error|exception|failure|failed|500|503|502)\b": {
            "categories": ["errors", "application"],
            "rules": ["elevated_error_rate"]
        },
        # External service patterns
        r"(?i)\b(external|downstream|upstream|api\s*call|third\s*party|payment|integration)\b": {
            "categories": ["external", "application"],
            "rules": ["downstream_timeout", "external_p99_timeout"]
        },
        # Disk patterns
        r"(?i)\b(disk|storage|io|filesystem|space|full)\b": {
            "categories": ["disk", "infrastructure"],
            "rules": ["disk_io_saturation", "filesystem_exhaustion"]
        },
        # Network patterns
        r"(?i)\b(network|connection|socket|packet|tcp|port)\b": {
            "categories": ["network", "infrastructure"],
            "rules": ["network_error_spike", "fd_exhaustion"]
        },
        # File descriptor patterns
        r"(?i)\b(file\s*descriptor|fd|too\s*many\s*open\s*files|ulimit)\b": {
            "categories": ["fd", "process"],
            "rules": ["fd_exhaustion"]
        },
        # Thread patterns
        r"(?i)\b(thread|threadpool|deadlock|blocked\s*thread)\b": {
            "categories": ["thread", "process"],
            "rules": ["thread_exhaustion"]
        }
    }
    
    def analyze(self, description: str) -> DescriptionHints:
        """Analyze incident description and extract hints."""
        hints = DescriptionHints(raw_description=description)
        
        if not description:
            return hints
        
        seen_categories = set()
        seen_rules = set()
        
        for pattern, mapping in self.KEYWORD_PATTERNS.items():
            if re.search(pattern, description):
                # Extract keywords that matched
                matches = re.findall(pattern, description)
                hints.keywords.extend([m.lower() if isinstance(m, str) else m[0].lower() for m in matches])
                
                # Add categories
                for cat in mapping.get("categories", []):
                    if cat not in seen_categories:
                        hints.suggested_categories.append(cat)
                        seen_categories.add(cat)
                
                # Add priority rules
                for rule in mapping.get("rules", []):
                    if rule not in seen_rules:
                        hints.priority_rules.append(rule)
                        seen_rules.add(rule)
        
        return hints


class RobocopPipeline:
    """
    Main Robocop RCA Pipeline.
    
    Usage:
        pipeline = RobocopPipeline()
        result = pipeline.run(
            itam_id="50540",
            incident_raised_time=datetime.now(timezone.utc),
            incident_description="Application latency spike, database queries slow"
        )
    """
    
    def __init__(
        self,
        elastic_host: Optional[str] = None,
        grafana_url: Optional[str] = None,
        rules_path: Optional[str] = None
    ):
        """
        Initialize pipeline with data source configurations.
        
        Args:
            elastic_host: Elasticsearch host URL
            grafana_url: Grafana API URL
            rules_path: Path to heuristic rules YAML
        """
        self.elastic_host = elastic_host or os.getenv("ELASTIC_HOST", "")
        self.grafana_url = grafana_url or os.getenv("GRAFANA_URL", "")
        self.rules_path = rules_path or "config/rules/heuristic_rules.yaml"
        
        self.description_analyzer = DescriptionAnalyzer()
        
        # Lazy imports to avoid circular dependencies
        self._collectors = None
        self._detection_engine = None
        self._correlation_engine = None
        self._heuristic_engine = None
    
    def run(
        self,
        itam_id: str,
        incident_raised_time: datetime,
        incident_description: str = "",
        lookback_hours: int = 24,
        mode: str = "heuristic"
    ) -> Dict[str, Any]:
        """
        Run the full RCA pipeline.
        
        Args:
            itam_id: ITAM ID (= App ID)
            incident_raised_time: When incident was raised (UTC)
            incident_description: Text description of the incident
            lookback_hours: Hours to look back from incident time
            mode: RCA mode - "heuristic" or "llm"
            
        Returns:
            RCA result with root cause, confidence, and actions
        """
        # Create input object
        incident = IncidentInput(
            itam_id=itam_id,
            incident_raised_time=incident_raised_time,
            incident_description=incident_description,
            lookback_hours=lookback_hours
        )
        
        print(f"\n{'='*60}")
        print(f"🚀 Robocop RCA Pipeline")
        print(f"{'='*60}")
        print(f"   ITAM ID: {incident.itam_id}")
        print(f"   Incident Time: {incident.incident_raised_time}")
        print(f"   Window: {incident.window_start} → {incident.window_end}")
        print(f"   Mode: {mode.upper()}")
        
        # Step 1: Analyze description for hints
        print(f"\n📝 Step 1: Analyzing incident description...")
        hints = self.description_analyzer.analyze(incident_description)
        if hints.priority_rules:
            print(f"   Keywords detected: {', '.join(hints.keywords[:5])}")
            print(f"   Priority rules: {', '.join(hints.priority_rules[:3])}")
        else:
            print(f"   No specific patterns detected in description")
        
        # Step 2: Collect data
        print(f"\n📊 Step 2: Collecting data from Elastic + Grafana...")
        collected_data = self._collect_data(incident)
        
        # Step 3: Run hybrid detection
        print(f"\n🔍 Step 3: Running hybrid anomaly detection...")
        detection_result = self._run_detection(collected_data)
        
        # Step 4: Correlate signals
        print(f"\n🔗 Step 4: Correlating alerts and anomalies...")
        correlation_result = self._run_correlation(detection_result, collected_data)
        
        # Step 5: RCA Extraction (mode-based)
        if mode.lower() == "llm":
            print(f"\n🤖 Step 5: Running LLM-based RCA...")
            rca_result = self._run_llm(correlation_result, detection_result, incident_description)
        else:
            print(f"\n🎯 Step 5: Evaluating heuristic rules...")
            rca_result = self._run_heuristics(correlation_result, hints)
        
        # Step 6: Generate report
        print(f"\n📋 Step 6: Generating RCA report...")
        report = self._generate_report(incident, rca_result, hints, mode)
        
        print(f"\n{'='*60}")
        print(f"✅ Pipeline Complete")
        print(f"{'='*60}")
        
        return report
    
    def _collect_data(self, incident: IncidentInput) -> Dict[str, Any]:
        """Collect data from all sources."""
        # Import collectors
        try:
            from src.collectors.elastic_apm_traces import ElasticAPMTracesCollector
            from src.collectors.elastic_metricbeat_system import ElasticMetricbeatSystemCollector
            from src.collectors.elastic_metricbeat_process import ElasticMetricbeatProcessCollector
            from src.collectors.grafana_alerts import GrafanaAlertsCollector
            
            # Collect from each source
            traces = ElasticAPMTracesCollector(self.elastic_host).collect(
                app_id=incident.app_id,
                start_time=incident.window_start,
                end_time=incident.window_end
            )
            
            system = ElasticMetricbeatSystemCollector(self.elastic_host).collect(
                app_id=incident.app_id,
                start_time=incident.window_start,
                end_time=incident.window_end
            )
            
            process = ElasticMetricbeatProcessCollector(self.elastic_host).collect(
                app_id=incident.app_id,
                start_time=incident.window_start,
                end_time=incident.window_end
            )
            
            alerts = GrafanaAlertsCollector(self.grafana_url).collect(
                app_id=incident.app_id,
                start_time=incident.window_start,
                end_time=incident.window_end
            )
            
            print(f"   Traces: {len(traces)} records")
            print(f"   System: {len(system)} records")
            print(f"   Process: {len(process)} records")
            print(f"   Alerts: {len(alerts)} records")
            
            return {
                "traces": traces,
                "system": system,
                "process": process,
                "alerts": alerts
            }
        except Exception as e:
            print(f"   ⚠️ Collection error: {e}")
            print(f"   Using empty data (run synthetic loader first if testing)")
            return {"traces": [], "system": [], "process": [], "alerts": []}
    
    def _run_detection(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Run hybrid detection across all sources."""
        try:
            from src.detection.hybrid_detection_engine import HybridDetectionEngine
            
            engine = HybridDetectionEngine()
            result = engine.detect(
                traces_data=data.get("traces", []),
                system_data=data.get("system", []),
                process_data=data.get("process", [])
            )
            
            print(f"   Trace anomalies: {len(result.trace_anomalies)}")
            print(f"   System anomalies: {len(result.system_anomalies)}")
            print(f"   Process anomalies: {len(result.process_anomalies)}")
            print(f"   Cross-source correlations: {len(result.cross_source_correlations)}")
            
            return result.to_dict()
        except Exception as e:
            print(f"   ⚠️ Detection error: {e}")
            return {"unified_anomalies": [], "cross_source_correlations": []}
    
    def _run_correlation(self, detection_result: Dict, data: Dict) -> Dict[str, Any]:
        """Correlate detection results with alerts."""
        try:
            from src.correlation.correlation_engine import CorrelationEngine
            
            engine = CorrelationEngine()
            result = engine.correlate(
                detection_result=detection_result,
                alerts=data.get("alerts", [])
            )
            
            print(f"   Timeline events: {len(result.get('timeline', []))}")
            print(f"   Alert insights: {len(result.get('alert_analysis', {}).get('insights', []))}")
            
            return result
        except Exception as e:
            print(f"   ⚠️ Correlation error: {e}")
            # Build minimal correlation result
            return {
                "anomalies": detection_result.get("unified_anomalies", []),
                "alert_analysis": {"total_alerts": len(data.get("alerts", []))}
            }
    
    def _run_heuristics(self, correlation_result: Dict, hints: DescriptionHints) -> Dict[str, Any]:
        """Evaluate heuristic rules with description hints."""
        try:
            from src.rca.heuristic_engine import HeuristicEngine
            
            engine = HeuristicEngine(self.rules_path)
            
            # Pass hints for rule prioritization
            result = engine.evaluate(
                correlation_result=correlation_result
            )
            
            # Boost confidence for priority rules from description
            if hints.priority_rules and result.primary_match:
                if result.primary_match.rule_id in hints.priority_rules:
                    # Boost by 10% for description match
                    boost = 0.10
                    old_conf = result.primary_match.confidence
                    result.primary_match.confidence = min(1.0, old_conf + boost)
                    result.primary_match.evidence_summary.append(
                        f"[Description Match] Incident description mentions '{', '.join(hints.keywords[:3])}' (+{boost:.0%})"
                    )
                    print(f"   📝 Description boost applied: {old_conf:.0%} → {result.primary_match.confidence:.0%}")
            
            print(f"   Rules matched: {len(result.all_matches)}")
            if result.primary_match:
                print(f"   Primary: {result.primary_match.rule_name} ({result.primary_match.confidence:.0%})")
            
            return result.to_dict()
        except Exception as e:
            print(f"   ⚠️ Heuristics error: {e}")
            return {"primary_match": None, "all_matches": []}
    
    def _run_llm(
        self,
        correlation_result: Dict,
        detection_result: Dict,
        incident_description: str
    ) -> Dict[str, Any]:
        """Run LLM-based RCA analysis."""
        try:
            from src.rca.llm_engine import LLMEngine
            
            # Get provider settings from environment
            provider = os.getenv("LLM_PROVIDER", "openai")
            model = os.getenv("LLM_MODEL", None)
            
            engine = LLMEngine(provider=provider, model=model)
            
            result = engine.analyze(
                correlation_result=correlation_result,
                detection_result=detection_result,
                incident_description=incident_description
            )
            
            print(f"   Provider: {result.provider} ({result.model})")
            print(f"   Root cause: {result.root_cause[:60]}...")
            print(f"   Confidence: {result.confidence:.0%} ({result.confidence_level})")
            print(f"   Tokens used: {result.prompt_tokens + result.completion_tokens}")
            
            return result.to_dict()
        except Exception as e:
            print(f"   ⚠️ LLM error: {e}")
            return {
                "root_cause": f"LLM analysis failed: {str(e)}",
                "confidence": 0,
                "confidence_level": "VERY_LOW",
                "severity": "UNKNOWN",
                "evidence": [],
                "recommended_actions": []
            }
    
    def _generate_report(
        self,
        incident: IncidentInput,
        rca_result: Dict,
        hints: DescriptionHints,
        mode: str = "heuristic"
    ) -> Dict[str, Any]:
        """Generate final RCA report."""
        
        if mode.lower() == "llm":
            # LLM result format
            report = {
                "incident": incident.to_dict(),
                "mode": "llm",
                "description_analysis": {
                    "keywords": hints.keywords,
                    "suggested_categories": hints.suggested_categories
                },
                "rca": {
                    "root_cause": rca_result.get("root_cause", "Unable to determine"),
                    "confidence": rca_result.get("confidence", 0),
                    "confidence_level": rca_result.get("confidence_level", "VERY_LOW"),
                    "severity": rca_result.get("severity", "UNKNOWN"),
                    "match_type": "llm"
                },
                "evidence": rca_result.get("evidence", []),
                "actions": rca_result.get("recommended_actions", []),
                "alternative_causes": rca_result.get("alternative_causes", []),
                "llm_metadata": rca_result.get("llm_metadata", {})
            }
        else:
            # Heuristic result format
            primary = rca_result.get("primary_match", {})
            report = {
                "incident": incident.to_dict(),
                "mode": "heuristic",
                "description_analysis": {
                    "keywords": hints.keywords,
                    "suggested_categories": hints.suggested_categories,
                    "description_matched_rule": primary.get("rule_id") in hints.priority_rules if primary else False
                },
                "rca": {
                    "root_cause": primary.get("rule_name", "Unable to determine") if primary else "No match found",
                    "confidence": primary.get("confidence", 0) if primary else 0,
                    "confidence_level": primary.get("confidence_level", "VERY_LOW") if primary else "VERY_LOW",
                    "severity": primary.get("severity", "UNKNOWN") if primary else "UNKNOWN",
                    "match_type": primary.get("match_type", "none") if primary else "none",
                    "conditions_met": primary.get("conditions_met", 0) if primary else 0,
                    "total_conditions": primary.get("total_conditions", 0) if primary else 0
                },
                "evidence": primary.get("evidence_summary", []) if primary else [],
                "actions": primary.get("actions", []) if primary else [],
                "all_matches": [
                    {"rule": m.get("rule_name"), "confidence": m.get("confidence")}
                    for m in rca_result.get("all_matches", [])[:5]
                ]
            }
        
        return report


# CLI Entrypoint
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Robocop RCA Pipeline")
    parser.add_argument("--itam-id", required=True, help="ITAM ID (= App ID)")
    parser.add_argument("--time", required=True, help="Incident time (ISO format, UTC)")
    parser.add_argument("--description", default="", help="Incident description")
    parser.add_argument("--lookback", type=int, default=24, help="Lookback hours")
    parser.add_argument("--mode", choices=["heuristic", "llm"], default="heuristic",
                        help="RCA mode: heuristic (rule-based) or llm (AI-powered)")
    parser.add_argument("--format", choices=["json", "markdown", "html"], default="json",
                        help="Output format: json, markdown, or html")
    parser.add_argument("--output", default="rca_report", help="Output file (extension auto-added)")
    
    args = parser.parse_args()
    
    # Parse incident time
    incident_time = datetime.fromisoformat(args.time.replace("Z", "+00:00"))
    
    # Run pipeline
    pipeline = RobocopPipeline()
    result = pipeline.run(
        itam_id=args.itam_id,
        incident_raised_time=incident_time,
        incident_description=args.description,
        lookback_hours=args.lookback,
        mode=args.mode
    )
    
    # Generate formatted report
    try:
        from src.report.report_generator import ReportGenerator, ReportFormat
        
        generator = ReportGenerator()
        report = generator.generate(result)
        
        format_map = {
            "json": ReportFormat.JSON,
            "markdown": ReportFormat.MARKDOWN,
            "html": ReportFormat.HTML
        }
        
        output_path = generator.save(report, args.output, format_map[args.format])
        print(f"\n💾 Report saved to: {output_path}")
        
        # Print summary
        print(f"\n📋 Report Summary:")
        print(f"   Root Cause: {report.executive_summary.root_cause}")
        print(f"   Confidence: {report.executive_summary.confidence:.0%} ({report.executive_summary.confidence_level})")
        print(f"   Severity: {report.executive_summary.severity}")
        print(f"   Evidence items: {len(report.evidence)}")
        print(f"   Actions: {len(report.actions)}")
        
    except ImportError:
        # Fallback to simple JSON if report module not available
        with open(args.output + ".json", "w") as f:
            json.dump(result, f, indent=2)
        print(f"\n💾 Report saved to: {args.output}.json")


