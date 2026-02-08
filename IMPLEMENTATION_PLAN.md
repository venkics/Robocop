# Robocop - Automated Incident RCA System

## Overview

Robocop is an automated **Root Cause Analysis (RCA)** system that:
1. Collects observability data during an incident window (143 fields across 4 sources)
2. Detects anomalies using **hybrid per-source detection** with cross-source correlation
3. Correlates signals across data sources with **hostname-based joins**
4. Determines probable root cause using **16 heuristic rules** (LLM optional)
5. Generates structured RCA reports with confidence scores

---

## Architecture (Current Implementation)

```mermaid
flowchart TB
    subgraph Input["📥 INPUT"]
        I1[Incident: App ID + Time]
    end

    subgraph Collection["📊 DATA COLLECTION (143 Fields)"]
        C1["Traces<br/>32 fields"]
        C2["Process<br/>47 fields"]
        C3["System<br/>64 fields"]
        C4["Grafana<br/>6 fields"]
    end

    subgraph Correlation["🔗 DATA CORRELATOR"]
        DC[Hostname-Based Join<br/>traces.host_hostnames ↔ system.hostname]
    end

    subgraph Detection["🔍 HYBRID DETECTION"]
        D1[Trace Detection]
        D2[System Detection]
        D3[Process Detection]
        DM[Unified Anomaly List<br/>+ Cross-Source Correlation]
    end

    subgraph RCA["🎯 RCA EXTRACTION"]
        E1[Heuristic Engine<br/>16 Rules]
        E2[LLM Engine<br/>Optional]
    end

    subgraph Output["📋 OUTPUT"]
        O1[RCA Report]
    end

    Input --> Collection
    C1 & C2 & C3 --> DC
    C4 --> DM
    DC --> D1 & D2 & D3
    D1 & D2 & D3 --> DM
    DM --> E1
    E1 --> O1
```

---

## Data Sources (Complete Field Coverage)

| # | Source | Index | Fields | Key Metrics |
|---|--------|-------|--------|-------------|
| 1 | **Elastic Traces** | `traces-apm*` | **32** | Latency (avg/p95/p99/max), Errors, External calls, DB metrics |
| 2 | **Elastic Process** | `metricbeat-*` | **47** | Process CPU/Memory, FD, Threads, I/O |
| 3 | **Elastic System** | `metricbeat-*` | **64** | Host CPU/Memory/Swap, Disk I/O, Network, Filesystem |
| 4 | **Grafana Alerts** | API | **6** | Alert rule, description, status, occurrences |

### Field Mapping Reference

**Traces Fields (32)**:
- Core: `timestamp`, `service_name`, `host_hostnames` (list for multi-host)
- Latency: `latency_avg_ms`, `latency_p95_ms`, `latency_max_ms`, `latency_p99_ms`
- Throughput: `throughput_avg_ms`, `throughput_p95_ms`, `throughput_max_ms`, `throughput_p99_ms`
- Errors: `error_count`, `error_rate`, `total_transactions`
- External: `external_call_count`, `external_avg_ms`, `external_p95_ms`, `external_p99_ms`, `external_error_count`, `external_error_rate`, `external_destinations`
- Database: `db_query_count`, `db_avg_ms`, `db_p95_ms`, `db_max_ms`, `db_p99`, `db_error_count`, `db_error_rate`, `db_types`, `db_instances`

**System Fields (64)**: CPU (total/user/system + percentiles), Memory (used/free/actual), Swap, Disk I/O, Filesystem, Network (bytes/packets/errors), Process counts

**Process Fields (47)**: PID, name, CPU%, Memory (size/RSS/share), I/O ops, File descriptors, Thread count

---

## Implementation Status

### ✅ Phase 0: Infrastructure Setup (COMPLETE)
- [x] Elastic connection configured
- [x] 735 documents indexed
- [x] Grafana OSS via Docker
- [x] Data simulation (8 scenarios)

### ✅ Phase 1: Data Collection Framework (COMPLETE)
- [x] `elastic_apm_traces.py` - 32 fields
- [x] `elastic_metricbeat_process.py` - 47 fields
- [x] `elastic_metricbeat_system.py` - 64 fields
- [x] `grafana_alerts.py` - 6 fields
- [x] `data_correlator.py` - Hostname-based joins

