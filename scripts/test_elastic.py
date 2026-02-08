"""
Elastic Connectivity Test Script
Tests connection to Elasticsearch and verifies index access.
"""
import os
from dotenv import load_dotenv
from elasticsearch import Elasticsearch

# Load environment variables
load_dotenv()

def test_elastic_connection():
    """Test basic connection to Elasticsearch."""
    host = os.getenv("ELASTIC_HOST")
    api_key = os.getenv("ELASTIC_API_KEY")
    
    if not host or not api_key:
        print("❌ ERROR: ELASTIC_HOST and ELASTIC_API_KEY must be set in .env")
        return None
    
    print(f"🔗 Connecting to: {host}")
    
    try:
        es = Elasticsearch(
            hosts=[host],
            api_key=api_key,
            verify_certs=True
        )
        
        # Test connection
        info = es.info()
        print(f"✅ Connected to Elasticsearch!")
        print(f"   Cluster: {info['cluster_name']}")
        print(f"   Version: {info['version']['number']}")
        return es
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return None


def verify_indices(es):
    """Verify required indices exist and check field mappings."""
    required_indices = [
        "metrics-apm*",
        "metricbeat-*",
        "traces-apm*"
    ]
    
    print("\n📋 Checking Required Indices:")
    print("-" * 50)
    
    for pattern in required_indices:
        try:
            # Check if index exists
            indices = es.indices.get(index=pattern, ignore_unavailable=True)
            if indices:
                index_names = list(indices.keys())[:3]  # Show first 3
                print(f"✅ {pattern}: Found {len(indices)} indices")
                for idx in index_names:
                    print(f"   - {idx}")
                if len(indices) > 3:
                    print(f"   ... and {len(indices) - 3} more")
            else:
                print(f"⚠️  {pattern}: No matching indices found")
        except Exception as e:
            print(f"❌ {pattern}: Error - {e}")


def sample_data_check(es):
    """Check if there's any data in the indices."""
    print("\n📊 Checking Data Availability:")
    print("-" * 50)
    
    index_checks = {
        "metrics-apm*": ["@timestamp", "service.name"],
        "metricbeat-*": ["@timestamp", "host.name"],
        "traces-apm*": ["@timestamp", "service.name", "transaction.duration.us"]
    }
    
    for pattern, fields in index_checks.items():
        try:
            # Count documents
            count = es.count(index=pattern, ignore_unavailable=True)
            doc_count = count.get('count', 0)
            
            if doc_count > 0:
                print(f"✅ {pattern}: {doc_count:,} documents")
                
                # Get sample to check fields
                sample = es.search(
                    index=pattern,
                    size=1,
                    ignore_unavailable=True
                )
                
                if sample['hits']['hits']:
                    source = sample['hits']['hits'][0]['_source']
                    print(f"   Sample fields: {list(source.keys())[:5]}...")
            else:
                print(f"⚠️  {pattern}: No documents (empty index)")
                
        except Exception as e:
            print(f"❌ {pattern}: Error checking data - {e}")


def main():
    print("=" * 60)
    print("🤖 ROBOCOP - Elasticsearch Connectivity Test")
    print("=" * 60)
    
    # Test connection
    es = test_elastic_connection()
    if not es:
        print("\n❌ Cannot proceed without Elasticsearch connection.")
        return
    
    # Verify indices
    verify_indices(es)
    
    # Check data
    sample_data_check(es)
    
    print("\n" + "=" * 60)
    print("✅ Connectivity test complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
