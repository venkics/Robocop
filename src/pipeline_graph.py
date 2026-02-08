"""
LangGraph-based RCA Pipeline - Robocop.

Converts the linear pipeline to a StateGraph for:
1. Execution visualization in Streamlit UI
2. Node status tracking (completed, running, pending)
3. Conditional branching (heuristic vs LLM mode)
4. Built-in graph export for diagrams

Usage:
    from src.pipeline_graph import RobocopGraph
    
    graph = RobocopGraph()
    result = graph.run(
        itam_id="50540",
        incident_time="2024-11-30T14:30:00Z",
        description="Database slow",
        mode="heuristic"
    )
"""
import os
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional, TypedDict, Annotated
from enum import Enum

from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages


# ============== STATE DEFINITION ==============

class NodeStatus(Enum):
    """Execution status of a node."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class PipelineState(TypedDict):
    """
    State that flows through the LangGraph pipeline.
    
    This TypedDict defines all data shared between nodes.
    """
    # Input parameters
    itam_id: str
    app_id: str
    incident_time: str
    incident_description: str
    lookback_hours: int
    mode: str  # "heuristic" or "llm"
    use_demo: bool  # If True, load from sample JSON files instead of Elastic
    
    # Time window
    window_start: str
    window_end: str
    
    # Collected data
    traces_data: List[Dict]
    system_data: List[Dict]
    process_data: List[Dict]
    alerts_data: List[Dict]
    
    # Detection results
    detection_result: Dict
    anomalies: List[Dict]
    cross_correlations: List[Dict]
    
    # Correlation results
    correlation_result: Dict
    timeline: List[Dict]
    alert_analysis: Dict
    
    # Description analysis
    keywords: List[str]
    priority_rules: List[str]
    
    # RCA results
    rca_result: Dict
    root_cause: str
    confidence: float
    confidence_level: str
    severity: str
    evidence: List[str]
    actions: List[Dict]
    
    # Final report
    report: Dict
    
    # Execution tracking
    node_statuses: Dict[str, str]
    execution_log: List[str]
    errors: List[str]


# ============== NODE FUNCTIONS ==============

def initialize_node(state: PipelineState) -> PipelineState:
    """Initialize pipeline state and calculate time window."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting pipeline initialization")
    
    # Parse incident time
    incident_time_str = state.get("incident_time", "")
    try:
        if incident_time_str:
            incident_time = datetime.fromisoformat(incident_time_str.replace("Z", "+00:00"))
        else:
            incident_time = datetime.now(timezone.utc)
    except:
        incident_time = datetime.now(timezone.utc)
    
    # Calculate time window
    lookback_hours = state.get("lookback_hours", 24)
    aftermath_hours = 1
    
    window_start = incident_time - timedelta(hours=lookback_hours)
    window_end = incident_time + timedelta(hours=aftermath_hours)
    
    # Analyze description for keywords
    description = state.get("incident_description", "")
    keywords, priority_rules = _analyze_description(description)
    
    log.append(f"[{datetime.utcnow().isoformat()}] Time window: {window_start} → {window_end}")
    log.append(f"[{datetime.utcnow().isoformat()}] Mode: {state.get('mode', 'heuristic')}")
    
    statuses = state.get("node_statuses", {})
    statuses["initialize"] = NodeStatus.COMPLETED.value
    statuses["collect"] = NodeStatus.RUNNING.value
    
    return {
        **state,
        "app_id": state.get("itam_id", "unknown"),
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "keywords": keywords,
        "priority_rules": priority_rules,
        "node_statuses": statuses,
        "execution_log": log,
        "traces_data": [],
        "system_data": [],
        "process_data": [],
        "alerts_data": [],
        "errors": state.get("errors", [])
    }


