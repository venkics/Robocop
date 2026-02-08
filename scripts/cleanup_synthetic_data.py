#!/usr/bin/env python3
"""
Cleanup Synthetic Data from Elastic and Grafana.

PURPOSE:
  Remove synthetic test data based on ITAM ID (app_id) and optionally time range.

USAGE:
  # Delete all synthetic data for app 50540
  python scripts/cleanup_synthetic_data.py --app-id 50540
  
  # Delete data within a specific time range
  python scripts/cleanup_synthetic_data.py --app-id 50540 \
      --start "2024-11-29T00:00:00Z" --end "2024-11-30T23:59:59Z"
  
  # Dry run (see what would be deleted)
  python scripts/cleanup_synthetic_data.py --app-id 50540 --dry-run
  
  # Delete only Elastic or only Grafana
  python scripts/cleanup_synthetic_data.py --app-id 50540 --elastic-only
  python scripts/cleanup_synthetic_data.py --app-id 50540 --grafana-only
"""
import os
import sys
import argparse
from datetime import datetime, timezone
from typing import Optional

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def cleanup_elastic(
    app_id: str,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    dry_run: bool = False
) -> dict:
    """
    Delete synthetic data from Elasticsearch indices.
    
    Deletes indices:
      - traces-apm-robocop-{app_id}
      - metricbeat-robocop-system-{app_id}
      - metricbeat-robocop-process-{app_id}
    """
    elastic_host = os.getenv("ELASTIC_HOST", "")
    
    indices = [
        f"traces-apm-robocop-{app_id}",
        f"metricbeat-robocop-system-{app_id}",
        f"metricbeat-robocop-process-{app_id}"
    ]
    
    stats = {"indices_deleted": 0, "documents_deleted": 0}
    
    if not elastic_host:
        print("   ⚠️ ELASTIC_HOST not set")
        return stats
    
    try:
        from elasticsearch import Elasticsearch
        
        api_key = os.getenv("ELASTIC_API_KEY", "")
        if api_key:
            es = Elasticsearch(elastic_host, api_key=api_key)
        else:
            es = Elasticsearch(elastic_host)
        
        for index in indices:
            try:
                # Check if index exists
                if not es.indices.exists(index=index):
                    print(f"   ⏭️ {index}: does not exist")
                    continue
                
                if start_time and end_time:
                    # Delete by time range query
                    query = {
                        "query": {
                            "range": {
                                "timestamp": {
                                    "gte": start_time.isoformat(),
                                    "lte": end_time.isoformat()
                                }
                            }
                        }
                    }
                    
                    if dry_run:
                        # Count documents that would be deleted
                        count = es.count(index=index, body=query)["count"]
                        print(f"   [DRY RUN] {index}: would delete {count} documents")
                        stats["documents_deleted"] += count
                    else:
                        result = es.delete_by_query(index=index, body=query)
                        deleted = result.get("deleted", 0)
                        print(f"   ✅ {index}: {deleted} documents deleted")
                        stats["documents_deleted"] += deleted
                else:
                    # Delete entire index
                    if dry_run:
                        count = es.count(index=index)["count"]
                        print(f"   [DRY RUN] {index}: would delete index ({count} documents)")
                        stats["indices_deleted"] += 1
                        stats["documents_deleted"] += count
                    else:
                        es.indices.delete(index=index)
                        print(f"   ✅ {index}: index deleted")
                        stats["indices_deleted"] += 1
                        
            except Exception as e:
                print(f"   ❌ {index}: {e}")
        
    except ImportError:
        print("   ⚠️ elasticsearch package not installed")
    except Exception as e:
        print(f"   ❌ Elastic error: {e}")
    
    return stats


