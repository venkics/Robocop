#!/usr/bin/env python3
"""
Test script for the Heuristic Rule Engine (Phase 4).

Validates rule loading, condition evaluation, and confidence scoring.
"""
import os
import sys
import json

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.rca import HeuristicEngine, MatchType, ConfidenceLevel


def test_heuristic_engine():
    """Test the heuristic engine with mock data."""
    print("=" * 60)
    print("🎯 Testing Heuristic Rule Engine (Phase 4)")
    print("=" * 60)
    
    # Initialize engine
    print("\n⚙️  Loading rules...")
    engine = HeuristicEngine()
    print(f"   Loaded {len(engine.rules)} rules from YAML")
    
    for rule in engine.rules:
        print(f"   - {rule['id']}: {rule['name']}")
    
    # Create mock correlation result (simulating DB Pool Exhaustion scenario)
    print("\n📊 Creating mock correlation data...")
    correlation_result = {
        "app_id": "50540",
        "incident_time": "2024-11-30T14:30:00Z",
        "anomalies": [
            {
                "rank": 1,
                "metric": "error_rate_pct",
                "severity": "CRITICAL",
                "score": 2.815,
                "z_score_max": 85.9,
                "deviation_pct": 2667.1,
                "baseline": {"mean": 0.5, "std": 0.2},
                "observed": {"avg": 13.1, "max": 19.3},
                "window": {"start_bucket": 77, "end_bucket": 96, "duration": 20}
            },
            {
                "rank": 2,
                "metric": "db_avg_ms",
                "severity": "CRITICAL",
                "score": 2.762,
                "z_score_max": 83.5,
                "deviation_pct": 1151.1,
                "baseline": {"mean": 50.8, "std": 8.6},
                "observed": {"avg": 635.0, "max": 764.9},
                "window": {"start_bucket": 77, "end_bucket": 96, "duration": 20}
            },
            {
                "rank": 3,
                "metric": "latency_avg_ms",
                "severity": "CRITICAL",
                "score": 2.596,
                "z_score_max": 46.2,
                "deviation_pct": 422.6,
                "baseline": {"mean": 150.4, "std": 16.8},
                "observed": {"avg": 785.9, "max": 927.8},
                "window": {"start_bucket": 77, "end_bucket": 96, "duration": 20}
            },
            {
                "rank": 4,
                "metric": "throughput_avg",
                "severity": "MEDIUM",
                "score": 1.147,
                "z_score_max": 16.6,
                "deviation_pct": 70.3,
                "baseline": {"mean": 1004.4, "std": 47.3},
                "observed": {"avg": 297.9, "max": 377.2},
                "window": {"start_bucket": 77, "end_bucket": 96, "duration": 20}
            }
        ],
        "alert_analysis": {
            "total_alerts": 3,
            "alerts_in_window": 1,
            "alerts_before_window": 2,
            "window_alerts": [
                {"alert_rule": "DB-Connection-Pool-Exhausted", "_bucket": 78}
            ],
            "precursor_alerts": [
                {"alert_rule": "DB-Slow-Query-Warning", "_bucket": 40},
                {"alert_rule": "Memory-Pressure", "_bucket": 65}
            ],
            "insights": [
                "✅ 1 alert fired within the anomaly window",
                "🟡 MODERATE precursor activity detected"
            ]
        }
    }
    
    # Run evaluation
    print("\n🚀 Running heuristic evaluation...")
    result = engine.evaluate(correlation_result)
    
    # Print results
    print("\n" + "=" * 60)
    print("📋 HEURISTIC EVALUATION RESULTS")
    print("=" * 60)
    
    print(f"\n📊 Summary:")
    print(f"   Rules evaluated: {result.rules_evaluated}")
    print(f"   Full matches: {result.full_matches}")
    print(f"   Partial matches: {result.partial_matches}")
    
    if result.alert_insights:
        print(f"\n💡 Alert Insights (from Phase 3):")
        for insight in result.alert_insights:
            print(f"   {insight}")
    
    if result.primary_match:
        match = result.primary_match
        print(f"\n🎯 Primary Match:")
        print(f"   Rule: {match.rule_name}")
        print(f"   Severity: {match.severity}")
        print(f"   Match Type: {match.match_type.value.upper()}")
        print(f"   Confidence: {match.confidence:.0%} ({match.confidence_level.value})")
        print(f"   Weighted Score: {match.weighted_score:.3f}")
        print(f"   Conditions Met: {match.conditions_met}/{match.total_conditions}")
        
        print(f"\n   Condition Details:")
        for cond in match.condition_results:
            status = "✅" if cond.met else "❌"
            print(f"   {status} {cond.field}: {cond.actual} (expected {cond.expected})")
        
        if match.evidence_results:
            print(f"\n   Evidence:")
            for ev in match.evidence_results:
                status = "✅" if ev.found else "❌"
                print(f"   {status} {ev.description} (+{ev.boost:.0%})")
        
        if match.evidence_boost > 0:
            print(f"\n   Evidence Boost: +{match.evidence_boost:.0%}")
        if match.precursor_boost > 0:
            print(f"   Precursor Boost: +{match.precursor_boost:.0%}")
        
        if match.root_cause:
            print(f"\n🔍 Root Cause Analysis:")
            print(f"   Summary: {match.root_cause.get('summary')}")
            print(f"   Explanation: {match.root_cause.get('explanation', '').strip()[:200]}...")
        
        if match.actions:
            print(f"\n📝 Recommended Actions:")
            for action in match.actions[:3]:
                print(f"   {action['priority']}. {action['action']}")
                print(f"      → {action['details']}")
    
    # Show all matches
    if len(result.all_matches) > 1:
        print(f"\n📋 All Matches (by confidence):")
        for i, m in enumerate(result.all_matches, 1):
            print(f"   {i}. {m.rule_name} [{m.match_type.value}] - {m.confidence:.0%}")
    
    # Save full results
    output_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "sample_data",
        "heuristic_result_test.json"
    )
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, "w") as f:
        json.dump(result.to_dict(), f, indent=2, default=str)
    
    print(f"\n💾 Full results saved to: {output_path}")
    
    # Validation
    print("\n" + "=" * 60)
    print("✅ VALIDATION")
    print("=" * 60)
    
    tests_passed = 0
    tests_total = 5
    
    # Test 1: Rules loaded
    if len(engine.rules) >= 5:
        print(f"   ✅ Rules loaded: {len(engine.rules)} rules")
        tests_passed += 1
    else:
        print(f"   ❌ Expected at least 5 rules, got {len(engine.rules)}")
    
    # Test 2: Match found
    if result.primary_match:
        print(f"   ✅ Primary match found: {result.primary_match.rule_name}")
        tests_passed += 1
    else:
        print("   ❌ No match found")
    
    # Test 3: Correct rule matched (DB Connection Pool)
    if result.primary_match and result.primary_match.rule_id == "db_connection_exhaustion":
        print("   ✅ Correct rule matched: db_connection_exhaustion")
        tests_passed += 1
    else:
        print(f"   ⚠️  Expected db_connection_exhaustion, got {result.primary_match.rule_id if result.primary_match else 'none'}")
    
    # Test 4: Confidence reasonable
    if result.primary_match and 0.5 <= result.primary_match.confidence <= 1.0:
        print(f"   ✅ Confidence in expected range: {result.primary_match.confidence:.0%}")
        tests_passed += 1
    else:
        print(f"   ❌ Confidence out of range")
    
    # Test 5: Evidence processed
    if result.primary_match and len(result.primary_match.evidence_results) > 0:
        print(f"   ✅ Evidence evaluated: {len(result.primary_match.evidence_results)} items")
        tests_passed += 1
    else:
        print("   ⚠️  No evidence evaluated")
    
    print(f"\n   Tests passed: {tests_passed}/{tests_total}")
    
    print("\n" + "=" * 60)
    if tests_passed >= 4:
        print("🎉 Heuristic Engine Test PASSED!")
    else:
        print("⚠️  Some tests need attention")
    print("=" * 60)
    
    return tests_passed >= 4


