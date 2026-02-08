# Robocop RCA - Usage Guide

## Table of Contents

1. [Quick Start](#quick-start)
2. [Installation](#installation)
3. [Configuration](#configuration)
4. [Data Prerequisites](#data-prerequisites)
5. [Running Demo Mode](#running-demo-mode)
6. [Running Live Mode](#running-live-mode)
7. [Streamlit Dashboard](#streamlit-dashboard)
8. [Command Line Interface](#command-line-interface)
9. [Troubleshooting](#troubleshooting)
10. [FAQ](#faq)

---

## 1. Quick Start

### 30-Second Demo

```bash
# 1. Clone and setup
cd Robocop
source venv/bin/activate

# 2. Run Streamlit
streamlit run app.py

# 3. In the UI:
#    - Select "📂 Demo (JSON Files)" in sidebar
#    - Click "🔍 Analyze"
#    - View the structured report
```

That's it! Demo mode loads from pre-built JSON files - no Elastic or data push required.

### Summary Table

| Mode | Data Source | Prerequisites | Speed |
|------|-------------|---------------|-------|
| **Demo + Heuristic** | JSON files | None | ~1 sec |
| **Demo + LLM** | JSON files | Azure OpenAI | ~10 sec |
| **Live + Heuristic** | Elasticsearch | Push data first | ~3 sec |
| **Live + LLM** | Elasticsearch | Push data + OpenAI | ~15 sec |

---

## 2. Installation

### 2.1 System Requirements

| Requirement | Minimum | Recommended |
|-------------|---------|-------------|
| Python | 3.9+ | 3.11+ |
| RAM | 4 GB | 8 GB |
| Disk | 500 MB | 1 GB |
| OS | macOS, Linux, Windows | macOS, Linux |

### 2.2 Clone Repository

```bash
# Clone the repository
git clone <repository-url> Robocop
cd Robocop
```

### 2.3 Create Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate - macOS/Linux
source venv/bin/activate

# Activate - Windows
.\venv\Scripts\activate
```

### 2.4 Install Dependencies

```bash
# Install all dependencies
pip install -r requirements.txt
```

### 2.5 Verify Installation

```bash
# Test import
python -c "from src.pipeline_graph import RobocopGraph; print('✅ Installation successful')"
```

Expected output:
```
✅ Installation successful
```

---

## 3. Configuration

### 3.1 Environment Variables

Create a `.env` file in the project root:

```bash
# .env file

# ========== ELASTICSEARCH ==========
# Elastic Cloud endpoint
ELASTIC_HOST=https://your-deployment.es.region.cloud.es.io

# API Key for authentication
ELASTIC_API_KEY=your-elastic-api-key

# ========== GRAFANA (Optional) ==========
# Grafana OSS URL (usually localhost for development)
GRAFANA_URL=http://localhost:3000

# Grafana API Key
GRAFANA_API_KEY=your-grafana-api-key

# ========== AZURE OPENAI (Required for LLM Mode) ==========
# Azure OpenAI endpoint
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/

# Azure OpenAI API Key
AZURE_OPENAI_API_KEY=your-openai-api-key

# API Version
AZURE_OPENAI_API_VERSION=2024-02-01

# Deployment name
AZURE_OPENAI_DEPLOYMENT=gpt-4

# ========== ALTERNATIVE: OpenAI Direct ==========
# If not using Azure, you can use OpenAI directly
# OPENAI_API_KEY=sk-your-openai-key
```

### 3.2 Configuration for Each Mode

| Mode | Required Config |
|------|-----------------|
| **Demo + Heuristic** | None (works out of box) |
| **Demo + LLM** | `AZURE_OPENAI_*` or `OPENAI_API_KEY` |
| **Live + Heuristic** | `ELASTIC_HOST`, `ELASTIC_API_KEY` |
| **Live + LLM** | All of the above |

### 3.3 Verify Configuration

```bash
# Check environment variables
python -c "
import os
from dotenv import load_dotenv
load_dotenv()

checks = {
    'Elastic': bool(os.getenv('ELASTIC_HOST')),
    'Grafana': bool(os.getenv('GRAFANA_URL')),
    'Azure OpenAI': bool(os.getenv('AZURE_OPENAI_ENDPOINT')),
    'OpenAI': bool(os.getenv('OPENAI_API_KEY'))
}

for name, ok in checks.items():
    status = '✅' if ok else '❌'
    print(f'{status} {name}')
"
```

---

## 4. Data Prerequisites

### 4.1 Demo Mode - No Prerequisites

Demo mode loads from pre-built JSON files in `sample_data/`:

```
sample_data/
├── 50540_db_connection_exhaustion_traces.json   (96 records)
├── 50540_db_connection_exhaustion_system.json   (192 records)
└── 50540_db_connection_exhaustion_process.json  (192 records)
```

**No data push required. No Elastic connection needed.**

### 4.2 Live Mode - Data Push Required

For Live mode, you must push fresh data to Elasticsearch.

**Why?** The pipeline queries data within a time window (last 24 hours by default). If data was pushed days ago, it won't match the time filter.

### 4.3 Pushing Sample Data

```bash
# Activate environment
source venv/bin/activate

# Set environment variables
export $(cat .env | xargs)

# Push sample data (with current timestamps)
python scripts/push_sample_data.py
```

Expected output:
```
============================================================
📤 Pushing Exact Sample Data to Elasticsearch
============================================================

🗑️ Clearing existing data...
   ✅ Cleared

📂 Loading sample_data/50540_db_connection_exhaustion_traces.json...
   ✅ Pushed 96 trace documents
   📊 latency_avg_ms range: 143 - 663 ms

📂 Loading sample_data/50540_db_connection_exhaustion_system.json...
   ✅ Pushed 192 system documents

📂 Loading sample_data/50540_db_connection_exhaustion_process.json...
   ✅ Pushed 192 process documents

============================================================
✅ Exact sample data pushed!
============================================================
```

### 4.4 Verifying Data in Elastic

```bash
# Verify data exists in Elastic
python -c "
from elasticsearch import Elasticsearch
import os
from dotenv import load_dotenv

load_dotenv()

es = Elasticsearch(
    hosts=[os.getenv('ELASTIC_HOST')],
    api_key=os.getenv('ELASTIC_API_KEY')
)

indices = ['traces-apm.robocop*', 'metricbeat-robocop*']
for idx in indices:
    count = es.count(index=idx)['count']
    print(f'{idx}: {count} documents')
"
```

Expected output:
```
traces-apm.robocop*: 96 documents
metricbeat-robocop*: 384 documents
```

### 4.5 Data Refresh Timeline

| Scenario | Need to Push Data? |
|----------|-------------------|
| First time setup | Yes |
| Ran demo yesterday, running again today | No (Demo mode) |
| Ran live yesterday, running again today | Yes (data is old) |
| Just pushed data | No |
| Changed ITAM ID | Maybe (depends on sample availability) |

---

## 5. Running Demo Mode

Demo mode is the easiest way to use Robocop. It loads from pre-built JSON files.

### 5.1 Demo Mode + Heuristic

**Via Streamlit:**
```bash
streamlit run app.py

# In UI:
# 1. Select "📂 Demo (JSON Files)" in sidebar
# 2. Keep "Use LLM" toggle OFF
# 3. Click "🔍 Analyze"
```

**Via Python:**
```python
from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph

graph = RobocopGraph()

result = graph.run(
    itam_id="50540",
    incident_time=datetime.now(timezone.utc).isoformat(),
    description="Database queries slow",
    lookback_hours=24,
    mode="heuristic",   # Rule-based
    use_demo=True       # Load from JSON
)

print(f"Root Cause: {result['root_cause']}")
print(f"Confidence: {result['confidence']:.0%}")
print(f"Severity: {result['severity']}")
```

**Expected Output:**
```
Root Cause: Database P95 Latency Degradation
Confidence: 90%
Severity: HIGH
```

### 5.2 Demo Mode + LLM

**Prerequisites:** Azure OpenAI or OpenAI API key configured.

**Via Streamlit:**
```bash
streamlit run app.py

# In UI:
# 1. Select "📂 Demo (JSON Files)" in sidebar
# 2. Turn ON "Use LLM" toggle
# 3. Click "🔍 Analyze"
```

**Via Python:**
```python
from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph

graph = RobocopGraph()

result = graph.run(
    itam_id="50540",
    incident_time=datetime.now(timezone.utc).isoformat(),
    description="Database queries slow, connection pool exhaustion",
    lookback_hours=24,
    mode="llm",         # AI-powered
    use_demo=True       # Load from JSON
)

print(f"Root Cause: {result['root_cause']}")
print(f"Confidence: {result['confidence']:.0%}")
print(f"Severity: {result['severity']}")
```

**Expected Output:**
```
Root Cause: Database connection pool exhaustion due to high query latency and error rates
Confidence: 95%
Severity: CRITICAL
```

### 5.3 Demo Mode - Complete Example

```python
"""
Complete Demo Mode Example
Run this script to see Robocop in action without any external dependencies.
"""

from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph

def run_demo():
    # Initialize graph
    graph = RobocopGraph()
    
    # Current time
    now = datetime.now(timezone.utc)
    
    # Run heuristic analysis
    print("=" * 60)
    print("Running Demo Mode + Heuristic")
    print("=" * 60)
    
    result = graph.run(
        itam_id="50540",
        incident_time=now.isoformat(),
        description="Database queries are slow and timing out",
        lookback_hours=24,
        mode="heuristic",
        use_demo=True
    )
    
    # Display results
    print(f"\n📊 Data Summary:")
    report = result.get("report", {})
    summary = report.get("data_summary", {})
    print(f"   Traces: {summary.get('traces_count', 0)}")
    print(f"   System: {summary.get('system_count', 0)}")
    print(f"   Process: {summary.get('process_count', 0)}")
    print(f"   Anomalies: {summary.get('anomalies_count', 0)}")
    
    print(f"\n🎯 Root Cause Analysis:")
    print(f"   Finding: {result['root_cause']}")
    print(f"   Confidence: {result['confidence']:.0%}")
    print(f"   Severity: {result['severity']}")
    
    print(f"\n📝 Evidence ({len(result.get('evidence', []))} items):")
    for i, ev in enumerate(result.get("evidence", [])[:5], 1):
        print(f"   {i}. {ev}")
    
    print(f"\n🔧 Recommended Actions ({len(result.get('actions', []))} items):")
    for i, action in enumerate(result.get("actions", [])[:5], 1):
        if isinstance(action, dict):
            print(f"   {i}. {action.get('action', action)}")
        else:
            print(f"   {i}. {action}")
    
    print(f"\n📜 Execution Log:")
    for entry in result.get("execution_log", [])[:5]:
        print(f"   {entry}")
    
    errors = result.get("errors", [])
    if errors:
        print(f"\n⚠️ Errors:")
        for err in errors:
            print(f"   {err}")
    else:
        print(f"\n✅ No errors!")
    
    return result

if __name__ == "__main__":
    run_demo()
```

---

## 6. Running Live Mode

Live mode queries Elasticsearch for real data.

### 6.1 Prerequisites Checklist

Before running live mode:

- [ ] Elasticsearch configured in `.env`
- [ ] Fresh data pushed with `python scripts/push_sample_data.py`
- [ ] (For LLM) Azure OpenAI configured

### 6.2 Live Mode + Heuristic

**Step 1: Push fresh data**
```bash
source venv/bin/activate
export $(cat .env | xargs)
python scripts/push_sample_data.py
```

**Step 2: Run analysis**

Via Streamlit:
```bash
streamlit run app.py

# In UI:
# 1. Select "🌐 Elastic (Live)" in sidebar
# 2. Keep "Use LLM" toggle OFF
# 3. Click "🔍 Analyze"
```

Via Python:
```python
from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph

graph = RobocopGraph()

result = graph.run(
    itam_id="50540",
    incident_time=datetime.now(timezone.utc).isoformat(),
    description="Database queries slow",
    lookback_hours=4,    # Smaller window for freshly pushed data
    mode="heuristic",
    use_demo=False       # Live mode
)

print(f"Root Cause: {result['root_cause']}")
```

### 6.3 Live Mode + LLM

**Prerequisites:** All of the above + Azure OpenAI configured.

```python
result = graph.run(
    itam_id="50540",
    incident_time=datetime.now(timezone.utc).isoformat(),
    description="Database queries slow, connection pool exhaustion",
    lookback_hours=4,
    mode="llm",          # AI-powered
    use_demo=False       # Live mode
)
```

### 6.4 Live Mode - Complete Script

```bash
#!/bin/bash
# run_live_analysis.sh

# Activate environment
source venv/bin/activate

# Load environment variables
export $(cat .env | xargs)

# Step 1: Push fresh data
echo "📤 Pushing fresh data to Elasticsearch..."
python scripts/push_sample_data.py

# Step 2: Run analysis
echo ""
echo "🔍 Running live analysis..."
python -c "
from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph

graph = RobocopGraph()
result = graph.run(
    itam_id='50540',
    incident_time=datetime.now(timezone.utc).isoformat(),
    description='Database slow',
    lookback_hours=4,
    mode='heuristic',
    use_demo=False
)

print(f'\\n🎯 Root Cause: {result[\"root_cause\"]}')
print(f'   Confidence: {result[\"confidence\"]:.0%}')
print(f'   Severity: {result[\"severity\"]}')
"
```

### 6.5 Full Test Script

```python
"""
Test all 4 mode combinations.
Run: python scripts/test_all_modes.py
"""

from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph
import os
from dotenv import load_dotenv

load_dotenv()

def test_all_modes():
    graph = RobocopGraph()
    now = datetime.now(timezone.utc)
    results = []
    
    modes = [
        ("Demo + Heuristic", "heuristic", True),
        ("Demo + LLM", "llm", True),
        ("Live + Heuristic", "heuristic", False),
        ("Live + LLM", "llm", False),
    ]
    
    for name, mode, use_demo in modes:
        print(f"\n{'='*60}")
        print(f"Testing: {name}")
        print(f"{'='*60}")
        
        try:
            result = graph.run(
                itam_id="50540",
                incident_time=now.isoformat(),
                description="Database queries slow, connection pool exhaustion",
                lookback_hours=4 if not use_demo else 24,
                mode=mode,
                use_demo=use_demo
            )
            
            errors = result.get("errors", [])
            root_cause = result.get("root_cause", "Unknown")
            
            if errors:
                status = "⚠️ PARTIAL"
                print(f"Errors: {errors[0][:50]}")
            elif "Unable" in root_cause:
                status = "⚠️ NO RESULT"
            else:
                status = "✅ PASS"
            
            print(f"Root Cause: {root_cause}")
            print(f"Confidence: {result.get('confidence', 0):.0%}")
            print(f"Status: {status}")
            
            results.append((name, status, root_cause[:40]))
            
        except Exception as e:
            print(f"❌ ERROR: {e}")
            results.append((name, "❌ ERROR", str(e)[:40]))
    
    # Summary
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    for name, status, cause in results:
        print(f"{status} {name}: {cause}")

if __name__ == "__main__":
    test_all_modes()
```

---

## 7. Streamlit Dashboard

### 7.1 Starting the Dashboard

```bash
# Activate environment
source venv/bin/activate

# Start Streamlit
streamlit run app.py
```

The dashboard will open at `http://localhost:8501`.

### 7.2 Dashboard Layout

```
┌─────────────────────────────────────────────────────────────────┐
│  🤖 Robocop RCA Dashboard                                       │
│  Intelligent Root Cause Analysis powered by LangGraph           │
├──────────────────┬──────────────────────────────────────────────┤
│                  │                                               │
│  ⚙️ Configuration │  📝 Incident Details                         │
│                  │  ┌─────────────────────────────────────────┐ │
│  📂 Data Source  │  │ ITAM ID: [50540        ]                │ │
│  ○ Elastic (Live)│  │ Date:    [2024-02-04   ]                │ │
│  ● Demo (JSON)   │  │ Time:    [14:30        ]                │ │
│                  │  │ Description:                             │ │
│  🧠 RCA Mode     │  │ [Database queries slow...             ] │ │
│  [ ] Use LLM     │  └─────────────────────────────────────────┘ │
│                  │                                               │
│  🔌 Connections  │  [🔍 Analyze]                                │
│  ✅ Elastic      │                                               │
│  ✅ Grafana      │  ─────────────────────────────────────────── │
│                  │                                               │
│  ℹ️ Help         │  📋 1. Incident Analysis Report              │
│                  │  ┌─────────────────────────────────────────┐ │
│                  │  │ ITAM: 50540 | Time: 14:30 | DB slow     │ │
│                  │  │ Traces: 96 | System: 192 | Anomalies: 10│ │
│                  │  └─────────────────────────────────────────┘ │
│                  │                                               │
│                  │  🎯 2. Root Cause                             │
│                  │  ┌─────────────────────────────────────────┐ │
│                  │  │ Database P95 Latency Degradation        │ │
│                  │  │ Confidence: 90% | Severity: [HIGH]      │ │
│                  │  └─────────────────────────────────────────┘ │
│                  │                                               │
│                  │  📝 3. Evidence                               │
│                  │  📝 4. Recommended Actions                    │
│                  │  🔗 5. Quick Links                            │
│                  │                                               │
└──────────────────┴──────────────────────────────────────────────┘
```

### 7.3 Sidebar Options

| Option | Description |
|--------|-------------|
| **Data Source** | Choose between Demo (JSON) or Elastic (Live) |
| **Use LLM** | Toggle between Heuristic (fast) and LLM (AI) |
| **Connections** | Shows status of Elastic, Grafana, OpenAI |

### 7.4 Report Sections

| Section | Description |
|---------|-------------|
| **1. Incident Analysis Report** | Input details + data counts |
| **2. Root Cause** | Main finding + confidence + severity |
| **3. Evidence** | Supporting data points |
| **4. Recommended Actions** | Remediation steps |
| **5. Quick Links** | Placeholders for external tools |

### 7.5 Advanced Options

Expand "⚙️ Advanced Options" to access:

- **Lookback Hours**: How far back to analyze (1-48 hours)
- **Report Format**: Currently structured HTML

---

## 8. Command Line Interface

### 8.1 Basic CLI Usage

```bash
# Using Python directly
python -c "
from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph

graph = RobocopGraph()
result = graph.run(
    itam_id='50540',
    incident_time=datetime.now(timezone.utc).isoformat(),
    description='Database slow',
    mode='heuristic',
    use_demo=True
)
print(f'Root Cause: {result[\"root_cause\"]}')
print(f'Confidence: {result[\"confidence\"]:.0%}')
"
```

### 8.2 CLI Script

Create `scripts/analyze.py`:

```python
#!/usr/bin/env python
"""
Command-line interface for Robocop RCA.

Usage:
    python scripts/analyze.py --itam 50540 --mode heuristic --demo
    python scripts/analyze.py --itam 50540 --mode llm --live
"""

import argparse
from datetime import datetime, timezone
from src.pipeline_graph import RobocopGraph
from dotenv import load_dotenv

load_dotenv()

def main():
    parser = argparse.ArgumentParser(description="Robocop RCA CLI")
    parser.add_argument("--itam", required=True, help="ITAM ID")
    parser.add_argument("--desc", default="", help="Incident description")
    parser.add_argument("--mode", choices=["heuristic", "llm"], default="heuristic")
    parser.add_argument("--lookback", type=int, default=24, help="Hours to look back")
    parser.add_argument("--demo", action="store_true", help="Use demo mode (JSON files)")
    parser.add_argument("--live", action="store_true", help="Use live mode (Elasticsearch)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    
    args = parser.parse_args()
    
    # Determine use_demo
    if args.demo:
        use_demo = True
    elif args.live:
        use_demo = False
    else:
        use_demo = True  # Default to demo
    
    # Run analysis
    graph = RobocopGraph()
    result = graph.run(
        itam_id=args.itam,
        incident_time=datetime.now(timezone.utc).isoformat(),
        description=args.desc,
        lookback_hours=args.lookback,
        mode=args.mode,
        use_demo=use_demo
    )
    
    # Output
    if args.json:
        import json
        output = {
            "root_cause": result.get("root_cause"),
            "confidence": result.get("confidence"),
            "severity": result.get("severity"),
            "evidence": result.get("evidence"),
            "actions": result.get("actions"),
            "errors": result.get("errors")
        }
        print(json.dumps(output, indent=2))
    else:
        print(f"\n🎯 Root Cause: {result['root_cause']}")
        print(f"   Confidence: {result['confidence']:.0%}")
        print(f"   Severity: {result['severity']}")
        
        evidence = result.get("evidence", [])
        if evidence:
            print(f"\n📝 Evidence:")
            for i, ev in enumerate(evidence[:5], 1):
                print(f"   {i}. {ev}")
        
        errors = result.get("errors", [])
        if errors:
            print(f"\n⚠️ Errors:")
            for err in errors:
                print(f"   - {err}")

if __name__ == "__main__":
    main()
```

**Usage examples:**

```bash
# Demo mode + Heuristic
python scripts/analyze.py --itam 50540 --demo --mode heuristic

# Demo mode + LLM
python scripts/analyze.py --itam 50540 --demo --mode llm

# Live mode + Heuristic (after pushing data)
python scripts/analyze.py --itam 50540 --live --mode heuristic

# With description
python scripts/analyze.py --itam 50540 --demo --desc "Database connection pool exhaustion"

# JSON output
python scripts/analyze.py --itam 50540 --demo --json
```

---

## 9. Troubleshooting

### 9.1 Common Issues

#### Issue: "No data collected"

**Symptoms:**
- Traces: 0, System: 0
- "Unable to determine root cause"

**Solutions:**

1. **If using Demo mode**: Check sample files exist
   ```bash
   ls -la sample_data/
   # Should show JSON files for ITAM 50540
   ```

2. **If using Live mode**: Push fresh data
   ```bash
   python scripts/push_sample_data.py
   ```

3. **Check ITAM ID matches**:
   - Demo mode only has data for ITAM `50540`
   - Verify your ITAM ID matches sample data

#### Issue: "ELASTIC_HOST not set"

**Solution:** Configure `.env` file:
```bash
# Check .env exists
cat .env | grep ELASTIC_HOST

# If missing, add it
echo 'ELASTIC_HOST=https://your-elastic.es.io' >> .env
```

#### Issue: "LLM analysis failed"

**Symptoms:**
- Error about Azure OpenAI connection

**Solutions:**

1. **Check API key**:
   ```bash
   cat .env | grep AZURE_OPENAI
   ```

2. **Test connection**:
   ```python
   from openai import AzureOpenAI
   import os
   from dotenv import load_dotenv
   
   load_dotenv()
   
   client = AzureOpenAI(
       api_key=os.getenv("AZURE_OPENAI_API_KEY"),
       api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
       azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
   )
   
   response = client.chat.completions.create(
       model=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
       messages=[{"role": "user", "content": "Hello"}],
       max_tokens=10
   )
   print("✅ Azure OpenAI connected!")
   ```

3. **Use Heuristic mode instead**:
   - Set `mode="heuristic"` - no LLM needed

#### Issue: "Data timestamps are old"

**Symptoms:**
- Live mode returns 0 traces
- Data was pushed days ago

**Solution:** Re-push data with current timestamps:
```bash
python scripts/push_sample_data.py
```

The script updates timestamps to current time.

### 9.2 Debug Mode

Enable verbose logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

from src.pipeline_graph import RobocopGraph
# ... rest of code
```

### 9.3 Check Execution Log

```python
result = graph.run(...)

# View execution log
for entry in result.get("execution_log", []):
    print(entry)

# View errors
for error in result.get("errors", []):
    print(f"ERROR: {error}")
```

---

## 10. FAQ

### Q: Can I use Demo mode for presentations?

**A:** Yes! Demo mode is perfect for presentations:
- No external dependencies
- Consistent results every time
- Fast (~1 second for heuristic)
- No need to push data

### Q: What ITAM IDs work with Demo mode?

**A:** Currently only `50540` has sample data. Add more by creating JSON files:
```
sample_data/<itam_id>_<scenario>_traces.json
sample_data/<itam_id>_<scenario>_system.json
sample_data/<itam_id>_<scenario>_process.json
```

### Q: How often do I need to push data for Live mode?

**A:** Push data when:
- Data is older than your lookback window (default 24 hours)
- You want fresh timestamps for demo

### Q: Can I use my own Elastic indices?

**A:** Yes, but you'll need to:
1. Modify `SimpleElasticCollector` index patterns
2. Ensure field mappings match
3. Include required fields (`@timestamp`, `labels.app_id`, etc.)

### Q: Heuristic vs LLM - which is better?

| Aspect | Heuristic | LLM |
|--------|-----------|-----|
| Speed | Fast (~1s) | Slower (~10s) |
| Accuracy | Good (rule-based) | Excellent (AI) |
| Cost | Free | API costs |
| Customization | Edit YAML | Edit prompts |
| Consistency | Deterministic | May vary |

**Recommendation:** Use Heuristic for automated triage, LLM for deep analysis.

### Q: Can I add custom detection rules?

**A:** Yes! Edit `config/rules/heuristic_rules.yaml`:

```yaml
- id: my_custom_rule
  name: "My Custom Issue"
  severity: HIGH
  conditions:
    - field: my_metric
      operator: gt
      threshold: 100
      weight: 0.5
  actions:
    - "Check my custom metric"
```

### Q: How do I integrate with ServiceNow or other ITSM?

**A:** Currently in Quick Links as placeholder. Full integration would require:
1. ServiceNow API client
2. Incident creation after RCA
3. Evidence attachment the root cause and confidence scores.

---

*End of Usage Guide*
