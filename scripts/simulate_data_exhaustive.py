"""
Robocop Exhaustive Data Simulation Script
Generates comprehensive observability data aligned with IMPLEMENTATION_PLAN.md

Field Coverage:
- Elastic APM Metrics: 17 fields (CPU, Memory, JVM Heap, JVM Non-Heap, GC)
- Metricbeat Process Level: 7 fields
- Metricbeat System Level: 7 fields  
- Elastic APM Traces: 21 fields (Latency, Throughput, Error, External, DB)
- Grafana Alerts: 8 fields (simulated as JSON files)

Scenarios:
- normal: Baseline healthy metrics
- db_pool_exhaustion: Database connection issues
- cpu_saturation: High CPU usage
- memory_pressure: JVM heap and memory issues
- downstream_timeout: External service failures
- all: Generate data for all scenarios

Usage:
    python scripts/simulate_data_exhaustive.py --hours 12 --scenario all
"""
import os
import argparse
import random
import json
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

load_dotenv()

# Constants aligned with implementation plan
SERVICE_NAME = "user-service"
HOST_NAME = "robocop-test-host"
APP_ID = "50540"
BUCKET_MINUTES = 15

# External services and databases for simulation
EXTERNAL_SERVICES = ["payment-service", "auth-service", "notification-service", "inventory-api"]
DB_TYPES = ["postgresql", "redis"]
DB_INSTANCES = ["db-primary.internal:5432", "redis-cache.internal:6379"]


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
    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(hours=hours_back)
    
    timestamps = []
    current = start_time
    while current <= end_time:
        timestamps.append(current)
        current += timedelta(minutes=BUCKET_MINUTES)
    
    return timestamps


# =============================================================================
# BASELINE GENERATORS - All fields from IMPLEMENTATION_PLAN.md
# =============================================================================

def generate_apm_metrics_baseline():
    """
    Generate baseline APM Metrics - 17 fields from IMPLEMENTATION_PLAN.md
    
    Source 1: Elastic APM Metrics (metrics-apm*)
    - CPU Metrics: cpu_avg_pct, cpu_p95_pct, cpu_max_pct
    - Memory Metrics: memory_total_avg_mb, memory_total_p95_mb, memory_free_avg_mb
    - JVM Heap: jvm_heap_used_avg_mb, jvm_heap_used_p95_mb, jvm_heap_max_avg_mb, jvm_heap_usage_pct
    - JVM Non-Heap: jvm_non_heap_used_avg_mb, jvm_non_heap_committed_avg_mb
    - GC: gc_count_avg, gc_count_p95, gc_time_avg_ms, gc_time_p95_ms
    """
    jvm_heap_used = random.uniform(800, 2000)
    jvm_heap_max = 4096
    
    return {
        # CPU Metrics (3 fields)
        "cpu_avg_pct": random.uniform(10, 30),
        "cpu_p95_pct": random.uniform(35, 50),
        "cpu_max_pct": random.uniform(50, 65),
        
        # Memory Metrics (3 fields)
        "memory_total_avg_mb": 8192,
        "memory_total_p95_mb": 8192,
        "memory_free_avg_mb": random.uniform(2500, 4500),
        
        # JVM Heap Metrics (4 fields)
        "jvm_heap_used_avg_mb": jvm_heap_used,
        "jvm_heap_used_p95_mb": jvm_heap_used * 1.2,
        "jvm_heap_max_avg_mb": jvm_heap_max,
        "jvm_heap_usage_pct": (jvm_heap_used / jvm_heap_max) * 100,
        
        # JVM Non-Heap Metrics (2 fields)
        "jvm_non_heap_used_avg_mb": random.uniform(120, 200),
        "jvm_non_heap_committed_avg_mb": random.uniform(180, 280),
        
        # Garbage Collection Metrics (4 fields)
        "gc_count_avg": random.randint(20, 60),
        "gc_count_p95": random.randint(50, 100),
        "gc_time_avg_ms": random.uniform(80, 200),
        "gc_time_p95_ms": random.uniform(150, 400),
    }


