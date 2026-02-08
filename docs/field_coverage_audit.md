# Data Sources Field Coverage Audit

> **Purpose**: Compare fields in `sources_fields` reference against what's implemented in collectors and detection.

---

## Summary

| Data Source | Required Fields | Currently Implemented | Gap |
|-------------|-----------------|----------------------|-----|
| **Elastic Traces** | 32 fields | ~21 fields | **11 missing** |
| **Elastic Process** | 47 fields | 7 fields | **40 missing** |
| **Elastic System** | 64 fields | 7 fields | **57 missing** |
| **Grafana Alerts** | 6 fields | 6 fields | ✅ Complete |

---

## Elastic Traces (traces-apm*)

### Currently Implemented ✅
| Field | Source |
|-------|--------|
| timestamp | ✅ |
| service_name | ✅ |
| host_hostnames | ✅ |
| latency_avg_ms | ✅ |
| latency_p95_ms | ✅ |
| latency_max_ms | ✅ |
| latency_p99_ms | ✅ |
| error_count | ✅ |
| error_rate | ✅ → error_rate_pct |
| total_transactions | ✅ |
| external_call_count | ✅ |
| external_avg_ms | ✅ |
| external_p95_ms | ✅ |
| external_max_ms | ✅ |
| external_error_count | ✅ |
| external_error_rate | ✅ → external_error_rate_pct |
| external_destinations | ✅ |
| db_query_count | ✅ |
| db_avg_ms | ✅ |
| db_p95_ms | ✅ |
| db_max_ms | ✅ |
| db_error_count | ✅ |
| db_error_rate | ✅ → db_error_rate_pct |
| db_types | ✅ |
| db_instances | ✅ |

### Missing Fields ❌
| Field | Priority | Notes |
|-------|----------|-------|
| throughput_avg_ms | HIGH | Have throughput_avg but not ms |
| throughput_p95_ms | MEDIUM | Percentile versions |
| throughput_max_ms | MEDIUM | |
| throughput_p99_ms | MEDIUM | |
| external_p99_ms | LOW | p99 variants |
| db_p99 | LOW | p99 variant |

**Status**: ~80% complete, minor gaps in throughput metrics

---

## Elastic Process Metrics (metricbeat-*)

### Currently Implemented ✅
| Field | Notes |
|-------|-------|
| timestamp | ✅ |
| hostname | ✅ → host_name |
| pid | ✅ → process_pid |
| process_name | ✅ |
| cpu_pct_avg | ✅ |
| memory_size_avg | ✅ |
| io_read_bytes | ✅ |
| io_write_bytes | ✅ |
| fd_open_avg | ✅ |

### Missing Fields ❌
| Field | Priority | Use Case |
|-------|----------|----------|
| process_cmdline | LOW | Debugging |
| process_state | LOW | Zombie detection |
| user_name | LOW | Security |
| cpu_pct_p95 | HIGH | Anomaly detection |
| cpu_pct_max | HIGH | Peak detection |
| cpu_pct_p99 | MEDIUM | |
| cpu_norm_pct_* | LOW | Normalized CPU |
| memory_size_p95/max/p99 | HIGH | Memory peaks |
| memory_rss_bytes_* | HIGH | RSS tracking |
| memory_rss_pct_* | HIGH | RSS percentage |
| memory_share_* | LOW | Shared memory |
| io_read_char | LOW | Character I/O |
| io_write_char | LOW | |
| io_read_ops | MEDIUM | IOPS |
| io_write_ops | MEDIUM | |
| fd_open_p95/max/p99 | MEDIUM | FD exhaustion |
| fd_limit_soft | HIGH | FD limit for alerts |
| fd_limit_hard | HIGH | |
| num_threads_* | MEDIUM | Thread count |

**Status**: ~15% complete, needs significant expansion

---

## Elastic System Metrics (metricbeat-*)

### Currently Implemented ✅
| Field | Notes |
|-------|-------|
| timestamp | ✅ |
| hostname | ✅ → host_name |
| cpu_total_pct | ✅ → cpu_total_pct_avg |
| memory_used_pct | ✅ |
| disk_read_bytes | ✅ → diskio_read_bytes |
| disk_write_bytes | ✅ → diskio_write_bytes |
| network_in_bytes | ✅ |
| network_out_bytes | ✅ |
| swap_used_pct | ✅ |

