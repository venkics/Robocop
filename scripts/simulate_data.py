"""
Robocop Data Simulation Script
Generates simulated observability data for testing the RCA system.

This script creates:
1. Elastic APM Metrics (metrics-apm*)
2. Metricbeat Process Level (metricbeat-*)
3. Metricbeat System Level (metricbeat-*)
4. Elastic APM Traces (traces-apm*)

Usage:
    python scripts/simulate_data.py --hours 12 --scenario normal
    python scripts/simulate_data.py --hours 12 --scenario db_pool_exhaustion
    python scripts/simulate_data.py --hours 12 --scenario cpu_saturation
    python scripts/simulate_data.py --hours 12 --scenario memory_pressure
"""
import os
import argparse
import random
from datetime import datetime, timedelta
from dotenv import load_dotenv
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk
import json

load_dotenv()

# Constants
SERVICE_NAME = "user-service"
HOST_NAME = "robocop-test-host"
APP_ID = "50540"
BUCKET_MINUTES = 15


def get_es_client():
    """Get Elasticsearch client."""
    host = os.getenv("ELASTIC_HOST")
    api_key = os.getenv("ELASTIC_API_KEY")
    
    return Elasticsearch(
        hosts=[host],
        api_key=api_key,
        verify_certs=True
    )


def generate_timestamp_range(hours_back):
    """Generate timestamps for the specified lookback period."""
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=hours_back)
    
    timestamps = []
    current = start_time
    while current <= end_time:
        timestamps.append(current)
        current += timedelta(minutes=BUCKET_MINUTES)
    
    return timestamps


def generate_baseline_metrics():
    """Generate normal baseline metrics."""
    return {
        "cpu_avg_pct": random.uniform(5, 25),
        "cpu_p95_pct": random.uniform(30, 45),
        "cpu_max_pct": random.uniform(40, 60),
        "memory_total_avg_mb": 8192,
        "memory_total_p95_mb": 8192,
        "memory_free_avg_mb": random.uniform(2000, 4000),
        "jvm_heap_used_avg_mb": random.uniform(500, 1500),
        "jvm_heap_used_p95_mb": random.uniform(1000, 2000),
        "jvm_heap_max_avg_mb": 4096,
        "jvm_heap_usage_pct": random.uniform(20, 50),
        "jvm_non_heap_used_avg_mb": random.uniform(100, 200),
        "jvm_non_heap_committed_avg_mb": random.uniform(150, 250),
        "gc_count_avg": random.randint(10, 50),
        "gc_count_p95": random.randint(40, 80),
        "gc_time_avg_ms": random.uniform(50, 150),
        "gc_time_p95_ms": random.uniform(100, 300),
    }


def generate_baseline_traces():
    """Generate normal baseline trace metrics."""
    return {
        "latency_avg_ms": random.uniform(100, 250),
        "latency_p95_ms": random.uniform(300, 500),
        "latency_p99_ms": random.uniform(500, 800),
        "latency_max_ms": random.uniform(800, 1500),
        "throughput_avg": random.uniform(100, 300),
        "total_transactions": random.randint(1000, 5000),
        "error_count": random.randint(0, 5),
        "error_rate_pct": random.uniform(0, 1),
        "external_call_count": random.randint(50, 200),
        "external_avg_ms": random.uniform(20, 80),
        "external_p95_ms": random.uniform(80, 150),
        "external_error_count": random.randint(0, 2),
        "external_error_rate_pct": random.uniform(0, 0.5),
        "db_query_count": random.randint(100, 500),
        "db_avg_ms": random.uniform(5, 20),
        "db_p95_ms": random.uniform(20, 50),
        "db_error_count": 0,
        "db_error_rate_pct": 0,
    }


def apply_anomaly(metrics, scenario, is_anomaly_window):
    """Apply anomaly patterns to metrics based on scenario."""
    if not is_anomaly_window:
        return metrics
    
    if scenario == "db_pool_exhaustion":
        metrics["db_avg_ms"] = random.uniform(500, 2000)
        metrics["db_p95_ms"] = random.uniform(1000, 5000)
        metrics["db_error_count"] = random.randint(10, 50)
        metrics["db_error_rate_pct"] = random.uniform(10, 30)
        metrics["latency_avg_ms"] = random.uniform(800, 2000)
        metrics["latency_p95_ms"] = random.uniform(2000, 5000)
        metrics["error_count"] = random.randint(20, 100)
        metrics["error_rate_pct"] = random.uniform(5, 15)
    
    elif scenario == "cpu_saturation":
        metrics["cpu_avg_pct"] = random.uniform(85, 98)
        metrics["cpu_p95_pct"] = random.uniform(92, 99)
        metrics["cpu_max_pct"] = random.uniform(95, 100)
        metrics["latency_avg_ms"] = random.uniform(500, 1500)
        metrics["latency_p95_ms"] = random.uniform(1500, 3000)
        metrics["throughput_avg"] = random.uniform(30, 80)
    
    elif scenario == "memory_pressure":
        metrics["jvm_heap_usage_pct"] = random.uniform(90, 98)
        metrics["jvm_heap_used_avg_mb"] = random.uniform(3800, 4000)
        metrics["gc_count_avg"] = random.randint(200, 500)
        metrics["gc_time_avg_ms"] = random.uniform(500, 2000)
        metrics["gc_time_p95_ms"] = random.uniform(1000, 5000)
        metrics["memory_free_avg_mb"] = random.uniform(100, 500)
        metrics["latency_avg_ms"] = random.uniform(400, 1000)
    
    elif scenario == "downstream_timeout":
        metrics["external_avg_ms"] = random.uniform(5000, 15000)
        metrics["external_p95_ms"] = random.uniform(10000, 30000)
        metrics["external_error_count"] = random.randint(20, 100)
        metrics["external_error_rate_pct"] = random.uniform(15, 40)
        metrics["latency_avg_ms"] = random.uniform(5000, 12000)
        metrics["latency_p95_ms"] = random.uniform(10000, 25000)
        metrics["throughput_avg"] = random.uniform(20, 50)
    
    return metrics