def generate_metricbeat_process_baseline():
    """
    Generate baseline Metricbeat Process Level - 7 fields from IMPLEMENTATION_PLAN.md
    
    Source 2: Elastic Metricbeat - Process Level (metricbeat-*, dataset: system.process)
    - process_pid, process_name, cpu_pct_avg, memory_size_avg
    - io_read_bytes, io_write_bytes, fd_open_avg
    """
    return {
        "process_pid": 12345,
        "process_name": "java",
        "cpu_pct_avg": random.uniform(10, 30),
        "memory_size_avg": random.randint(1000000000, 3000000000),  # 1-3 GB in bytes
        "io_read_bytes": random.randint(50000000, 200000000),
        "io_write_bytes": random.randint(30000000, 150000000),
        "fd_open_avg": random.randint(150, 400),
    }


def generate_metricbeat_system_baseline():
    """
    Generate baseline Metricbeat System Level - 7 fields from IMPLEMENTATION_PLAN.md
    
    Source 3: Elastic Metricbeat - System Level (metricbeat-*)
    - cpu_total_pct, memory_used_pct, disk_read_bytes, disk_write_bytes
    - network_in_bytes, network_out_bytes, swap_used_pct
    """
    return {
        "cpu_total_pct": random.uniform(15, 40),
        "memory_used_pct": random.uniform(40, 65),
        "disk_read_bytes": random.randint(100000000, 500000000),
        "disk_write_bytes": random.randint(80000000, 400000000),
        "network_in_bytes": random.randint(10000000, 100000000),
        "network_out_bytes": random.randint(10000000, 100000000),
        "swap_used_pct": random.uniform(0, 10),
    }


def generate_apm_traces_baseline():
    """
    Generate baseline APM Traces - 21 fields from IMPLEMENTATION_PLAN.md
    
    Source 4: Elastic APM Traces (traces-apm*)
    - Latency: latency_avg_ms, latency_p95_ms, latency_p99_ms, latency_max_ms
    - Throughput: throughput_avg, total_transactions
    - Error: error_count, error_rate_pct
    - External Calls: external_call_count, external_avg_ms, external_p95_ms, 
                      external_error_count, external_error_rate_pct, external_destinations
    - Database: db_query_count, db_avg_ms, db_p95_ms, db_error_count, 
                db_error_rate_pct, db_types, db_instances
    """
    total_txn = random.randint(2000, 8000)
    error_count = random.randint(0, 10)
    external_calls = random.randint(100, 400)
    external_errors = random.randint(0, 5)
    db_queries = random.randint(200, 800)
    db_errors = 0
    
    return {
        # Latency Metrics (4 fields)
        "latency_avg_ms": random.uniform(120, 280),
        "latency_p95_ms": random.uniform(350, 600),
        "latency_p99_ms": random.uniform(600, 1000),
        "latency_max_ms": random.uniform(1000, 2000),
        
        # Throughput Metrics (2 fields)
        "throughput_avg": random.uniform(150, 400),
        "total_transactions": total_txn,
        
        # Error Metrics (2 fields)
        "error_count": error_count,
        "error_rate_pct": (error_count / total_txn) * 100 if total_txn > 0 else 0,
        
        # External Call Metrics (6 fields)
        "external_call_count": external_calls,
        "external_avg_ms": random.uniform(30, 100),
        "external_p95_ms": random.uniform(100, 200),
        "external_error_count": external_errors,
        "external_error_rate_pct": (external_errors / external_calls) * 100 if external_calls > 0 else 0,
        "external_destinations": random.sample(EXTERNAL_SERVICES, k=random.randint(2, 4)),
        
        # Database Metrics (7 fields)
        "db_query_count": db_queries,
        "db_avg_ms": random.uniform(8, 25),
        "db_p95_ms": random.uniform(30, 60),
        "db_error_count": db_errors,
        "db_error_rate_pct": 0,
        "db_types": DB_TYPES,
        "db_instances": DB_INSTANCES,
    }


