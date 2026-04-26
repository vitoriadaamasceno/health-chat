"""Cobertura de app.repositories."""
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.models.database import Conversation, Document, Message, User
from app.repositories import (
    BaseRepository,
    ConversationRepository,
    DocumentRepository,
    MessageRepository,
    UserRepository,
)


@pytest.fixture
def admin_user(db_session):
    user = User(
        email="a@a.com",
        hashed_password="h",
        full_name="A",
        is_active=True,
        is_admin=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def regular_user(db_session):
    user = User(
        email="b@b.com",
        hashed_password="h",
        full_name="B",
        is_active=True,
        is_admin=False,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


# === BaseRepository ===
class TestBase:
    def test_get_found(self, db_session, admin_user):
        repo = UserRepository(db_session)
        assert repo.get(admin_user.id).id == admin_user.id

    def test_get_not_found(self, db_session):
        repo = UserRepository(db_session)
        assert repo.get("missing") is None

    def test_get_failure(self, db_session, monkeypatch):
        repo = UserRepository(db_session)

        def fail(*a, **k):
            raise RuntimeError("boom")

        monkeypatch.setattr(db_session, "query", fail)
        with pytest.raises(RuntimeError):
            repo.get("x")

    def test_get_all(self, db_session, admin_user):
        repo = UserRepository(db_session)
        assert len(repo.get_all()) >= 1

    def test_get_all_failure(self, db_session, monkeypatch):
        repo = UserRepository(db_session)
        monkeypatch.setattr(
            db_session,
            "query",
            lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")),
        )
        with pytest.raises(RuntimeError):
            repo.get_all()

    def test_create(self, db_session):
        repo = UserRepository(db_session)
        u = User(email="c@c.com", hashed_password="h")
        out = repo.create(u)
        assert out.id

    def test_create_failure(self, db_session, monkeypatch):
        repo = UserRepository(db_session)
        u = User(email="d@d.com", hashed_password="h")

        def bad_commit():
            raise RuntimeError("nope")

        monkeypatch.setattr(db_session, "commit", bad_commit)
        with pytest.raises(RuntimeError):
            repo.create(u)

    def test_update(self, db_session, admin_user):
        repo = UserRepository(db_session)
        out = repo.update(admin_user, {"full_name": "Renamed", "ignored": "x"})
        assert out.full_name == "Renamed"

    def test_update_failure(self, db_session, admin_user, monkeypatch):
        repo = UserRepository(db_session)
        monkeypatch.setattr(
            db_session, "commit", lambda: (_ for _ in ()).throw(RuntimeError("x"))
        )
        with pytest.raises(RuntimeError):
            repo.update(admin_user, {"full_name": "x"})

    def test_delete_existing(self, db_session, admin_user):
        repo = UserRepository(db_session)
        assert repo.delete(admin_user.id) is True

    def test_delete_missing(self, db_session):
        repo = UserRepository(db_session)
        assert repo.delete("nope") is False

    def test_delete_failure(self, db_session, admin_user, monkeypatch):
        repo = UserRepository(db_session)
        monkeypatch.setattr(
            db_session, "commit", lambda: (_ for _ in ()).throw(RuntimeError("x"))
        )
        with pytest.raises(RuntimeError):
            repo.delete(admin_user.id)


# === Specialised repos ===
class TestUserRepository:
    def test_get_by_email(self, db_session, admin_user):
        repo = UserRepository(db_session)
        assert repo.get_by_email("a@a.com").id == admin_user.id

    def test_get_active(self, db_session, admin_user, regular_user):
        repo = UserRepository(db_session)
        assert len(repo.get_active_users()) == 2

    def test_get_admins(self, db_session, admin_user, regular_user):
        repo = UserRepository(db_session)
        assert [u.id for u in repo.get_admin_users()] == [admin_user.id]


class TestDocumentRepository:
    def test_specialised_methods(self, db_session, admin_user):
        repo = DocumentRepository(db_session)
        doc = Document(
            user_id=admin_user.id,
            filename="foo.pdf",
            file_path="/tmp/x.pdf",
            file_size=10,
            pages=1,
            is_indexed=True,
        )
        db_session.add(doc)
        db_session.commit()
        assert len(repo.get_by_user(admin_user.id)) == 1
        assert len(repo.get_indexed_documents()) == 1
        assert len(repo.search_by_filename("foo")) == 1


class TestConversationAndMessage:
    def test_conv_methods(self, db_session, admin_user):
        repo = ConversationRepository(db_session)
        conv = Conversation(user_id=admin_user.id, title="t")
        db_session.add(conv)
        db_session.commit()
        assert len(repo.get_by_user(admin_user.id)) == 1
        assert len(repo.get_recent(admin_user.id)) == 1

    def test_msg_methods(self, db_session, admin_user):
        conv = Conversation(user_id=admin_user.id, title="t")
        db_session.add(conv)
        db_session.commit()
        m1 = Message(conversation_id=conv.id, role="user", content="hi")
        m2 = Message(conversation_id=conv.id, role="assistant", content="hello")
        db_session.add_all([m1, m2])
        db_session.commit()
        repo = MessageRepository(db_session)
        assert len(repo.get_by_conversation(conv.id)) == 2
        assert repo.get_latest_message(conv.id) is not None
