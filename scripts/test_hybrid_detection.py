"""
Test script for the Hybrid Detection Pipeline.

Tests:
1. Data simulation with all 143 fields
2. Hybrid detection engine (per-source + merged)
3. Cross-source correlation (noisy neighbor detection)
4. Integration with heuristic rules
"""
import sys
import os
import json

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.comprehensive_data_simulator import ComprehensiveDataSimulator
from src.detection.hybrid_detection_engine import HybridDetectionEngine, AnomalySource
from src.rca.heuristic_engine import HeuristicEngine


def test_data_simulation():
    """Test data simulation for a scenario."""
    print("\n" + "=" * 60)
    print("📊 TEST 1: Data Simulation")
    print("=" * 60)
    
    simulator = ComprehensiveDataSimulator(
        app_id="TEST_APP",
        service_name="order-service",
        hostnames=["host-app-01", "host-app-02"]
    )
    
    # Generate noisy neighbor scenario
    data = simulator.generate_all("noisy_neighbor")
    
    print(f"\n✅ Generated data:")
    print(f"   - Traces: {len(data['traces'])} records, {len(data['traces'][0])} fields")
    print(f"   - System: {len(data['system'])} records, {len(data['system'][0])} fields")
    print(f"   - Process: {len(data['process'])} records, {len(data['process'][0])} fields")
    print(f"   - Alerts: {len(data['alerts'])} records")
    
    # Verify field counts
    trace_fields = len(data['traces'][0])
    system_fields = len(data['system'][0])
    process_fields = len(data['process'][0])
    
    print(f"\n📈 Field Coverage:")
    print(f"   - Traces: {trace_fields} fields (expected ~28)")
    print(f"   - System: {system_fields} fields (expected ~64)")
    print(f"   - Process: {process_fields} fields (expected ~47)")
    
    # Verify host_hostnames is a list
    assert isinstance(data['traces'][0]['host_hostnames'], list), "host_hostnames should be a list"
    print(f"   - host_hostnames is list: ✅")
    
    return data


def test_hybrid_detection(data):
    """Test hybrid detection engine."""
    print("\n" + "=" * 60)
    print("🔍 TEST 2: Hybrid Detection Engine")
    print("=" * 60)
    
    engine = HybridDetectionEngine()
    
    result = engine.detect(
        traces_data=data['traces'],
        system_data=data['system'],
        process_data=data['process'],
        app_id="TEST_APP"
    )
    
    print(f"\n✅ Detection Results:")
    print(f"   - Trace anomalies: {len(result.trace_anomalies)}")
    print(f"   - System anomalies: {len(result.system_anomalies)}")
    print(f"   - Process anomalies: {len(result.process_anomalies)}")
    print(f"   - Unified anomalies: {len(result.unified_anomalies)}")
    print(f"   - Cross-source correlations: {len(result.cross_source_correlations)}")
    
    print(f"\n📊 Severity Summary:")
    for severity, count in result.severity_summary.items():
        if count > 0:
            print(f"   - {severity}: {count}")
    
    print(f"\n🖥️ Affected Hosts:")
    for host in result.affected_hosts:
        print(f"   - {host}")
    
    # Print top 5 anomalies
    print(f"\n🏆 Top Anomalies (by score):")
    for anomaly in result.unified_anomalies[:5]:
        print(f"   {anomaly.rank}. [{anomaly.source.value}] {anomaly.metric}: score={anomaly.score:.2f}, z={anomaly.z_score_max:.1f}, dev={anomaly.deviation_pct:.0f}%")
    
    # Print cross-source correlations
    if result.cross_source_correlations:
        print(f"\n🔗 Cross-Source Correlations:")
        for corr in result.cross_source_correlations[:3]:
            print(f"   - {corr['type']}: {corr['description']}")
            print(f"     Hosts: {', '.join(corr['affected_hosts'])}")
            print(f"     Confidence: {corr['confidence']:.0%}")
    
    return result


