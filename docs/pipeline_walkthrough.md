# Robocop Pipeline Walkthrough

> **Purpose**: Visual walkthrough of the Robocop RCA pipeline with current hybrid architecture.

---

## Pipeline Architecture

```mermaid
flowchart TB
    subgraph Input["📥 INPUT"]
        I1[Incident: App ID]
        I2[Time Window: 24h]
    end

    subgraph Phase1["📊 PHASE 1: Data Collection (143 Fields)"]
        C1["Traces (32 fields)<br/>host_hostnames, latency, errors, DB, external"]
        C2["System (64 fields)<br/>CPU, memory, swap, disk, network"]
        C3["Process (47 fields)<br/>CPU, memory, FD, threads"]
        C4["Grafana Alerts (6 fields)"]
        DC["Data Correlator<br/>hostname-based join"]
    end

    subgraph Phase2["🔍 PHASE 2: Hybrid Detection"]
        D1["Trace Detection<br/>latency, errors, DB metrics"]
        D2["System Detection<br/>CPU, memory, disk, network"]
        D3["Process Detection<br/>FD, threads, per-process CPU"]
        DM["Unified Anomaly List<br/>Source Attribution"]
        CC["Cross-Source Correlation<br/>Noisy Neighbor Detection"]
    end

    subgraph Phase3["🔗 PHASE 3: Correlation"]
        E1["Alert Analysis<br/>24-hour window"]
        E2["Precursor Detection<br/>Early warnings"]
        E3["Timeline Builder"]
    end

    subgraph Phase4["🎯 PHASE 4: RCA Extraction"]
        F1["Heuristic Engine<br/>16 Rules"]
    end

    subgraph Output["📋 OUTPUT"]
        O1[RCA Report]
        O2[Root Cause + Confidence]
        O3[Recommended Actions]
    end

    Input --> C1 & C2 & C3 & C4
    C1 & C2 & C3 --> DC
    DC --> D1 & D2 & D3
    D1 & D2 & D3 --> DM
    DM --> CC
    C4 --> E1
    CC --> E1
    E1 --> E2 --> E3
    E3 --> F1
    F1 --> Output
```

---

## Phase 1: Data Collection (143 Fields)

### Data Sources

| Source | Fields | Key Metrics | Join Key |
|--------|--------|-------------|----------|
| **Traces** | 32 | latency, errors, DB, external calls | `host_hostnames` (list) |
| **System** | 64 | CPU, memory, swap, disk, network | `hostname` |
| **Process** | 47 | per-process CPU, memory, FD, threads | `hostname` |
| **Alerts** | 6 | rule, description, status | `timestamp` |

### Hostname-Based Correlation

```
Trace Record:
{
  "service_name": "order-service",
  "host_hostnames": ["host-app-01", "host-app-02"],  ← LIST!
  "latency_avg_ms": 820,
  ...
}

System Record (per host):
{
  "hostname": "host-app-01",
  "cpu_total_pct_avg": 92,
  "memory_actual_used_pct_avg": 88,
  ...
}

JOIN: traces.host_hostnames ↔ system.hostname
```

### Output: Correlated Data

```json
{
  "timestamp": "2024-11-30T14:30:00Z",
  "app_id": "50540",
  "trace_data": {
    "latency_avg_ms": 820,
    "error_rate": 12.5,
    "db_avg_ms": 580
  },
  "system_metrics": {
    "host-app-01": {"cpu_total_pct_avg": 92, "memory_actual_used_pct_avg": 88},
    "host-app-02": {"cpu_total_pct_avg": 45, "memory_actual_used_pct_avg": 62}
  },
  "hosts": ["host-app-01", "host-app-02"]
}
```

---

## Phase 2: Hybrid Detection

### Per-Source Detection

Instead of detecting on combined data, we detect anomalies **per source** with source-specific thresholds:

