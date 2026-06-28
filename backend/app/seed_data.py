"""
Database bootstrap script - initializes database tables.
Run with: python -m backend.app.seed_data
"""
import logging
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.db import init_db  # noqa: E402

logger = logging.getLogger(__name__)


def seed_database():
    """Initialize database tables without creating default users."""

    # Initialize database (create all tables)
    print("🔧 Initializing database tables...")
    init_db()

    print("✅ Database initialized successfully")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    seed_database()