def test_partial_match():
    """Test partial match scenario."""
    print("\n" + "=" * 60)
    print("🔍 Testing Partial Match Scenario")
    print("=" * 60)
    
    engine = HeuristicEngine()
    
    # Create data with only some conditions met
    correlation_result = {
        "app_id": "50540",
        "incident_time": "2024-11-30T14:30:00Z",
        "anomalies": [
            {
                "metric": "error_rate_pct",
                "severity": "CRITICAL",
                "deviation_pct": 500.0,
                "baseline": {"mean": 1.0, "std": 0.3},
                "observed": {"avg": 6.0, "max": 8.0}  # > 5%, meets condition
            },
            {
                "metric": "latency_avg_ms",
                "severity": "MEDIUM",
                "deviation_pct": 180.0,
                "baseline": {"mean": 100.0, "std": 15.0},
                "observed": {"avg": 280.0, "max": 320.0}  # 2.8x baseline, meets condition
            }
            # NOTE: db_avg_ms NOT present - partial match
        ],
        "alert_analysis": {
            "total_alerts": 0,
            "alerts_in_window": 0,
            "alerts_before_window": 0,
            "window_alerts": [],
            "precursor_alerts": [],
            "insights": []
        }
    }
    
    result = engine.evaluate(correlation_result)
    
    if result.primary_match:
        match = result.primary_match
        print(f"\n   Rule: {match.rule_name}")
        print(f"   Match Type: {match.match_type.value}")
        print(f"   Conditions Met: {match.conditions_met}/{match.total_conditions}")
        print(f"   Weighted Score: {match.weighted_score:.3f}")
        print(f"   Confidence: {match.confidence:.0%}")
        
        if match.match_type == MatchType.PARTIAL:
            print("\n   ✅ Partial match correctly identified!")
            return True
    
    print("\n   ⚠️  No partial match found")
    return False


