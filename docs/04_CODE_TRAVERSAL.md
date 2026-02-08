# Robocop RCA - Code Traversal Documentation

## Table of Contents

1. [Overview](#overview)
2. [Entry Points](#entry-points)
3. [Complete Request Flow](#complete-request-flow)
4. [Node-by-Node Walkthrough](#node-by-node-walkthrough)
5. [Data Transformations](#data-transformations)
6. [Conditional Logic](#conditional-logic)
7. [Error Handling Flow](#error-handling-flow)
8. [State Evolution](#state-evolution)
9. [Annotated Code Examples](#annotated-code-examples)
10. [Debugging Guide](#debugging-guide)

---

## 1. Overview

This document provides a detailed walkthrough of how code executes when you run a Robocop RCA analysis. We'll trace the path from user input through every function call to final output.

### Call Graph Summary

```
User Request
     │
     ▼
┌────────────────────────────────────────────────────────────────────┐
│  app.py (Streamlit UI)                                              │
│    └── graph.run(itam_id, time, desc, mode, use_demo)               │
└────────────────────────────────────────────────────────────────────┘
     │
     ▼
┌────────────────────────────────────────────────────────────────────┐
│  src/pipeline_graph.py                                              │
│    └── RobocopGraph.run()                                           │
│         └── graph.invoke(initial_state)                             │
└────────────────────────────────────────────────────────────────────┘
     │
     ▼
┌────────────────────────────────────────────────────────────────────┐
│  LangGraph StateGraph Execution                                     │
│    Node 1: initialize_node()                                        │
│    Node 2: collect_node()                                           │
│    Node 3: detect_node()                                            │
│    Node 4: correlate_node()                                         │
│    Node 5: rca_heuristic_node() OR rca_llm_node()                   │
│    Node 6: report_node()                                            │
└────────────────────────────────────────────────────────────────────┘
     │
     ▼
Final State (Dict) returned to app.py
```

---

## 2. Entry Points

### 2.1 Streamlit Entry (`app.py`)

When user clicks "Analyze", execution starts here:

```python
# app.py - Line ~300

if analyze_btn:
    # Combine date and time from UI inputs
    incident_datetime = datetime.combine(incident_date, incident_time_input)
    incident_time_str = incident_datetime.isoformat() + "Z"
    
    # == ENTRY POINT ==
    # Import and instantiate the graph
    from src.pipeline_graph import RobocopGraph, NodeStatus
    
    graph = RobocopGraph()
    
    # == MAIN CALL ==
    # This is where all the magic happens
    result = graph.run(
        itam_id=itam_id,              # "50540"
        incident_time=incident_time_str,  # "2024-02-04T14:30:00Z"
        description=description,      # "Database slow"
        lookback_hours=lookback_hours,    # 24
        mode=mode_str,                # "heuristic" or "llm"
        use_demo=use_demo             # True or False
    )
    
    # Result is now a dict with:
    # - root_cause: str
    # - confidence: float
    # - severity: str
    # - evidence: List[str]
    # - actions: List[Dict]
    # - report: Dict
    # - node_statuses: Dict
    # - execution_log: List[str]
    # - errors: List[str]
```

**Code Location:** `app.py`, lines 290-340

### 2.2 Pipeline Entry (`RobocopGraph.run`)

The `run` method is the main entry point for the pipeline:

```python
# src/pipeline_graph.py - Line ~717

class RobocopGraph:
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
        
        This is THE entry point. It:
        1. Creates initial state with all required fields
        2. Invokes the LangGraph pipeline
        3. Returns final state with results
        """
        
        # Step 1: Create initial state
        initial_state: PipelineState = {
            "itam_id": itam_id,
            "app_id": itam_id,
            "incident_time": incident_time,
            "incident_description": description,
            "lookback_hours": lookback_hours,
            "mode": mode,
            "use_demo": use_demo,  # <-- NEW: Demo mode flag
            
            # Time window (filled by initialize_node)
            "window_start": "",
            "window_end": "",
            
            # Data (filled by collect_node)
            "traces_data": [],
            "system_data": [],
            "process_data": [],
            "alerts_data": [],
            
            # Detection (filled by detect_node)
            "detection_result": {},
            "anomalies": [],
            "cross_correlations": [],
            
            # Correlation (filled by correlate_node)
            "correlation_result": {},
            "timeline": [],
            "alert_analysis": {},
            
            # Description analysis (filled by initialize_node)
            "keywords": [],
            "priority_rules": [],
            
            # RCA (filled by rca_*_node)
            "rca_result": {},
            "root_cause": "",
            "confidence": 0.0,
            "confidence_level": "",
            "severity": "",
            "evidence": [],
            "actions": [],
            
            # Report (filled by report_node)
            "report": {},
            
            # Tracking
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
        
        # Step 2: Invoke the graph
        result = self.graph.invoke(initial_state)
        
        # Step 3: Return final state
        return result
```

**Code Location:** `src/pipeline_graph.py`, lines 717-800

---

## 3. Complete Request Flow

### 3.1 Full Execution Trace (Demo + Heuristic)

Let's trace a complete request:

```
INPUT:
  itam_id: "50540"
  incident_time: "2024-02-04T14:30:00Z"
  description: "Database queries slow"
  mode: "heuristic"
  use_demo: True

EXECUTION TRACE:

[T+0ms] app.py: User clicks "Analyze"
        │
[T+1ms] ├── Import src.pipeline_graph.RobocopGraph
        │
[T+2ms] ├── graph = RobocopGraph()
        │   │
        │   └── __init__()
        │       └── self.graph = self._build_graph()
        │           │
        │           ├── graph_builder = StateGraph(PipelineState)
        │           ├── add_node("initialize", initialize_node)
        │           ├── add_node("collect", collect_node)
        │           ├── add_node("detect", detect_node)
        │           ├── add_node("correlate", correlate_node)
        │           ├── add_node("rca_heuristic", rca_heuristic_node)
        │           ├── add_node("rca_llm", rca_llm_node)
        │           ├── add_node("report", report_node)
        │           ├── add_edge("initialize", "collect")
        │           ├── add_edge("collect", "detect")
        │           ├── add_edge("detect", "correlate")
        │           ├── add_conditional_edges("correlate", route_rca_mode, {...})
        │           ├── add_edge("rca_heuristic", "report")
        │           ├── add_edge("rca_llm", "report")
        │           ├── add_edge("report", END)
        │           └── set_entry_point("initialize")
        │
[T+5ms] ├── result = graph.run(...)
        │   │
        │   ├── Create initial_state dict
        │   │
        │   └── self.graph.invoke(initial_state)
        │       │
        │       ├── [Node 1] initialize_node(state)
        │       │   ├── Parse incident_time
        │       │   ├── Calculate window_start, window_end
        │       │   ├── Extract keywords from description
        │       │   ├── Update node_statuses
        │       │   └── Return updated state
        │       │
        │       ├── [Node 2] collect_node(state)
        │       │   ├── Check use_demo flag
        │       │   ├── IF use_demo=True:
        │       │   │   ├── Build path: sample_data/50540_db_connection_exhaustion_traces.json
        │       │   │   ├── json.load() traces file → 96 records
        │       │   │   ├── json.load() system file → 192 records
        │       │   │   └── json.load() process file → 192 records
        │       │   ├── Update node_statuses
        │       │   └── Return state with data
        │       │
        │       ├── [Node 3] detect_node(state)
        │       │   ├── Import HybridDetectionEngine
        │       │   ├── engine = HybridDetectionEngine()
        │       │   ├── result = engine.detect(traces, system, process)
        │       │   │   ├── _detect_traces() → MAD + Changepoint + Z-Score
        │       │   │   ├── _detect_system() → MAD + Changepoint + Z-Score
        │       │   │   ├── _detect_process() → MAD + Changepoint + Z-Score
        │       │   │   ├── _unify_anomalies() → Merge all anomalies
        │       │   │   └── _cross_correlate() → Find patterns
        │       │   └── Return state with anomalies (10 found)
        │       │
        │       ├── [Node 4] correlate_node(state)
        │       │   ├── Build timeline
        │       │   ├── Analyze alerts
        │       │   ├── Link related anomalies
        │       │   └── Return state with correlations
        │       │
        │       ├── route_rca_mode(state)
        │       │   └── Return "heuristic" (mode == "heuristic")
        │       │
        │       ├── [Node 5] rca_heuristic_node(state)
        │       │   ├── Import HeuristicEngine
        │       │   ├── engine = HeuristicEngine("config/rules/heuristic_rules.yaml")
        │       │   ├── result = engine.analyze(anomalies, traces, system, keywords)
        │       │   │   ├── Load 16 rules from YAML
        │       │   │   ├── For each rule: evaluate conditions
        │       │   │   ├── Score rules by match percentage
        │       │   │   ├── Top match: "Database P95 Latency Degradation" (90%)
        │       │   │   └── Collect evidence and actions
        │       │   └── Return state with root_cause, confidence, evidence
        │       │
        │       └── [Node 6] report_node(state)
        │           ├── Import ReportGenerator
        │           ├── report = generator.generate(state)
        │           ├── Create structured report dict
        │           └── Return final state
        │
[T+350ms] └── Return result to app.py

OUTPUT:
  result["root_cause"] = "Database P95 Latency Degradation"
  result["confidence"] = 0.90
  result["severity"] = "HIGH"
```

### 3.2 Call Stack Diagram

```
app.py::analyze_btn_click
  └── RobocopGraph.run()
        └── self.graph.invoke(initial_state)
              │
              ├── initialize_node()
              │     ├── datetime.fromisoformat()
              │     ├── _analyze_description()
              │     └── return {...state}
              │
              ├── collect_node()
              │     ├── [if use_demo]
              │     │     ├── json.load(traces)
              │     │     ├── json.load(system)
              │     │     └── json.load(process)
              │     ├── [else]
              │     │     ├── SimpleElasticCollector()
              │     │     │     ├── collect_traces()
              │     │     │     ├── collect_system()
              │     │     │     └── collect_process()
              │     │     └── GrafanaAlertsCollector()
              │     │           └── collect()
              │     └── return {...state}
              │
              ├── detect_node()
              │     ├── HybridDetectionEngine()
              │     ├── engine.detect(traces, system, process)
              │     │     ├── _detect_traces()
              │     │     │     ├── MADScanner.scan()
              │     │     │     ├── ChangepointDetector.detect()
              │     │     │     ├── ZScoreDetector.detect()
              │     │     │     └── AnomalyScorer.score()
              │     │     ├── _detect_system()
              │     │     ├── _detect_process()
              │     │     ├── _unify_anomalies()
              │     │     └── _cross_correlate()
              │     └── return {...state}
              │
              ├── correlate_node()
              │     ├── CorrelationEngine()
              │     ├── engine.correlate()
              │     │     ├── _build_timeline()
              │     │     ├── _temporal_correlate()
              │     │     └── _find_causal_patterns()
              │     └── return {...state}
              │
              ├── route_rca_mode() → "heuristic"
              │
              ├── rca_heuristic_node()
              │     ├── HeuristicEngine()
              │     ├── engine.analyze()
              │     │     ├── _load_rules()
              │     │     ├── _evaluate_rule() × 16
              │     │     ├── _collect_evidence()
              │     │     └── return RCAResult
              │     └── return {...state}
              │
              └── report_node()
                    ├── ReportGenerator()
                    ├── generator.generate()
                    └── return final_state
```

---

## 4. Node-by-Node Walkthrough

### 4.1 Node 1: Initialize (`initialize_node`)

**File:** `src/pipeline_graph.py`, lines 99-147

**Purpose:** Set up pipeline state and calculate time window.

```python
def initialize_node(state: PipelineState) -> PipelineState:
    """Initialize pipeline state and calculate time window."""
    
    # Start execution log
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting pipeline initialization")
    
    # ========== Step 1: Parse incident time ==========
    incident_time_str = state.get("incident_time", "")
    try:
        if incident_time_str:
            # Handle "Z" suffix for UTC
            incident_time = datetime.fromisoformat(
                incident_time_str.replace("Z", "+00:00")
            )
        else:
            incident_time = datetime.now(timezone.utc)
    except:
        incident_time = datetime.now(timezone.utc)
    
    # ========== Step 2: Calculate time window ==========
    lookback_hours = state.get("lookback_hours", 24)
    aftermath_hours = 1  # Also look 1 hour after incident
    
    window_start = incident_time - timedelta(hours=lookback_hours)
    window_end = incident_time + timedelta(hours=aftermath_hours)
    
    # ========== Step 3: Analyze description for keywords ==========
    description = state.get("incident_description", "")
    keywords, priority_rules = _analyze_description(description)
    
    # Log details
    log.append(f"[{datetime.utcnow().isoformat()}] Time window: {window_start} → {window_end}")
    log.append(f"[{datetime.utcnow().isoformat()}] Mode: {state.get('mode', 'heuristic')}")
    
    # ========== Step 4: Update node statuses ==========
    statuses = state.get("node_statuses", {})
    statuses["initialize"] = NodeStatus.COMPLETED.value
    statuses["collect"] = NodeStatus.RUNNING.value
    
    # ========== Step 5: Return updated state ==========
    return {
        **state,  # Spread existing state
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
```

**Input State:**
```python
{
    "itam_id": "50540",
    "incident_time": "2024-02-04T14:30:00Z",
    "incident_description": "Database queries slow",
    "lookback_hours": 24,
    "mode": "heuristic",
    "use_demo": True,
    ...
}
```

**Output State (additions/changes):**
```python
{
    ...
    "app_id": "50540",
    "window_start": "2024-02-03T14:30:00+00:00",
    "window_end": "2024-02-04T15:30:00+00:00",
    "keywords": ["database", "queries", "slow"],
    "priority_rules": ["db_p95_degradation"],
    "node_statuses": {
        "initialize": "completed",
        "collect": "running",
        ...
    }
}
```

### 4.2 Node 2: Collect (`collect_node`)

**File:** `src/pipeline_graph.py`, lines 150-268

**Purpose:** Gather data from sources (Demo JSON or Elastic).

```python
def collect_node(state: PipelineState) -> PipelineState:
    """Collect data from Elastic/Grafana or demo JSON files."""
    import json
    
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting data collection")
    
    # Initialize empty data
    traces = []
    system = []
    process = []
    alerts = []
    errors = state.get("errors", [])
    
    app_id = state.get("app_id", "")
    use_demo = state.get("use_demo", False)
    
    # ========== BRANCH: Demo Mode ==========
    if use_demo:
        log.append(f"[{datetime.utcnow().isoformat()}] 📂 DEMO MODE: Loading from sample_data/*.json")
        
        try:
            # Build file paths
            sample_dir = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "sample_data"
            )
            
            scenario = "db_connection_exhaustion"
            
            trace_file = os.path.join(sample_dir, f"{app_id}_{scenario}_traces.json")
            system_file = os.path.join(sample_dir, f"{app_id}_{scenario}_system.json")
            process_file = os.path.join(sample_dir, f"{app_id}_{scenario}_process.json")
            
            # Load traces
            if os.path.exists(trace_file):
                with open(trace_file) as f:
                    traces = json.load(f)
                log.append(f"[...] Loaded {len(traces)} traces from {os.path.basename(trace_file)}")
            
            # Load system
            if os.path.exists(system_file):
                with open(system_file) as f:
                    system = json.load(f)
                log.append(f"[...] Loaded {len(system)} system from {os.path.basename(system_file)}")
            
            # Load process
            if os.path.exists(process_file):
                with open(process_file) as f:
                    process = json.load(f)
                log.append(f"[...] Loaded {len(process)} process from {os.path.basename(process_file)}")
            
            # Error if no data found
            if not traces and not system:
                errors.append("Demo mode: No sample data files found")
                
        except Exception as e:
            errors.append(f"Demo mode error: {str(e)}")
    
    # ========== BRANCH: Live Mode ==========
    else:
        window_start = state.get("window_start", "")
        window_end = state.get("window_end", "")
        
        try:
            elastic_host = os.getenv("ELASTIC_HOST", "")
            
            if not elastic_host:
                errors.append("ELASTIC_HOST environment variable not set")
            else:
                # Import and create Elastic client
                from elasticsearch import Elasticsearch
                from src.collectors.simple_elastic import SimpleElasticCollector
                
                api_key = os.getenv("ELASTIC_API_KEY", "")
                es_client = Elasticsearch(hosts=[elastic_host], api_key=api_key)
                
                # Parse time window
                start = datetime.fromisoformat(window_start)
                end = datetime.fromisoformat(window_end)
                
                # Collect via SimpleElasticCollector
                collector = SimpleElasticCollector(es_client, app_id)
                traces = collector.collect_traces(start, end)
                system = collector.collect_system(start, end)
                process = collector.collect_process(start, end)
                
                log.append(f"[...] Elastic: {len(traces)} traces, {len(system)} system, {len(process)} process")
            
            # Grafana alerts (optional)
            grafana_url = os.getenv("GRAFANA_URL", "")
            if grafana_url:
                from src.collectors.grafana_alerts import GrafanaAlertsCollector
                
                grafana_api_key = os.getenv("GRAFANA_API_KEY", "")
                alerts = GrafanaAlertsCollector(grafana_url, grafana_api_key, app_id).collect(
                    datetime.fromisoformat(window_start),
                    datetime.fromisoformat(window_end)
                )
                log.append(f"[...] Grafana: {len(alerts)} alerts")
                
        except Exception as e:
            errors.append(f"Collection error: {str(e)}")
    
    # Update statuses
    statuses = state.get("node_statuses", {})
    statuses["collect"] = NodeStatus.COMPLETED.value
    statuses["detect"] = NodeStatus.RUNNING.value
    
    # Return updated state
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
```

**Output State (additions):**
```python
{
    ...
    "traces_data": [{...}, {...}, ...],  # 96 records
    "system_data": [{...}, {...}, ...],  # 192 records
    "process_data": [{...}, {...}, ...], # 192 records
    "alerts_data": [],                    # 0 in demo mode
}
```

### 4.3 Node 3: Detect (`detect_node`)

**File:** `src/pipeline_graph.py`, lines 270-330

**Purpose:** Run hybrid anomaly detection.

```python
def detect_node(state: PipelineState) -> PipelineState:
    """Run hybrid anomaly detection."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting anomaly detection")
    
    detection_result = {}
    anomalies = []
    cross_correlations = []
    errors = state.get("errors", [])
    
    try:
        # Import detection engine
        from src.detection.hybrid_detection_engine import HybridDetectionEngine
        
        # Create engine instance
        engine = HybridDetectionEngine()
        
        # Run detection on all data sources
        result = engine.detect(
            traces_data=state.get("traces_data", []),
            system_data=state.get("system_data", []),
            process_data=state.get("process_data", [])
        )
        
        # Extract results
        detection_result = result.to_dict()
        anomalies = detection_result.get("unified_anomalies", [])
        cross_correlations = detection_result.get("cross_source_correlations", [])
        
        # Log summary
        log.append(f"[...] Detection complete: {len(anomalies)} anomalies found")
        
        # Log severity breakdown
        severity_summary = detection_result.get("severity_summary", {})
        for sev, count in severity_summary.items():
            if count > 0:
                log.append(f"[...] {sev}: {count}")
        
    except Exception as e:
        errors.append(f"Detection error: {str(e)}")
        log.append(f"[...] Detection error: {str(e)}")
    
    # Update statuses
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
```

**Inside HybridDetectionEngine.detect():**

```python
# src/detection/hybrid_detection_engine.py (simplified)

def detect(self, traces_data, system_data, process_data):
    # 1. Detect anomalies per source
    trace_anomalies = self._detect_traces(traces_data)
    system_anomalies = self._detect_system(system_data)
    process_anomalies = self._detect_process(process_data)
    
    # 2. Unify all anomalies
    unified = self._unify_anomalies(
        trace_anomalies,
        system_anomalies,
        process_anomalies
    )
    
    # 3. Find cross-source correlations
    correlations = self._cross_correlate(
        trace_anomalies,
        system_anomalies,
        process_anomalies
    )
    
    return HybridDetectionResult(
        trace_anomalies=trace_anomalies,
        system_anomalies=system_anomalies,
        process_anomalies=process_anomalies,
        unified_anomalies=unified,
        cross_source_correlations=correlations,
        total_anomalies=len(unified),
        severity_summary=self._summarize_severity(unified)
    )

def _detect_traces(self, traces_data):
    """Detect anomalies in trace data."""
    if not traces_data:
        return []
    
    anomalies = []
    
    # Extract metrics to analyze
    metrics = [
        ("latency_avg_ms", [t.get("latency_avg_ms", 0) for t in traces_data]),
        ("latency_p95_ms", [t.get("latency_p95_ms", 0) for t in traces_data]),
        ("db_p95_ms", [t.get("db_p95_ms", 0) for t in traces_data]),
        ("error_rate", [t.get("error_rate", 0) for t in traces_data]),
    ]
    
    for metric_name, values in metrics:
        # Run MAD scanner
        mad_outliers = self.mad_scanner.scan(values)
        
        # Run changepoint detector
        changepoints = self.changepoint_detector.detect(values)
        
        # Run z-score detector
        z_anomalies = self.z_score_detector.detect(values)
        
        # Combine and score
        scored = self.anomaly_scorer.score(
            mad_outliers,
            changepoints,
            z_anomalies,
            metric_name
        )
        
        anomalies.extend(scored)
    
    return anomalies
```

**Output State (additions):**
```python
{
    ...
    "anomalies": [
        {
            "metric": "db_p95_ms",
            "value": 391.08,
            "baseline": 55.0,
            "deviation": 7.1,
            "severity": "CRITICAL",
            "source": "traces"
        },
        {
            "metric": "error_rate",
            "value": 9.16,
            "baseline": 0.5,
            "deviation": 18.3,
            "severity": "CRITICAL",
            "source": "traces"
        },
        # ... 8 more
    ],
    "detection_result": {
        "total_anomalies": 10,
        "severity_summary": {"CRITICAL": 8, "HIGH": 0, "MEDIUM": 1, "LOW": 1}
    }
}
```

### 4.4 Node 4: Correlate (`correlate_node`)

**File:** `src/pipeline_graph.py`, lines 335-400

**Purpose:** Build timeline and correlate anomalies.

```python
def correlate_node(state: PipelineState) -> PipelineState:
    """Correlate anomalies and build timeline."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting correlation analysis")
    
    correlation_result = {}
    timeline = []
    alert_analysis = {}
    errors = state.get("errors", [])
    
    try:
        from src.correlation.correlation_engine import CorrelationEngine
        
        engine = CorrelationEngine()
        
        result = engine.correlate(
            anomalies=state.get("anomalies", []),
            alerts=state.get("alerts_data", []),
            changepoints=state.get("cross_correlations", [])
        )
        
        correlation_result = result.to_dict()
        timeline = correlation_result.get("timeline", [])
        alert_analysis = correlation_result.get("alert_analysis", {})
        
        log.append(f"[...] Built timeline with {len(timeline)} events")
        
    except Exception as e:
        errors.append(f"Correlation error: {str(e)}")
    
    # Mark statuses
    statuses = state.get("node_statuses", {})
    statuses["correlate"] = NodeStatus.COMPLETED.value
    
    return {
        **state,
        "correlation_result": correlation_result,
        "timeline": timeline,
        "alert_analysis": alert_analysis,
        "node_statuses": statuses,
        "execution_log": log,
        "errors": errors
    }
```

### 4.5 RCA Router (`route_rca_mode`)

**File:** `src/pipeline_graph.py`, lines 405-415

**Purpose:** Conditional routing based on mode.

```python
def route_rca_mode(state: PipelineState) -> str:
    """
    Route to appropriate RCA node based on mode.
    
    This is a conditional edge function used by LangGraph
    to determine which node to execute next.
    
    Args:
        state: Current pipeline state
    
    Returns:
        "heuristic" or "llm" - the next node to execute
    """
    mode = state.get("mode", "heuristic")
    
    if mode == "heuristic":
        return "heuristic"
    elif mode == "llm":
        return "llm"
    else:
        # Default to heuristic
        return "heuristic"
```

**LangGraph uses this to choose the next node:**

```python
# In graph construction:
graph_builder.add_conditional_edges(
    "correlate",           # Source node
    route_rca_mode,        # Router function
    {
        "heuristic": "rca_heuristic",  # If returns "heuristic"
        "llm": "rca_llm"               # If returns "llm"
    }
)
```

### 4.6 Node 5A: RCA Heuristic (`rca_heuristic_node`)

**File:** `src/pipeline_graph.py`, lines 420-500

**Purpose:** Rule-based root cause analysis.

```python
def rca_heuristic_node(state: PipelineState) -> PipelineState:
    """Run heuristic (rule-based) RCA."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting heuristic RCA")
    
    rca_result = {}
    root_cause = ""
    confidence = 0.0
    severity = ""
    evidence = []
    actions = []
    errors = state.get("errors", [])
    
    try:
        from src.rca.heuristic_engine import HeuristicEngine
        
        # Load rules and create engine
        engine = HeuristicEngine("config/rules/heuristic_rules.yaml")
        
        # Run analysis
        result = engine.analyze(
            anomalies=state.get("anomalies", []),
            traces_data=state.get("traces_data", []),
            system_data=state.get("system_data", []),
            keywords=state.get("keywords", [])
        )
        
        # Extract results
        rca_result = result.to_dict()
        root_cause = result.root_cause
        confidence = result.confidence
        severity = result.severity
        evidence = result.evidence
        actions = result.actions
        
        log.append(f"[...] RCA complete: {root_cause} ({confidence:.0%})")
        
    except Exception as e:
        errors.append(f"Heuristic RCA error: {str(e)}")
        root_cause = "Unable to determine (error)"
    
    # Update statuses
    statuses = state.get("node_statuses", {})
    statuses["rca_heuristic"] = NodeStatus.COMPLETED.value
    statuses["rca_llm"] = NodeStatus.SKIPPED.value  # Mark other path as skipped
    statuses["report"] = NodeStatus.RUNNING.value
    
    return {
        **state,
        "rca_result": rca_result,
        "root_cause": root_cause,
        "confidence": confidence,
        "confidence_level": _confidence_to_level(confidence),
        "severity": severity,
        "evidence": evidence,
        "actions": actions,
        "node_statuses": statuses,
        "execution_log": log,
        "errors": errors
    }
```

**Inside HeuristicEngine.analyze():**

```python
# src/rca/heuristic_engine.py (simplified)

def analyze(self, anomalies, traces_data, system_data, keywords):
    scored_rules = []
    
    # Evaluate each rule
    for rule in self.rules:
        score = self._evaluate_rule(rule, anomalies, traces_data)
        
        # Keyword boost
        if keywords:
            for kw in keywords:
                if kw.lower() in rule["name"].lower():
                    score *= 1.1  # 10% boost
        
        if score > 0:
            scored_rules.append((rule, score))
    
    # Sort by score (highest first)
    scored_rules.sort(key=lambda x: x[1], reverse=True)
    
    if scored_rules:
        top_rule, top_score = scored_rules[0]
        return RCAResult(
            root_cause=top_rule["name"],
            confidence=min(top_score, 1.0),
            severity=top_rule["severity"],
            evidence=self._collect_evidence(top_rule, anomalies),
            actions=top_rule.get("actions", [])
        )
    
    return RCAResult(
        root_cause="Unable to determine",
        confidence=0.0,
        severity="UNKNOWN",
        evidence=[],
        actions=[]
    )

def _evaluate_rule(self, rule, anomalies, data):
    total_weight = 0
    matched_weight = 0
    
    for condition in rule["conditions"]:
        weight = condition.get("weight", 1.0)
        total_weight += weight
        
        # Check if any anomaly matches this condition
        for anomaly in anomalies:
            if anomaly["metric"] == condition["field"]:
                if self._check_threshold(
                    anomaly["value"],
                    condition["operator"],
                    condition["threshold"]
                ):
                    matched_weight += weight
                    break
    
    return matched_weight / total_weight if total_weight > 0 else 0
```

### 4.7 Node 5B: RCA LLM (`rca_llm_node`)

**File:** `src/pipeline_graph.py`, lines 505-600

**Purpose:** AI-powered root cause analysis using Azure OpenAI.

```python
def rca_llm_node(state: PipelineState) -> PipelineState:
    """Run LLM-based RCA."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Starting LLM RCA")
    
    # ... similar structure to heuristic ...
    
    try:
        from src.rca.llm_engine import LLMEngine
        
        engine = LLMEngine()
        
        result = engine.analyze(
            anomalies=state.get("anomalies", []),
            traces_data=state.get("traces_data", []),
            system_data=state.get("system_data", []),
            incident_description=state.get("incident_description", ""),
            incident_time=state.get("incident_time", "")
        )
        
        # ... extract results ...
        
    except Exception as e:
        errors.append(f"LLM RCA error: {str(e)}")
    
    # Mark statuses (opposite of heuristic)
    statuses["rca_llm"] = NodeStatus.COMPLETED.value
    statuses["rca_heuristic"] = NodeStatus.SKIPPED.value
    
    # ... return state ...
```

### 4.8 Node 6: Report (`report_node`)

**File:** `src/pipeline_graph.py`, lines 605-680

**Purpose:** Generate final structured report.

```python
def report_node(state: PipelineState) -> PipelineState:
    """Generate final report."""
    log = state.get("execution_log", [])
    log.append(f"[{datetime.utcnow().isoformat()}] Generating report")
    
    report = {}
    errors = state.get("errors", [])
    
    try:
        from src.report.report_generator import ReportGenerator
        
        generator = ReportGenerator()
        report = generator.generate(state)
        
        log.append(f"[...] Report generated successfully")
        
    except Exception as e:
        errors.append(f"Report error: {str(e)}")
    
    # Final statuses
    statuses = state.get("node_statuses", {})
    statuses["report"] = NodeStatus.COMPLETED.value
    
    log.append(f"[{datetime.utcnow().isoformat()}] Pipeline complete")
    
    return {
        **state,
        "report": report,
        "node_statuses": statuses,
        "execution_log": log,
        "errors": errors
    }
```

---

## 5. Data Transformations

### 5.1 Input to Output Mapping

```
USER INPUT                       FINAL OUTPUT
-----------                      ------------
itam_id: "50540"            ->   root_cause: "Database P95 Latency Degradation"
incident_time: "14:30"      ->   confidence: 0.90
description: "DB slow"      ->   severity: "HIGH"
mode: "heuristic"           ->   evidence: ["db_p95_ms: 7.1x", ...]
use_demo: True              ->   actions: ["Check slow queries", ...]
```

### 5.2 Data Size Evolution

```
Node          Data Size       Notes
----          ---------       -----
Initialize    ~1 KB           State setup
Collect       ~50 KB          96 traces + 192 system + 192 process
Detect        +5 KB           10 anomalies detected
Correlate     +2 KB           Timeline built
RCA           +1 KB           Root cause determined
Report        +5 KB           Structured report
-----------------------------------------
Final State   ~65 KB          Complete result
```

### 5.3 Trace Data Transformation

```python
# Input (from JSON/Elastic)
raw_trace = {
    "@timestamp": "2024-02-04T14:25:00Z",
    "service_name": "service-50540",
    "latency_avg_ms": 662.5,
    "latency_p95_ms": 897.2,
    "db_p95_ms": 391.08,
    "error_rate": 9.16
}

# After Detection
anomaly = {
    "metric": "db_p95_ms",
    "value": 391.08,
    "baseline": 55.0,     # Calculated from historical data
    "deviation": 7.1,     # How many x above baseline
    "z_score": 4.2,       # Statistical significance
    "severity": "CRITICAL",
    "source": "traces",
    "timestamp": "2024-02-04T14:25:00Z"
}

# After RCA
evidence = "db_p95_ms: Metric spiked to 391.08ms (7.1x above baseline of 55ms)"
```

---

## 6. Conditional Logic

### 6.1 Demo vs Live Mode

```python
# In collect_node()

if use_demo:
    # DEMO PATH
    traces = json.load(open("sample_data/50540_db_connection_exhaustion_traces.json"))
    # No Elastic connection needed
else:
    # LIVE PATH
    es_client = Elasticsearch(hosts=[ELASTIC_HOST], api_key=API_KEY)
    collector = SimpleElasticCollector(es_client, app_id)
    traces = collector.collect_traces(start, end)
```

### 6.2 Heuristic vs LLM Mode

```python
# In graph construction

graph_builder.add_conditional_edges(
    "correlate",
    route_rca_mode,  # Router function
    {
        "heuristic": "rca_heuristic",
        "llm": "rca_llm"
    }
)

# Router function
def route_rca_mode(state):
    mode = state.get("mode", "heuristic")
    return "heuristic" if mode == "heuristic" else "llm"
```

### 6.3 Error Handling Branches

```python
# In each node

try:
    # Main logic
    result = engine.process(...)
except Exception as e:
    # Error path - log and continue
    errors.append(f"Error: {str(e)}")
    result = default_value

# Always return state (graceful degradation)
return {**state, "result": result, "errors": errors}
```

---

## 7. Error Handling Flow

### 7.1 Error Propagation

```
Error in Node          Error Handling              Result
---------------        ---------------             ------
initialize_node        Use defaults                Continue with fallbacks
collect_node           Add to errors, empty data   Detection gets no input
detect_node            Add to errors               No anomalies detected
correlate_node         Add to errors               Empty timeline
rca_*_node             Add to errors               "Unable to determine"
report_node            Add to errors               Partial report
```

### 7.2 Error Accumulation

```python
# Errors are accumulated across nodes

# Node 1
errors = state.get("errors", [])
errors.append("Error 1")
return {**state, "errors": errors}

# Node 2
errors = state.get("errors", [])  # Has "Error 1"
errors.append("Error 2")
return {**state, "errors": errors}  # Now has both

# Final state
result["errors"] = ["Error 1", "Error 2"]
```

### 7.3 Graceful Degradation

```python
# If detection fails, RCA can still attempt analysis
def rca_heuristic_node(state):
    anomalies = state.get("anomalies", [])  # May be empty
    
    if not anomalies:
        # No anomalies - can't determine root cause
        return {
            **state,
            "root_cause": "Unable to determine (no anomalies detected)",
            "confidence": 0.0,
            "severity": "UNKNOWN"
        }
    
    # Normal processing if data exists
    ...
```

---

## 8. State Evolution

### 8.1 State at Each Node

```
After Initialize:
{
    itam_id: "50540"
    window_start: "2024-02-03T14:30:00Z"
    window_end: "2024-02-04T15:30:00Z"
    keywords: ["database", "slow"]
    node_statuses: {initialize: "completed", collect: "running", ...}
}

After Collect:
{
    ...
    traces_data: [{...}, ...] // 96 items
    system_data: [{...}, ...] // 192 items
    process_data: [{...}, ...] // 192 items
    node_statuses: {initialize: "completed", collect: "completed", detect: "running", ...}
}

After Detect:
{
    ...
    anomalies: [{metric: "db_p95_ms", severity: "CRITICAL"}, ...] // 10 items
    detection_result: {total_anomalies: 10, severity_summary: {...}}
    node_statuses: {..., detect: "completed", correlate: "running"}
}

After Correlate:
{
    ...
    timeline: [{time: "14:25", event: "..."}, ...]
    correlation_result: {...}
    node_statuses: {..., correlate: "completed"}
}

After RCA (Heuristic):
{
    ...
    root_cause: "Database P95 Latency Degradation"
    confidence: 0.90
    severity: "HIGH"
    evidence: ["db_p95_ms spiked...", ...]
    actions: [{action: "Check slow queries", priority: "HIGH"}, ...]
    node_statuses: {..., rca_heuristic: "completed", rca_llm: "skipped"}
}

After Report (Final):
{
    ... (all above)
    report: {
        metadata: {...},
        executive_summary: "...",
        data_summary: {traces_count: 96, ...},
        root_cause: {...},
        evidence: [...],
        recommended_actions: [...]
    }
    node_statuses: {
        initialize: "completed",
        collect: "completed",
        detect: "completed",
        correlate: "completed",
        rca_heuristic: "completed",
        rca_llm: "skipped",
        report: "completed"
    }
}
```

---

## 9. Annotated Code Examples

### 9.1 Complete Minimal Example

```python
"""
Minimal example showing the complete flow.
Run: python examples/minimal.py
"""

from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph

# Step 1: Create graph (loads all node functions)
graph = RobocopGraph()

# Step 2: Call run() with parameters
result = graph.run(
    itam_id="50540",                              # Application ID
    incident_time=datetime.now(timezone.utc).isoformat(),  # ISO timestamp
    description="Database queries slow",          # Free text
    lookback_hours=24,                            # Analysis window
    mode="heuristic",                             # "heuristic" or "llm"
    use_demo=True                                 # True=JSON, False=Elastic
)

# Step 3: Access results
print(f"Root Cause: {result['root_cause']}")
print(f"Confidence: {result['confidence']:.0%}")
print(f"Severity: {result['severity']}")

# Step 4: Access detailed data
for evidence in result['evidence'][:3]:
    print(f"  - {evidence}")

# Step 5: Check for errors
if result['errors']:
    print("Errors occurred:")
    for err in result['errors']:
        print(f"  ⚠️ {err}")
```

### 9.2 Debug Example

```python
"""
Debug example with detailed logging.
Run: python examples/debug.py
"""

import logging
logging.basicConfig(level=logging.DEBUG)

from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph

# Create and run
graph = RobocopGraph()
result = graph.run(
    itam_id="50540",
    incident_time=datetime.now(timezone.utc).isoformat(),
    description="Database slow",
    mode="heuristic",
    use_demo=True
)

# Print execution log (timestamped)
print("\n📜 Execution Log:")
for entry in result['execution_log']:
    print(f"  {entry}")

# Print node statuses
print("\n📊 Node Statuses:")
for node, status in result['node_statuses'].items():
    icon = "✅" if status == "completed" else "⏭️" if status == "skipped" else "❌"
    print(f"  {icon} {node}: {status}")

# Print detection details
print("\n🔍 Anomalies Detected:")
for i, anomaly in enumerate(result['anomalies'][:5], 1):
    print(f"  {i}. {anomaly['metric']}: {anomaly['severity']}")
    print(f"     Value: {anomaly.get('value')}, Baseline: {anomaly.get('baseline')}")
```

---

## 10. Debugging Guide

### 10.1 Common Debug Points

| Issue | Debug Location |
|-------|----------------|
| No data collected | `collect_node()` - check paths/Elastic connection |
| No anomalies | `detect_node()` - check if data has variance |
| Wrong root cause | `rca_*_node()` - check rule matching |
| LLM errors | `rca_llm_node()` - check API credentials |

### 10.2 Adding Debug Logging

```python
# Add to any node for debugging
def my_node(state):
    print(f"DEBUG: Entering node with state keys: {state.keys()}")
    print(f"DEBUG: traces_data count: {len(state.get('traces_data', []))}")
    
    # ... node logic ...
    
    print(f"DEBUG: Exiting node with result: {result}")
    return state
```

### 10.3 Inspecting State

```python
# After running
result = graph.run(...)

# Dump full state
import json
with open("/tmp/debug_state.json", "w") as f:
    # Filter non-serializable items
    serializable = {k: v for k, v in result.items() 
                    if isinstance(v, (str, int, float, list, dict, bool, type(None)))}
    json.dump(serializable, f, indent=2, default=str)
print("State dumped to /tmp/debug_state.json")
```

### 10.4 Testing Individual Nodes

```python
# Test a single node in isolation
from src.pipeline_graph import collect_node

# Create minimal test state
test_state = {
    "app_id": "50540",
    "use_demo": True,
    "window_start": "2024-02-03T14:30:00Z",
    "window_end": "2024-02-04T15:30:00Z",
    "execution_log": [],
    "errors": [],
    "node_statuses": {}
}

# Run just this node
result = collect_node(test_state)

# Inspect output
print(f"Traces loaded: {len(result['traces_data'])}")
print(f"System loaded: {len(result['system_data'])}")
print(f"Errors: {result['errors']}")
```

---

*End of Code Traversal Documentation*