### Missing Fields ❌ (Critical for RCA)
| Field | Priority | Use Case |
|-------|----------|----------|
| cpu_total_pct_p95/max/p99 | HIGH | CPU spike detection |
| cpu_user_pct_* | MEDIUM | User vs system CPU |
| cpu_system_pct_* | MEDIUM | Kernel activity |
| cpu_cores | LOW | Normalization |
| memory_total_bytes | HIGH | Capacity calculation |
| memory_used_bytes_* | HIGH | Absolute memory |
| memory_free_bytes_* | HIGH | Available memory |
| memory_actual_used_* | MEDIUM | Actual vs cached |
| swap_total | MEDIUM | Swap capacity |
| swap_used_bytes_* | MEDIUM | |
| swap_free_* | LOW | |
| diskio_read_count | MEDIUM | IOPS |
| diskio_write_count | MEDIUM | |
| diskio_io_time_ms | HIGH | Disk latency! |
| filesystem_* | HIGH | Disk space issues |
| network_in_packets | LOW | Packet count |
| network_out_packets | LOW | |
| network_in_errors | HIGH | Network errors! |
| network_out_errors | HIGH | |
| process_total | LOW | Process count |
| process_running | LOW | |
| process_sleeping | LOW | |
| process_zombie | MEDIUM | Zombie processes |

**Status**: ~10% complete, needs major expansion

---

## Grafana Alerts

### Implemented ✅
| Field | Status |
|-------|--------|
| alert_id | ✅ |
| app_id | ✅ |
| timestamp | ✅ |
| alert_rule | ✅ |
| alert_desc | ✅ |
| occurrence | ✅ |

**Status**: 100% complete ✅

---

## Impact on Heuristic Rules

### Current Heuristic Rules (6) vs Available Fields

| Rule ID | Required Fields | Currently Available | Gap Impact |
|---------|-----------------|--------------------|----|
| db_connection_exhaustion | db_avg_ms, error_rate_pct, latency_avg_ms | ✅ All available | None |
| memory_exhaustion | jvm_heap_usage_pct, gc_time_avg_ms, memory_used_pct | ⚠️ Missing JVM fields | Partial |
| downstream_timeout | external_avg_ms, external_error_rate_pct | ✅ All available | None |
| cpu_saturation | cpu_avg_pct, latency_avg_ms, throughput_avg | ✅ All available | None |
| error_rate_spike | error_rate_pct, latency_avg_ms, throughput_avg | ✅ All available | None |
| grafana_alert_only | N/A | ✅ | None |

### Additional Rules Possible With Missing Fields

If we implement the missing fields, we can add:
1. **Disk Space Exhaustion** (filesystem_used_pct)
2. **Disk I/O Saturation** (diskio_io_time_ms, io_read_ops, io_write_ops)
3. **Network Error Spike** (network_in_errors, network_out_errors)
4. **File Descriptor Exhaustion** (fd_open_avg vs fd_limit_soft)
5. **Thread Exhaustion** (num_threads_avg vs limit)
6. **Swap Thrashing** (swap_used_pct, memory_used_pct)
7. **Zombie Process Accumulation** (process_zombie)
8. **Memory Pressure with RSS** (memory_rss_pct_*)

---

## Recommendations

### Option A: Proceed with Current Fields (Quick)
- Keep existing 6 rules
- Add 9 more rules using **only available fields**
- Total: 15 rules

### Option B: Expand Collectors First (Thorough)
1. Update collectors to include all fields
2. Update data simulation
3. Then create 15+ comprehensive rules

### Questions for User

1. **Do you want to expand collectors first** or proceed with available fields?
2. **Are percentile fields (p95, p99, max) required** for detection, or is avg sufficient?
3. **For heuristics, should we focus on**:
   - Application-level (latency, errors, DB, external)
   - Infrastructure-level (CPU, memory, disk, network)
   - Both?
