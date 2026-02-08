# Robocop Anomaly Detection Design

## Executive Summary

Best-possible non-ML design for **24-hour lookback data**. Uses a **5-stage pipeline**: MAD Scan → Changepoint Detection → Clean Baseline → Z-Score Detection → Cross-Metric Correlation → Scoring.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                           INPUT                                      │
│  97 buckets × 60 metrics = 5,820 data points (24h @ 15-min)         │
└─────────────────────────────────────────────────────────────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
┌───────────────┐    ┌───────────────────┐    ┌───────────────┐
│  STAGE 1      │    │  STAGE 2          │    │ (parallel)    │
│  MAD SCAN     │───►│  CHANGEPOINT      │    │               │
│  Flag outliers│    │  Find shift point │    │               │
└───────────────┘    └───────────────────┘    └───────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  STAGE 3: BASELINE ISOLATION                                        │
│  Use data BEFORE changepoint (or exclude MAD-flagged) as baseline   │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  STAGE 4: Z-SCORE DETECTION                                         │
│  Precise deviation measurement against clean baseline               │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  STAGE 5: CROSS-METRIC CORRELATION                                  │
│  Link anomalies that spike together (latency ↔ db_time ↔ errors)   │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  STAGE 6: SCORING & RANKING                                         │
│  Prioritize by severity, output ranked anomaly list                 │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Stage Details

### Stage 1: MAD Scan

**Purpose**: Robust outlier detection without assumptions about anomaly location.

```python
# Median Absolute Deviation - robust to outliers
median = median(all_values)
MAD = median([|v - median| for v in all_values])
modified_z = 0.6745 × (value - median) / MAD

# Flag if |modified_z| > 3.5
```

**Why MAD?** Unlike mean+std, MAD is not skewed by extreme outliers.

---

### Stage 2: Changepoint Detection

**Purpose**: Find WHERE the behavior shift occurred.

```python
# PELT algorithm (Pruned Exact Linear Time)
import ruptures as rpt
algo = rpt.Pelt(model="rbf").fit(values)
changepoints = algo.predict(pen=10)
# Returns: [45] → behavior changed at bucket 45
```

**Output**: List of bucket indices where significant changes occurred.

---

### Stage 3: Baseline Isolation

**Purpose**: Create clean baseline from healthy data only.

```python
# Method 1: Use data BEFORE first changepoint
baseline_data = values[:first_changepoint]

# Method 2: Exclude MAD-flagged buckets
baseline_data = [v for i, v in enumerate(values) if i not in mad_flagged]

# Calculate baseline metrics
baseline = {
    "mean": mean(baseline_data),
    "std": std(baseline_data),
    "median": median(baseline_data),
    "count": len(baseline_data)
}
```

---

### Stage 4: Z-Score Detection

**Purpose**: Precise measurement of deviation from baseline.

```python
z_score = (observed - baseline_mean) / baseline_std

# Per-metric thresholds
THRESHOLDS = {
    "error_rate_pct": 2.0,     # Critical - stricter
    "latency_p99_ms": 2.5,     # Critical
    "cpu_avg_pct": 3.0,        # Standard
    "throughput_avg": 3.5      # Relaxed
}
```

---

### Stage 5: Cross-Metric Correlation

**Purpose**: Link related anomalies to identify root cause patterns.

```python
# For each anomaly window, check correlation with other metrics
from scipy.stats import pearsonr

correlation = pearsonr(latency_values, db_time_values)
# correlation > 0.7 → "These anomalies are related"
```

**Correlation Groups** (domain knowledge):
```yaml
database_related:
  - db_avg_ms, db_p95_ms, latency_avg_ms, latency_p95_ms, error_rate_pct
  
resource_exhaustion:
  - cpu_avg_pct, memory_used_pct, gc_time_avg_ms, jvm_heap_usage_pct
  
external_dependency:
  - external_avg_ms, external_error_rate_pct, latency_p99_ms
```

---

### Stage 6: Scoring & Ranking

**Formula**:
```python
score = (
    (z_score_max / 10) × 0.35 +       # Deviation magnitude
    (duration_buckets / 20) × 0.25 +  # How long it lasted
    (metric_criticality) × 0.25 +     # How important is this metric
    (correlation_count / 5) × 0.15    # Correlated with other anomalies
)

# Severity mapping
CRITICAL if score > 2.0
HIGH     if score > 1.5
MEDIUM   if score > 1.0
LOW      otherwise
```

---

## Output Format

```json
{
  "changepoints": [
    {"bucket": 45, "timestamp": "2026-02-02T00:15:00Z", "confidence": 0.92}
  ],
  "anomalies": [
    {
      "rank": 1,
      "metric": "latency_p95_ms",
      "source": "traces-apm",
      "severity": "CRITICAL",
      "score": 2.45,
      "window": {"start_bucket": 45, "end_bucket": 65, "duration": 20},
      "baseline": {"mean": 155, "std": 15},
      "observed": {"avg": 1800, "max": 3000},
      "z_score_max": 190,
      "correlated_with": ["db_avg_ms", "error_rate_pct"]
    }
  ],
  "correlation_groups": [
    {
      "pattern": "database_related",
      "metrics": ["latency_p95_ms", "db_avg_ms", "error_rate_pct"],
      "correlation_strength": 0.89
    }
  ]
}
```

---

## Implementation Files

| File | Purpose |
|------|---------|
| `src/detection/mad_scanner.py` | Stage 1: MAD-based outlier detection |
| `src/detection/changepoint_detector.py` | Stage 2: PELT changepoint detection |
| `src/detection/baseline_calculator.py` | Stage 3: Clean baseline computation |
| `src/detection/zscore_detector.py` | Stage 4: Precise Z-score detection |
| `src/detection/correlation_analyzer.py` | Stage 5: Cross-metric correlation |
| `src/detection/anomaly_scorer.py` | Stage 6: Scoring and severity ranking |
| `src/detection/detection_engine.py` | Pipeline orchestrator |
| `config/metric_thresholds.yaml` | Per-metric sensitivity config |

---

## Why This Is Best For 24-Hour Data

| Technique | Included | Notes |
|-----------|----------|-------|
| MAD (robust stats) | ✅ | Most robust to outliers |
| Changepoint detection | ✅ | Finds incident start time |
| Z-score | ✅ | Precise deviation measurement |
| Cross-metric correlation | ✅ | Links related anomalies |
| Seasonality (STL) | ❌ | Needs 48+ hours |
| ML models | ❌ | Out of scope |
