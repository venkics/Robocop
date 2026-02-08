"""
Robocop RCA Dashboard - Streamlit UI.

A modern, interactive dashboard for Root Cause Analysis with:
- Incident input form
- Data source toggle (Elastic vs Demo)
- Heuristic/LLM mode toggle
- Structured report output

Usage:
    streamlit run app.py
"""
import os
import sys
from datetime import datetime, timezone
from typing import Dict, Any

import streamlit as st

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Load environment variables from .env
from dotenv import load_dotenv
load_dotenv()


# ============== PAGE CONFIG ==============

st.set_page_config(
    page_title="Robocop RCA",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============== CUSTOM CSS ==============

st.markdown("""
<style>
    /* Main theme - darker for better contrast */
    .stApp {
        background: linear-gradient(135deg, #0d1117 0%, #161b22 100%);
    }
    
    /* Force all text to be visible */
    .stApp, .stApp p, .stApp span, .stApp label, .stApp div {
        color: #e6edf3 !important;
    }
    
    /* Header styling */
    .main-header {
        background: linear-gradient(90deg, #238636 0%, #1f6feb 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        margin-bottom: 2rem;
        box-shadow: 0 4px 20px rgba(35, 134, 54, 0.3);
    }
    
    .main-header h1 {
        color: white !important;
        margin: 0;
        font-size: 2rem;
    }
    
    .main-header p {
        color: rgba(255,255,255,0.9) !important;
        margin: 0.5rem 0 0 0;
    }
    
    /* Input labels */
    .stTextInput label, .stTextArea label, .stDateInput label, 
    .stTimeInput label, .stSelectbox label, .stRadio label,
    .stSlider label, .stToggle label {
        color: #e6edf3 !important;
        font-weight: 500;
    }
    
    /* Report section cards */
    .report-section {
        background: rgba(33, 38, 45, 0.9);
        border: 1px solid rgba(48, 54, 61, 0.8);
        border-radius: 12px;
        padding: 1.5rem;
        margin-bottom: 1.5rem;
    }
    
    .report-section h2 {
        color: #58a6ff !important;
        margin: 0 0 1rem 0;
        font-size: 1.3rem;
        border-bottom: 1px solid rgba(48, 54, 61, 0.8);
        padding-bottom: 0.5rem;
    }
    
    /* Severity badges */
    .severity-critical {
        background: linear-gradient(135deg, #f85149, #da3633);
        color: white !important;
        padding: 0.3rem 0.8rem;
        border-radius: 6px;
        font-weight: bold;
        display: inline-block;
    }
    
    .severity-high {
        background: linear-gradient(135deg, #f0883e, #db6d28);
        color: white !important;
        padding: 0.3rem 0.8rem;
        border-radius: 6px;
        font-weight: bold;
        display: inline-block;
    }
    
    .severity-medium {
        background: linear-gradient(135deg, #d29922, #bb8009);
        color: white !important;
        padding: 0.3rem 0.8rem;
        border-radius: 6px;
        font-weight: bold;
        display: inline-block;
    }
    
    .severity-low {
        background: linear-gradient(135deg, #238636, #2ea043);
        color: white !important;
        padding: 0.3rem 0.8rem;
        border-radius: 6px;
        font-weight: bold;
        display: inline-block;
    }
    
    /* Evidence items */
    .evidence-item {
        background: rgba(56, 139, 253, 0.1);
        border-left: 3px solid #58a6ff;
        padding: 0.75rem 1rem;
        margin: 0.5rem 0;
        border-radius: 0 8px 8px 0;
        color: #e6edf3 !important;
    }
    
    /* Action items */
    .action-item {
        background: rgba(46, 160, 67, 0.1);
        border-left: 3px solid #2ea043;
        padding: 0.75rem 1rem;
        margin: 0.5rem 0;
        border-radius: 0 8px 8px 0;
        color: #e6edf3 !important;
    }
    
    /* Quick link items */
    .quick-link {
        background: rgba(139, 148, 158, 0.1);
        border: 1px solid rgba(139, 148, 158, 0.3);
        padding: 0.75rem 1rem;
        margin: 0.5rem 0;
        border-radius: 8px;
        color: #8b949e !important;
        font-style: italic;
    }
    
    /* Node status nodes */
    .node-completed {
        background: rgba(46, 160, 67, 0.2);
        border: 1px solid #2ea043;
        color: #2ea043 !important;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-size: 0.85rem;
    }
    
    .node-skipped {
        background: rgba(56, 139, 253, 0.2);
        border: 1px solid #58a6ff;
        color: #58a6ff !important;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-size: 0.85rem;
    }
    
    .node-pending {
        background: rgba(139, 148, 158, 0.2);
        border: 1px solid #8b949e;
        color: #8b949e !important;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-size: 0.85rem;
    }
    
    /* Metric cards */
    .metric-value {
        font-size: 2rem;
        font-weight: bold;
        color: #58a6ff !important;
    }
    
    /* Info box for incident details */
    .incident-info {
        background: rgba(33, 38, 45, 0.9);
        border: 1px solid rgba(48, 54, 61, 0.8);
        border-radius: 8px;
        padding: 1rem;
        margin: 0.5rem 0;
    }
    
    .incident-info strong {
        color: #8b949e !important;
    }
    
    .incident-info span {
        color: #e6edf3 !important;
    }
</style>
""", unsafe_allow_html=True)


# ============== HEADER ==============

st.markdown("""
<div class="main-header">
    <h1>🤖 Robocop RCA Dashboard</h1>
    <p>Intelligent Root Cause Analysis powered by LangGraph</p>
</div>
""", unsafe_allow_html=True)


# ============== SIDEBAR ==============

with st.sidebar:
    st.header("⚙️ Configuration")
    
    # Data Source selector
    st.subheader("📂 Data Source")
    data_source = st.radio(
        "Choose data source",
        ["🌐 Elastic (Live)", "📂 Demo (JSON Files)"],
        index=1,  # Default to Demo
        help="Demo mode loads from sample_data/*.json - no Elastic needed, works every time!"
    )
    use_demo = "Demo" in data_source
    
    if use_demo:
        st.success("📂 **Demo Mode**: Using sample JSON files. No data push needed!")
    else:
        st.info("🌐 **Elastic Mode**: Queries live data (requires fresh data push)")
    
    st.divider()
    
    # RCA Mode selector
    st.subheader("🧠 RCA Mode")
    mode = st.toggle("Use LLM (AI-Powered)", value=False, help="Toggle between Heuristic (rule-based) and LLM (AI-powered) analysis")
    mode_str = "llm" if mode else "heuristic"
    
    if mode:
        st.info("🤖 **LLM Mode**: Uses Azure OpenAI GPT-4 for intelligent analysis")
    else:
        st.info("📋 **Heuristic Mode**: Uses configurable rules for pattern matching")
    
    st.divider()
    
    # Connection status
    st.subheader("🔌 Connections")
    
    elastic_ok = bool(os.getenv("ELASTIC_HOST"))
    grafana_ok = bool(os.getenv("GRAFANA_URL"))
    llm_ok = bool(os.getenv("AZURE_OPENAI_ENDPOINT") or os.getenv("OPENAI_API_KEY"))
    
    col1, col2 = st.columns(2)
    with col1:
        if elastic_ok:
            st.success("✅ Elastic")
        else:
            st.warning("⚠️ Elastic")
    with col2:
        if grafana_ok:
            st.success("✅ Grafana")
        else:
            st.warning("⚠️ Grafana")
    
    if mode and not llm_ok:
        st.error("❌ LLM API not configured")
    elif mode:
        st.success("✅ Azure OpenAI")
    
    st.divider()
    
    # Help
    with st.expander("ℹ️ Help"):
        st.markdown("""
        **Quick Start:**
        1. Select **Demo Mode** for instant results
        2. Enter ITAM ID (default: 50540)
        3. Click **Analyze**
        
        **Data Sources:**
        - **Demo**: Uses sample_data/*.json
        - **Elastic**: Queries live data (needs push)
        
        **RCA Modes:**
        - **Heuristic**: Fast, rule-based
        - **LLM**: Deep AI analysis
        """)


# ============== MAIN CONTENT ==============

# Incident Input Form
st.subheader("📝 Incident Details")

col1, col2, col3 = st.columns([1, 1, 2])

with col1:
    itam_id = st.text_input(
        "ITAM ID (App ID)",
        value="50540",
        help="Enter the application's ITAM ID"
    )

with col2:
    incident_date = st.date_input("Incident Date", value=datetime.now().date())
    incident_time_input = st.time_input("Incident Time", value=datetime.now().time())

with col3:
    description = st.text_area(
        "Incident Description",
        placeholder="Describe the incident... (e.g., 'Database queries slow, connection pool exhaustion')",
        height=100
    )

# Advanced options
with st.expander("⚙️ Advanced Options"):
    col1, col2 = st.columns(2)
    with col1:
        lookback_hours = st.slider("Lookback Hours", 1, 48, 24)
    with col2:
        st.caption("Report format: Structured HTML")


# Run Analysis Button
run_col, status_col = st.columns([1, 3])

with run_col:
    analyze_btn = st.button("🔍 Analyze", type="primary", use_container_width=True)

with status_col:
    status_placeholder = st.empty()


# ============== RUN PIPELINE ==============

if analyze_btn:
    # Combine date and time
    incident_datetime = datetime.combine(incident_date, incident_time_input)
    incident_time_str = incident_datetime.isoformat() + "Z"
    
    status_placeholder.info("🔄 Initializing pipeline...")
    
    try:
        from src.pipeline_graph import RobocopGraph, NodeStatus
        
        graph = RobocopGraph()
        
        # Progress display
        progress_container = st.container()
        with progress_container:
            st.subheader("📊 Execution Progress")
            node_cols = st.columns(6)
            node_names = ["initialize", "collect", "detect", "correlate", 
                         "rca_heuristic" if mode_str == "heuristic" else "rca_llm", "report"]
            node_placeholders = {}
            
            for i, (col, name) in enumerate(zip(node_cols, node_names)):
                with col:
                    node_placeholders[name] = st.empty()
                    node_placeholders[name].markdown(f"""
                    <div class="node-pending">⏳ {name}</div>
                    """, unsafe_allow_html=True)
        
        data_mode = "Demo (JSON)" if use_demo else "Elastic (Live)"
        status_placeholder.info(f"🔄 Running {mode_str.upper()} analysis using {data_mode}...")
        
        # Run the pipeline with use_demo flag
        result = graph.run(
            itam_id=itam_id,
            incident_time=incident_time_str,
            description=description,
            lookback_hours=lookback_hours,
            mode=mode_str,
            use_demo=use_demo
        )
        
        # Update node statuses
        for name, status in result.get("node_statuses", {}).items():
            if name in node_placeholders:
                icon = "✅" if status == "completed" else "⏭️" if status == "skipped" else "❌"
                css_class = f"node-{status}"
                node_placeholders[name].markdown(f"""
                <div class="{css_class}">{icon} {name}</div>
                """, unsafe_allow_html=True)
        
        status_placeholder.success("✅ Analysis complete!")
        
        # Store result in session state
        st.session_state.result = result
        st.session_state.mode = mode_str
        st.session_state.use_demo = use_demo
        st.session_state.itam_id = itam_id
        st.session_state.incident_time = incident_datetime
        st.session_state.description = description
        
    except Exception as e:
        status_placeholder.error(f"❌ Error: {str(e)}")
        st.exception(e)


# ============== DISPLAY RESULTS ==============

if "result" in st.session_state:
    result = st.session_state.result
    
    st.divider()
    
    # ========== SECTION 1: Incident Analysis Report ==========
    st.markdown("""
    <div class="report-section">
        <h2>📋 1. Incident Analysis Report</h2>
    </div>
    """, unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(f"""
        <div class="incident-info">
            <strong>ITAM ID:</strong><br>
            <span style="font-size: 1.3rem; font-weight: bold;">{st.session_state.get('itam_id', 'N/A')}</span>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        inc_time = st.session_state.get('incident_time', datetime.now())
        st.markdown(f"""
        <div class="incident-info">
            <strong>Incident Time:</strong><br>
            <span>{inc_time.strftime('%Y-%m-%d %H:%M:%S')}</span>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        desc = st.session_state.get('description', 'No description provided')
        st.markdown(f"""
        <div class="incident-info">
            <strong>Description:</strong><br>
            <span>{desc if desc else 'No description provided'}</span>
        </div>
        """, unsafe_allow_html=True)
    
    # Data summary row
    report = result.get("report", {})
    data_summary = report.get("data_summary", {})
    
    st.markdown("**Data Collected:**")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Traces", data_summary.get("traces_count", len(result.get("traces_data", []))))
    col2.metric("System", data_summary.get("system_count", len(result.get("system_data", []))))
    col3.metric("Process", data_summary.get("process_count", len(result.get("process_data", []))))
    col4.metric("Anomalies", data_summary.get("anomalies_count", len(result.get("anomalies", []))))
    
    # ========== SECTION 2: Root Cause ==========
    st.markdown("""
    <div class="report-section">
        <h2>🎯 2. Root Cause</h2>
    </div>
    """, unsafe_allow_html=True)
    
    root_cause = result.get("root_cause", "Unable to determine")
    confidence = result.get("confidence", 0)
    severity = result.get("severity", "UNKNOWN")
    severity_class = f"severity-{severity.lower()}"
    
    col1, col2, col3 = st.columns([3, 1, 1])
    
    with col1:
        st.markdown(f"### {root_cause}")
    
    with col2:
        st.markdown(f"**Confidence:** {confidence:.0%}")
    
    with col3:
        st.markdown(f'<span class="{severity_class}">{severity}</span>', unsafe_allow_html=True)
    
    # ========== SECTION 3: Evidence ==========
    st.markdown("""
    <div class="report-section">
        <h2>📝 3. Evidence</h2>
    </div>
    """, unsafe_allow_html=True)
    
    evidence_list = result.get("evidence", [])
    if evidence_list:
        for i, ev in enumerate(evidence_list[:8], 1):
            if isinstance(ev, str):
                st.markdown(f"""
                <div class="evidence-item"><strong>{i}.</strong> {ev}</div>
                """, unsafe_allow_html=True)
    else:
        st.caption("No evidence collected")
    
    # ========== SECTION 4: Recommended Actions ==========
    st.markdown("""
    <div class="report-section">
        <h2>🔧 4. Recommended Actions</h2>
    </div>
    """, unsafe_allow_html=True)
    
    actions = result.get("actions", [])
    if actions:
        for i, action in enumerate(actions[:6], 1):
            if isinstance(action, dict):
                action_text = action.get("action", str(action))
                priority = action.get("priority", "")
                priority_badge = f" [{priority}]" if priority else ""
            else:
                action_text = str(action)
                priority_badge = ""
            st.markdown(f"""
            <div class="action-item"><strong>{i}.</strong> {action_text}{priority_badge}</div>
            """, unsafe_allow_html=True)
    else:
        st.caption("No actions recommended")
    
    # ========== SECTION 5: Quick Links ==========
    st.markdown("""
    <div class="report-section">
        <h2>🔗 5. Quick Links</h2>
    </div>
    """, unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        <div class="quick-link">🎫 ServiceNow Incident: [Placeholder]</div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="quick-link">📊 Elastic APM Dashboard: [Placeholder]</div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div class="quick-link">📈 Grafana Metrics: [Placeholder]</div>
        """, unsafe_allow_html=True)
    
    # ========== Execution Details (Collapsible) ==========
    with st.expander("📊 Execution Graph"):
        node_statuses = result.get("node_statuses", {})
        cols = st.columns(len(node_statuses))
        
        for i, (name, status) in enumerate(node_statuses.items()):
            with cols[i]:
                icon = "✅" if status == "completed" else "⏭️" if status == "skipped" else "⏳"
                color = "#2ea043" if status == "completed" else "#58a6ff" if status == "skipped" else "#8b949e"
                st.markdown(f"""
                <div style="text-align: center; padding: 1rem; background: rgba(33,38,45,0.9); border-radius: 8px; border-bottom: 3px solid {color};">
                    <div style="font-size: 1.5rem;">{icon}</div>
                    <div style="font-size: 0.8rem; color: {color}; margin-top: 0.5rem;">{name}</div>
                </div>
                """, unsafe_allow_html=True)
    
    with st.expander("📜 Execution Log"):
        log = result.get("execution_log", [])
        for entry in log:
            st.text(entry)
    
    errors = result.get("errors", [])
    if errors:
        with st.expander("⚠️ Errors", expanded=True):
            for err in errors:
                st.error(err)
    
    with st.expander("🔢 Raw JSON"):
        display_result = {
            "root_cause": result.get("root_cause"),
            "confidence": result.get("confidence"),
            "severity": result.get("severity"),
            "evidence": result.get("evidence", []),
            "actions": result.get("actions", []),
            "data_summary": data_summary,
            "node_statuses": result.get("node_statuses", {}),
            "errors": result.get("errors", [])
        }
        st.json(display_result)


# ============== FOOTER ==============

st.divider()
st.caption("Robocop RCA Dashboard v2.0 | Demo Mode + Structured Report | Powered by LangGraph")