### ✅ Phase 2: Anomaly Detection (COMPLETE)
- [x] 5-stage statistical pipeline (MAD → Changepoint → Baseline → Z-Score → Scoring)
- [x] **Hybrid Detection Engine** - Per-source detection + unified merge
- [x] Cross-source correlation (noisy neighbor detection)
- [x] 4/4 tests passing

### ✅ Phase 3: Correlation Engine (COMPLETE)
- [x] Time-based joining
- [x] Alert analysis (24-hour window)
- [x] Precursor detection

### ✅ Phase 4: Heuristic Rules (COMPLETE)
- [x] 16 rules in YAML
- [x] Weighted conditions + partial matching
- [x] Evidence boost + precursor patterns

### 🔲 Phase 5: Report Generation (PENDING)
### 🔲 Phase 6: Streamlit UI (PENDING)

---

## Heuristic Rules (16 Rules)

| Category | Rules | Coverage |
|----------|-------|----------|
| **Application (6)** | DB Exhaustion, Downstream Timeout, Error Spike, P95 Latency, DB P95 Degradation, External P99 |
| **Infrastructure (6)** | CPU Saturation, Memory Exhaustion, Swap Thrashing, Disk I/O, Filesystem Exhaustion, Network Errors |
| **Process (3)** | FD Exhaustion, Thread Exhaustion, Zombie Processes |
| **Special (1)** | Alert-Only (Grafana alert without metric anomalies) |

**Matching Logic**:
- Full match: All conditions met → 90% confidence
- Partial match: ≥2 conditions + ≥50% weighted score → 65% base confidence
- Evidence boost: +5-15% for corroborating signals
- Precursor boost: +5-10% for early warning alerts

---

## Project Structure

```
robocop/
├── config/
│   ├── rules/heuristic_rules.yaml    # 16 rules
│   └── thresholds/metric_thresholds.yaml
├── src/
│   ├── collectors/
│   │   ├── elastic_apm_traces.py     # 32 fields
│   │   ├── elastic_metricbeat_process.py  # 47 fields
│   │   ├── elastic_metricbeat_system.py   # 64 fields
│   │   ├── grafana_alerts.py         # 6 fields
│   │   └── data_correlator.py        # Hostname joins
│   ├── detection/
│   │   ├── detection_engine.py       # 5-stage pipeline
│   │   └── hybrid_detection_engine.py # Per-source + merge
│   ├── correlation/
│   │   └── correlation_engine.py     # Time-based joining
│   └── rca/
│       └── heuristic_engine.py       # Rule evaluation
├── scripts/
│   ├── comprehensive_data_simulator.py  # 8 scenarios
│   ├── test_hybrid_detection.py      # 4/4 tests
│   └── test_heuristic_engine.py
└── sample_data/                      # Generated test data
```

---

## Key Design Decisions

### 1. Hybrid Detection (Per-Source → Merge)
```
Traces ──► Trace Detection ───────┐
System ──► System Detection ──────┼──► Unified Anomalies ──► Heuristics
Process ──► Process Detection ────┘
```
**Rationale**: Allows source-specific thresholds and enables noisy neighbor detection.

### 2. Hostname-Based Correlation
- `traces.host_hostnames` is a **list** (services run on multiple hosts)
- Joins with `system.hostname` and `process.hostname`
- Aggregates system metrics across all hosts for a service

### 3. Noisy Neighbor Detection
If System CPU spikes on `host-app-01` AND Trace latency spikes for services on that host → Flag as potential noisy neighbor impact.

---

## Test Results (Latest)

```
✅ Data Simulation: 32/67/48 fields generated
✅ Hybrid Detection: 7 trace anomalies (5 CRITICAL, 1 HIGH, 1 MEDIUM)
✅ Heuristic Integration: 3 matches found
✅ Noisy Neighbor: Cross-source correlation ready
Total: 4/4 tests passed
```

---

## Next Steps

1. **LLM Integration** - Prompt templates for AI-powered RCA
2. **Report Generator** - Executive summary + timeline
3. **Streamlit UI** - Incident input + visualization
