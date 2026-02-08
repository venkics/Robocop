#!/usr/bin/env python3
"""
Test script for LangGraph Pipeline with both Heuristic and LLM modes.

This script loads synthetic data directly into pipeline state (bypassing
the collect_node) to test the detection, correlation, and RCA stages.

Usage:
    python scripts/test_langgraph_pipeline.py --mode heuristic
    python scripts/test_langgraph_pipeline.py --mode llm
    python scripts/test_langgraph_pipeline.py --mode both
"""
import os
import sys
import json
import argparse
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.pipeline_graph import (
    RobocopGraph, 
    PipelineState, 
    NodeStatus,
    initialize_node,
    detect_node,
    correlate_node,
    rca_heuristic_node,
    rca_llm_node,
    report_node,
    _analyze_description
)


def load_sample_data(app_id: str, scenario: str = "db_connection_exhaustion"):
    """Load sample data from JSON files."""
    sample_dir = "sample_data"
    
    data = {
        "traces": [],
        "system": [],
        "process": [],
        "alerts": []
    }
    
    for data_type in data.keys():
        filename = f"{app_id}_{scenario}_{data_type}.json"
        filepath = os.path.join(sample_dir, filename)
        if os.path.exists(filepath):
            with open(filepath, 'r') as f:
                data[data_type] = json.load(f)
            print(f"   ✅ Loaded {len(data[data_type])} {data_type}")
        else:
            print(f"   ⚠️ Not found: {filename}")
    
    return data


def run_pipeline_with_data(
    app_id: str,
    data: dict,
    mode: str,
    description: str
):
    """Run pipeline with pre-loaded data (bypasses collect_node)."""
    
    # Initialize state
    keywords, priority_rules = _analyze_description(description)
    
    state: PipelineState = {
        "itam_id": app_id,
        "app_id": app_id,
        "incident_time": datetime.utcnow().isoformat() + "Z",
        "incident_description": description,
        "lookback_hours": 24,
        "mode": mode,
        "window_start": (datetime.utcnow()).isoformat(),
        "window_end": (datetime.utcnow()).isoformat(),
        "traces_data": data["traces"],
        "system_data": data["system"],
        "process_data": data["process"],
        "alerts_data": data["alerts"],
        "detection_result": {},
        "anomalies": [],
        "cross_correlations": [],
        "correlation_result": {},
        "timeline": [],
        "alert_analysis": {},
        "keywords": keywords,
        "priority_rules": priority_rules,
        "rca_result": {},
        "root_cause": "",
        "confidence": 0.0,
        "confidence_level": "",
        "severity": "",
        "evidence": [],
        "actions": [],
        "report": {},
        "node_statuses": {
            "initialize": NodeStatus.COMPLETED.value,  # Already done
            "collect": NodeStatus.COMPLETED.value,     # Bypassed with data
            "detect": NodeStatus.RUNNING.value,
            "correlate": NodeStatus.PENDING.value,
            "rca_heuristic": NodeStatus.PENDING.value,
            "rca_llm": NodeStatus.PENDING.value,
            "report": NodeStatus.PENDING.value
        },
        "execution_log": [
            f"[{datetime.utcnow().isoformat()}] Test: Data loaded from files",
            f"[{datetime.utcnow().isoformat()}] Test: Mode = {mode}"
        ],
        "errors": []
    }
    
    # Run nodes sequentially
    print(f"\n   🔍 Running detect_node...")
    state = detect_node(state)
    print(f"      Anomalies: {len(state['anomalies'])}")
    
    print(f"   🔗 Running correlate_node...")
    state = correlate_node(state)
    print(f"      Timeline: {len(state['timeline'])} events")
    
    if mode == "llm":
        print(f"   🤖 Running rca_llm_node...")
        state = rca_llm_node(state)
    else:
        print(f"   🎯 Running rca_heuristic_node...")
        state = rca_heuristic_node(state)
    
    print(f"   📋 Running report_node...")
    state = report_node(state)
    
    return state