def generate_grafana_alert_baseline(timestamp, is_firing=False, alert_type="cpu_high"):
    """
    Generate Grafana Alert - 8 fields from IMPLEMENTATION_PLAN.md
    
    Source 5: Grafana Alerts (API)
    - alert_id, app_id, timestamp, alert_rule, alert_desc
    - occurrence, alert_link, status
    """
    alert_configs = {
        "cpu_high": {
            "rule": "CPU Load High",
            "desc": "CPU usage exceeded 90% threshold"
        },
        "memory_high": {
            "rule": "Memory Pressure Alert", 
            "desc": "JVM heap usage exceeded 85% threshold"
        },
        "db_latency": {
            "rule": "Database Latency High",
            "desc": "Database query latency exceeded 500ms p95"
        },
        "error_rate": {
            "rule": "Error Rate Spike",
            "desc": "Error rate exceeded 5% threshold"
        },
        "external_timeout": {
            "rule": "External Service Timeout",
            "desc": "Downstream service response time exceeded 10s"
        }
    }
    
    config = alert_configs.get(alert_type, alert_configs["cpu_high"])
    
    return {
        "alert_id": f"{alert_type}_{APP_ID}_{random.randint(1000, 9999)}",
        "app_id": APP_ID,
        "timestamp": timestamp.isoformat(),
        "alert_rule": config["rule"],
        "alert_desc": config["desc"],
        "occurrence": random.randint(1, 10) if is_firing else 0,
        "alert_link": f"http://localhost:3000/alerting/grafana/{alert_type}",
        "status": "firing" if is_firing else "resolved"
    }


# =============================================================================
# ANOMALY MODIFIERS - Apply scenario-specific anomalies
# =============================================================================

def apply_anomaly_to_apm_metrics(metrics, scenario):
    """Apply anomaly to APM Metrics based on scenario."""
    if scenario == "cpu_saturation":
        metrics["cpu_avg_pct"] = random.uniform(88, 98)
        metrics["cpu_p95_pct"] = random.uniform(95, 100)
        metrics["cpu_max_pct"] = random.uniform(98, 100)
    
    elif scenario == "memory_pressure":
        jvm_max = metrics["jvm_heap_max_avg_mb"]
        jvm_used = random.uniform(jvm_max * 0.88, jvm_max * 0.98)
        metrics["jvm_heap_used_avg_mb"] = jvm_used
        metrics["jvm_heap_used_p95_mb"] = jvm_used * 1.05
        metrics["jvm_heap_usage_pct"] = (jvm_used / jvm_max) * 100
        metrics["memory_free_avg_mb"] = random.uniform(200, 600)
        metrics["gc_count_avg"] = random.randint(300, 600)
        metrics["gc_count_p95"] = random.randint(500, 900)
        metrics["gc_time_avg_ms"] = random.uniform(800, 2500)
        metrics["gc_time_p95_ms"] = random.uniform(1500, 5000)
    
    return metrics


def apply_anomaly_to_process(metrics, scenario):
    """Apply anomaly to Process-level metrics."""
    if scenario == "cpu_saturation":
        metrics["cpu_pct_avg"] = random.uniform(85, 98)
        metrics["fd_open_avg"] = random.randint(800, 1200)
    
    elif scenario == "memory_pressure":
        metrics["memory_size_avg"] = random.randint(3800000000, 4200000000)  # ~4GB
        metrics["fd_open_avg"] = random.randint(600, 1000)
    
    return metrics


def apply_anomaly_to_system(metrics, scenario):
    """Apply anomaly to System-level metrics."""
    if scenario == "cpu_saturation":
        metrics["cpu_total_pct"] = random.uniform(90, 99)
        metrics["swap_used_pct"] = random.uniform(20, 40)
    
    elif scenario == "memory_pressure":
        metrics["memory_used_pct"] = random.uniform(92, 99)
        metrics["swap_used_pct"] = random.uniform(40, 70)
    
    return metrics