def collect_node(state: PipelineState) -> PipelineState:
    """Collect data from Elastic/Grafana or demo JSON files."""
    import json
    
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting data collection")
    
    traces = []
    system = []
    process = []
    alerts = []
    errors = state.get("errors", [])
    
    app_id = state.get("app_id", "")
    use_demo = state.get("use_demo", False)
    
    # ========== DEMO MODE: Load from JSON files ==========
    if use_demo:
        log.append(f"[{datetime.utcnow().isoformat()}] 📂 DEMO MODE: Loading from sample_data/*.json")
        
        try:
            sample_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_data")
            
            # Find matching sample files for this app_id
            # Default to db_connection_exhaustion scenario
            scenario = "db_connection_exhaustion"
            
            trace_file = os.path.join(sample_dir, f"{app_id}_{scenario}_traces.json")
            system_file = os.path.join(sample_dir, f"{app_id}_{scenario}_system.json")
            process_file = os.path.join(sample_dir, f"{app_id}_{scenario}_process.json")
            
            if os.path.exists(trace_file):
                with open(trace_file) as f:
                    traces = json.load(f)
                log.append(f"[{datetime.utcnow().isoformat()}] Loaded {len(traces)} traces from {os.path.basename(trace_file)}")
            
            if os.path.exists(system_file):
                with open(system_file) as f:
                    system = json.load(f)
                log.append(f"[{datetime.utcnow().isoformat()}] Loaded {len(system)} system from {os.path.basename(system_file)}")
            
            if os.path.exists(process_file):
                with open(process_file) as f:
                    process = json.load(f)
                log.append(f"[{datetime.utcnow().isoformat()}] Loaded {len(process)} process from {os.path.basename(process_file)}")
            
            if not traces and not system:
                errors.append("Demo mode: No sample data files found")
                
        except Exception as e:
            error_msg = str(e)
            errors.append(f"Demo mode error: {error_msg}")
            log.append(f"[{datetime.utcnow().isoformat()}] Demo error: {error_msg}")
    
    # ========== LIVE MODE: Query Elastic and Grafana ==========
    else:
        window_start = state.get("window_start", "")
        window_end = state.get("window_end", "")
        
        try:
            elastic_host = os.getenv("ELASTIC_HOST", "")
            grafana_url = os.getenv("GRAFANA_URL", "")
            
            if not elastic_host:
                log.append(f"[{datetime.utcnow().isoformat()}] ⚠️ ELASTIC_HOST not set - no data will be collected")
                errors.append("ELASTIC_HOST environment variable not set")
            else:
                from elasticsearch import Elasticsearch
                from src.collectors.simple_elastic import SimpleElasticCollector
                
                # Create ES client
                api_key = os.getenv("ELASTIC_API_KEY", "")
                es_client = Elasticsearch(
                    hosts=[elastic_host],
                    api_key=api_key
                )
                
                start = datetime.fromisoformat(window_start)
                end = datetime.fromisoformat(window_end)
                
                # Use simple collector for pre-aggregated data
                collector = SimpleElasticCollector(es_client, app_id)
                traces = collector.collect_traces(start, end)
                system = collector.collect_system(start, end)
                process = collector.collect_process(start, end)
                
                log.append(f"[{datetime.utcnow().isoformat()}] Elastic: {len(traces)} traces, {len(system)} system, {len(process)} process")
            
            if grafana_url:
                from src.collectors.grafana_alerts import GrafanaAlertsCollector
                
                grafana_api_key = os.getenv("GRAFANA_API_KEY", "")
                alerts = GrafanaAlertsCollector(grafana_url, grafana_api_key, app_id).collect(
                    datetime.fromisoformat(window_start),
                    datetime.fromisoformat(window_end)
                )
                log.append(f"[{datetime.utcnow().isoformat()}] Grafana: {len(alerts)} alerts")
            else:
                log.append(f"[{datetime.utcnow().isoformat()}] ⚠️ GRAFANA_URL not set - no alerts collected")
                
        except Exception as e:
            error_msg = str(e)
            errors.append(f"Collection error: {error_msg}")
            log.append(f"[{datetime.utcnow().isoformat()}] Collection error: {error_msg}")
    
    
    statuses = state.get("node_statuses", {})
    statuses["collect"] = NodeStatus.COMPLETED.value
    statuses["detect"] = NodeStatus.RUNNING.value
    
    return {
        **state,
        "traces_data": traces,
        "system_data": system,
        "process_data": process,
        "alerts_data": alerts,
        "node_statuses": statuses,
        "execution_log": log,
        "errors": errors
    }


