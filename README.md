# Robocop - Automated Incident RCA System
See [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for full documentation.

## Quick Start
```bash
# Install dependencies
pip install -r requirements.txt

# Test Elastic connectivity
python scripts/test_elastic.py

# Run Streamlit UI (Phase 6)
streamlit run ui/streamlit_app.py
```

## Configuration
Copy `.env.example` to `.env` and fill in your credentials.