def cleanup_grafana(
    app_id: str,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    dry_run: bool = False
) -> dict:
    """
    Delete synthetic annotations from Grafana.
    
    Deletes annotations with tag: app_id:{app_id} AND synthetic:true
    """
    grafana_url = os.getenv("GRAFANA_URL", "http://localhost:3000")
    grafana_token = os.getenv("GRAFANA_API_TOKEN", "")
    
    stats = {"annotations_deleted": 0}
    
    try:
        import requests
        
        headers = {"Content-Type": "application/json"}
        if grafana_token:
            headers["Authorization"] = f"Bearer {grafana_token}"
        
        # Build query parameters
        params = {
            "tags": [f"app_id:{app_id}", "synthetic:true"],
            "limit": 1000
        }
        
        if start_time:
            params["from"] = int(start_time.timestamp() * 1000)
        if end_time:
            params["to"] = int(end_time.timestamp() * 1000)
        
        # Get annotations
        response = requests.get(
            f"{grafana_url}/api/annotations",
            headers=headers,
            params=params,
            timeout=10
        )
        
        if response.status_code != 200:
            print(f"   ⚠️ Failed to query annotations: {response.status_code}")
            return stats
        
        annotations = response.json()
        
        if not annotations:
            print(f"   ⏭️ No synthetic annotations found for app_id:{app_id}")
            return stats
        
        if dry_run:
            print(f"   [DRY RUN] Would delete {len(annotations)} annotations")
            stats["annotations_deleted"] = len(annotations)
            for ann in annotations[:3]:
                print(f"     - ID {ann.get('id')}: {ann.get('text', '')[:40]}")
            return stats
        
        # Delete each annotation
        for ann in annotations:
            ann_id = ann.get("id")
            if ann_id:
                del_response = requests.delete(
                    f"{grafana_url}/api/annotations/{ann_id}",
                    headers=headers,
                    timeout=10
                )
                if del_response.status_code in [200, 204]:
                    stats["annotations_deleted"] += 1
        
        print(f"   ✅ Grafana: {stats['annotations_deleted']} annotations deleted")
        
    except ImportError:
        print("   ⚠️ requests package not installed")
    except requests.exceptions.ConnectionError:
        print(f"   ⚠️ Cannot connect to Grafana at {grafana_url}")
    except Exception as e:
        print(f"   ❌ Grafana error: {e}")
    
    return stats


def cleanup_files(app_id: str, output_dir: str = "sample_data") -> dict:
    """Delete local JSON files for the app."""
    import glob
    
    stats = {"files_deleted": 0}
    
    pattern = f"{output_dir}/{app_id}_*.json"
    files = glob.glob(pattern)
    
    if not files:
        print(f"   ⏭️ No local files matching {pattern}")
        return stats
    
    for filepath in files:
        try:
            os.remove(filepath)
            print(f"   ✅ Deleted: {filepath}")
            stats["files_deleted"] += 1
        except Exception as e:
            print(f"   ❌ {filepath}: {e}")
    
    return stats


def main():
    parser = argparse.ArgumentParser(
        description="Cleanup Synthetic Data from Elastic and Grafana",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Delete all synthetic data for app 50540
  python scripts/cleanup_synthetic_data.py --app-id 50540
  
  # Delete data within a time range
  python scripts/cleanup_synthetic_data.py --app-id 50540 \\
      --start "2024-11-29T00:00:00Z" --end "2024-11-30T23:59:59Z"
  
  # Dry run
  python scripts/cleanup_synthetic_data.py --app-id 50540 --dry-run
        """
    )
    
    parser.add_argument("--app-id", required=True, help="App ID (= ITAM ID) to cleanup")
    parser.add_argument("--start", help="Start time (ISO format, UTC)")
    parser.add_argument("--end", help="End time (ISO format, UTC)")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be deleted")
    parser.add_argument("--elastic-only", action="store_true", help="Only cleanup Elastic")
    parser.add_argument("--grafana-only", action="store_true", help="Only cleanup Grafana")
    parser.add_argument("--include-files", action="store_true", help="Also delete local JSON files")
    
    args = parser.parse_args()
    
    # Parse times
    start_time = None
    end_time = None
    if args.start:
        start_time = datetime.fromisoformat(args.start.replace("Z", "+00:00"))
    if args.end:
        end_time = datetime.fromisoformat(args.end.replace("Z", "+00:00"))
    
    print("\n" + "=" * 60)
    print("🧹 Synthetic Data Cleanup")
    print("=" * 60)
    print(f"   App ID: {args.app_id}")
    if start_time and end_time:
        print(f"   Time Range: {start_time} → {end_time}")
    else:
        print(f"   Time Range: ALL DATA")
    print(f"   Dry Run: {args.dry_run}")
    
    total_stats = {}
    
    # Cleanup Elastic
    if not args.grafana_only:
        print(f"\n🔌 Cleaning up Elasticsearch...")
        elastic_stats = cleanup_elastic(args.app_id, start_time, end_time, args.dry_run)
        total_stats.update(elastic_stats)
    
    # Cleanup Grafana
    if not args.elastic_only:
        print(f"\n📊 Cleaning up Grafana...")
        grafana_stats = cleanup_grafana(args.app_id, start_time, end_time, args.dry_run)
        total_stats.update(grafana_stats)
    
    # Cleanup local files
    if args.include_files:
        print(f"\n💾 Cleaning up local files...")
        file_stats = cleanup_files(args.app_id)
        total_stats.update(file_stats)
    
    # Summary
    print(f"\n" + "=" * 60)
    if args.dry_run:
        print(f"🔍 DRY RUN Summary (nothing deleted):")
    else:
        print(f"✅ Cleanup Complete!")
    print("=" * 60)
    
    for key, value in total_stats.items():
        print(f"   {key}: {value}")
    
    print()


if __name__ == "__main__":
    main()
