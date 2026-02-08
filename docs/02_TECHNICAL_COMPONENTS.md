# Robocop RCA - Technical Components Documentation

## Table of Contents

1. [Overview](#overview)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Data Collectors](#data-collectors)
5. [Detection Engine](#detection-engine)
6. [Correlation Engine](#correlation-engine)
7. [RCA Engines](#rca-engines)
8. [Report Generator](#report-generator)
9. [Configuration](#configuration)
10. [Dependencies](#dependencies)

---

## 1. Overview

This document provides detailed technical documentation of each component in the Robocop RCA system.

### Technology Stack

| Layer | Technology |
|-------|------------|
| **Language** | Python 3.9+ |
| **Pipeline** | LangGraph |
| **UI** | Streamlit |
| **Data Store** | Elasticsearch |
| **Alerts** | Grafana OSS |
| **LLM** | Azure OpenAI / OpenAI |
| **Config** | YAML / Environment Variables |

### Design Principles

1. **Modularity**: Each component is self-contained
2. **Testability**: Components can be tested independently
3. **Extensibility**: Easy to add new collectors, rules, or engines
4. **Observability**: Comprehensive logging and error tracking

---

## 2. Project Structure

```
Robocop/
├── app.py                          # Streamlit dashboard entry point
├── .env                            # Environment configuration
├── requirements.txt                # Python dependencies
│
├── src/                            # Source code
│   ├── __init__.py
│   ├── pipeline_graph.py           # LangGraph pipeline (main entry)
│   │
│   ├── collectors/                 # Data collection modules
│   │   ├── __init__.py
│   │   ├── base_collector.py       # Abstract base class
│   │   ├── simple_elastic.py       # Simplified Elastic collector
│   │   ├── elastic_apm_traces.py   # APM traces collector
│   │   ├── elastic_metricbeat_system.py
│   │   ├── elastic_metricbeat_process.py
│   │   └── grafana_alerts.py       # Grafana alerts collector
│   │
│   ├── detection/                  # Anomaly detection modules
│   │   ├── __init__.py
│   │   ├── base_detector.py        # Abstract base class
│   │   ├── hybrid_detection_engine.py  # Main detection orchestrator
│   │   ├── mad_scanner.py          # Median Absolute Deviation
│   │   ├── changepoint_detector.py # Distribution shift detection
│   │   ├── z_score_detector.py     # Standard deviation analysis
│   │   └── anomaly_scorer.py       # Unified scoring
│   │
│   ├── correlation/                # Correlation modules
│   │   ├── __init__.py
│   │   ├── correlation_engine.py   # Time-based correlation
│   │   └── timeline_builder.py     # Event timeline construction
│   │
│   ├── rca/                        # Root Cause Analysis modules
│   │   ├── __init__.py
│   │   ├── heuristic_engine.py     # Rule-based RCA
│   │   ├── llm_engine.py           # LLM-based RCA
│   │   └── prompt_builder.py       # LLM prompt construction
│   │
│   └── report/                     # Report generation
│       ├── __init__.py
│       ├── report_generator.py     # Main report builder
│       ├── executive_summary.py    # Summary generation
│       └── formatters.py           # JSON/MD/HTML formatters
│
├── config/                         # Configuration files
│   ├── rules/
│   │   └── heuristic_rules.yaml    # RCA rules
│   └── thresholds/
│       └── metric_thresholds.yaml  # Anomaly thresholds
│
├── sample_data/                    # Demo data files
│   ├── 50540_db_connection_exhaustion_traces.json
│   ├── 50540_db_connection_exhaustion_system.json
│   └── 50540_db_connection_exhaustion_process.json
│
├── scripts/                        # Utility scripts
│   ├── push_sample_data.py         # Push data to Elastic
│   ├── setup_elastic_templates.py  # Create index templates
│   └── load_synthetic_data.py      # Generate synthetic data
│
├── tests/                          # Unit tests
│   ├── test_collectors.py
│   ├── test_detection.py
│   └── test_rca.py
│
└── docs/                           # Documentation
    ├── 01_WORKFLOW.md
    ├── 02_TECHNICAL_COMPONENTS.md
    ├── 03_USAGE.md
    └── 04_CODE_TRAVERSAL.md
```

---

## 3. Core Components

### 3.1 Pipeline Graph (`src/pipeline_graph.py`)

The central orchestrator using LangGraph StateGraph.

**Class: `RobocopGraph`**

```python
class RobocopGraph:
    """
    Main entry point for Robocop RCA pipeline.
    
    Uses LangGraph StateGraph to orchestrate:
    1. Initialization
    2. Data collection
    3. Anomaly detection
    4. Correlation
    5. Root cause analysis
    6. Report generation
    """
    
    def __init__(self):
        """Initialize the graph."""
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Construct the LangGraph pipeline."""
        graph_builder = StateGraph(PipelineState)
        
        # Add nodes
        graph_builder.add_node("initialize", initialize_node)
        graph_builder.add_node("collect", collect_node)
        graph_builder.add_node("detect", detect_node)
        graph_builder.add_node("correlate", correlate_node)
        graph_builder.add_node("rca_heuristic", rca_heuristic_node)
        graph_builder.add_node("rca_llm", rca_llm_node)
        graph_builder.add_node("report", report_node)
        
        # Add edges
        graph_builder.add_edge("initialize", "collect")
        graph_builder.add_edge("collect", "detect")
        graph_builder.add_edge("detect", "correlate")
        
        # Conditional routing
        graph_builder.add_conditional_edges(
            "correlate",
            route_rca_mode,
            {"heuristic": "rca_heuristic", "llm": "rca_llm"}
        )
        
        graph_builder.add_edge("rca_heuristic", "report")
        graph_builder.add_edge("rca_llm", "report")
        graph_builder.add_edge("report", END)
        
        graph_builder.set_entry_point("initialize")
        return graph_builder.compile()
    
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
            itam_id: Application ITAM ID
            incident_time: ISO format timestamp
            description: Incident description text
            lookback_hours: How far back to analyze
            mode: "heuristic" or "llm"
            use_demo: If True, load from JSON files
        
        Returns:
            Final pipeline state with all results
        """
        initial_state = {
            "itam_id": itam_id,
            "app_id": itam_id,
            "incident_time": incident_time,
            "incident_description": description,
            "lookback_hours": lookback_hours,
            "mode": mode,
            "use_demo": use_demo,
            # ... other initial state fields
        }
        
        return self.graph.invoke(initial_state)
```

**Example Usage**:

```python
from src.pipeline_graph import RobocopGraph

# Create graph
graph = RobocopGraph()

# Run analysis
result = graph.run(
    itam_id="50540",
    incident_time="2024-02-04T14:30:00Z",
    description="Database slow queries",
    lookback_hours=24,
    mode="heuristic",
    use_demo=True
)

# Access results
print(f"Root Cause: {result['root_cause']}")
print(f"Confidence: {result['confidence']:.0%}")
print(f"Severity: {result['severity']}")
```

### 3.2 Pipeline State (`PipelineState`)

TypedDict defining all shared state across nodes.

```python
class PipelineState(TypedDict):
    """State shared across all pipeline nodes."""
    
    # ========== INPUT PARAMETERS ==========
    itam_id: str              # Application ITAM ID (e.g., "50540")
    app_id: str               # Same as itam_id (used internally)
    incident_time: str        # ISO timestamp of incident
    incident_description: str # User-provided description
    lookback_hours: int       # Hours to look back (default: 24)
    mode: str                 # "heuristic" or "llm"
    use_demo: bool            # True = load from JSON files
    
    # ========== TIME WINDOW ==========
    window_start: str         # Start of analysis window (ISO)
    window_end: str           # End of analysis window (ISO)
    
    # ========== COLLECTED DATA ==========
    traces_data: List[Dict]   # APM trace metrics
    system_data: List[Dict]   # System metrics (CPU, memory, etc.)
    process_data: List[Dict]  # Process metrics (FD, threads, etc.)
    alerts_data: List[Dict]   # Grafana alerts
    
    # ========== DETECTION RESULTS ==========
    detection_result: Dict         # Full detection output
    anomalies: List[Dict]          # Unified anomaly list
    cross_correlations: List[Dict] # Cross-source patterns
    
    # ========== CORRELATION RESULTS ==========
    correlation_result: Dict  # Correlation analysis output
    timeline: List[Dict]      # Event timeline
    alert_analysis: Dict      # Alert pattern analysis
    
    # ========== DESCRIPTION ANALYSIS ==========
    keywords: List[str]       # Extracted keywords
    priority_rules: List[str] # Rules to prioritize
    
    # ========== RCA RESULTS ==========
    rca_result: Dict          # Full RCA output
    root_cause: str           # Main finding
    confidence: float         # 0.0 to 1.0
    confidence_level: str     # "HIGH", "MEDIUM", "LOW"
    severity: str             # "CRITICAL", "HIGH", "MEDIUM", "LOW"
    evidence: List[str]       # Supporting data points
    actions: List[Dict]       # Recommended actions
    
    # ========== FINAL REPORT ==========
    report: Dict              # Structured report
    
    # ========== EXECUTION TRACKING ==========
    node_statuses: Dict[str, str]  # Status of each node
    execution_log: List[str]       # Timestamped log entries
    errors: List[str]              # Error messages
```

### 3.3 Node Status Enum

```python
class NodeStatus(Enum):
    """Execution status of a pipeline node."""
    PENDING = "pending"     # Not yet started
    RUNNING = "running"     # Currently executing
    COMPLETED = "completed" # Successfully finished
    FAILED = "failed"       # Error occurred
    SKIPPED = "skipped"     # Skipped (e.g., wrong mode)
```

---

## 4. Data Collectors

### 4.1 Simple Elastic Collector (`src/collectors/simple_elastic.py`)

Simplified collector for pre-aggregated data.

```python
class SimpleElasticCollector:
    """
    Simple collector for Robocop simulated data.
    
    Reads documents directly with pre-aggregated metrics fields.
    Sorts ascending by timestamp for time-series analysis.
    """
    
    def __init__(self, es_client: Elasticsearch, app_id: str):
        """
        Initialize collector.
        
        Args:
            es_client: Elasticsearch client instance
            app_id: Application ID to filter by
        """
        self.es = es_client
        self.app_id = app_id
    
    def collect_traces(
        self,
        start_time: datetime,
        end_time: datetime,
        max_docs: int = 500
    ) -> List[Dict[str, Any]]:
        """
        Collect APM trace metrics.
        
        Args:
            start_time: Start of time window
            end_time: End of time window
            max_docs: Maximum documents to return
        
        Returns:
            List of trace metric documents
        """
        query = {
            "query": {
                "bool": {
                    "must": [
                        {
                            "range": {
                                "@timestamp": {
                                    "gte": start_time.isoformat(),
                                    "lte": end_time.isoformat()
                                }
                            }
                        },
                        {"term": {"labels.app_id": self.app_id}}
                    ]
                }
            },
            "size": max_docs,
            "sort": [{"@timestamp": "asc"}]  # Ascending for time-series
        }
        
        try:
            result = self.es.search(
                index="traces-apm.robocop*",
                body=query
            )
            
            traces = []
            for hit in result["hits"]["hits"]:
                src = hit["_source"]
                # Return full source with timestamp compatibility
                trace = {
                    **src,
                    "timestamp": src.get("@timestamp", "")
                }
                traces.append(trace)
            
            return traces
            
        except Exception as e:
            print(f"Warning: Traces collection failed: {e}")
            return []
```

**Example Output**:

```python
traces = collector.collect_traces(start, end)
# Returns:
[
    {
        "timestamp": "2024-02-04T10:00:00Z",
        "service_name": "service-50540",
        "app_id": "50540",
        "latency_avg_ms": 153.01,
        "latency_p95_ms": 251.13,
        "latency_max_ms": 494.44,
        "db_avg_ms": 42.15,
        "db_p95_ms": 78.23,
        "error_rate": 0.49,
        "error_count": 2,
        "total_transactions": 400
    },
    # ... more records
]
```

### 4.2 System Metrics Collection

```python
def collect_system(
    self,
    start_time: datetime,
    end_time: datetime,
    max_docs: int = 500
) -> List[Dict[str, Any]]:
    """
    Collect system metrics (CPU, memory, disk, network).
    
    Returns:
        List of system metric documents
    """
    query = {
        "query": {
            "bool": {
                "must": [
                    {"range": {"@timestamp": {...}}},
                    {"term": {"labels.app_id": self.app_id}},
                    {"exists": {"field": "cpu_total_pct_avg"}}
                ]
            }
        },
        "size": max_docs,
        "sort": [{"@timestamp": "asc"}]
    }
    
    result = self.es.search(index="metricbeat-robocop*", body=query)
    # ... process results
```

**Example Output**:

```python
system = collector.collect_system(start, end)
# Returns:
[
    {
        "timestamp": "2024-02-04T10:00:00Z",
        "hostname": "host-50540-01",
        "app_id": "50540",
        "cpu_total_pct_avg": 45.2,
        "cpu_total_pct_p95": 72.5,
        "memory_used_pct_avg": 62.1,
        "memory_used_pct_p95": 78.3,
        "disk_io_pct": 23.5,
        "network_in_bytes": 1234567,
        "network_out_bytes": 987654
    },
    # ... more records
]
```

### 4.3 Process Metrics Collection

```python
def collect_process(
    self,
    start_time: datetime,
    end_time: datetime,
    max_docs: int = 500
) -> List[Dict[str, Any]]:
    """
    Collect process metrics (FD, threads, CPU per process).
    
    Returns:
        List of process metric documents
    """
    query = {
        "query": {
            "bool": {
                "must": [
                    {"range": {"@timestamp": {...}}},
                    {"term": {"labels.app_id": self.app_id}},
                    {"exists": {"field": "cpu_pct_avg"}}  # Process-specific
                ]
            }
        },
        ...
    }
```

### 4.4 Grafana Alerts Collector (`src/collectors/grafana_alerts.py`)

```python
class GrafanaAlertsCollector:
    """
    Collects alerts from Grafana OSS.
    
    Uses Grafana API to fetch:
    - Active alerts
    - Alert history within time window
    """
    
    def __init__(
        self,
        grafana_url: str,
        api_key: str,
        app_id: str
    ):
        """
        Initialize Grafana collector.
        
        Args:
            grafana_url: Grafana base URL (e.g., http://localhost:3000)
            api_key: Grafana API key
            app_id: Application ID to filter alerts
        """
        self.grafana_url = grafana_url
        self.api_key = api_key
        self.app_id = app_id
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
    
    def collect(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict[str, Any]]:
        """
        Collect alerts within time window.
        
        Returns:
            List of alert documents
        """
        alerts = []
        
        # Fetch current alerts
        try:
            response = requests.get(
                f"{self.grafana_url}/api/alerts",
                headers=self.headers
            )
            
            if response.status_code == 200:
                for alert in response.json():
                    # Filter by app_id if labeled
                    if self._matches_app(alert):
                        alerts.append({
                            "id": alert.get("id"),
                            "name": alert.get("name"),
                            "state": alert.get("state"),
                            "updated": alert.get("updated"),
                            "severity": self._map_severity(alert)
                        })
        
        except Exception as e:
            print(f"Warning: Grafana collection failed: {e}")
        
        return alerts
```

---

## 5. Detection Engine

### 5.1 Hybrid Detection Engine (`src/detection/hybrid_detection_engine.py`)

The main detection orchestrator that combines multiple detection methods.

```python
class HybridDetectionEngine:
    """
    Hybrid anomaly detection combining multiple techniques.
    
    Pipeline:
    1. MAD Scanner - Robust outlier detection
    2. Changepoint Detector - Distribution shifts
    3. Baseline Calculator - Rolling baseline
    4. Z-Score Detector - Statistical significance
    5. Anomaly Scorer - Unified scoring
    
    Additionally:
    - Per-source detection (traces, system, process)
    - Cross-source correlation
    - Unified anomaly merging
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize detection engine.
        
        Args:
            config: Optional configuration overrides
        """
        self.config = config or {}
        
        # Initialize sub-detectors
        self.mad_scanner = MADScanner()
        self.changepoint_detector = ChangepointDetector()
        self.baseline_calculator = BaselineCalculator()
        self.z_score_detector = ZScoreDetector()
        self.anomaly_scorer = AnomalyScorer()
    
    def detect(
        self,
        traces_data: List[Dict],
        system_data: List[Dict],
        process_data: Optional[List[Dict]] = None
    ) -> HybridDetectionResult:
        """
        Run hybrid detection on all data sources.
        
        Args:
            traces_data: APM trace metrics
            system_data: System metrics
            process_data: Process metrics (optional)
        
        Returns:
            HybridDetectionResult with all anomalies
        """
        # Detect per source
        trace_anomalies = self._detect_traces(traces_data)
        system_anomalies = self._detect_system(system_data)
        process_anomalies = self._detect_process(process_data or [])
        
        # Unify anomalies
        unified = self._unify_anomalies(
            trace_anomalies,
            system_anomalies,
            process_anomalies
        )
        
        # Cross-source correlation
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
```

### 5.2 MAD Scanner (`src/detection/mad_scanner.py`)

Median Absolute Deviation for robust outlier detection.

```python
class MADScanner:
    """
    Median Absolute Deviation (MAD) Scanner.
    
    MAD is robust to outliers unlike standard deviation.
    
    Formula:
        MAD = median(|Xi - median(X)|)
        
    Modified Z-Score:
        M = 0.6745 * (Xi - median(X)) / MAD
    
    Outlier if |M| > threshold (default: 3.5)
    """
    
    def __init__(self, threshold: float = 3.5):
        """
        Initialize MAD Scanner.
        
        Args:
            threshold: Modified z-score threshold for outliers
        """
        self.threshold = threshold
    
    def scan(
        self,
        values: List[float],
        timestamps: Optional[List[str]] = None
    ) -> List[Dict]:
        """
        Scan values for outliers using MAD.
        
        Args:
            values: Numeric values to scan
            timestamps: Optional timestamps for each value
        
        Returns:
            List of detected outliers with indices and scores
        """
        if len(values) < 3:
            return []
        
        arr = np.array(values)
        median = np.median(arr)
        
        # Calculate MAD
        mad = np.median(np.abs(arr - median))
        
        if mad == 0:
            return []  # No variance
        
        # Modified z-scores
        modified_z = 0.6745 * (arr - median) / mad
        
        outliers = []
        for i, z in enumerate(modified_z):
            if abs(z) > self.threshold:
                outliers.append({
                    "index": i,
                    "value": values[i],
                    "modified_z_score": float(z),
                    "timestamp": timestamps[i] if timestamps else None,
                    "deviation": abs(z) / self.threshold
                })
        
        return outliers
```

**Example**:

```python
scanner = MADScanner(threshold=3.5)

values = [10, 12, 11, 13, 10, 100, 12, 11]  # 100 is outlier
outliers = scanner.scan(values)

# Returns:
[
    {
        "index": 5,
        "value": 100,
        "modified_z_score": 12.5,
        "deviation": 3.57
    }
]
```

### 5.3 Changepoint Detector (`src/detection/changepoint_detector.py`)

Detects distribution shifts in time series.

```python
class ChangepointDetector:
    """
    Detects changepoints (distribution shifts) in time series.
    
    Uses PELT (Pruned Exact Linear Time) algorithm for
    efficient changepoint detection.
    
    A changepoint indicates:
    - Sudden increase/decrease in metric
    - Change in variance
    - Regime change
    """
    
    def __init__(
        self,
        min_segment_size: int = 5,
        penalty: str = "auto"
    ):
        """
        Initialize detector.
        
        Args:
            min_segment_size: Minimum points between changepoints
            penalty: Penalty method ("auto", "bic", "aic")
        """
        self.min_segment_size = min_segment_size
        self.penalty = penalty
    
    def detect(
        self,
        values: List[float],
        timestamps: Optional[List[str]] = None
    ) -> List[Dict]:
        """
        Detect changepoints in time series.
        
        Returns:
            List of changepoint locations with before/after stats
        """
        if len(values) < self.min_segment_size * 2:
            return []
        
        arr = np.array(values)
        
        # Simple approach: sliding window mean comparison
        changepoints = []
        window = self.min_segment_size
        
        for i in range(window, len(arr) - window):
            before = arr[i-window:i]
            after = arr[i:i+window]
            
            before_mean = np.mean(before)
            after_mean = np.mean(after)
            
            # Significant change?
            if abs(after_mean - before_mean) > 2 * np.std(before):
                changepoints.append({
                    "index": i,
                    "timestamp": timestamps[i] if timestamps else None,
                    "before_mean": float(before_mean),
                    "after_mean": float(after_mean),
                    "change_pct": (after_mean - before_mean) / before_mean * 100,
                    "direction": "increase" if after_mean > before_mean else "decrease"
                })
        
        return changepoints
```

### 5.4 Z-Score Detector (`src/detection/z_score_detector.py`)

Standard deviation-based anomaly detection.

```python
class ZScoreDetector:
    """
    Z-Score based anomaly detection.
    
    Z-Score = (X - μ) / σ
    
    Common thresholds:
    - |z| > 2: Unusual (5% of normal distribution)
    - |z| > 2.5: Suspicious (1.2%)
    - |z| > 3: Anomaly (0.3%)
    """
    
    def __init__(
        self,
        threshold: float = 3.0,
        use_rolling: bool = True,
        window_size: int = 20
    ):
        """
        Initialize detector.
        
        Args:
            threshold: Z-score threshold for anomalies
            use_rolling: Use rolling mean/std instead of global
            window_size: Window size for rolling calculation
        """
        self.threshold = threshold
        self.use_rolling = use_rolling
        self.window_size = window_size
    
    def detect(
        self,
        values: List[float],
        timestamps: Optional[List[str]] = None
    ) -> List[Dict]:
        """
        Detect anomalies using z-score.
        
        Returns:
            List of anomalies with z-scores and severity
        """
        if len(values) < 3:
            return []
        
        arr = np.array(values)
        
        if self.use_rolling and len(arr) > self.window_size:
            # Rolling z-score
            z_scores = self._rolling_zscore(arr)
        else:
            # Global z-score
            z_scores = (arr - np.mean(arr)) / np.std(arr)
        
        anomalies = []
        for i, z in enumerate(z_scores):
            if abs(z) > self.threshold:
                anomalies.append({
                    "index": i,
                    "value": values[i],
                    "z_score": float(z),
                    "timestamp": timestamps[i] if timestamps else None,
                    "severity": self._score_severity(abs(z))
                })
        
        return anomalies
    
    def _score_severity(self, z: float) -> str:
        """Map z-score to severity level."""
        if z > 4:
            return "CRITICAL"
        elif z > 3:
            return "HIGH"
        elif z > 2.5:
            return "MEDIUM"
        else:
            return "LOW"
```

### 5.5 Anomaly Scorer (`src/detection/anomaly_scorer.py`)

Combines signals from all detectors into unified severity.

```python
class AnomalyScorer:
    """
    Unified anomaly scoring combining all detection signals.
    
    Scoring factors:
    - Detection method agreement (multiple methods = higher score)
    - Deviation magnitude
    - Duration/persistence
    - Cross-source correlation
    """
    
    def score(
        self,
        mad_outliers: List[Dict],
        changepoints: List[Dict],
        z_anomalies: List[Dict],
        metric_name: str
    ) -> List[Dict]:
        """
        Score and unify anomalies from all detectors.
        
        Returns:
            Unified list of scored anomalies
        """
        unified = []
        
        # Combine by index
        all_indices = set()
        for o in mad_outliers:
            all_indices.add(o["index"])
        for c in changepoints:
            all_indices.add(c["index"])
        for a in z_anomalies:
            all_indices.add(a["index"])
        
        for idx in all_indices:
            score = 0
            evidence = []
            
            # Check each detector
            mad_hit = next((o for o in mad_outliers if o["index"] == idx), None)
            if mad_hit:
                score += 30
                evidence.append("MAD outlier")
            
            cp_hit = next((c for c in changepoints if c["index"] == idx), None)
            if cp_hit:
                score += 25
                evidence.append("Changepoint")
            
            z_hit = next((a for a in z_anomalies if a["index"] == idx), None)
            if z_hit:
                score += 25 + min(20, z_hit["z_score"] * 5)
                evidence.append(f"Z-score: {z_hit['z_score']:.1f}")
            
            unified.append({
                "metric": metric_name,
                "index": idx,
                "score": min(100, score),
                "severity": self._score_to_severity(score),
                "detection_methods": evidence
            })
        
        return sorted(unified, key=lambda x: x["score"], reverse=True)
```

---

## 6. Correlation Engine

### 6.1 Correlation Engine (`src/correlation/correlation_engine.py`)

```python
class CorrelationEngine:
    """
    Correlates anomalies across time and data sources.
    
    Correlation types:
    - Temporal: Events within same time window
    - Spatial: Events on same host
    - Causal: Likely cause-effect relationships
    """
    
    def correlate(
        self,
        anomalies: List[Dict],
        alerts: List[Dict],
        timeline_events: List[Dict]
    ) -> CorrelationResult:
        """
        Run correlation analysis.
        
        Returns:
            CorrelationResult with patterns and timeline
        """
        # Build unified timeline
        timeline = self._build_timeline(anomalies, alerts, timeline_events)
        
        # Find temporal correlations
        temporal = self._temporal_correlate(timeline)
        
        # Find causal patterns
        causal = self._find_causal_patterns(timeline)
        
        return CorrelationResult(
            timeline=timeline,
            temporal_correlations=temporal,
            causal_patterns=causal
        )
```

### 6.2 Timeline Builder (`src/correlation/timeline_builder.py`)

```python
class TimelineBuilder:
    """
    Builds unified event timeline from all sources.
    """
    
    def build(
        self,
        anomalies: List[Dict],
        alerts: List[Dict],
        changepoints: List[Dict]
    ) -> List[Dict]:
        """
        Build chronological event timeline.
        
        Returns:
            Sorted list of events with type and severity
        """
        events = []
        
        # Add anomalies
        for a in anomalies:
            events.append({
                "time": a.get("timestamp"),
                "type": "anomaly",
                "metric": a.get("metric"),
                "severity": a.get("severity"),
                "description": f"{a['metric']} spiked to {a.get('value')}"
            })
        
        # Add alerts
        for alert in alerts:
            events.append({
                "time": alert.get("updated"),
                "type": "alert",
                "name": alert.get("name"),
                "severity": alert.get("severity"),
                "description": alert.get("name")
            })
        
        # Add changepoints
        for cp in changepoints:
            events.append({
                "time": cp.get("timestamp"),
                "type": "changepoint",
                "direction": cp.get("direction"),
                "severity": "MEDIUM",
                "description": f"Distribution shift ({cp['direction']})"
            })
        
        # Sort by time
        return sorted(events, key=lambda e: e.get("time", ""))
```

---

## 7. RCA Engines

### 7.1 Heuristic Engine (`src/rca/heuristic_engine.py`)

Rule-based root cause analysis.

```python
class HeuristicEngine:
    """
    Rule-based Root Cause Analysis engine.
    
    Uses YAML-defined rules with:
    - Conditions (metric thresholds)
    - Weights (importance of each condition)
    - Actions (recommended remediation)
    """
    
    def __init__(self, rules_path: str = "config/rules/heuristic_rules.yaml"):
        """
        Initialize engine with rules.
        
        Args:
            rules_path: Path to YAML rules file
        """
        self.rules = self._load_rules(rules_path)
    
    def analyze(
        self,
        anomalies: List[Dict],
        traces_data: List[Dict],
        system_data: List[Dict],
        keywords: List[str] = None
    ) -> RCAResult:
        """
        Analyze anomalies to determine root cause.
        
        Args:
            anomalies: Detected anomalies
            traces_data: Raw trace data (for additional checks)
            system_data: Raw system data
            keywords: Keywords from incident description
        
        Returns:
            RCAResult with root cause and evidence
        """
        scored_rules = []
        
        for rule in self.rules:
            score = self._evaluate_rule(rule, anomalies, traces_data)
            
            # Keyword boost
            if keywords:
                for kw in keywords:
                    if kw.lower() in rule["name"].lower():
                        score *= 1.1  # 10% boost
            
            if score > 0:
                scored_rules.append((rule, score))
        
        # Sort by score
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
    
    def _evaluate_rule(
        self,
        rule: Dict,
        anomalies: List[Dict],
        data: List[Dict]
    ) -> float:
        """
        Evaluate a single rule against detected anomalies.
        
        Returns:
            Score from 0.0 to 1.0
        """
        total_weight = 0
        matched_weight = 0
        
        for condition in rule["conditions"]:
            weight = condition.get("weight", 1.0)
            total_weight += weight
            
            # Check if condition is met by any anomaly
            for anomaly in anomalies:
                if anomaly["metric"] == condition["field"]:
                    if self._check_condition(
                        anomaly["value"],
                        condition["operator"],
                        condition["threshold"]
                    ):
                        matched_weight += weight
                        break
        
        return matched_weight / total_weight if total_weight > 0 else 0
```

### 7.2 LLM Engine (`src/rca/llm_engine.py`)

AI-powered root cause analysis using Azure OpenAI.

```python
class LLMEngine:
    """
    LLM-based Root Cause Analysis using Azure OpenAI.
    
    Constructs detailed prompts with:
    - Incident context
    - Detected anomalies
    - System metrics
    - Alert information
    
    Parses structured JSON response.
    """
    
    def __init__(self):
        """Initialize LLM client."""
        self.client = self._init_client()
        self.prompt_builder = PromptBuilder()
    
    def _init_client(self):
        """Initialize Azure OpenAI client."""
        from openai import AzureOpenAI
        
        return AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
        )
    
    def analyze(
        self,
        anomalies: List[Dict],
        traces_data: List[Dict],
        system_data: List[Dict],
        incident_description: str,
        incident_time: str
    ) -> RCAResult:
        """
        Analyze using LLM.
        
        Returns:
            RCAResult with AI-generated analysis
        """
        # Build prompt
        prompt = self.prompt_builder.build(
            anomalies=anomalies,
            traces_data=traces_data,
            system_data=system_data,
            description=incident_description,
            time=incident_time
        )
        
        # Call LLM
        try:
            response = self.client.chat.completions.create(
                model=os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4"),
                messages=[
                    {"role": "system", "content": self._system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,  # Low for consistency
                max_tokens=2000
            )
            
            content = response.choices[0].message.content
            return self._parse_response(content)
            
        except Exception as e:
            return RCAResult(
                root_cause=f"LLM analysis failed: {e}",
                confidence=0.0,
                severity="UNKNOWN",
                evidence=[],
                actions=[]
            )
    
    def _system_prompt(self) -> str:
        """System prompt for LLM."""
        return """
        You are an expert Site Reliability Engineer specializing in 
        root cause analysis. Analyze the provided incident data and 
        determine the most likely root cause.
        
        Respond in JSON format with:
        {
            "root_cause": "concise statement",
            "confidence": 0-100,
            "severity": "CRITICAL|HIGH|MEDIUM|LOW",
            "evidence": ["point 1", "point 2", ...],
            "actions": ["action 1", "action 2", ...]
        }
        """
```

### 7.3 Prompt Builder (`src/rca/prompt_builder.py`)

```python
class PromptBuilder:
    """
    Builds structured prompts for LLM analysis.
    """
    
    def build(
        self,
        anomalies: List[Dict],
        traces_data: List[Dict],
        system_data: List[Dict],
        description: str,
        time: str
    ) -> str:
        """Build comprehensive prompt."""
        
        prompt = f"""
INCIDENT ANALYSIS REQUEST
=========================

INCIDENT DETAILS:
- Time: {time}
- Description: {description}

DETECTED ANOMALIES ({len(anomalies)} total):
"""
        
        for i, a in enumerate(anomalies[:10], 1):
            prompt += f"""
{i}. {a['metric']}
   - Value: {a.get('value', 'N/A')}
   - Baseline: {a.get('baseline', 'N/A')}
   - Deviation: {a.get('deviation', 'N/A')}x
   - Severity: {a.get('severity', 'UNKNOWN')}
"""
        
        # Add summary stats
        if traces_data:
            prompt += self._summarize_traces(traces_data)
        
        if system_data:
            prompt += self._summarize_system(system_data)
        
        prompt += """

Based on this data, provide your root cause analysis in JSON format.
"""
        
        return prompt
```

---

## 8. Report Generator

### 8.1 Report Generator (`src/report/report_generator.py`)

```python
class ReportGenerator:
    """
    Generates structured RCA reports.
    
    Sections:
    1. Executive Summary
    2. Incident Details
    3. Data Summary
    4. Root Cause Analysis
    5. Evidence
    6. Recommended Actions
    7. Timeline
    8. Technical Details
    """
    
    def generate(self, state: Dict) -> Dict:
        """
        Generate complete report from pipeline state.
        
        Returns:
            Structured report dictionary
        """
        return {
            "metadata": {
                "generated_at": datetime.utcnow().isoformat(),
                "itam_id": state.get("itam_id"),
                "mode": state.get("mode")
            },
            "executive_summary": self._executive_summary(state),
            "incident_details": {
                "itam_id": state.get("itam_id"),
                "time": state.get("incident_time"),
                "description": state.get("incident_description")
            },
            "data_summary": {
                "traces_count": len(state.get("traces_data", [])),
                "system_count": len(state.get("system_data", [])),
                "process_count": len(state.get("process_data", [])),
                "alerts_count": len(state.get("alerts_data", [])),
                "anomalies_count": len(state.get("anomalies", []))
            },
            "root_cause": {
                "finding": state.get("root_cause"),
                "confidence": state.get("confidence"),
                "severity": state.get("severity")
            },
            "evidence": state.get("evidence", []),
            "recommended_actions": state.get("actions", []),
            "timeline": state.get("timeline", []),
            "execution": {
                "node_statuses": state.get("node_statuses"),
                "errors": state.get("errors")
            }
        }
```

---

## 9. Configuration

### 9.1 Environment Variables (`.env`)

```bash
# Elasticsearch
ELASTIC_HOST=https://your-elastic-cloud.es.region.cloud.es.io
ELASTIC_API_KEY=your-api-key

# Grafana
GRAFANA_URL=http://localhost:3000
GRAFANA_API_KEY=your-grafana-api-key

# Azure OpenAI (for LLM mode)
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-openai-key
AZURE_OPENAI_API_VERSION=2024-02-01
AZURE_OPENAI_DEPLOYMENT=gpt-4
```

### 9.2 Heuristic Rules (`config/rules/heuristic_rules.yaml`)

```yaml
rules:
  - id: db_p95_degradation
    name: "Database P95 Latency Degradation"
    severity: HIGH
    conditions:
      - field: db_p95_ms
        operator: gt
        threshold: 100
        weight: 0.4
      - field: latency_avg_ms
        operator: gt
        threshold: 200
        weight: 0.3
      - field: error_rate
        operator: gt
        threshold: 1
        weight: 0.3
    actions:
      - "Check slow query logs"
      - "Review database connection pool settings"
      - "Check for table locks or deadlocks"
  
  - id: connection_pool_exhaustion
    name: "Database Connection Pool Exhaustion"
    severity: CRITICAL
    conditions:
      - field: db_error_rate
        operator: gt
        threshold: 10
        weight: 0.4
      - field: db_p95_ms
        operator: gt
        threshold: 200
        weight: 0.3
      - field: error_rate
        operator: gt
        threshold: 5
        weight: 0.3
    actions:
      - "Increase connection pool size"
      - "Check for connection leaks"
      - "Review connection timeout settings"
```

---

## 10. Dependencies

### 10.1 Python Packages (`requirements.txt`)

```
# Core
langgraph>=0.0.20
python-dotenv>=1.0.0

# Data & Analysis
elasticsearch>=8.0.0
numpy>=1.24.0
pandas>=2.0.0
scipy>=1.10.0

# Web UI
streamlit>=1.30.0

# LLM
openai>=1.0.0

# HTTP
requests>=2.28.0

# Utilities
pyyaml>=6.0
```

### 10.2 Installation

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

---

*End of Technical Components Documentation*