def generate_apm_metrics_doc(timestamp, metrics, is_anomaly):
    """Generate an APM metrics document."""
    return {
        "_index": "metrics-apm.simulated-default",
        "_source": {
            "@timestamp": timestamp.isoformat() + "Z",
            "service": {"name": SERVICE_NAME},
            "host": {"name": HOST_NAME},
            "labels": {"app_id": APP_ID},
            "system": {
                "process": {"cpu": {"total": {"pct": metrics["cpu_avg_pct"] / 100}}},
                "memory": {"total": metrics["memory_total_avg_mb"] * 1024 * 1024}
            },
            "jvm": {
                "memory": {
                    "heap": {
                        "used": metrics["jvm_heap_used_avg_mb"] * 1024 * 1024,
                        "max": metrics["jvm_heap_max_avg_mb"] * 1024 * 1024
                    },
                    "non_heap": {
                        "used": metrics["jvm_non_heap_used_avg_mb"] * 1024 * 1024,
                        "committed": metrics["jvm_non_heap_committed_avg_mb"] * 1024 * 1024
                    }
                },
                "gc": {
                    "count": metrics["gc_count_avg"],
                    "time": int(metrics["gc_time_avg_ms"])
                }
            },
            "robocop": {
                "simulated": True,
                "is_anomaly": is_anomaly,
                "aggregated": {
                    "cpu_avg_pct": metrics["cpu_avg_pct"],
                    "cpu_p95_pct": metrics["cpu_p95_pct"],
                    "cpu_max_pct": metrics["cpu_max_pct"],
                    "memory_free_avg_mb": metrics["memory_free_avg_mb"],
                    "jvm_heap_usage_pct": metrics["jvm_heap_usage_pct"],
                    "gc_count_p95": metrics["gc_count_p95"],
                    "gc_time_p95_ms": metrics["gc_time_p95_ms"]
                }
            }
        }
    }


def generate_traces_doc(timestamp, metrics, is_anomaly):
    """Generate an APM traces document."""
    return {
        "_index": "traces-apm.simulated-default",
        "_source": {
            "@timestamp": timestamp.isoformat() + "Z",
            "service": {"name": SERVICE_NAME},
            "host": {"name": HOST_NAME},
            "labels": {"app_id": APP_ID},
            "transaction": {
                "name": "/api/users",
                "type": "request",
                "result": "failure" if metrics["error_count"] > 10 else "success",
                "duration": {"us": int(metrics["latency_avg_ms"] * 1000)}
            },
            "robocop": {
                "simulated": True,
                "is_anomaly": is_anomaly,
                "aggregated": {
                    "latency_avg_ms": metrics["latency_avg_ms"],
                    "latency_p95_ms": metrics["latency_p95_ms"],
                    "latency_p99_ms": metrics["latency_p99_ms"],
                    "latency_max_ms": metrics["latency_max_ms"],
                    "throughput_avg": metrics["throughput_avg"],
                    "total_transactions": metrics["total_transactions"],
                    "error_count": metrics["error_count"],
                    "error_rate_pct": metrics["error_rate_pct"],
                    "external_call_count": metrics["external_call_count"],
                    "external_avg_ms": metrics["external_avg_ms"],
                    "external_p95_ms": metrics["external_p95_ms"],
                    "external_error_count": metrics["external_error_count"],
                    "external_error_rate_pct": metrics["external_error_rate_pct"],
                    "db_query_count": metrics["db_query_count"],
                    "db_avg_ms": metrics["db_avg_ms"],
                    "db_p95_ms": metrics["db_p95_ms"],
                    "db_error_count": metrics["db_error_count"],
                    "db_error_rate_pct": metrics["db_error_rate_pct"]
                }
            }
        }
    }