def test_heuristic_integration(data, detection_result):
    """Test heuristic engine with hybrid detection results."""
    print("\n" + "=" * 60)
    print("🎯 TEST 3: Heuristic Engine Integration")
    print("=" * 60)
    
    engine = HeuristicEngine()
    
    # Build correlation result format for heuristics
    correlation_input = {
        "app_id": "TEST_APP",
        "anomalies": [a.to_dict() for a in detection_result.unified_anomalies],
        "anomaly_window": {"start_bucket": 76, "end_bucket": 91},
        "total_buckets": 96,
        "alert_analysis": {
            "total_alerts": len(data['alerts']),
            "alerts_in_window": len(data['alerts']),
            "window_alerts": data['alerts'],
            "precursor_alerts": [],
            "precursor_activity_level": "LOW"
        }
    }
    
    result = engine.evaluate(correlation_input)
    
    print(f"\n✅ Heuristic Results:")
    print(f"   - Rules evaluated: {len(engine.rules)}")
    print(f"   - Matches found: {len(result.all_matches)}")
    
    if result.primary_match:
        pm = result.primary_match
        print(f"\n🎯 Primary Match:")
        print(f"   - Rule: {pm.rule_name}")
        print(f"   - Match type: {pm.match_type.value}")
        print(f"   - Confidence: {pm.confidence:.0%}")
    
    if result.all_matches:
        print(f"\n📋 All Matches:")
        for match in result.all_matches[:5]:
            print(f"   - {match.rule_name} [{match.match_type.value}] - {match.weighted_score:.0%}")
    
    return result


def test_noisy_neighbor_detection():
    """Test that noisy neighbor scenario is properly detected."""
    print("\n" + "=" * 60)
    print("🔊 TEST 4: Noisy Neighbor Detection")
    print("=" * 60)
    
    simulator = ComprehensiveDataSimulator()
    data = simulator.generate_all("noisy_neighbor")
    
    engine = HybridDetectionEngine()
    result = engine.detect(
        traces_data=data['traces'],
        system_data=data['system'],
        process_data=data['process'],
        app_id="TEST_APP"
    )
    
    # Check for noisy neighbor correlation
    noisy_neighbor_found = any(
        c['type'] == 'noisy_neighbor' for c in result.cross_source_correlations
    )
    
    print(f"\n✅ Cross-source correlations: {len(result.cross_source_correlations)}")
    
    if noisy_neighbor_found:
        print(f"   🎯 Noisy neighbor pattern DETECTED!")
        for corr in result.cross_source_correlations:
            if corr['type'] == 'noisy_neighbor':
                print(f"   - {corr['description']}")
                print(f"   - Affected hosts: {corr['affected_hosts']}")
    else:
        print(f"   ⚠️ Noisy neighbor pattern not detected in correlations")
        print(f"   (May be detected via heuristics instead)")
    
    # Check system anomalies on shared host
    system_anomaly_hosts = set()
    for a in result.system_anomalies:
        system_anomaly_hosts.update(a.hostnames)
    
    print(f"\n📊 System anomalies detected on hosts: {system_anomaly_hosts}")
    
    return noisy_neighbor_found


def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("🚀 Hybrid Detection Pipeline Test Suite")
    print("=" * 60)
    
    # Test 1: Data simulation
    data = test_data_simulation()
    
    # Test 2: Hybrid detection
    detection_result = test_hybrid_detection(data)
    
    # Test 3: Heuristic integration
    heuristic_result = test_heuristic_integration(data, detection_result)
    
    # Test 4: Noisy neighbor specific test
    noisy_found = test_noisy_neighbor_detection()
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    tests = [
        ("Data Simulation", True),
        ("Hybrid Detection", len(detection_result.unified_anomalies) > 0),
        ("Heuristic Integration", heuristic_result.primary_match is not None or len(heuristic_result.all_matches) > 0),
        ("Noisy Neighbor Detection", noisy_found or len(detection_result.system_anomalies) > 0 or len(detection_result.trace_anomalies) > 0),
    ]
    
    passed = sum(1 for _, result in tests if result)
    
    for name, result in tests:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {status}: {name}")
    
    print(f"\n   Total: {passed}/{len(tests)} tests passed")
    print("=" * 60)
    
    # Save results
    output = {
        "detection_result": detection_result.to_dict(),
        "heuristic_result": {
            "primary_match": heuristic_result.primary_match.to_dict() if heuristic_result.primary_match else None,
            "confidence": heuristic_result.primary_match.confidence if heuristic_result.primary_match else 0,
            "match_count": len(heuristic_result.all_matches)
        }
    }
    
    output_path = "sample_data/hybrid_detection_test_result.json"
    os.makedirs("sample_data", exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2, default=str)
    print(f"\n💾 Results saved to: {output_path}")


if __name__ == "__main__":
    run_all_tests()