```mermaid
flowchart LR
    subgraph Trace["Trace Detection"]
        T1[latency_avg_ms]
        T2[error_rate]
        T3[db_avg_ms]
    end
    
    subgraph System["System Detection"]
        S1[cpu_total_pct_avg]
        S2[memory_actual_used_pct_avg]
        S3[network_in_errors]
    end
    
    subgraph Process["Process Detection"]
        P1[fd_open_max]
        P2[num_threads_max]
    end
    
    Trace --> U[Unified List]
    System --> U
    Process --> U
    U --> X[Cross-Source Correlation]
```

### Source-Specific Thresholds

| Source | Metric | Z-Score Threshold | Min Deviation |
|--------|--------|-------------------|---------------|
| **Traces** | latency_avg_ms | 3.0 | 50% |
| **Traces** | error_rate | 3.0 | 100% |
| **System** | cpu_total_pct_avg | 2.5 | 30% |
| **System** | memory_actual_used_pct_avg | 2.5 | 15% |
| **Process** | fd_open_max | 3.0 | 50% |

### Cross-Source Correlation (Noisy Neighbor)

**Scenario**: Service A and Service B on same host. Service B causes CPU spike → Service A latency increases.

```json
{
  "type": "noisy_neighbor",
  "description": "System issue (cpu_total_pct_avg) may be impacting latency_avg_ms",
  "affected_hosts": ["host-app-01"],
  "system_anomaly": {
    "metric": "cpu_total_pct_avg",
    "severity": "CRITICAL",
    "deviation_pct": 150
  },
  "trace_anomaly": {
    "metric": "latency_avg_ms",
    "severity": "HIGH",
    "deviation_pct": 200
  },
  "confidence": 0.75
}
```

### Detection Output

```json
{
  "trace_anomalies": [
    {"rank": 1, "metric": "error_rate", "source": "traces", "severity": "CRITICAL", "score": 2.88},
    {"rank": 2, "metric": "latency_avg_ms", "source": "traces", "severity": "CRITICAL", "score": 2.02}
  ],
  "system_anomalies": [
    {"rank": 1, "metric": "cpu_total_pct_avg", "source": "system", "severity": "HIGH", "score": 1.85}
  ],
  "process_anomalies": [],
  "unified_anomalies": [...],  // Merged and ranked
  "cross_source_correlations": [...],  // Noisy neighbor patterns
  "severity_summary": {"CRITICAL": 5, "HIGH": 1, "MEDIUM": 1}
}
```

---

## Phase 3: Correlation Engine

### Alert Analysis (Full 24 Hours)

```
Timeline (96 buckets = 24 hours):

Bucket 40: 🟡 "DB-Slow-Query-Warning"     → PRECURSOR
Bucket 65: 🟡 "Memory-Pressure"           → PRECURSOR
                                           
Bucket 76: ⚡ Anomaly window starts
Bucket 78: 🔴 "DB-Connection-Pool-Exhausted" → IN-WINDOW
Bucket 91: 🟢 Anomaly window ends
```

### Precursor Detection

| Alert | Time Before Anomaly | Significance |
|-------|---------------------|--------------|
| DB-Slow-Query-Warning | 36 buckets (9 hours) | Early warning of DB issues |
| Memory-Pressure | 11 buckets (2.75 hours) | Memory building up |

---

## Phase 4: Heuristic Engine (16 Rules)

### Rule Categories

| Category | Count | Rules |
|----------|-------|-------|
| **Application** | 6 | DB Exhaustion, Downstream Timeout, Error Spike, P95 Latency, DB P95, External P99 |
| **Infrastructure** | 6 | CPU Saturation, Memory Exhaustion, Swap Thrashing, Disk I/O, Filesystem, Network |
| **Process** | 3 | FD Exhaustion, Thread Exhaustion, Zombie Processes |
| **Special** | 1 | Alert-Only Detection |

### Rule Evaluation Example: CPU Saturation

