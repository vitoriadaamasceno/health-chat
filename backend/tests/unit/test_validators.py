"""Cobertura completa de app.utils.validators."""
import pytest

from app.utils.validators import (
    FileValidation,
    validate_chunk_size,
    validate_email,
    validate_filename,
    validate_password,
    validate_pdf_filename,
    validate_retrieval_top_k,
    validate_similarity_score,
)


class TestValidateEmail:
    def test_valid(self):
        assert validate_email("Foo@Bar.COM") == "foo@bar.com"

    def test_invalid(self):
        with pytest.raises(ValueError):
            validate_email("not-an-email")


class TestValidateFilename:
    def test_valid(self):
        assert validate_filename(" file_1.pdf ") == "file_1.pdf"

    def test_invalid(self):
        with pytest.raises(ValueError):
            validate_filename("../../etc/passwd")


class TestValidatePdfFilename:
    def test_valid(self):
        assert validate_pdf_filename("doc.pdf") == "doc.pdf"

    def test_wrong_extension(self):
        with pytest.raises(ValueError):
            validate_pdf_filename("doc.txt")


class TestValidatePassword:
    def test_valid(self):
        assert validate_password("Aa1!aaaa") == "Aa1!aaaa"

    @pytest.mark.parametrize(
        "pw",
        ["short", "alllowercase1!", "ALLUPPER1!", "NoDigits!", "NoSpecial1A"],
    )
    def test_invalid(self, pw):
        with pytest.raises(ValueError):
            validate_password(pw)


class TestNumericValidators:
    def test_chunk_size_ok(self):
        assert validate_chunk_size(500) == 500

    def test_chunk_size_too_small(self):
        with pytest.raises(ValueError):
            validate_chunk_size(50)

    def test_chunk_size_too_large(self):
        with pytest.raises(ValueError):
            validate_chunk_size(5000)

    def test_top_k(self):
        assert validate_retrieval_top_k(5) == 5
        with pytest.raises(ValueError):
            validate_retrieval_top_k(0)
        with pytest.raises(ValueError):
            validate_retrieval_top_k(99)

    def test_similarity(self):
        assert validate_similarity_score(0.5) == 0.5
        with pytest.raises(ValueError):
            validate_similarity_score(2.0)


class TestFileValidation:
    def test_extension_ok(self):
        assert FileValidation.validate_extension("a.PDF") is True

    def test_extension_bad(self):
        assert FileValidation.validate_extension("a.txt") is False

    def test_size_ok(self):
        assert FileValidation.validate_size(1024) is True

    def test_size_too_big(self):
        assert FileValidation.validate_size(10**9) is False

    def test_size_in_mb(self):
        assert FileValidation.get_size_in_mb(1024 * 1024) == 1.0