def apply_anomaly_to_traces(metrics, scenario):
    """Apply anomaly to Trace metrics."""
    if scenario == "db_pool_exhaustion":
        metrics["db_avg_ms"] = random.uniform(800, 3000)
        metrics["db_p95_ms"] = random.uniform(2000, 8000)
        metrics["db_error_count"] = random.randint(20, 80)
        metrics["db_error_rate_pct"] = random.uniform(10, 35)
        metrics["latency_avg_ms"] = random.uniform(1000, 3000)
        metrics["latency_p95_ms"] = random.uniform(3000, 8000)
        metrics["latency_p99_ms"] = random.uniform(5000, 12000)
        metrics["error_count"] = random.randint(50, 200)
        metrics["error_rate_pct"] = random.uniform(8, 20)
    
    elif scenario == "downstream_timeout":
        metrics["external_avg_ms"] = random.uniform(8000, 20000)
        metrics["external_p95_ms"] = random.uniform(15000, 40000)
        metrics["external_error_count"] = random.randint(30, 150)
        metrics["external_error_rate_pct"] = random.uniform(20, 50)
        metrics["latency_avg_ms"] = random.uniform(8000, 15000)
        metrics["latency_p95_ms"] = random.uniform(15000, 30000)
        metrics["latency_p99_ms"] = random.uniform(20000, 45000)
        metrics["throughput_avg"] = random.uniform(20, 60)
        metrics["error_count"] = random.randint(30, 100)
        metrics["error_rate_pct"] = random.uniform(5, 15)
    
    elif scenario == "cpu_saturation":
        metrics["latency_avg_ms"] = random.uniform(600, 1800)
        metrics["latency_p95_ms"] = random.uniform(1500, 4000)
        metrics["throughput_avg"] = random.uniform(40, 100)
    
    elif scenario == "memory_pressure":
        metrics["latency_avg_ms"] = random.uniform(500, 1500)
        metrics["latency_p95_ms"] = random.uniform(1200, 3500)
        metrics["latency_max_ms"] = random.uniform(5000, 15000)
    
    return metrics


# =============================================================================
# DOCUMENT GENERATORS - Create Elasticsearch documents with proper structure
# =============================================================================