def test_no_match_scenario():
    """Test scenario where no rules should match."""
    print("\n" + "=" * 60)
    print("🔍 Testing No Match Scenario (No Anomalies)")
    print("=" * 60)
    
    engine = HeuristicEngine()
    
    # No anomalies, but has alerts
    correlation_result = {
        "app_id": "50540",
        "incident_time": "2024-11-30T14:30:00Z",
        "anomalies": [],  # No anomalies!
        "alert_analysis": {
            "total_alerts": 2,
            "alerts_in_window": 1,
            "alerts_before_window": 1,
            "window_alerts": [
                {"alert_rule": "Test-Alert", "_bucket": 80}
            ],
            "precursor_alerts": [
                {"alert_rule": "Warning-Alert", "_bucket": 60}
            ],
            "insights": ["⚠️ No metric anomalies detected"]
        }
    }
    
    result = engine.evaluate(correlation_result)
    
    if result.primary_match and result.primary_match.rule_id == "grafana_alert_only":
        print(f"\n   ✅ Alert-only rule correctly matched!")
        print(f"   Rule: {result.primary_match.rule_name}")
        print(f"   Confidence: {result.primary_match.confidence:.0%}")
        return True
    else:
        print("\n   Rule matched:", result.primary_match.rule_id if result.primary_match else "None")
        return False


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("  HEURISTIC ENGINE TEST SUITE")
    print("=" * 70)
    
    test1 = test_heuristic_engine()
    test2 = test_partial_match()
    test3 = test_no_match_scenario()
    
    print("\n" + "=" * 70)
    print("  TEST SUMMARY")
    print("=" * 70)
    print(f"   Full Match Test: {'✅ PASSED' if test1 else '❌ FAILED'}")
    print(f"   Partial Match Test: {'✅ PASSED' if test2 else '❌ FAILED'}")
    print(f"   Alert-Only Test: {'✅ PASSED' if test3 else '❌ FAILED'}")
    print("=" * 70)