def detect_node(state: PipelineState) -> PipelineState:
    """Run hybrid anomaly detection."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting anomaly detection")
    
    detection_result = {}
    anomalies = []
    cross_correlations = []
    errors = state.get("errors", [])
    
    try:
        from src.detection.hybrid_detection_engine import HybridDetectionEngine
        
        engine = HybridDetectionEngine()
        result = engine.detect(
            traces_data=state.get("traces_data", []),
            system_data=state.get("system_data", []),
            process_data=state.get("process_data", [])
        )
        
        detection_result = result.to_dict()
        anomalies = detection_result.get("unified_anomalies", [])
        cross_correlations = detection_result.get("cross_source_correlations", [])
        
        log.append(f"[{datetime.utcnow().isoformat()}] Detected {len(anomalies)} anomalies, {len(cross_correlations)} correlations")
        
    except Exception as e:
        errors.append(f"Detection error: {str(e)}")
        log.append(f"[{datetime.utcnow().isoformat()}] Detection error: {e}")
    
    statuses = state.get("node_statuses", {})
    statuses["detect"] = NodeStatus.COMPLETED.value
    statuses["correlate"] = NodeStatus.RUNNING.value
    
    return {
        **state,
        "detection_result": detection_result,
        "anomalies": anomalies,
        "cross_correlations": cross_correlations,
        "node_statuses": statuses,
        "execution_log": log,
        "errors": errors
    }


def correlate_node(state: PipelineState) -> PipelineState:
    """Correlate detections with alerts."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting correlation")
    
    correlation_result = {}
    timeline = []
    alert_analysis = {}
    errors = state.get("errors", [])
    
    try:
        from src.correlation.correlation_engine import CorrelationEngine
        
        engine = CorrelationEngine()
        result = engine.correlate(
            detection_result=state.get("detection_result", {}),
            alerts=state.get("alerts_data", [])
        )
        
        # CorrelationEngine returns CorrelationResult object - convert to dict
        if hasattr(result, 'to_dict'):
            correlation_result = result.to_dict()
        else:
            correlation_result = result
        
        timeline = correlation_result.get("timeline", [])
        alert_analysis = correlation_result.get("alert_analysis", {})
        
        log.append(f"[{datetime.utcnow().isoformat()}] Timeline: {len(timeline)} events")
        
    except Exception as e:
        errors.append(f"Correlation error: {str(e)}")
        log.append(f"[{datetime.utcnow().isoformat()}] Correlation error: {e}")
        # Build minimal result
        correlation_result = {
            "anomalies": state.get("anomalies", []),
            "alert_analysis": {"total_alerts": len(state.get("alerts_data", []))}
        }
    
    statuses = state.get("node_statuses", {})
    statuses["correlate"] = NodeStatus.COMPLETED.value
    
    # Set next node based on mode
    mode = state.get("mode", "heuristic")
    if mode == "llm":
        statuses["rca_llm"] = NodeStatus.RUNNING.value
        statuses["rca_heuristic"] = NodeStatus.SKIPPED.value
    else:
        statuses["rca_heuristic"] = NodeStatus.RUNNING.value
        statuses["rca_llm"] = NodeStatus.SKIPPED.value
    
    return {
        **state,
        "correlation_result": correlation_result,
        "timeline": timeline,
        "alert_analysis": alert_analysis,
        "node_statuses": statuses,
        "execution_log": log,
        "errors": errors
    }


