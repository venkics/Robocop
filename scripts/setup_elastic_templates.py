#!/usr/bin/env python3
"""
Create proper index templates in Elasticsearch for Robocop simulated data.

This script creates index templates with proper field mappings (including .keyword
sub-fields) so that aggregation queries work correctly.

Run this BEFORE pushing sample data.

Usage:
    python scripts/setup_elastic_templates.py
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()


def create_templates():
    from elasticsearch import Elasticsearch
    
    es_host = os.getenv("ELASTIC_HOST")
    api_key = os.getenv("ELASTIC_API_KEY")
    
    if not es_host or not api_key:
        print("❌ ELASTIC_HOST and ELASTIC_API_KEY must be set in .env")
        sys.exit(1)
    
    es = Elasticsearch(hosts=[es_host], api_key=api_key)
    
    print("=" * 60)
    print("🔧 Setting Up Elasticsearch Index Templates")
    print("=" * 60)
    
    # Common text field mapping with keyword sub-field
    text_with_keyword = {
        "type": "text",
        "fields": {
            "keyword": {
                "type": "keyword",
                "ignore_above": 256
            }
        }
    }
    
    # APM Traces template
    traces_template = {
        "index_patterns": ["traces-apm.robocop*"],
        "priority": 100,
        "template": {
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 0
            },
            "mappings": {
                "properties": {
                    "@timestamp": {"type": "date"},
                    "service": {
                        "properties": {
                            "name": text_with_keyword
                        }
                    },
                    "host": {
                        "properties": {
                            "name": text_with_keyword,
                            "hostname": text_with_keyword
                        }
                    },
                    "labels": {
                        "properties": {
                            "app_id": {"type": "keyword"}
                        }
                    },
                    "transaction": {
                        "properties": {
                            "name": text_with_keyword,
                            "type": {"type": "keyword"},
                            "result": {"type": "keyword"},
                            "duration": {
                                "properties": {
                                    "us": {"type": "long"}
                                }
                            }
                        }
                    },
                    "span": {
                        "properties": {
                            "type": {"type": "keyword"},
                            "subtype": text_with_keyword,
                            "destination": {
                                "properties": {
                                    "service": {
                                        "properties": {
                                            "resource": text_with_keyword
                                        }
                                    }
                                }
                            },
                            "db": {
                                "properties": {
                                    "instance": text_with_keyword,
                                    "type": {"type": "keyword"}
                                }
                            },
                            "duration": {
                                "properties": {
                                    "us": {"type": "long"}
                                }
                            }
                        }
                    },
                    # Simulated metrics (pre-aggregated)
                    "latency_avg_ms": {"type": "float"},
                    "latency_p95_ms": {"type": "float"},
                    "latency_max_ms": {"type": "float"},
                    "db_avg_ms": {"type": "float"},
                    "db_p95_ms": {"type": "float"},
                    "db_error_rate": {"type": "float"},
                    "external_avg_ms": {"type": "float"},
                    "external_p95_ms": {"type": "float"},
                    "error_rate": {"type": "float"},
                    "throughput_avg_ms": {"type": "float"}
                }
            }
        }
    }
    
    # Metricbeat template
    metricbeat_template = {
        "index_patterns": ["metricbeat-robocop*"],
        "priority": 100,
        "template": {
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 0
            },
            "mappings": {
                "properties": {
                    "@timestamp": {"type": "date"},
                    "host": {
                        "properties": {
                            "name": text_with_keyword,
                            "hostname": text_with_keyword
                        }
                    },
                    "labels": {
                        "properties": {
                            "app_id": {"type": "keyword"}
                        }
                    },
                    "system": {
                        "properties": {
                            "cpu": {
                                "properties": {
                                    "total": {
                                        "properties": {
                                            "pct": {"type": "float"}
                                        }
                                    },
                                    "user": {
                                        "properties": {
                                            "pct": {"type": "float"}
                                        }
                                    },
                                    "system": {
                                        "properties": {
                                            "pct": {"type": "float"}
                                        }
                                    }
                                }
                            },
                            "memory": {
                                "properties": {
                                    "used": {
                                        "properties": {
                                            "pct": {"type": "float"}
                                        }
                                    },
                                    "swap": {
                                        "properties": {
                                            "used": {
                                                "properties": {
                                                    "pct": {"type": "float"}
                                                }
                                            }
                                        }
                                    }
                                }
                            },
                            "load": {
                                "properties": {
                                    "1": {"type": "float"},
                                    "5": {"type": "float"},
                                    "15": {"type": "float"}
                                }
                            },
                            "network": {
                                "properties": {
                                    "in": {
                                        "properties": {
                                            "bytes": {"type": "long"}
                                        }
                                    },
                                    "out": {
                                        "properties": {
                                            "bytes": {"type": "long"}
                                        }
                                    }
                                }
                            }
                        }
                    },
                    "process": {
                        "properties": {
                            "name": text_with_keyword,
                            "pid": {"type": "long"},
                            "cpu": {
                                "properties": {
                                    "pct": {"type": "float"}
                                }
                            },
                            "memory": {
                                "properties": {
                                    "pct": {"type": "float"}
                                }
                            },
                            "fd": {
                                "properties": {
                                    "open": {"type": "long"}
                                }
                            }
                        }
                    },
                    # Simulated metrics (pre-aggregated)
                    "cpu_pct": {"type": "float"},
                    "memory_pct": {"type": "float"},
                    "disk_io_pct": {"type": "float"},
                    "network_in_bytes": {"type": "long"},
                    "network_out_bytes": {"type": "long"},
                    "fd_open": {"type": "long"}
                }
            }
        }
    }
    
    # Delete old indices
    print("\n🗑️ Deleting old simulated indices...")
    try:
        es.indices.delete(index="traces-apm.robocop-simulated", ignore_unavailable=True)
        es.indices.delete(index="metricbeat-robocop-simulated", ignore_unavailable=True)
        print("   ✅ Old indices deleted")
    except Exception as e:
        print(f"   ⚠️ Could not delete: {e}")
    
    # Create templates
    print("\n📋 Creating index templates...")
    
    try:
        es.indices.put_index_template(name="robocop-traces", body=traces_template)
        print("   ✅ traces-apm.robocop* template created")
    except Exception as e:
        print(f"   ❌ Traces template failed: {e}")
    
    try:
        es.indices.put_index_template(name="robocop-metricbeat", body=metricbeat_template)
        print("   ✅ metricbeat-robocop* template created")
    except Exception as e:
        print(f"   ❌ Metricbeat template failed: {e}")
    
    print("\n" + "=" * 60)
    print("✅ Templates created! Now run: python scripts/push_sample_data.py")
    print("=" * 60)


if __name__ == "__main__":
    create_templates()
