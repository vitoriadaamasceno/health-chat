#!/bin/bash
set -e

echo "🚀 Backend Initialization Script"
echo "================================"

# Wait for PostgreSQL to be ready
echo "⏳ Waiting for PostgreSQL..."
until nc -z postgres 5432; do
  echo "PostgreSQL is unavailable - sleeping"
  sleep 1
done
echo "✅ PostgreSQL is up"

# Wait for ChromaDB to be ready
echo "⏳ Waiting for ChromaDB..."
until curl -f http://chroma:8000/api/v2/heartbeat 2>/dev/null; do
  echo "ChromaDB is unavailable - sleeping"
  sleep 1
done
echo "✅ ChromaDB is up"

# Run Alembic migrations
echo "🗄️  Running database migrations..."
cd /app
alembic upgrade head 2>/dev/null || echo "⚠️  Migrations not yet configured (will create in next sprint)"

# Create directories
echo "📁 Creating required directories..."
mkdir -p /app/uploads
mkdir -p /app/logs

# Start the FastAPI application
echo "🎬 Starting FastAPI application..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