def rca_heuristic_node(state: PipelineState) -> PipelineState:
    """Run heuristic-based RCA."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Running heuristic RCA")
    
    rca_result = {}
    root_cause = "Unable to determine"
    confidence = 0.0
    confidence_level = "VERY_LOW"
    severity = "UNKNOWN"
    evidence = []
    actions = []
    errors = state.get("errors", [])
    
    try:
        from src.rca.heuristic_engine import HeuristicEngine
        
        engine = HeuristicEngine()
        
        # Merge correlation_result with anomalies from detection_result
        # The heuristic engine needs anomalies to evaluate rules
        correlation_result = state.get("correlation_result", {})
        detection_result = state.get("detection_result", {})
        
        # Add unified_anomalies from detection if not in correlation
        if not correlation_result.get("anomalies") and not correlation_result.get("unified_anomalies"):
            correlation_result["unified_anomalies"] = detection_result.get("unified_anomalies", [])
        
        result = engine.evaluate(
            correlation_result=correlation_result
        )
        
        # Apply description boost
        priority_rules = state.get("priority_rules", [])
        if priority_rules and result.primary_match:
            if result.primary_match.rule_id in priority_rules:
                result.primary_match.confidence = min(1.0, result.primary_match.confidence + 0.10)
                result.primary_match.evidence_summary.append(
                    f"[Description Match] Keywords: {', '.join(state.get('keywords', [])[:3])}"
                )
        
        rca_result = result.to_dict()
        
        if result.primary_match:
            root_cause = result.primary_match.rule_name
            confidence = result.primary_match.confidence
            confidence_level = result.primary_match.confidence_level
            severity = result.primary_match.severity
            evidence = result.primary_match.evidence_summary
            actions = result.primary_match.actions
        
        log.append(f"[{datetime.utcnow().isoformat()}] Heuristic result: {root_cause} ({confidence:.0%})")
        
    except Exception as e:
        errors.append(f"Heuristic RCA error: {str(e)}")
        log.append(f"[{datetime.utcnow().isoformat()}] Heuristic error: {e}")
    
    statuses = state.get("node_statuses", {})
    statuses["rca_heuristic"] = NodeStatus.COMPLETED.value
    statuses["report"] = NodeStatus.RUNNING.value
    
    return {
        **state,
        "rca_result": rca_result,
        "root_cause": root_cause,
        "confidence": confidence,
        "confidence_level": confidence_level,
        "severity": severity,
        "evidence": evidence,
        "actions": actions,
        "node_statuses": statuses,
        "execution_log": log,
        "errors": errors
    }


def rca_llm_node(state: PipelineState) -> PipelineState:
    """Run LLM-based RCA."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Running LLM RCA")
    
    rca_result = {}
    root_cause = "Unable to determine"
    confidence = 0.0
    confidence_level = "VERY_LOW"
    severity = "UNKNOWN"
    evidence = []
    actions = []
    errors = state.get("errors", [])
    
    try:
        from src.rca.llm_engine import LLMEngine
        
        # Auto-detect provider from environment
        provider = os.getenv("LLM_PROVIDER", "")
        if not provider:
            # Auto-detect: Azure takes priority if AZURE_OPENAI_ENDPOINT is set
            if os.getenv("AZURE_OPENAI_ENDPOINT"):
                provider = "azure_openai"
            elif os.getenv("ANTHROPIC_API_KEY"):
                provider = "anthropic"
            else:
                provider = "openai"
        
        model = os.getenv("LLM_MODEL") or os.getenv("AZURE_OPENAI_DEPLOYMENT")
        
        log.append(f"[{datetime.utcnow().isoformat()}] Using LLM provider: {provider}, model: {model}")
        
        engine = LLMEngine(provider=provider, model=model)
        
        result = engine.analyze(
            correlation_result=state.get("correlation_result", {}),
            detection_result=state.get("detection_result", {}),
            incident_description=state.get("incident_description", "")
        )
        
        rca_result = result.to_dict()
        root_cause = result.root_cause
        confidence = result.confidence
        confidence_level = result.confidence_level
        severity = result.severity
        evidence = result.evidence
        actions = result.recommended_actions
        
        log.append(f"[{datetime.utcnow().isoformat()}] LLM result: {root_cause[:50]}... ({confidence:.0%})")
        
    except Exception as e:
        errors.append(f"LLM RCA error: {str(e)}")
        log.append(f"[{datetime.utcnow().isoformat()}] LLM error: {e}")
    
    statuses = state.get("node_statuses", {})
    statuses["rca_llm"] = NodeStatus.COMPLETED.value
    statuses["report"] = NodeStatus.RUNNING.value
    
    return {
        **state,
        "rca_result": rca_result,
        "root_cause": root_cause,
        "confidence": confidence,
        "confidence_level": confidence_level,
        "severity": severity,
        "evidence": evidence,
        "actions": actions,
        "node_statuses": statuses,
        "execution_log": log,
        "errors": errors
    }


