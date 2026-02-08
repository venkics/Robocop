# Robocop Usage Guide

## Quick Start

```bash
# 1. Load test data (for development/testing)
python scripts/load_synthetic_data.py --app-id 50540 --scenario db_connection_exhaustion

# 2. Run RCA pipeline (heuristic mode - default)
python -m src.pipeline \
  --itam-id 50540 \
  --time "2024-11-30T14:30:00Z" \
  --description "Database queries slow, connection timeouts"

# 3. Run RCA pipeline (LLM mode)
python -m src.pipeline \
  --itam-id 50540 \
  --time "2024-11-30T14:30:00Z" \
  --description "Database queries slow" \
  --mode llm

# 4. Cleanup when done
python scripts/cleanup_synthetic_data.py --app-id 50540
```

---

## Pipeline Usage

The main pipeline requires only **3 inputs** + mode selection:

| Input | Description | Required |
|-------|-------------|----------|
| `--itam-id` | ITAM ID (= App ID) | ✅ Yes |
| `--time` | Incident raised time (ISO format, UTC) | ✅ Yes |
| `--description` | Incident description text | Optional |
| `--lookback` | Hours to look back (default: 24) | Optional |
| `--mode` | RCA mode: `heuristic` or `llm` (default: heuristic) | Optional |
| `--output` | Output file path (default: rca_report.json) | Optional |

### Mode Comparison

| Aspect | Heuristic Mode | LLM Mode |
|--------|----------------|----------|
| Speed | ⚡ Fast (~100ms) | 🐢 Slower (1-5s) |
| Cost | Free | API costs apply |
| Transparency | Full rule trace | Black box reasoning |
| Best for | Known patterns | Novel incidents |
| Offline | ✅ Works offline | ❌ Requires API |

### Output Formats

```bash
# JSON output (default)
python -m src.pipeline --itam-id 50540 --time "2024-11-30T14:30:00Z" --format json

# Markdown output
python -m src.pipeline --itam-id 50540 --time "2024-11-30T14:30:00Z" --format markdown

# HTML output (styled report)
python -m src.pipeline --itam-id 50540 --time "2024-11-30T14:30:00Z" --format html
```

| Format | Best For |
|--------|----------|
| `json` | API integration, programmatic access |
| `markdown` | Documentation, wiki, Slack/Teams |
| `html` | Email, stakeholder reports, browser viewing |

### Description Keywords

The pipeline analyzes incident descriptions and boosts confidence for matching rules:

| Keywords | Prioritized Rules |
|----------|-------------------|
| `database`, `db`, `connection pool`, `sql` | db_connection_exhaustion |
| `timeout`, `slow`, `latency`, `delay` | downstream_timeout, latency_spike |
| `memory`, `oom`, `heap`, `gc` | memory_exhaustion |
| `cpu`, `processor` | cpu_saturation |
| `disk`, `io`, `storage` | disk_io_saturation |
| `file descriptor`, `fd`, `too many files` | fd_exhaustion |
| `network`, `connection`, `socket` | network_error_spike |

---

## Synthetic Data Loader

For testing when no production data exists.

### List Scenarios

```bash
python scripts/load_synthetic_data.py --list-scenarios
```

Output:
```
📊 Available Scenarios:
============================================================
  db_connection_exhaustion     → DB latency 8x, errors 15x, connection pool issues
  downstream_timeout           → External service latency 10x, timeout errors
  memory_exhaustion            → Memory 95%+, swap thrashing, GC pressure
  cpu_saturation               → CPU 85%+, latency degradation
  disk_io_saturation           → Disk I/O 10x, DB slowdown
  noisy_neighbor               → Cross-host CPU impact (multi-service)
  fd_exhaustion                → File descriptor leak, socket errors
  normal                       → Healthy baseline (no anomalies)
```

### Load Data

```bash
# Load specific scenario
python scripts/load_synthetic_data.py \
  --app-id 50540 \
  --scenario cpu_saturation

# For specific incident time
python scripts/load_synthetic_data.py \
  --app-id 50540 \
  --scenario db_connection_exhaustion \
  --time "2024-11-30T14:30:00Z"

# Dry run (see what would be loaded)
python scripts/load_synthetic_data.py \
  --app-id 50540 \
  --scenario noisy_neighbor \
  --dry-run
```

### Data Destinations

| Data Type | Elastic Index | Grafana |
|-----------|---------------|---------|
| Traces | `traces-apm-robocop-{app_id}` | - |
| System | `metricbeat-robocop-system-{app_id}` | - |
| Process | `metricbeat-robocop-process-{app_id}` | - |
| Alerts | - | Annotations with tags |

---

## Cleanup Script

Remove synthetic data after testing.

### Examples

```bash
# Delete all data for an app
python scripts/cleanup_synthetic_data.py --app-id 50540

# Delete within time range only
python scripts/cleanup_synthetic_data.py \
  --app-id 50540 \
  --start "2024-11-29T00:00:00Z" \
  --end "2024-11-30T23:59:59Z"

# Dry run (see what would be deleted)
python scripts/cleanup_synthetic_data.py --app-id 50540 --dry-run

# Only Elastic
python scripts/cleanup_synthetic_data.py --app-id 50540 --elastic-only

# Only Grafana
python scripts/cleanup_synthetic_data.py --app-id 50540 --grafana-only

# Include local JSON files
python scripts/cleanup_synthetic_data.py --app-id 50540 --include-files
```

---

## Environment Variables

Create a `.env` file in the project root:

```bash
# Elasticsearch
ELASTIC_HOST=https://your-elastic-host:9243
ELASTIC_API_KEY=your-api-key-here

# Grafana
GRAFANA_URL=http://localhost:3000
GRAFANA_API_TOKEN=your-grafana-token

# LLM Configuration (for --mode llm)
LLM_PROVIDER=openai          # Options: openai, azure_openai, anthropic
LLM_MODEL=gpt-4              # Optional, provider-specific default used if not set

# Provider-specific API keys (only set what you need)
OPENAI_API_KEY=sk-...
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
ANTHROPIC_API_KEY=...
```

---

## Complete Example: DB Connection Exhaustion

```bash
# Step 1: Load synthetic data
python scripts/load_synthetic_data.py \
  --app-id 50540 \
  --scenario db_connection_exhaustion \
  --time "2024-11-30T14:30:00Z"

# Step 2: Run RCA pipeline
python -m src.pipeline \
  --itam-id 50540 \
  --time "2024-11-30T14:30:00Z" \
  --description "Database connection errors, queries timing out, pool exhaustion"

# Expected output:
# Root Cause: Database Connection Pool Exhaustion
# Confidence: 85%+
# Evidence: DB latency 8x, error rate spike, connection pool alerts

# Step 3: Cleanup
python scripts/cleanup_synthetic_data.py --app-id 50540
```

---

## Complete Example: CPU Saturation

```bash
# Step 1: Load synthetic data
python scripts/load_synthetic_data.py \
  --app-id 60100 \
  --scenario cpu_saturation

# Step 2: Run RCA pipeline
python -m src.pipeline \
  --itam-id 60100 \
  --time "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --description "High CPU usage, application slowness"

# Expected output:
# Root Cause: CPU Saturation
# Confidence: 75%+
# Evidence: System CPU >85%, latency 3x baseline

# Step 3: Cleanup
python scripts/cleanup_synthetic_data.py --app-id 60100
```

---

## Testing the Hybrid Detection

```bash
# Run the detection test suite
python scripts/test_hybrid_detection.py

# Expected: 4/4 tests passing
```
