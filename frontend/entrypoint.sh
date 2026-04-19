#!/bin/bash
set -e

echo "🎨 Frontend Initialization Script"
echo "=================================="

# Wait for backend to be ready
echo "⏳ Waiting for Backend API..."
until curl -f http://backend:8000/api/health 2>/dev/null; do
  echo "Backend is unavailable - sleeping"
  sleep 1
done
echo "✅ Backend is up"

# Create directories
echo "📁 Creating required directories..."
mkdir -p /app/logs

# Start Streamlit
echo "🎬 Starting Streamlit application..."
exec streamlit run streamlit_app.py --server.port=8501 --server.address=0.0.0.0 --logger.level=info