def report_node(state: PipelineState) -> PipelineState:
    """Generate final RCA report."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Generating report")
    
    mode = state.get("mode", "heuristic")
    
    report = {
        "incident": {
            "itam_id": state.get("itam_id", ""),
            "app_id": state.get("app_id", ""),
            "incident_time": state.get("incident_time", ""),
            "description": state.get("incident_description", ""),
            "window_start": state.get("window_start", ""),
            "window_end": state.get("window_end", "")
        },
        "mode": mode,
        "rca": {
            "root_cause": state.get("root_cause", "Unable to determine"),
            "confidence": state.get("confidence", 0),
            "confidence_level": state.get("confidence_level", "VERY_LOW"),
            "severity": state.get("severity", "UNKNOWN")
        },
        "evidence": state.get("evidence", []),
        "actions": state.get("actions", []),
        "description_analysis": {
            "keywords": state.get("keywords", []),
            "priority_rules": state.get("priority_rules", [])
        },
        "data_summary": {
            "traces_count": len(state.get("traces_data", [])),
            "system_count": len(state.get("system_data", [])),
            "process_count": len(state.get("process_data", [])),
            "alerts_count": len(state.get("alerts_data", [])),
            "anomalies_count": len(state.get("anomalies", [])),
            "correlations_count": len(state.get("cross_correlations", []))
        },
        "execution": {
            "node_statuses": state.get("node_statuses", {}),
            "log": state.get("execution_log", []),
            "errors": state.get("errors", [])
        }
    }
    
    # Add LLM-specific fields
    if mode == "llm":
        report["alternative_causes"] = state.get("rca_result", {}).get("alternative_causes", [])
        report["llm_metadata"] = state.get("rca_result", {}).get("llm_metadata", {})
    else:
        report["all_matches"] = [
            {"rule": m.get("rule_name"), "confidence": m.get("confidence")}
            for m in state.get("rca_result", {}).get("all_matches", [])[:5]
        ]
    
    log.append(f"[{datetime.utcnow().isoformat()}] Report generated successfully")
    
    statuses = state.get("node_statuses", {})
    statuses["report"] = NodeStatus.COMPLETED.value
    
    return {
        **state,
        "report": report,
        "node_statuses": statuses,
        "execution_log": log
    }


# ============== HELPER FUNCTIONS ==============

def _analyze_description(description: str) -> tuple:
    """Analyze incident description for keywords and priority rules."""
    import re
    
    patterns = {
        r'\b(database|db|sql|connection\s*pool|query|queries)\b': [
            "db_connection_exhaustion", "db_p95_latency"
        ],
        r'\b(timeout|slow|latency|delay|response\s*time)\b': [
            "downstream_timeout", "latency_spike"
        ],
        r'\b(memory|oom|out\s*of\s*memory|heap|gc)\b': [
            "memory_exhaustion", "swap_thrashing"
        ],
        r'\b(cpu|processor|compute)\b': [
            "cpu_saturation"
        ],
        r'\b(disk|io|storage|write|read)\b': [
            "disk_io_saturation"
        ],
        r'\b(file\s*descriptor|fd|too\s*many\s*(open\s*)?files)\b': [
            "fd_exhaustion"
        ],
        r'\b(network|connection|socket|tcp|port)\b': [
            "network_error_spike"
        ]
    }
    
    keywords = []
    priority_rules = []
    seen_rules = set()
    
    for pattern, rules in patterns.items():
        matches = re.findall(pattern, description.lower())
        if matches:
            for match in matches:
                if isinstance(match, tuple):
                    keywords.append(match[0])
                else:
                    keywords.append(match)
            for rule in rules:
                if rule not in seen_rules:
                    priority_rules.append(rule)
                    seen_rules.add(rule)
    
    return keywords, priority_rules


def should_use_llm(state: PipelineState) -> str:
    """Routing function to choose between heuristic and LLM nodes."""
    mode = state.get("mode", "heuristic")
    if mode.lower() == "llm":
        return "rca_llm"
    return "rca_heuristic"


# ============== GRAPH BUILDER ==============

class RobocopGraph:
    """
    LangGraph-based RCA Pipeline.
    
    Provides execution visualization and node status tracking.
    
    Usage:
        graph = RobocopGraph()
        result = graph.run(
            itam_id="50540",
            incident_time="2024-11-30T14:30:00Z",
            description="Database slow",
            mode="heuristic"
        )
        
        # Get graph visualization
        mermaid = graph.get_mermaid()
    """
    
    def __init__(self):
        """Initialize the LangGraph pipeline."""
        self.graph = self._build_graph()
        self.compiled = self.graph.compile()
    
    def _build_graph(self) -> StateGraph:
        """Build the StateGraph with all nodes and edges."""
        
        # Create graph with state schema
        graph = StateGraph(PipelineState)
        
        # Add nodes
        graph.add_node("initialize", initialize_node)
        graph.add_node("collect", collect_node)
        graph.add_node("detect", detect_node)
        graph.add_node("correlate", correlate_node)
        graph.add_node("rca_heuristic", rca_heuristic_node)
        graph.add_node("rca_llm", rca_llm_node)
        graph.add_node("report", report_node)
        
        # Add edges
        graph.set_entry_point("initialize")
        graph.add_edge("initialize", "collect")
        graph.add_edge("collect", "detect")
        graph.add_edge("detect", "correlate")
        
        # Conditional edge for RCA mode selection
        graph.add_conditional_edges(
            "correlate",
            should_use_llm,
            {
                "rca_heuristic": "rca_heuristic",
                "rca_llm": "rca_llm"
            }
        )
        
        # Both RCA nodes lead to report
        graph.add_edge("rca_heuristic", "report")
        graph.add_edge("rca_llm", "report")
        graph.add_edge("report", END)
        
        return graph
    
    def run(
        self,
        itam_id: str,
        incident_time: str,
        description: str = "",
        lookback_hours: int = 24,
        mode: str = "heuristic",
        use_demo: bool = False
    ) -> Dict[str, Any]:
        """
        Run the RCA pipeline.
        
        Args:
            itam_id: ITAM ID (= App ID)
            incident_time: Incident time (ISO format)
            description: Incident description
            lookback_hours: Hours to look back
            mode: "heuristic" or "llm"
            use_demo: If True, load from sample JSON files instead of Elastic
            
        Returns:
            Final pipeline state with report
        """
        initial_state: PipelineState = {
            "itam_id": itam_id,
            "app_id": itam_id,
            "incident_time": incident_time,
            "incident_description": description,
            "lookback_hours": lookback_hours,
            "mode": mode,
            "use_demo": use_demo,
            "window_start": "",
            "window_end": "",
            "traces_data": [],
            "system_data": [],
            "process_data": [],
            "alerts_data": [],
            "detection_result": {},
            "anomalies": [],
            "cross_correlations": [],
            "correlation_result": {},
            "timeline": [],
            "alert_analysis": {},
            "keywords": [],
            "priority_rules": [],
            "rca_result": {},
            "root_cause": "",
            "confidence": 0.0,
            "confidence_level": "",
            "severity": "",
            "evidence": [],
            "actions": [],
            "report": {},
            "node_statuses": {
                "initialize": NodeStatus.RUNNING.value,
                "collect": NodeStatus.PENDING.value,
                "detect": NodeStatus.PENDING.value,
                "correlate": NodeStatus.PENDING.value,
                "rca_heuristic": NodeStatus.PENDING.value,
                "rca_llm": NodeStatus.PENDING.value,
                "report": NodeStatus.PENDING.value
            },
            "execution_log": [],
            "errors": []
        }
        
        # Run the graph
        final_state = self.compiled.invoke(initial_state)
        
        return final_state
    
    def get_mermaid(self) -> str:
        """Get Mermaid diagram of the graph."""
        return self.compiled.get_graph().draw_mermaid()
    
    def get_node_list(self) -> List[str]:
        """Get list of all node names."""
        return [
            "initialize",
            "collect", 
            "detect",
            "correlate",
            "rca_heuristic",
            "rca_llm",
            "report"
        ]


# ============== CLI ENTRYPOINT ==============

if __name__ == "__main__":
    import argparse
    import json
    
    parser = argparse.ArgumentParser(description="Robocop RCA Pipeline (LangGraph)")
    parser.add_argument("--itam-id", required=True, help="ITAM ID (= App ID)")
    parser.add_argument("--time", required=True, help="Incident time (ISO format)")
    parser.add_argument("--description", default="", help="Incident description")
    parser.add_argument("--lookback", type=int, default=24, help="Lookback hours")
    parser.add_argument("--mode", choices=["heuristic", "llm"], default="heuristic")
    parser.add_argument("--format", choices=["json", "markdown", "html"], default="json")
    parser.add_argument("--output", default="rca_report", help="Output file")
    parser.add_argument("--show-graph", action="store_true", help="Print graph diagram")
    
    args = parser.parse_args()
    
    print(f"\n{'='*60}")
    print(f"🚀 Robocop RCA Pipeline (LangGraph)")
    print(f"{'='*60}")
    print(f"   ITAM ID: {args.itam_id}")
    print(f"   Mode: {args.mode.upper()}")
    
    # Create and run graph
    graph = RobocopGraph()
    
    if args.show_graph:
        print(f"\n📊 Graph Structure:")
        print(graph.get_mermaid())
    
    print(f"\n🔄 Running pipeline...")
    
    result = graph.run(
        itam_id=args.itam_id,
        incident_time=args.time,
        description=args.description,
        lookback_hours=args.lookback,
        mode=args.mode
    )
    
    # Print execution summary
    print(f"\n📋 Execution Summary:")
    for node, status in result.get("node_statuses", {}).items():
        icon = "✅" if status == "completed" else "⏭️" if status == "skipped" else "❌"
        print(f"   {icon} {node}: {status}")
    
    # Print RCA result
    print(f"\n🎯 RCA Result:")
    print(f"   Root Cause: {result.get('root_cause', 'Unknown')}")
    print(f"   Confidence: {result.get('confidence', 0):.0%} ({result.get('confidence_level', 'N/A')})")
    print(f"   Severity: {result.get('severity', 'Unknown')}")
    
    # Save report
    report = result.get("report", {})
    
    try:
        from src.report.report_generator import ReportGenerator, ReportFormat
        
        generator = ReportGenerator()
        rca_report = generator.generate(report)
        
        format_map = {
            "json": ReportFormat.JSON,
            "markdown": ReportFormat.MARKDOWN,
            "html": ReportFormat.HTML
        }
        
        output_path = generator.save(rca_report, args.output, format_map[args.format])
        print(f"\n💾 Report saved to: {output_path}")
        
    except ImportError:
        output_path = args.output + ".json"
        with open(output_path, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\n💾 Report saved to: {output_path}")
    
    print(f"\n{'='*60}")
    print(f"✅ Pipeline Complete")
    print(f"{'='*60}")
