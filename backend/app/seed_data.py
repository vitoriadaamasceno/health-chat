"""
Database seed script - creates initial data for testing
Run with: python -m backend.app.seed_data
"""
import sys
from pathlib import Path
import logging

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.db import SessionLocal, init_db, engine
from app.models.database import User, Base
from passlib.context import CryptContext
from datetime import datetime

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def seed_database():
    """Create initial database with seed data"""
    
    # Initialize database (create all tables)
    print("🔧 Initializing database tables...")
    init_db()
    
    # Create session
    db = SessionLocal()
    
    try:
        # Check if admin user exists
        admin_user = db.query(User).filter(User.email == "admin@chatbot.local").first()
        
        if not admin_user:
            print("➕ Creating admin user...")
            admin_user = User(
                email="admin@chatbot.local",
                hashed_password=pwd_context.hash("admin123!"),
                full_name="Administrator",
                is_active=True,
                is_admin=True,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(admin_user)
            db.commit()
            print("✅ Admin user created successfully")
            print("   Email: admin@chatbot.local")
            print("   Password: admin123!")
        else:
            print("⏭️  Admin user already exists, skipping...")
        
        # Check if demo user exists
        demo_user = db.query(User).filter(User.email == "user@chatbot.local").first()
        
        if not demo_user:
            print("➕ Creating demo user...")
            demo_user = User(
                email="user@chatbot.local",
                hashed_password=pwd_context.hash("user123!"),
                full_name="Demo User",
                is_active=True,
                is_admin=False,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(demo_user)
            db.commit()
            print("✅ Demo user created successfully")
            print("   Email: user@chatbot.local")
            print("   Password: user123!")
        else:
            print("⏭️  Demo user already exists, skipping...")
        
        print("\n✅ Database seeding completed successfully!")
        print("\n📊 Current users in database:")
        users = db.query(User).all()
        for user in users:
            admin_badge = "👑" if user.is_admin else "👤"
            active_status = "🟢" if user.is_active else "🔴"
            print(f"   {admin_badge} {active_status} {user.email} ({user.full_name})")
    
    except Exception as e:
        print(f"❌ Error seeding database: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    seed_database()
