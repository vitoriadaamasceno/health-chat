#!/bin/bash
set -e

echo "🚀 Chatbot RAG - Setup Script"
echo "=============================="

# Check if .env exists
if [ ! -f .env ]; then
    echo "📋 Creating .env from .env.example..."
    cp .env.example .env
    echo "✅ .env created. Please edit with your API keys!"
fi

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

echo ""
echo "🐳 Building Docker images..."
docker-compose build

echo ""
echo "🎬 Starting containers..."
docker-compose up -d

echo ""
echo "⏳ Waiting for services to be healthy..."
sleep 10

# Check PostgreSQL
echo "🗄️  PostgreSQL status:"
docker-compose exec -T postgres pg_isready -U chatbot_user -d chatbot_db || echo "⚠️  PostgreSQL not ready"

# Check ChromaDB
echo "🔍 ChromaDB status:"
curl -s http://localhost:8000/healthz | jq . || echo "⚠️  ChromaDB not ready"

# Check Backend
echo "🔌 Backend status:"
curl -s http://localhost:8000/api/health | jq . || echo "⚠️  Backend not ready"

# Check Frontend
echo "🎨 Frontend status:"
curl -s http://localhost:8501/_stcore/health | jq . || echo "⚠️  Frontend not ready"

echo ""
echo "✅ Setup complete!"
echo ""
echo "🌐 Access the application:"
echo "   Frontend:  http://localhost:8501"
echo "   Backend:   http://localhost:8000"
echo "   API Docs:  http://localhost:8000/docs"
echo ""
echo "📋 View logs:"
echo "   All:       docker-compose logs -f"
echo "   Backend:   docker-compose logs -f backend"
echo "   Frontend:  docker-compose logs -f frontend"
echo ""
echo "⏹️  Stop containers:"
echo "   docker-compose down"
echo ""