```yaml
- id: cpu_saturation
  name: CPU Saturation
  severity: HIGH
  conditions:
    - field: sys_cpu_total_pct_avg
      operator: ">"
      threshold: 85
      weight: 0.35
    - field: latency_avg_ms
      operator: spike_ratio
      threshold: 2.0
      weight: 0.30
    - field: throughput_avg_ms
      operator: drop_ratio
      threshold: 0.6
      weight: 0.20
```

### Matching Logic

```
Full Match:   All conditions met        → 90% confidence
Partial:     ≥2 conditions + ≥50% score → 65% base (scaled)
Evidence:    Corroborating signals      → +5-15% boost
Precursor:   Early warning alerts       → +5-10% boost
```

### Output

```json
{
  "primary_match": {
    "rule_id": "cpu_saturation",
    "rule_name": "CPU Saturation",
    "match_type": "partial",
    "confidence": 0.49,
    "conditions_met": 2,
    "total_conditions": 3,
    "evidence_summary": [
      "latency_avg_ms: 820ms (3.5x baseline)",
      "error_rate: 12.5% (25x baseline)"
    ]
  },
  "all_matches": [
    {"rule_name": "CPU Saturation", "weighted_score": 0.60},
    {"rule_name": "Long-tail Latency Spike", "weighted_score": 0.60},
    {"rule_name": "Elevated Error Rate", "weighted_score": 0.50}
  ]
}
```

---

## Simulation Scenarios

The `comprehensive_data_simulator.py` generates 8 scenarios:

| Scenario | Primary Symptoms | Cross-Source Effect |
|----------|------------------|---------------------|
| `db_connection_exhaustion` | DB latency 8x, errors 15x | Process FD increase |
| `downstream_timeout` | External latency 10x, errors 25x | - |
| `memory_exhaustion` | Latency 5x, System memory 90%+ | Swap 12x |
| `cpu_saturation` | System CPU 85%+, Latency 3x | - |
| `disk_io_saturation` | Disk I/O 10x, DB latency 6x | - |
| **`noisy_neighbor`** | System CPU 85% on host-1, Latency 2.5x | Cross-host correlation |
| `fd_exhaustion` | Process FD 200x, Errors 30x | - |
| `normal` | All metrics within baseline | - |

---

## Test Results (Latest Run)

```
🚀 Hybrid Detection Pipeline Test Suite
============================================================

📊 TEST 1: Data Simulation
   ✅ Traces: 96 records, 32 fields
   ✅ System: 192 records, 67 fields  
   ✅ Process: 192 records, 48 fields
   ✅ host_hostnames is list: ✓

🔍 TEST 2: Hybrid Detection
   ✅ Trace anomalies: 7
   ✅ System anomalies: 0
   ✅ Unified anomalies: 7
   ✅ Severity: 5 CRITICAL, 1 HIGH, 1 MEDIUM

🎯 TEST 3: Heuristic Integration  
   ✅ Rules evaluated: 16
   ✅ Matches found: 3
   ✅ Primary: CPU Saturation (49%)

📊 TEST SUMMARY
   ✅ PASS: Data Simulation
   ✅ PASS: Hybrid Detection
   ✅ PASS: Heuristic Integration
   ✅ PASS: Noisy Neighbor Detection
   Total: 4/4 tests passed
```

---

## File Structure

```
src/
├── collectors/
│   ├── elastic_apm_traces.py        # 32 fields
│   ├── elastic_metricbeat_process.py  # 47 fields
│   ├── elastic_metricbeat_system.py   # 64 fields
│   ├── grafana_alerts.py            # 6 fields
│   └── data_correlator.py           # Hostname joins
├── detection/
│   ├── detection_engine.py          # 5-stage pipeline
│   └── hybrid_detection_engine.py   # Per-source + merge
├── correlation/
│   └── correlation_engine.py        # Alert analysis + timeline
└── rca/
    └── heuristic_engine.py          # 16 rules evaluation
```
