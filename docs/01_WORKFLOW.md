# Robocop RCA - Overall Workflow Documentation

## Table of Contents

1. [Introduction](#introduction)
2. [System Overview](#system-overview)
3. [Architecture Diagram](#architecture-diagram)
4. [Data Flow](#data-flow)
5. [LangGraph Pipeline](#langgraph-pipeline)
6. [Node Descriptions](#node-descriptions)
7. [Mode Selection](#mode-selection)
8. [Execution Flow Examples](#execution-flow-examples)
9. [State Management](#state-management)
10. [Error Handling](#error-handling)

---

## 1. Introduction

### What is Robocop RCA?

Robocop RCA (Root Cause Analysis) is an intelligent incident analysis system that automatically identifies the root cause of application performance issues. It combines:

- **Data Collection**: Gathers metrics from Elasticsearch APM, Metricbeat, and Grafana alerts
- **Anomaly Detection**: Uses hybrid statistical and ML-based detection
- **Correlation Engine**: Links anomalies across time and sources
- **RCA Extraction**: Determines root cause using heuristic rules or LLM

### Key Features

| Feature | Description |
|---------|-------------|
| **Multi-Source Data Collection** | Collects from Elastic APM traces, system metrics, process metrics, and Grafana alerts |
| **Hybrid Detection** | Combines MAD, changepoint detection, z-score, and isolation forest |
| **Dual RCA Modes** | Heuristic (rule-based) and LLM (AI-powered) analysis |
| **Demo Mode** | Load from JSON files without requiring live Elastic connection |
| **Structured Reports** | 5-section report with incident details, root cause, evidence, actions, links |

### Design Philosophy

```
+---------------------------+
|   Simplicity First       |
|   - 3 inputs only         |
|   - Automatic analysis    |
|   - Clear outputs         |
+---------------------------+
           |
           v
+---------------------------+
|   Production Ready       |
|   - Error handling        |
|   - Logging               |
|   - Configurable          |
+---------------------------+
           |
           v
+---------------------------+
|   Extensible             |
|   - Add new rules         |
|   - Add new collectors    |
|   - Swap LLM providers    |
+---------------------------+
```

---

## 2. System Overview

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         ROBOCOP RCA SYSTEM                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌──────────────┐    ┌──────────────┐    ┌──────────────┐              │
│   │   Streamlit  │    │    CLI       │    │    API       │              │
│   │   Dashboard  │    │  Interface   │    │  (Future)    │              │
│   └──────┬───────┘    └──────┬───────┘    └──────┬───────┘              │
│          │                   │                   │                       │
│          └───────────────────┼───────────────────┘                       │
│                              │                                           │
│                              v                                           │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                    LANGGRAPH PIPELINE                            │   │
│   │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐│   │
│   │  │Initialize│→ │ Collect │→ │ Detect  │→ │Correlate│→ │   RCA   ││   │
│   │  └─────────┘  └─────────┘  └─────────┘  └─────────┘  └────┬────┘│   │
│   │                                                             │     │   │
│   │                                          ┌─────────────────┴┐    │   │
│   │                                          │                  │    │   │
│   │                                    ┌─────▼─────┐   ┌───────▼───┐│   │
│   │                                    │ Heuristic │   │    LLM    ││   │
│   │                                    └─────┬─────┘   └─────┬─────┘│   │
│   │                                          └───────┬───────┘      │   │
│   │                                                  │              │   │
│   │                                           ┌──────▼──────┐       │   │
│   │                                           │   Report    │       │   │
│   │                                           └─────────────┘       │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                      DATA SOURCES                                │   │
│   │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│   │  │  Elastic    │  │  Grafana    │  │  Sample     │              │   │
│   │  │  APM/Metric │  │  Alerts     │  │  JSON Files │              │   │
│   │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Component Summary

| Component | Purpose | Location |
|-----------|---------|----------|
| **Pipeline Graph** | LangGraph state machine | `src/pipeline_graph.py` |
| **Collectors** | Data retrieval | `src/collectors/` |
| **Detection Engine** | Anomaly detection | `src/detection/` |
| **Correlation Engine** | Timeline building | `src/correlation/` |
| **RCA Engines** | Root cause analysis | `src/rca/` |
| **Report Generator** | Output formatting | `src/report/` |
| **Streamlit App** | Web UI | `app.py` |

---

## 3. Architecture Diagram

### Mermaid Diagram - Complete System

```mermaid
graph TB
    subgraph "User Interface"
        UI[Streamlit Dashboard]
        CLI[CLI Interface]
    end
    
    subgraph "Input Layer"
        IN1[ITAM ID]
        IN2[Incident Time]
        IN3[Description]
    end
    
    subgraph "LangGraph Pipeline"
        N1[Initialize Node]
        N2[Collect Node]
        N3[Detect Node]
        N4[Correlate Node]
        N5A[RCA Heuristic]
        N5B[RCA LLM]
        N6[Report Node]
    end
    
    subgraph "Data Sources"
        ES[Elasticsearch]
        GF[Grafana]
        JSON[Sample JSON Files]
    end
    
    subgraph "Detection"
        MAD[MAD Scanner]
        CP[Changepoint Detector]
        ZS[Z-Score Detector]
        IF[Isolation Forest]
    end
    
    subgraph "Output"
        ROOT[Root Cause]
        CONF[Confidence Score]
        EVID[Evidence List]
        ACT[Recommended Actions]
    end
    
    UI --> IN1 & IN2 & IN3
    CLI --> IN1 & IN2 & IN3
    
    IN1 & IN2 & IN3 --> N1
    N1 --> N2
    N2 --> ES & GF & JSON
    N2 --> N3
    N3 --> MAD & CP & ZS & IF
    N3 --> N4
    N4 --> N5A & N5B
    N5A --> N6
    N5B --> N6
    N6 --> ROOT & CONF & EVID & ACT
```

### Sequence Diagram - Request Flow

```mermaid
sequenceDiagram
    participant User
    participant UI as Streamlit
    participant Graph as LangGraph
    participant Collect as Collector
    participant Detect as Detector
    participant RCA as RCA Engine
    participant Report as Reporter
    
    User->>UI: Enter ITAM ID, Time, Description
    UI->>Graph: run(itam_id, time, desc, mode)
    
    Graph->>Graph: Initialize State
    Note over Graph: Calculate time window
    
    Graph->>Collect: Collect Data
    alt Demo Mode
        Collect->>Collect: Load from JSON files
    else Live Mode
        Collect->>Collect: Query Elasticsearch
        Collect->>Collect: Query Grafana
    end
    Collect-->>Graph: traces, system, process, alerts
    
    Graph->>Detect: Run Detection
    Note over Detect: MAD + Changepoint + Z-Score
    Detect-->>Graph: anomalies, correlations
    
    Graph->>RCA: Analyze Root Cause
    alt Heuristic Mode
        RCA->>RCA: Apply YAML rules
    else LLM Mode
        RCA->>RCA: Query Azure OpenAI
    end
    RCA-->>Graph: root_cause, confidence, evidence
    
    Graph->>Report: Generate Report
    Report-->>Graph: structured report
    
    Graph-->>UI: Final State
    UI-->>User: Display Results
```

---

## 4. Data Flow

### Input Processing

```
User Input                    Parsed State
+----------------+           +------------------+
| ITAM ID: 50540 |           | itam_id: "50540" |
| Time: 14:30    |    -->    | app_id: "50540"  |
| Desc: "DB slow"|           | incident_time: ISO|
+----------------+           | lookback_hours: 24|
                             +------------------+
```

### Time Window Calculation

```python
# Example: Incident at 14:30 with 24h lookback
incident_time = "2024-02-04T14:30:00Z"
lookback_hours = 24
aftermath_hours = 1

# Calculated window:
window_start = "2024-02-03T14:30:00Z"  # 24h before
window_end = "2024-02-04T15:30:00Z"    # 1h after
```

### Data Collection Flow

```
                          ┌─────────────────┐
                          │   Collect Node  │
                          └────────┬────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
              v                    v                    v
    ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
    │ use_demo=True?  │  │  Elastic Host   │  │  Grafana URL    │
    │ Load JSON files │  │  Query traces   │  │  Query alerts   │
    └────────┬────────┘  │  Query system   │  └────────┬────────┘
             │           │  Query process  │           │
             │           └────────┬────────┘           │
             │                    │                    │
             └────────────────────┼────────────────────┘
                                  │
                                  v
                       ┌─────────────────────┐
                       │   Collected Data    │
                       │ - traces_data: []   │
                       │ - system_data: []   │
                       │ - process_data: []  │
                       │ - alerts_data: []   │
                       └─────────────────────┘
```

### Detection Flow

```
Collected Data                  Detection Pipeline
+--------------+               +------------------+
| traces_data  |               |                  |
| 96 records   |    -------->  | HybridDetection  |
+--------------+               | Engine           |
                               |                  |
+--------------+               | 1. Per-source    |
| system_data  |    -------->  |    detection     |
| 192 records  |               |                  |
+--------------+               | 2. Anomaly       |
                               |    unification   |
+--------------+               |                  |
| process_data |    -------->  | 3. Cross-source  |
| 192 records  |               |    correlation   |
+--------------+               +--------+---------+
                                        |
                                        v
                               +-----------------+
                               | Detection Result|
                               | - anomalies: 10 |
                               | - severity: HIGH|
                               +-----------------+
```

### RCA Flow

```
                    Mode Selection
                         │
           ┌─────────────┴─────────────┐
           │                           │
           v                           v
    ┌─────────────┐            ┌─────────────┐
    │  Heuristic  │            │     LLM     │
    │   Engine    │            │   Engine    │
    ├─────────────┤            ├─────────────┤
    │ Load YAML   │            │ Build       │
    │ rules       │            │ prompt      │
    │             │            │             │
    │ Evaluate    │            │ Call Azure  │
    │ conditions  │            │ OpenAI      │
    │             │            │             │
    │ Score &     │            │ Parse       │
    │ rank        │            │ response    │
    └──────┬──────┘            └──────┬──────┘
           │                          │
           └──────────┬───────────────┘
                      │
                      v
              ┌──────────────┐
              │  RCA Result  │
              │              │
              │ root_cause   │
              │ confidence   │
              │ evidence[]   │
              │ actions[]    │
              └──────────────┘
```

---

## 5. LangGraph Pipeline

### State Definition

The pipeline uses a TypedDict to define all shared state:

```python
class PipelineState(TypedDict):
    # Input parameters
    itam_id: str
    app_id: str
    incident_time: str
    incident_description: str
    lookback_hours: int
    mode: str  # "heuristic" or "llm"
    use_demo: bool  # True = load from JSON files
    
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
```

### Graph Construction

```python
from langgraph.graph import StateGraph, END

# Create graph
graph_builder = StateGraph(PipelineState)

# Add nodes
graph_builder.add_node("initialize", initialize_node)
graph_builder.add_node("collect", collect_node)
graph_builder.add_node("detect", detect_node)
graph_builder.add_node("correlate", correlate_node)
graph_builder.add_node("rca_heuristic", rca_heuristic_node)
graph_builder.add_node("rca_llm", rca_llm_node)
graph_builder.add_node("report", report_node)

# Linear flow
graph_builder.add_edge("initialize", "collect")
graph_builder.add_edge("collect", "detect")
graph_builder.add_edge("detect", "correlate")

# Conditional routing for RCA
graph_builder.add_conditional_edges(
    "correlate",
    route_rca_mode,
    {
        "heuristic": "rca_heuristic",
        "llm": "rca_llm"
    }
)

# Both RCA paths lead to report
graph_builder.add_edge("rca_heuristic", "report")
graph_builder.add_edge("rca_llm", "report")
graph_builder.add_edge("report", END)

# Set entry point
graph_builder.set_entry_point("initialize")

# Compile
graph = graph_builder.compile()
```

### Node Status Tracking

Each node updates status in the state:

```python
def some_node(state: PipelineState) -> PipelineState:
    statuses = state.get("node_statuses", {})
    
    # Mark current as running
    statuses["current_node"] = NodeStatus.RUNNING.value
    
    # ... do work ...
    
    # Mark current as completed, next as running
    statuses["current_node"] = NodeStatus.COMPLETED.value
    statuses["next_node"] = NodeStatus.RUNNING.value
    
    return {**state, "node_statuses": statuses}
```

---

## 6. Node Descriptions

### Node 1: Initialize

**Purpose**: Set up pipeline state and calculate time window.

**Inputs**:
- `itam_id`: Application ITAM ID
- `incident_time`: When the incident occurred
- `lookback_hours`: How far back to look

**Outputs**:
- `window_start`: Start of analysis window
- `window_end`: End of analysis window
- `keywords`: Extracted from description
- `priority_rules`: Matched rules to prioritize

**Example**:

```python
# Input
state = {
    "itam_id": "50540",
    "incident_time": "2024-02-04T14:30:00Z",
    "incident_description": "Database queries slow, connection pool exhaustion",
    "lookback_hours": 24
}

# After Initialize
state = {
    ...
    "window_start": "2024-02-03T14:30:00Z",
    "window_end": "2024-02-04T15:30:00Z",
    "keywords": ["database", "queries", "slow", "connection", "pool"],
    "priority_rules": ["database_connection_exhaustion", "db_p95_degradation"]
}
```

### Node 2: Collect

**Purpose**: Gather data from sources.

**Branches**:
- **Demo Mode** (`use_demo=True`): Load from `sample_data/*.json`
- **Live Mode** (`use_demo=False`): Query Elasticsearch and Grafana

**Example - Demo Mode**:

```python
# Demo mode loads directly from files
traces = json.load(open("sample_data/50540_db_connection_exhaustion_traces.json"))
system = json.load(open("sample_data/50540_db_connection_exhaustion_system.json"))
process = json.load(open("sample_data/50540_db_connection_exhaustion_process.json"))

# Result
state = {
    ...
    "traces_data": traces,   # 96 records
    "system_data": system,   # 192 records
    "process_data": process  # 192 records
}
```

**Example - Live Mode**:

```python
# Live mode queries Elasticsearch
from elasticsearch import Elasticsearch

es = Elasticsearch(hosts=[ELASTIC_HOST], api_key=API_KEY)
collector = SimpleElasticCollector(es, app_id="50540")

traces = collector.collect_traces(start, end)
system = collector.collect_system(start, end)
process = collector.collect_process(start, end)
```

### Node 3: Detect

**Purpose**: Run hybrid anomaly detection.

**Detection Pipeline**:

```
Input Data
    │
    v
┌─────────────────────────────────────┐
│        5-Stage Detection            │
│                                     │
│  Stage 1: MAD Scanner               │
│  ├─ Median Absolute Deviation       │
│  └─ Robust outlier detection        │
│                                     │
│  Stage 2: Changepoint Detector      │
│  ├─ Detect distribution shifts      │
│  └─ Identify regime changes         │
│                                     │
│  Stage 3: Baseline Calculator       │
│  ├─ Rolling window baseline         │
│  └─ Deviation from normal           │
│                                     │
│  Stage 4: Z-Score Detector          │
│  ├─ Standard deviation analysis     │
│  └─ Statistical significance        │
│                                     │
│  Stage 5: Anomaly Scorer            │
│  ├─ Combine all signals             │
│  └─ Unified severity scoring        │
└─────────────────────────────────────┘
    │
    v
Anomalies List
```

**Example Output**:

```python
state = {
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
        }
    ],
    "detection_result": {
        "total_anomalies": 10,
        "severity_summary": {"CRITICAL": 8, "HIGH": 0, "MEDIUM": 1, "LOW": 0}
    }
}
```

### Node 4: Correlate

**Purpose**: Build unified timeline and correlate across sources.

**Correlation Types**:

| Type | Description |
|------|-------------|
| **Time-based** | Events within same time bucket |
| **Host-based** | Events from same host |
| **Metric-based** | Related metrics (e.g., CPU + load) |
| **Causal** | Likely cause-effect relationships |

**Example Output**:

```python
state = {
    ...
    "timeline": [
        {"time": "14:00", "event": "DB P95 latency spike starts", "severity": "HIGH"},
        {"time": "14:15", "event": "Error rate increases", "severity": "CRITICAL"},
        {"time": "14:20", "event": "Connection pool exhaustion", "severity": "CRITICAL"},
        {"time": "14:30", "event": "Incident reported", "severity": "INFO"}
    ],
    "correlation_result": {
        "primary_cause": "database",
        "affected_metrics": ["latency", "errors", "connections"]
    }
}
```

### Node 5A: RCA Heuristic

**Purpose**: Apply YAML rules to determine root cause.

**Rule Evaluation**:

```yaml
# Example rule from heuristic_rules.yaml
- id: database_connection_exhaustion
  name: "Database Connection Pool Exhaustion"
  severity: CRITICAL
  conditions:
    - field: db_p95_ms
      operator: gt
      threshold: 100
      weight: 0.3
    - field: error_rate
      operator: gt
      threshold: 5
      weight: 0.3
    - field: db_error_rate
      operator: gt
      threshold: 10
      weight: 0.4
  actions:
    - "Increase database connection pool size"
    - "Check for connection leaks"
    - "Review query optimization"
```

**Scoring**:

```
Rule Score = Σ (condition_met × weight)

Example:
- db_p95_ms > 100: Met (0.3)
- error_rate > 5: Met (0.3)
- db_error_rate > 10: Met (0.4)

Total Score = 0.3 + 0.3 + 0.4 = 1.0 (100% match)
```

### Node 5B: RCA LLM

**Purpose**: Use Azure OpenAI for intelligent analysis.

**Prompt Construction**:

```
You are an expert Site Reliability Engineer analyzing an incident.

INCIDENT DETAILS:
- ITAM ID: 50540
- Time: 2024-02-04T14:30:00Z
- Description: Database queries slow, connection pool exhaustion

ANOMALIES DETECTED:
1. db_p95_ms: 391.08ms (baseline: 55ms, 7.1x deviation) - CRITICAL
2. error_rate: 9.16% (baseline: 0.5%, 18.3x deviation) - CRITICAL
3. latency_avg_ms: 662ms (baseline: 150ms, 4.4x deviation) - CRITICAL

SYSTEM METRICS:
- CPU: 45% average
- Memory: 62% used
- Disk I/O: Normal

Based on this data, determine:
1. Root cause (concise statement)
2. Confidence level (0-100%)
3. Severity (CRITICAL/HIGH/MEDIUM/LOW)
4. Supporting evidence
5. Recommended actions
```

**Example Response**:

```json
{
    "root_cause": "Database connection pool exhaustion due to high query latency",
    "confidence": 95,
    "severity": "CRITICAL",
    "evidence": [
        "DB P95 latency spiked to 391ms (7.1x normal)",
        "Error rate increased to 9.16% (18x normal)",
        "Pattern consistent with connection pool starvation"
    ],
    "actions": [
        "Increase connection pool size from 100 to 200",
        "Enable connection pool monitoring",
        "Review and optimize slow queries"
    ]
}
```

### Node 6: Report

**Purpose**: Generate final structured report.

**Report Sections**:

1. **Executive Summary** - High-level findings
2. **Incident Details** - Input information
3. **Data Summary** - What was collected
4. **Root Cause Analysis** - Main finding
5. **Evidence** - Supporting data
6. **Recommended Actions** - Next steps
7. **Timeline** - Event sequence
8. **Technical Details** - Raw data

---

## 7. Mode Selection

### Data Source Modes

| Mode | Value | Description |
|------|-------|-------------|
| **Demo** | `use_demo=True` | Load from `sample_data/*.json` |
| **Live** | `use_demo=False` | Query Elasticsearch and Grafana |

### RCA Modes

| Mode | Value | Description |
|------|-------|-------------|
| **Heuristic** | `mode="heuristic"` | Fast, rule-based analysis |
| **LLM** | `mode="llm"` | Deep AI analysis |

### Mode Comparison

```
+-------------------+-------------------+-------------------+
|                   |    Heuristic      |       LLM         |
+-------------------+-------------------+-------------------+
| Speed             | Fast (<1 sec)     | Slower (~5-10 sec)|
| Accuracy          | Good (rule-based) | Excellent (AI)    |
| Explainability    | High              | Medium            |
| Cost              | Free              | API costs         |
| Customization     | Edit YAML rules   | Edit prompts      |
| Consistency       | Deterministic     | May vary          |
+-------------------+-------------------+-------------------+
```

### Conditional Routing

```python
def route_rca_mode(state: PipelineState) -> str:
    """Route to appropriate RCA node based on mode."""
    mode = state.get("mode", "heuristic")
    return "heuristic" if mode == "heuristic" else "llm"
```

---

## 8. Execution Flow Examples

### Example 1: Demo Mode + Heuristic

```
INPUT:
  itam_id: "50540"
  incident_time: "2024-02-04T14:30:00Z"
  description: "Database slow"
  mode: "heuristic"
  use_demo: True

EXECUTION:
  [14:30:00.000] initialize: START
  [14:30:00.001] - Calculated time window: 02-03T14:30 → 02-04T15:30
  [14:30:00.002] - Extracted keywords: [database, slow]
  [14:30:00.003] initialize: COMPLETED
  
  [14:30:00.004] collect: START
  [14:30:00.005] - DEMO MODE: Loading from sample_data/*.json
  [14:30:00.010] - Loaded 96 traces
  [14:30:00.015] - Loaded 192 system metrics
  [14:30:00.020] - Loaded 192 process metrics
  [14:30:00.021] collect: COMPLETED
  
  [14:30:00.022] detect: START
  [14:30:00.100] - MAD Scanner: 5 outliers
  [14:30:00.150] - Changepoint: 3 shifts
  [14:30:00.200] - Z-Score: 10 anomalies
  [14:30:00.250] - Total unified: 10 anomalies
  [14:30:00.251] detect: COMPLETED
  
  [14:30:00.252] correlate: START
  [14:30:00.300] - Built timeline: 12 events
  [14:30:00.350] - Cross-correlation: 3 patterns
  [14:30:00.351] correlate: COMPLETED
  
  [14:30:00.352] rca_heuristic: START
  [14:30:00.360] - Evaluating 16 rules
  [14:30:00.380] - Top match: db_p95_degradation (90%)
  [14:30:00.381] rca_heuristic: COMPLETED
  
  [14:30:00.382] report: START
  [14:30:00.400] - Generated 5-section report
  [14:30:00.401] report: COMPLETED

OUTPUT:
  root_cause: "Database P95 Latency Degradation"
  confidence: 90%
  severity: HIGH
  evidence:
    - "db_p95_ms: 7.1x baseline"
    - "db_avg_ms: 7.2x baseline"
    - "latency_avg_ms: 3.2x baseline"
```

### Example 2: Live Mode + LLM

```
INPUT:
  itam_id: "50540"
  incident_time: "2024-02-04T14:30:00Z"
  description: "Database queries slow, connection pool exhaustion"
  mode: "llm"
  use_demo: False

EXECUTION:
  [14:30:00.000] initialize: START
  [14:30:00.005] initialize: COMPLETED
  
  [14:30:00.006] collect: START
  [14:30:00.100] - Connecting to Elasticsearch...
  [14:30:00.500] - Queried traces: 96 documents
  [14:30:01.000] - Queried system: 192 documents
  [14:30:01.500] - Queried process: 192 documents
  [14:30:01.600] - Grafana alerts: 0
  [14:30:01.601] collect: COMPLETED
  
  [14:30:01.602] detect: START
  [14:30:02.100] - Detected 10 anomalies
  [14:30:02.101] detect: COMPLETED
  
  [14:30:02.102] correlate: START
  [14:30:02.500] correlate: COMPLETED
  
  [14:30:02.501] rca_llm: START
  [14:30:02.600] - Building prompt...
  [14:30:02.700] - Calling Azure OpenAI GPT-4...
  [14:30:08.500] - Received response
  [14:30:08.600] - Parsed result
  [14:30:08.601] rca_llm: COMPLETED
  
  [14:30:08.602] report: START
  [14:30:08.700] report: COMPLETED

OUTPUT:
  root_cause: "Database connection pool exhaustion due to high query latency"
  confidence: 95%
  severity: CRITICAL
  evidence:
    - "DB P95 latency spiked to 391ms (7.1x normal)"
    - "Error rate increased to 9.16% (18x normal)"
    - "Pattern consistent with connection pool starvation"
```

---

## 9. State Management

### State Immutability

Each node returns a new state dict (immutable updates):

```python
def some_node(state: PipelineState) -> PipelineState:
    # DON'T: Mutate state directly
    # state["errors"].append("error")  # BAD
    
    # DO: Create new state with updates
    errors = state.get("errors", [])
    errors = errors + ["new error"]  # Create new list
    
    return {
        **state,  # Spread existing state
        "errors": errors  # Override specific field
    }
```

### State Inspection

Access state at any point:

```python
result = graph.run(...)

# Access any state field
print(result["root_cause"])
print(result["confidence"])
print(result["node_statuses"])
print(result["execution_log"])
```

---

## 10. Error Handling

### Error Categories

| Category | Example | Handling |
|----------|---------|----------|
| **Input Errors** | Invalid ITAM ID | Log and continue with defaults |
| **Collection Errors** | Elastic timeout | Add to errors list, continue |
| **Detection Errors** | Empty data | Skip detection, log warning |
| **RCA Errors** | LLM API failure | Fall back to heuristic |
| **Report Errors** | Missing fields | Use defaults |

### Error Propagation

```python
def collect_node(state: PipelineState) -> PipelineState:
    errors = state.get("errors", [])
    
    try:
        traces = collector.collect_traces(...)
    except Exception as e:
        errors.append(f"Trace collection failed: {e}")
        traces = []  # Continue with empty
    
    return {
        **state,
        "traces_data": traces,
        "errors": errors
    }
```

### Error Display

Errors are displayed in the UI:

```python
errors = result.get("errors", [])
if errors:
    with st.expander("⚠️ Errors", expanded=True):
        for err in errors:
            st.error(err)
```

---

## Summary

Robocop RCA is a production-ready root cause analysis system with:

- **Clear Architecture**: LangGraph-based pipeline with 7 nodes
- **Flexible Data Sources**: Demo (JSON) or Live (Elastic/Grafana)
- **Dual RCA Modes**: Heuristic (fast) or LLM (intelligent)
- **Comprehensive Output**: 5-section structured report
- **Error Resilience**: Graceful handling and error propagation

The system is designed for:
- Quick incident triage
- Automated root cause identification
- Evidence-based recommendations
- Integration with existing tools

---

*End of Overall Workflow Documentation*
