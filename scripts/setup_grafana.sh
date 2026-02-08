#!/bin/bash
# Grafana OSS Docker Setup for Robocop
# This script sets up a local Grafana instance for alert testing

set -e

echo "🚀 Starting Grafana OSS Docker setup..."

# Stop existing container if running
docker stop robocop-grafana 2>/dev/null || true
docker rm robocop-grafana 2>/dev/null || true

# Create volume for persistence
docker volume create robocop-grafana-storage 2>/dev/null || true

# Run Grafana OSS
docker run -d \
  --name robocop-grafana \
  -p 3000:3000 \
  -v robocop-grafana-storage:/var/lib/grafana \
  -e "GF_SECURITY_ADMIN_USER=admin" \
  -e "GF_SECURITY_ADMIN_PASSWORD=robocop123" \
  -e "GF_USERS_ALLOW_SIGN_UP=false" \
  grafana/grafana-oss:latest

echo ""
echo "✅ Grafana is starting..."
echo ""
echo "📋 Access Details:"
echo "   URL: http://localhost:3000"
echo "   Username: admin"
echo "   Password: robocop123"
echo ""
echo "⏳ Wait ~30 seconds for Grafana to fully start"
echo ""
echo "🔑 To create an API key:"
echo "   1. Go to http://localhost:3000"
echo "   2. Login with admin/robocop123"
echo "   3. Navigate to: Administration > Service accounts"
echo "   4. Create a new service account and token"
echo "   5. Add the token to your .env file as GRAFANA_API_KEY"