def generate_metricbeat_system_doc(timestamp, metrics, is_anomaly):
    """Generate a Metricbeat system-level document."""
    return {
        "_index": "metricbeat-simulated",
        "_source": {
            "@timestamp": timestamp.isoformat() + "Z",
            "host": {"name": HOST_NAME},
            "labels": {"app_id": APP_ID},
            "data_stream": {"dataset": "system.cpu"},
            "system": {
                "cpu": {"total": {"pct": metrics["cpu_avg_pct"] / 100}},
                "memory": {"used": {"pct": (1 - metrics["memory_free_avg_mb"] / metrics["memory_total_avg_mb"])}},
                "swap": {"used": {"pct": random.uniform(0, 0.1)}},
                "diskio": {
                    "read": {"bytes": random.randint(100000, 1000000)},
                    "write": {"bytes": random.randint(100000, 1000000)}
                },
                "network": {
                    "in": {"bytes": random.randint(1000000, 10000000)},
                    "out": {"bytes": random.randint(1000000, 10000000)}
                }
            },
            "robocop": {
                "simulated": True,
                "is_anomaly": is_anomaly
            }
        }
    }


def generate_metricbeat_process_doc(timestamp, metrics, is_anomaly):
    """Generate a Metricbeat process-level document."""
    return {
        "_index": "metricbeat-simulated",
        "_source": {
            "@timestamp": timestamp.isoformat() + "Z",
            "host": {"name": HOST_NAME},
            "labels": {"app_id": APP_ID},
            "data_stream": {"dataset": "system.process"},
            "process": {
                "pid": 12345,
                "name": "java"
            },
            "system": {
                "process": {
                    "cpu": {"total": {"pct": metrics["cpu_avg_pct"] / 100}},
                    "memory": {"size": int(metrics["jvm_heap_used_avg_mb"] * 1024 * 1024)},
                    "io": {
                        "read_bytes": random.randint(10000, 100000),
                        "write_bytes": random.randint(10000, 100000)
                    },
                    "fd": {"open": random.randint(100, 500)}
                }
            },
            "robocop": {
                "simulated": True,
                "is_anomaly": is_anomaly
            }
        }
    }


def run_simulation(es, hours, scenario):
    """Run the data simulation."""
    print(f"🔄 Generating {hours} hours of data with scenario: {scenario}")
    
    timestamps = generate_timestamp_range(hours)
    total_buckets = len(timestamps)
    
    # Define anomaly window (last 20% of time range for non-normal scenarios)
    anomaly_start_idx = int(total_buckets * 0.8) if scenario != "normal" else total_buckets + 1
    
    documents = []
    
    for idx, ts in enumerate(timestamps):
        is_anomaly = idx >= anomaly_start_idx
        
        # Generate base metrics
        base_metrics = generate_baseline_metrics()
        trace_metrics = generate_baseline_traces()
        
        # Apply anomaly if in anomaly window
        if is_anomaly:
            base_metrics = apply_anomaly(base_metrics, scenario, True)
            trace_metrics = apply_anomaly(trace_metrics, scenario, True)
        
        # Generate documents for each index
        documents.append(generate_apm_metrics_doc(ts, base_metrics, is_anomaly))
        documents.append(generate_traces_doc(ts, trace_metrics, is_anomaly))
        documents.append(generate_metricbeat_system_doc(ts, base_metrics, is_anomaly))
        documents.append(generate_metricbeat_process_doc(ts, base_metrics, is_anomaly))
    
    print(f"📦 Generated {len(documents)} documents")
    print(f"   - Time range: {timestamps[0]} to {timestamps[-1]}")
    if scenario != "normal":
        print(f"   - Anomaly window: last {int((1 - anomaly_start_idx/total_buckets) * 100)}% of data")
    
    # Bulk index documents
    print("📤 Indexing documents to Elasticsearch...")
    success, failed = bulk(es, documents, raise_on_error=False)
    
    print(f"✅ Successfully indexed: {success}")
    if failed:
        print(f"❌ Failed: {len(failed)}")
    
    return success


def main():
    parser = argparse.ArgumentParser(description="Robocop Data Simulation")
    parser.add_argument("--hours", type=int, default=12, help="Hours of data to generate")
    parser.add_argument("--scenario", type=str, default="normal",
                        choices=["normal", "db_pool_exhaustion", "cpu_saturation", 
                                 "memory_pressure", "downstream_timeout"],
                        help="Anomaly scenario to simulate")
    args = parser.parse_args()
    
    print("=" * 60)
    print("🤖 ROBOCOP - Data Simulation")
    print("=" * 60)
    
    es = get_es_client()
    
    # Verify connection
    info = es.info()
    print(f"✅ Connected to Elasticsearch {info['version']['number']}")
    
    # Run simulation
    run_simulation(es, args.hours, args.scenario)
    
    print("\n" + "=" * 60)
    print("✅ Simulation complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
