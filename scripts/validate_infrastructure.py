"""
Robocop Infrastructure Validation Script
Tests connectivity to both Elasticsearch and Grafana.
"""
import os
import requests
from dotenv import load_dotenv
from elasticsearch import Elasticsearch

load_dotenv()


def test_elasticsearch():
    """Test Elasticsearch connectivity."""
    print("\n" + "=" * 50)
    print("📊 ELASTICSEARCH CONNECTIVITY TEST")
    print("=" * 50)
    
    host = os.getenv("ELASTIC_HOST")
    api_key = os.getenv("ELASTIC_API_KEY")
    
    if not host or not api_key:
        print("❌ ELASTIC_HOST and ELASTIC_API_KEY not set in .env")
        return False
    
    print(f"🔗 Connecting to: {host}")
    
    try:
        es = Elasticsearch(hosts=[host], api_key=api_key, verify_certs=True)
        info = es.info()
        print(f"✅ Connected to Elasticsearch!")
        print(f"   Cluster: {info['cluster_name']}")
        print(f"   Version: {info['version']['number']}")
        
        # Check indices
        indices = {
            "metrics-apm*": 0,
            "metricbeat-*": 0,
            "traces-apm*": 0
        }
        
        print("\n📋 Index Status:")
        for pattern in indices:
            try:
                count = es.count(index=pattern, ignore_unavailable=True)
                indices[pattern] = count.get('count', 0)
                status = "✅" if indices[pattern] > 0 else "⚠️ "
                print(f"   {status} {pattern}: {indices[pattern]:,} documents")
            except Exception as e:
                print(f"   ❌ {pattern}: Error - {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return False


def test_grafana():
    """Test Grafana connectivity."""
    print("\n" + "=" * 50)
    print("📈 GRAFANA CONNECTIVITY TEST")
    print("=" * 50)
    
    url = os.getenv("GRAFANA_URL")
    api_key = os.getenv("GRAFANA_API_KEY")
    
    if not url:
        print("❌ GRAFANA_URL not set in .env")
        return False
    
    if not api_key:
        print("⚠️  GRAFANA_API_KEY not set - testing basic connectivity only")
    
    print(f"🔗 Connecting to: {url}")
    
    # Test basic health endpoint (no auth needed)
    try:
        health_resp = requests.get(f"{url}/api/health", timeout=5)
        if health_resp.status_code == 200:
            health = health_resp.json()
            print(f"✅ Grafana is healthy!")
            print(f"   Database: {health.get('database', 'unknown')}")
            print(f"   Version: {health.get('version', 'unknown')}")
        else:
            print(f"⚠️  Health check returned: {health_resp.status_code}")
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to Grafana - is Docker running?")
        return False
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return False
    
    # Test authenticated endpoint
    if api_key:
        headers = {"Authorization": f"Bearer {api_key}"}
        try:
            # Test org info
            org_resp = requests.get(f"{url}/api/org", headers=headers, timeout=5)
            if org_resp.status_code == 200:
                org = org_resp.json()
                print(f"✅ API Key authenticated!")
                print(f"   Organization: {org.get('name', 'unknown')}")
            else:
                print(f"⚠️  API authentication failed: {org_resp.status_code}")
                print(f"   Response: {org_resp.text[:100]}")
            
            # Test alerts endpoint
            alerts_resp = requests.get(
                f"{url}/api/alertmanager/grafana/api/v2/alerts",
                headers=headers,
                timeout=5
            )
            if alerts_resp.status_code == 200:
                alerts = alerts_resp.json()
                print(f"✅ Alerts API accessible!")
                print(f"   Active alerts: {len(alerts)}")
            else:
                print(f"⚠️  Alerts API: {alerts_resp.status_code}")
                
        except Exception as e:
            print(f"❌ API test failed: {e}")
            return False
    
    return True


def main():
    print("=" * 60)
    print("🤖 ROBOCOP - Infrastructure Validation")
    print("=" * 60)
    
    es_ok = test_elasticsearch()
    grafana_ok = test_grafana()
    
    print("\n" + "=" * 60)
    print("📋 SUMMARY")
    print("=" * 60)
    print(f"   Elasticsearch: {'✅ OK' if es_ok else '❌ FAILED'}")
    print(f"   Grafana:       {'✅ OK' if grafana_ok else '❌ FAILED'}")
    
    if es_ok and grafana_ok:
        print("\n🎉 All systems operational! Ready for Phase 1.")
    else:
        print("\n⚠️  Some issues detected. Please check above for details.")
    
    print("=" * 60)


if __name__ == "__main__":
    main()
