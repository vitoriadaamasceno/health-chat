"""
Repository pattern example for database operations
This file shows best practices for CRUD operations with comprehensive logging
"""
from sqlalchemy.orm import Session
from typing import Optional, List, Generic, TypeVar
from app.models.database import User, Document, Conversation, Message
from app.utils.logging import get_logger

# Type variable para criar repositórios genéricos
T = TypeVar('T')
logger = get_logger(__name__)


class BaseRepository(Generic[T]):
    """Base repository class with common CRUD operations and logging"""
    
    def __init__(self, db: Session, model: type[T]):
        self.db = db
        self.model = model
        self.logger = logger
    
    def get(self, id: str) -> Optional[T]:
        """Get single item by ID with logging"""
        try:
            result = self.db.query(self.model).filter(self.model.id == id).first()
            if result:
                self.logger.info(
                    "Record retrieved",
                    model=self.model.__name__,
                    id=id,
                    found=True
                )
            else:
                self.logger.warning(
                    "Record not found",
                    model=self.model.__name__,
                    id=id,
                    found=False
                )
            return result
        except Exception as e:
            self.logger.error(
                "Database query failed",
                model=self.model.__name__,
                id=id,
                error=str(e),
                error_type=type(e).__name__
            )
            raise
    
    def get_all(self, skip: int = 0, limit: int = 100) -> List[T]:
        """Get all items with pagination and logging"""
        try:
            results = self.db.query(self.model).offset(skip).limit(limit).all()
            self.logger.info(
                "Records retrieved",
                model=self.model.__name__,
                count=len(results),
                skip=skip,
                limit=limit
            )
            return results
        except Exception as e:
            self.logger.error(
                "Database query failed",
                model=self.model.__name__,
                error=str(e)
            )
            raise
    
    def create(self, obj: T) -> T:
        """Create new item with logging"""
        try:
            self.db.add(obj)
            self.db.commit()
            self.db.refresh(obj)
            self.logger.info(
                "Record created",
                model=self.model.__name__,
                id=getattr(obj, 'id', None)
            )
            return obj
        except Exception as e:
            self.db.rollback()
            self.logger.error(
                "Record creation failed",
                model=self.model.__name__,
                error=str(e)
            )
            raise
    
    def update(self, db_obj: T, obj_in: dict) -> T:
        """Update item with logging"""
        try:
            for field, value in obj_in.items():
                if hasattr(db_obj, field):
                    setattr(db_obj, field, value)
            self.db.add(db_obj)
            self.db.commit()
            self.db.refresh(db_obj)
            self.logger.info(
                "Record updated",
                model=self.model.__name__,
                id=getattr(db_obj, 'id', None),
                fields_updated=list(obj_in.keys())
            )
            return db_obj
        except Exception as e:
            self.db.rollback()
            self.logger.error(
                "Record update failed",
                model=self.model.__name__,
                error=str(e)
            )
            raise
    
    def delete(self, id: str) -> bool:
        """Delete item by ID with logging"""
        try:
            obj = self.get(id)
            if obj:
                self.db.delete(obj)
                self.db.commit()
                self.logger.info(
                    "Record deleted",
                    model=self.model.__name__,
                    id=id,
                    deleted=True
                )
                return True
            self.logger.warning(
                "Record not found for deletion",
                model=self.model.__name__,
                id=id,
                deleted=False
            )
            return False
        except Exception as e:
            self.db.rollback()
            self.logger.error(
                "Record deletion failed",
                model=self.model.__name__,
                id=id,
                error=str(e)
            )
            raise


class UserRepository(BaseRepository[User]):
    """Repository for User model"""
    
    def __init__(self, db: Session):
        super().__init__(db, User)
    
    def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        return self.db.query(User).filter(User.email == email).first()
    
    def get_active_users(self) -> List[User]:
        """Get all active users"""
        return self.db.query(User).filter(User.is_active == True).all()
    
    def get_admin_users(self) -> List[User]:
        """Get all admin users"""
        return self.db.query(User).filter(User.is_admin == True).all()


class DocumentRepository(BaseRepository[Document]):
    """Repository for Document model"""
    
    def __init__(self, db: Session):
        super().__init__(db, Document)
    
    def get_by_user(self, user_id: str) -> List[Document]:
        """Get all documents from a user"""
        return self.db.query(Document).filter(Document.user_id == user_id).all()
    
    def get_indexed_documents(self) -> List[Document]:
        """Get only indexed documents"""
        return self.db.query(Document).filter(Document.is_indexed == True).all()
    
    def search_by_filename(self, filename: str) -> List[Document]:
        """Search documents by filename"""
        return self.db.query(Document).filter(Document.filename.ilike(f"%{filename}%")).all()


class ConversationRepository(BaseRepository[Conversation]):
    """Repository for Conversation model"""
    
    def __init__(self, db: Session):
        super().__init__(db, Conversation)
    
    def get_by_user(self, user_id: str) -> List[Conversation]:
        """Get all conversations from a user"""
        return self.db.query(Conversation).filter(Conversation.user_id == user_id).all()
    
    def get_recent(self, user_id: str, limit: int = 10) -> List[Conversation]:
        """Get recent conversations from a user"""
        return (
            self.db.query(Conversation)
            .filter(Conversation.user_id == user_id)
            .order_by(Conversation.created_at.desc())
            .limit(limit)
            .all()
        )


class MessageRepository(BaseRepository[Message]):
    """Repository for Message model"""
    
    def __init__(self, db: Session):
        super().__init__(db, Message)
    
    def get_by_conversation(self, conversation_id: str) -> List[Message]:
        """Get all messages in a conversation"""
        return (
            self.db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
            .all()
        )
    
    def get_latest_message(self, conversation_id: str) -> Optional[Message]:
        """Get the latest message in a conversation"""
        return (
            self.db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .first()
        )


# Example usage (do NOT run at module import):
# 
# from app.db import SessionLocal
# from app.repositories import UserRepository
# 
# def example_usage():
#     db = SessionLocal()
#     user_repo = UserRepository(db)
#     
#     # Get user by email
#     user = user_repo.get_by_email("admin@chatbot.local")
#     
#     # Get all active users
#     active_users = user_repo.get_active_users()
#     
#     # Create new user
#     from app.models.database import User
#     new_user = User(email="test@example.com", hashed_password="...", ...)
#     user_repo.create(new_user)
#     
#     # Update user
#     user_repo.update(user, {"full_name": "New Name"})
#     
#     # Delete user
#     user_repo.delete(user.id)
#     
#     db.close()