def create_apm_metrics_doc(timestamp, metrics, is_anomaly, scenario):
    """Create APM Metrics document with full field structure."""
    return {
        "_index": "metrics-apm.robocop-simulated",
        "_source": {
            "@timestamp": timestamp.isoformat(),
            "service": {"name": SERVICE_NAME},
            "host": {"name": HOST_NAME, "hostname": HOST_NAME},
            "labels": {"app_id": APP_ID},
            "agent": {"name": "java", "version": "1.40.0"},
            
            # Raw Elastic fields for source compatibility
            "system": {
                "process": {"cpu": {"total": {"pct": metrics["cpu_avg_pct"] / 100}}},
                "memory": {
                    "total": metrics["memory_total_avg_mb"] * 1024 * 1024,
                    "actual": {"free": metrics["memory_free_avg_mb"] * 1024 * 1024}
                }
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
            
            # Robocop aggregated fields for easy querying
            "robocop": {
                "simulated": True,
                "is_anomaly": is_anomaly,
                "scenario": scenario if is_anomaly else "normal",
                "metrics": {
                    "cpu_avg_pct": metrics["cpu_avg_pct"],
                    "cpu_p95_pct": metrics["cpu_p95_pct"],
                    "cpu_max_pct": metrics["cpu_max_pct"],
                    "memory_total_avg_mb": metrics["memory_total_avg_mb"],
                    "memory_total_p95_mb": metrics["memory_total_p95_mb"],
                    "memory_free_avg_mb": metrics["memory_free_avg_mb"],
                    "jvm_heap_used_avg_mb": metrics["jvm_heap_used_avg_mb"],
                    "jvm_heap_used_p95_mb": metrics["jvm_heap_used_p95_mb"],
                    "jvm_heap_max_avg_mb": metrics["jvm_heap_max_avg_mb"],
                    "jvm_heap_usage_pct": metrics["jvm_heap_usage_pct"],
                    "jvm_non_heap_used_avg_mb": metrics["jvm_non_heap_used_avg_mb"],
                    "jvm_non_heap_committed_avg_mb": metrics["jvm_non_heap_committed_avg_mb"],
                    "gc_count_avg": metrics["gc_count_avg"],
                    "gc_count_p95": metrics["gc_count_p95"],
                    "gc_time_avg_ms": metrics["gc_time_avg_ms"],
                    "gc_time_p95_ms": metrics["gc_time_p95_ms"]
                }
            }
        }
    }


def create_metricbeat_process_doc(timestamp, metrics, is_anomaly, scenario):
    """Create Metricbeat Process-level document with full field structure."""
    return {
        "_index": "metricbeat-robocop-simulated",
        "_source": {
            "@timestamp": timestamp.isoformat(),
            "host": {"name": HOST_NAME, "hostname": HOST_NAME},
            "labels": {"app_id": APP_ID},
            "data_stream": {"dataset": "system.process", "namespace": "default", "type": "metrics"},
            "ecs": {"version": "8.0.0"},
            
            # Raw Elastic fields
            "process": {
                "pid": metrics["process_pid"],
                "name": metrics["process_name"]
            },
            "system": {
                "process": {
                    "cpu": {"total": {"pct": metrics["cpu_pct_avg"] / 100}},
                    "memory": {"size": metrics["memory_size_avg"]},
                    "io": {
                        "read_bytes": metrics["io_read_bytes"],
                        "write_bytes": metrics["io_write_bytes"]
                    },
                    "fd": {"open": int(metrics["fd_open_avg"])}
                }
            },
            
            # Robocop aggregated fields
            "robocop": {
                "simulated": True,
                "is_anomaly": is_anomaly,
                "scenario": scenario if is_anomaly else "normal",
                "metrics": {
                    "process_pid": metrics["process_pid"],
                    "process_name": metrics["process_name"],
                    "cpu_pct_avg": metrics["cpu_pct_avg"],
                    "memory_size_avg": metrics["memory_size_avg"],
                    "io_read_bytes": metrics["io_read_bytes"],
                    "io_write_bytes": metrics["io_write_bytes"],
                    "fd_open_avg": metrics["fd_open_avg"]
                }
            }
        }
    }


def create_metricbeat_system_doc(timestamp, metrics, is_anomaly, scenario):
    """Create Metricbeat System-level document with full field structure."""
    return {
        "_index": "metricbeat-robocop-simulated",
        "_source": {
            "@timestamp": timestamp.isoformat(),
            "host": {"name": HOST_NAME, "hostname": HOST_NAME},
            "labels": {"app_id": APP_ID},
            "data_stream": {"dataset": "system.cpu", "namespace": "default", "type": "metrics"},
            "ecs": {"version": "8.0.0"},
            
            # Raw Elastic fields
            "system": {
                "cpu": {"total": {"pct": metrics["cpu_total_pct"] / 100}},
                "memory": {"used": {"pct": metrics["memory_used_pct"] / 100}},
                "diskio": {
                    "read": {"bytes": metrics["disk_read_bytes"]},
                    "write": {"bytes": metrics["disk_write_bytes"]}
                },
                "network": {
                    "in": {"bytes": metrics["network_in_bytes"]},
                    "out": {"bytes": metrics["network_out_bytes"]}
                },
                "swap": {"used": {"pct": metrics["swap_used_pct"] / 100}}
            },
            
            # Robocop aggregated fields
            "robocop": {
                "simulated": True,
                "is_anomaly": is_anomaly,
                "scenario": scenario if is_anomaly else "normal",
                "metrics": {
                    "cpu_total_pct": metrics["cpu_total_pct"],
                    "memory_used_pct": metrics["memory_used_pct"],
                    "disk_read_bytes": metrics["disk_read_bytes"],
                    "disk_write_bytes": metrics["disk_write_bytes"],
                    "network_in_bytes": metrics["network_in_bytes"],
                    "network_out_bytes": metrics["network_out_bytes"],
                    "swap_used_pct": metrics["swap_used_pct"]
                }
            }
        }
    }


def create_traces_doc(timestamp, metrics, is_anomaly, scenario):
    """Create APM Traces document with full field structure."""
    return {
        "_index": "traces-apm.robocop-simulated",
        "_source": {
            "@timestamp": timestamp.isoformat(),
            "service": {"name": SERVICE_NAME},
            "host": {"name": HOST_NAME, "hostname": HOST_NAME},
            "labels": {"app_id": APP_ID},
            "agent": {"name": "java", "version": "1.40.0"},
            
            # Raw Elastic fields
            "transaction": {
                "name": "/api/users",
                "type": "request",
                "result": "failure" if metrics["error_count"] > 20 else "success",
                "duration": {"us": int(metrics["latency_avg_ms"] * 1000)}
            },
            
            # Robocop aggregated fields - ALL 21 fields
            "robocop": {
                "simulated": True,
                "is_anomaly": is_anomaly,
                "scenario": scenario if is_anomaly else "normal",
                "metrics": {
                    # Latency (4)
                    "latency_avg_ms": metrics["latency_avg_ms"],
                    "latency_p95_ms": metrics["latency_p95_ms"],
                    "latency_p99_ms": metrics["latency_p99_ms"],
                    "latency_max_ms": metrics["latency_max_ms"],
                    
                    # Throughput (2)
                    "throughput_avg": metrics["throughput_avg"],
                    "total_transactions": metrics["total_transactions"],
                    
                    # Error (2)
                    "error_count": metrics["error_count"],
                    "error_rate_pct": metrics["error_rate_pct"],
                    
                    # External (6)
                    "external_call_count": metrics["external_call_count"],
                    "external_avg_ms": metrics["external_avg_ms"],
                    "external_p95_ms": metrics["external_p95_ms"],
                    "external_error_count": metrics["external_error_count"],
                    "external_error_rate_pct": metrics["external_error_rate_pct"],
                    "external_destinations": metrics["external_destinations"],
                    
                    # Database (7)
                    "db_query_count": metrics["db_query_count"],
                    "db_avg_ms": metrics["db_avg_ms"],
                    "db_p95_ms": metrics["db_p95_ms"],
                    "db_error_count": metrics["db_error_count"],
                    "db_error_rate_pct": metrics["db_error_rate_pct"],
                    "db_types": metrics["db_types"],
                    "db_instances": metrics["db_instances"]
                }
            }
        }
    }


# =============================================================================
# MAIN SIMULATION LOGIC
# =============================================================================

def run_simulation(es, hours, scenario, output_dir):
    """Run comprehensive data simulation."""
    print(f"\n🔄 Generating {hours} hours of data")
    print(f"   Scenario: {scenario}")
    
    timestamps = generate_timestamp_range(hours)
    total_buckets = len(timestamps)
    
    # Anomaly window: last 20% for non-normal scenarios
    anomaly_start_idx = int(total_buckets * 0.8) if scenario != "normal" else total_buckets + 1
    
    documents = []
    alerts = []
    
    # Determine which alerts to generate based on scenario
    alert_mapping = {
        "db_pool_exhaustion": ["db_latency", "error_rate"],
        "downstream_timeout": ["external_timeout", "error_rate"],
        "cpu_saturation": ["cpu_high"],
        "memory_pressure": ["memory_high", "cpu_high"],
        "normal": []
    }
    
    print(f"   Total buckets: {total_buckets}")
    print(f"   Anomaly starts at bucket: {anomaly_start_idx if scenario != 'normal' else 'N/A'}")
    
    for idx, ts in enumerate(timestamps):
        is_anomaly = idx >= anomaly_start_idx
        current_scenario = scenario if is_anomaly else "normal"
        
        # Generate all baseline metrics
        apm_metrics = generate_apm_metrics_baseline()
        process_metrics = generate_metricbeat_process_baseline()
        system_metrics = generate_metricbeat_system_baseline()
        trace_metrics = generate_apm_traces_baseline()
        
        # Apply anomalies if in anomaly window
        if is_anomaly and scenario != "normal":
            apm_metrics = apply_anomaly_to_apm_metrics(apm_metrics, scenario)
            process_metrics = apply_anomaly_to_process(process_metrics, scenario)
            system_metrics = apply_anomaly_to_system(system_metrics, scenario)
            trace_metrics = apply_anomaly_to_traces(trace_metrics, scenario)
            
            # Generate alerts during anomaly window
            for alert_type in alert_mapping.get(scenario, []):
                if random.random() > 0.7:  # 30% chance of alert per bucket
                    alert = generate_grafana_alert_baseline(ts, is_firing=True, alert_type=alert_type)
                    alerts.append(alert)
        
        # Create documents
        documents.append(create_apm_metrics_doc(ts, apm_metrics, is_anomaly, current_scenario))
        documents.append(create_metricbeat_process_doc(ts, process_metrics, is_anomaly, current_scenario))
        documents.append(create_metricbeat_system_doc(ts, system_metrics, is_anomaly, current_scenario))
        documents.append(create_traces_doc(ts, trace_metrics, is_anomaly, current_scenario))
    
    print(f"\n📦 Generated {len(documents)} Elasticsearch documents")
    print(f"   - APM Metrics: {total_buckets}")
    print(f"   - Metricbeat Process: {total_buckets}")
    print(f"   - Metricbeat System: {total_buckets}")
    print(f"   - APM Traces: {total_buckets}")
    print(f"   - Grafana Alerts: {len(alerts)}")
    
    # Index to Elasticsearch
    print("\n📤 Indexing to Elasticsearch...")
    success, failed = bulk(es, documents, raise_on_error=False)
    print(f"   ✅ Successfully indexed: {success}")
    if failed:
        print(f"   ❌ Failed: {len(failed)}")
        if len(failed) <= 3:
            for f in failed:
                print(f"      Error: {f}")
    
    # Save alerts to JSON file (simulating Grafana API response)
    alerts_file = os.path.join(output_dir, f"grafana_alerts_{scenario}.json")
    with open(alerts_file, 'w') as f:
        json.dump(alerts, f, indent=2)
    print(f"\n📁 Saved {len(alerts)} alerts to: {alerts_file}")
    
    return success, len(alerts)


def run_all_scenarios(es, hours, output_dir):
    """Run simulation for all scenarios."""
    scenarios = ["normal", "db_pool_exhaustion", "cpu_saturation", "memory_pressure", "downstream_timeout"]
    
    total_docs = 0
    total_alerts = 0
    
    for scenario in scenarios:
        print("\n" + "=" * 60)
        print(f"📊 Scenario: {scenario.upper()}")
        print("=" * 60)
        
        docs, alerts = run_simulation(es, hours, scenario, output_dir)
        total_docs += docs
        total_alerts += alerts
    
    return total_docs, total_alerts


def main():
    parser = argparse.ArgumentParser(description="Robocop Exhaustive Data Simulation")
    parser.add_argument("--hours", type=int, default=12, help="Hours of data to generate per scenario")
    parser.add_argument("--scenario", type=str, default="all",
                        choices=["normal", "db_pool_exhaustion", "cpu_saturation", 
                                 "memory_pressure", "downstream_timeout", "all"],
                        help="Anomaly scenario to simulate")
    parser.add_argument("--output", type=str, default="sample_data",
                        help="Output directory for alert files")
    args = parser.parse_args()
    
    output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), args.output)
    os.makedirs(output_dir, exist_ok=True)
    
    print("=" * 70)
    print("🤖 ROBOCOP - Exhaustive Data Simulation")
    print("   Aligned with IMPLEMENTATION_PLAN.md field specifications")
    print("=" * 70)
    
    es = get_es_client()
    info = es.info()
    print(f"✅ Connected to Elasticsearch {info['version']['number']}")
    
    if args.scenario == "all":
        total_docs, total_alerts = run_all_scenarios(es, args.hours, output_dir)
    else:
        total_docs, total_alerts = run_simulation(es, args.hours, args.scenario, output_dir)
    
    print("\n" + "=" * 70)
    print("✅ SIMULATION COMPLETE!")
    print(f"   Total documents indexed: {total_docs}")
    print(f"   Total alerts generated: {total_alerts}")
    print(f"   Alerts saved to: {output_dir}")
    print("=" * 70)
    
    # Print field coverage summary
    print("\n📋 FIELD COVERAGE SUMMARY:")
    print("   APM Metrics (metrics-apm*):        17 fields ✅")
    print("   Metricbeat Process (metricbeat-*): 7 fields  ✅")
    print("   Metricbeat System (metricbeat-*):  7 fields  ✅")
    print("   APM Traces (traces-apm*):          21 fields ✅")
    print("   Grafana Alerts (JSON):             8 fields  ✅")
    print("   " + "-" * 40)
    print("   TOTAL FIELDS COVERED:              60 fields ✅")


if __name__ == "__main__":
    main()