def print_result(state: dict, mode: str):
    """Print formatted result."""
    print(f"\n{'='*60}")
    print(f"🎯 {mode.upper()} MODE RESULT")
    print(f"{'='*60}")
    
    print(f"\n📊 Data Summary:")
    print(f"   Traces: {len(state['traces_data'])}")
    print(f"   System: {len(state['system_data'])}")
    print(f"   Process: {len(state['process_data'])}")
    print(f"   Alerts: {len(state['alerts_data'])}")
    print(f"   Anomalies: {len(state['anomalies'])}")
    print(f"   Cross-correlations: {len(state['cross_correlations'])}")
    
    print(f"\n📋 RCA Result:")
    print(f"   Root Cause: {state.get('root_cause', 'N/A')}")
    print(f"   Confidence: {state.get('confidence', 0):.0%}")
    print(f"   Confidence Level: {state.get('confidence_level', 'N/A')}")
    print(f"   Severity: {state.get('severity', 'N/A')}")
    
    print(f"\n📝 Evidence:")
    for i, ev in enumerate(state.get('evidence', [])[:5], 1):
        if isinstance(ev, str):
            print(f"   {i}. {ev[:70]}..." if len(ev) > 70 else f"   {i}. {ev}")
        else:
            print(f"   {i}. {ev}")
    
    print(f"\n🔧 Recommended Actions:")
    for i, action in enumerate(state.get('actions', [])[:3], 1):
        if isinstance(action, dict):
            print(f"   {i}. {action.get('action', action)}")
        else:
            print(f"   {i}. {action}")
    
    if state.get('errors'):
        print(f"\n⚠️ Errors:")
        for err in state['errors']:
            print(f"   • {err}")
    
    print(f"\n✅ Node Statuses:")
    for node, status in state.get('node_statuses', {}).items():
        icon = "✅" if status == "completed" else "⏭️" if status == "skipped" else "❌"
        print(f"   {icon} {node}: {status}")


def main():
    parser = argparse.ArgumentParser(description="Test LangGraph Pipeline")
    parser.add_argument("--mode", choices=["heuristic", "llm", "both"], default="both",
                        help="RCA mode to test")
    parser.add_argument("--app-id", default="50540", help="App ID for test data")
    parser.add_argument("--scenario", default="db_connection_exhaustion",
                        help="Scenario name for test data")
    parser.add_argument("--description", 
                        default="Database queries slow, connection pool exhaustion alerts",
                        help="Incident description")
    
    args = parser.parse_args()
    
    print(f"\n{'='*60}")
    print(f"🧪 LangGraph Pipeline Test")
    print(f"{'='*60}")
    print(f"   App ID: {args.app_id}")
    print(f"   Scenario: {args.scenario}")
    print(f"   Mode: {args.mode}")
    
    # Load sample data
    print(f"\n📂 Loading sample data...")
    data = load_sample_data(args.app_id, args.scenario)
    
    if not any([data["traces"], data["system"], data["process"]]):
        print("❌ No data loaded. Please run:")
        print(f"   python scripts/load_synthetic_data.py --app-id {args.app_id} --scenario {args.scenario}")
        return 1
    
    # Test mode(s)
    if args.mode in ["heuristic", "both"]:
        print(f"\n{'='*60}")
        print(f"🔄 Testing HEURISTIC mode...")
        print(f"{'='*60}")
        result = run_pipeline_with_data(args.app_id, data, "heuristic", args.description)
        print_result(result, "heuristic")
    
    if args.mode in ["llm", "both"]:
        # Check for API key
        has_key = any([
            os.getenv("OPENAI_API_KEY"),
            os.getenv("AZURE_OPENAI_API_KEY"),
            os.getenv("ANTHROPIC_API_KEY")
        ])
        
        if not has_key:
            print(f"\n{'='*60}")
            print(f"⚠️ LLM Mode Skipped")
            print(f"{'='*60}")
            print(f"   No LLM API key found. Set one of:")
            print(f"   - OPENAI_API_KEY")
            print(f"   - AZURE_OPENAI_API_KEY + AZURE_OPENAI_ENDPOINT")
            print(f"   - ANTHROPIC_API_KEY")
        else:
            print(f"\n{'='*60}")
            print(f"🔄 Testing LLM mode...")
            print(f"{'='*60}")
            result = run_pipeline_with_data(args.app_id, data, "llm", args.description)
            print_result(result, "llm")
    
    print(f"\n{'='*60}")
    print(f"✅ Tests Complete!")
    print(f"{'='*60}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
