"""Cobertura completa do frontend."""
import io
import json
from unittest.mock import MagicMock, patch

import pytest


# === config.py ===
class TestConfig:
    def test_configure_page(self, reset_modules):
        from frontend_app import config

        config.configure_page()

    def test_detect_no_external(self, monkeypatch, reset_modules):
        from frontend_app import config

        for k in [
            "OPENAI_API_KEY",
            "AZURE_OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "GOOGLE_API_KEY",
            "GEMINI_API_KEY",
            "GROQ_API_KEY",
        ]:
            monkeypatch.delenv(k, raising=False)
        out = config.detect_available_llm_options()
        assert ("Ollama Local", "ollama") in out

    def test_detect_all_providers(self, monkeypatch, reset_modules):
        from frontend_app import config

        for k in [
            "OPENAI_API_KEY",
            "AZURE_OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "GOOGLE_API_KEY",
            "GROQ_API_KEY",
        ]:
            monkeypatch.setenv(k, "x")
        out = config.detect_available_llm_options()
        names = [n for n, _ in out]
        assert "OpenAI GPT-4o" in names
        assert "Azure OpenAI" in names
        assert "Anthropic Claude" in names
        assert "Google Gemini" in names
        assert "Groq" in names


# === state.py ===
class TestState:
    def test_initialize_idempotent(self, streamlit_stub, reset_modules):
        from frontend_app import state

        state.initialize_session_state()
        streamlit_stub.session_state["foo"] = "bar"
        state.initialize_session_state()
        assert streamlit_stub.session_state["foo"] == "bar"

    def test_reset_conversation(self, streamlit_stub, reset_modules):
        from frontend_app import state

        state.initialize_session_state()
        streamlit_stub.session_state["messages"] = [1]
        streamlit_stub.session_state["conversation_id"] = "x"
        state.reset_conversation()
        assert streamlit_stub.session_state["messages"] == []
        assert streamlit_stub.session_state["conversation_id"] is None


# === api_client.py ===
class TestApiClient:
    def test_send_chat(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake_resp = MagicMock(ok=True)
        fake_resp.json.return_value = {"response": "ok", "conversation_id": "c"}
        monkeypatch.setattr(
            api_client.requests, "request", MagicMock(return_value=fake_resp)
        )
        c = api_client.ApiClient()
        out = c.send_chat_message({"message": "x"})
        assert out["response"] == "ok"

    def test_request_invalid_json(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake_resp = MagicMock(ok=False)
        fake_resp.json.side_effect = ValueError
        monkeypatch.setattr(
            api_client.requests, "request", MagicMock(return_value=fake_resp)
        )
        with pytest.raises(api_client.FrontendApiError):
            api_client.ApiClient().send_chat_message({})

    def test_request_not_ok(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake_resp = MagicMock(ok=False)
        fake_resp.json.return_value = {"detail": "boom"}
        monkeypatch.setattr(
            api_client.requests, "request", MagicMock(return_value=fake_resp)
        )
        with pytest.raises(api_client.FrontendApiError, match="boom"):
            api_client.ApiClient().send_chat_message({})

    def test_request_non_dict(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake_resp = MagicMock(ok=True)
        fake_resp.json.return_value = ["not", "dict"]
        monkeypatch.setattr(
            api_client.requests, "request", MagicMock(return_value=fake_resp)
        )
        with pytest.raises(api_client.FrontendApiError):
            api_client.ApiClient().send_chat_message({})

    def test_list_documents(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake = MagicMock()
        fake.json.return_value = [{"id": "x"}]
        fake.raise_for_status = MagicMock()
        monkeypatch.setattr(api_client.requests, "get", MagicMock(return_value=fake))
        out = api_client.ApiClient().list_documents()
        assert out == [{"id": "x"}]

    def test_list_documents_non_list(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake = MagicMock()
        fake.json.return_value = {}
        fake.raise_for_status = MagicMock()
        monkeypatch.setattr(api_client.requests, "get", MagicMock(return_value=fake))
        assert api_client.ApiClient().list_documents() == []

    def test_upload_document(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake_resp = MagicMock(ok=True)
        fake_resp.json.return_value = {"document": {}}
        monkeypatch.setattr(
            api_client.requests, "request", MagicMock(return_value=fake_resp)
        )
        out = api_client.ApiClient().upload_document(
            "f.pdf", io.BytesIO(b"x"), "application/pdf", "desc"
        )
        assert "document" in out

    def test_delete_document(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake_resp = MagicMock(ok=True)
        fake_resp.json.return_value = {"status": "deleted"}
        monkeypatch.setattr(
            api_client.requests, "request", MagicMock(return_value=fake_resp)
        )
        assert api_client.ApiClient().delete_document("id")["status"] == "deleted"

    def test_stream_chat(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def raise_for_status(self):
                pass

            def iter_lines(self):
                return iter(
                    [
                        b"",
                        b"data: " + json.dumps({"token": "hi"}).encode(),
                        b"data: not-json",
                        b"other-line",
                        b"data: " + json.dumps({"done": True, "conversation_id": "c"}).encode(),
                    ]
                )

        monkeypatch.setattr(
            api_client.requests, "post", MagicMock(return_value=FakeResponse())
        )
        gen, meta = api_client.ApiClient().stream_chat_message({})
        tokens = list(gen)
        assert "hi " in tokens
        assert meta.get("done") is True

    def test_stream_chat_request_failure(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client
        import requests as rq

        monkeypatch.setattr(
            api_client.requests,
            "post",
            MagicMock(side_effect=rq.RequestException("x")),
        )
        gen, meta = api_client.ApiClient().stream_chat_message({})
        with pytest.raises(api_client.FrontendApiError):
            list(gen)

    def test_get_runtime_llm_status_openai(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake_resp = MagicMock(ok=True)
        fake_resp.json.return_value = {"llm": "configured"}
        monkeypatch.setattr(
            api_client.requests,
            "request",
            MagicMock(return_value=fake_resp),
        )

        out = api_client.ApiClient().get_runtime_llm_status()
        assert out["primary_provider"] == "openai"
        assert out["openai_valid"] is True

    def test_get_runtime_llm_status_ollama(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client

        fake_resp = MagicMock(ok=True)
        fake_resp.json.return_value = {"llm": "connected"}
        monkeypatch.setattr(
            api_client.requests,
            "request",
            MagicMock(return_value=fake_resp),
        )

        out = api_client.ApiClient().get_runtime_llm_status()
        assert out["primary_provider"] == "ollama"
        assert out["openai_valid"] is False

    def test_get_runtime_llm_status_health_unavailable(self, monkeypatch, reset_modules):
        from frontend_app.services import api_client
        import requests as rq

        monkeypatch.setattr(
            api_client.requests,
            "request",
            MagicMock(side_effect=rq.RequestException("down")),
        )

        out = api_client.ApiClient().get_runtime_llm_status()
        assert out["health_unavailable"] is True


# === ui/stream_renderer.py ===
class TestStreamRenderer:
    def test_with_write_stream(self, reset_modules):
        from frontend_app.ui.stream_renderer import render_token_stream

        out = render_token_stream(iter(["a", "b", "c"]))
        assert "a" in out

    def test_fallback_no_write_stream(self, streamlit_stub, reset_modules, monkeypatch):
        del streamlit_stub.write_stream
        from frontend_app.ui.stream_renderer import render_token_stream

        out = render_token_stream(iter(["x", None, "y"]))
        assert "x" in out and "y" in out


# === ui/theme.py ===
class TestTheme:
    def test_inject(self, reset_modules):
        from frontend_app.ui import theme

        theme.inject_app_theme()

    def test_show_toast(self, reset_modules):
        from frontend_app.ui import theme

        theme.show_toast("oi", "success")
        theme.show_toast("oi", "warning")
        theme.show_toast("oi", "unknown_level")

    def test_render_loading_overlay(self, reset_modules):
        from frontend_app.ui import theme

        target = MagicMock()
        theme.render_loading_overlay(target, "msg")
        target.markdown.assert_called()

    def test_disclaimer(self, reset_modules):
        from frontend_app.ui import theme

        theme.display_disclaimer()


# === ui/chat_presenters.py ===
class TestPresenters:
    def test_sanitize_empty(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        assert p.sanitize_chat_response("") == p.INSUFFICIENT_RESPONSE

    def test_sanitize_strict_bullets(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        text = '- conduta x | Evidência: "trecho"'
        assert p.sanitize_chat_response(text) == text

    def test_sanitize_insufficient_keyword(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        assert "insuficiente" in p.sanitize_chat_response("Evidência insuficiente para isso").lower()

    def test_sanitize_default_falls_back(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        assert p.sanitize_chat_response("conteudo qualquer") == p.INSUFFICIENT_RESPONSE

    def test_is_strict_no_text(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        assert p.is_strict_chat_response("") is False

    def test_is_strict_bullets(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        assert p.is_strict_chat_response('- a | Evidência: "x"')

    def test_is_strict_invalid_bullets(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        assert p.is_strict_chat_response("- bad bullet") is False

    def test_is_strict_insufficient(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        assert p.is_strict_chat_response(p.INSUFFICIENT_RESPONSE)

    def test_sanitize_message_history(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        msgs = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "x"}]
        out = p.sanitize_message_history(msgs)
        assert out[1]["content"] == p.INSUFFICIENT_RESPONSE

    def test_response_state(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        assert p.get_response_state("Evidência insuficiente isso") == "warning"
        assert p.get_response_state("não estrito") == "error"
        assert p.get_response_state('- a | Evidência: "x"') == "normal"

    def test_parse_strict_bullets(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        out = p.parse_strict_bullets('- assertion | Evidência: "trecho"')
        assert out == [("assertion", "trecho")]

    def test_classify(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        assert p.classify_bullet_section("aferir hidratação", "x") == "Conduta inicial"
        assert p.classify_bullet_section("alerta confusão", "x") == "Sinais de alerta"
        assert p.classify_bullet_section("nada", "y") == "Resumo"

    def test_render_sources_panel_empty(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        p.render_sources_panel([])

    def test_render_sources_panel(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        p.render_sources_panel(
            [
                {"document_name": "d", "page": 1, "text_snippet": "t", "similarity_score": 0.5}
            ]
        )

    def test_render_assistant_strict(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        p.render_assistant_message(
            '- aferir hidratação | Evidência: "trecho"\n- confusão | Evidência: "outro"\n- resumo | Evidência: "z"',
            [{"document_name": "d", "page": 1, "text_snippet": "t", "similarity_score": 0.5}],
            123.0,
            0.5,
        )

    def test_render_assistant_warning(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        p.render_assistant_message("Evidência insuficiente", [], 0, 0)

    def test_render_assistant_error(self, reset_modules):
        from frontend_app.ui import chat_presenters as p

        p.render_assistant_message("texto livre não estrito", [], 0, 0)


# === features/documents.py ===
class TestDocumentsFeature:
    def test_render_upload_no_file(self, monkeypatch, reset_modules):
        from frontend_app.features import documents as feat

        feat.render_document_upload(MagicMock())

    def test_render_upload_with_file(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat

        fake_file = MagicMock()
        fake_file.name = "x.pdf"
        fake_file.type = "application/pdf"
        streamlit_stub.file_uploader = lambda *a, **k: fake_file
        streamlit_stub.button = lambda *a, **k: True
        api = MagicMock()
        api.upload_document.return_value = {
            "stages": [{"status": "success", "message": "ok"}],
            "indexed": True,
            "document": {"id": "1"},
        }
        streamlit_stub.session_state["uploaded_documents"] = []
        feat.render_document_upload(api)

    def test_submit_upload_api_error(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat
        from frontend_app.services.api_client import FrontendApiError

        api = MagicMock()
        api.upload_document.side_effect = FrontendApiError("oops")
        streamlit_stub.session_state["uploaded_documents"] = []
        feat._submit_document_upload(api, MagicMock(name="f.pdf", type="application/pdf"), "")

    def test_submit_upload_unexpected_error(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat

        api = MagicMock()
        api.upload_document.side_effect = RuntimeError("oops")
        streamlit_stub.session_state["uploaded_documents"] = []
        feat._submit_document_upload(api, MagicMock(name="f.pdf", type="application/pdf"), "")

    def test_notify_stages_partial(self, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat

        feat._notify_upload_stages({"stages": [{"status": "warning", "message": "w"}], "indexed": False})

    def test_render_list_empty(self, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat

        api = MagicMock()
        api.list_documents.return_value = []
        streamlit_stub.session_state["uploaded_documents"] = []
        feat.render_document_list(api)

    def test_render_list_with_docs(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat

        api = MagicMock()
        api.list_documents.return_value = [
            {"id": "1", "filename": "x.pdf", "pages": 1, "file_size": 1024, "is_indexed": True, "description": "d", "created_at": "2024"}
        ]
        streamlit_stub.session_state["uploaded_documents"] = []
        streamlit_stub.button = lambda *a, **k: False
        feat.render_document_list(api)

    def test_render_list_with_delete_action(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat

        api = MagicMock()
        api.list_documents.return_value = []
        api.delete_document.return_value = {"warning": "w"}
        streamlit_stub.session_state["uploaded_documents"] = [
            {"id": "1", "filename": "x.pdf", "pages": 1, "file_size": 1024, "is_indexed": True, "created_at": "x"}
        ]
        streamlit_stub.button = lambda *a, **k: True
        feat.render_document_list(api)

    def test_render_list_api_error(self, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat
        from frontend_app.services.api_client import FrontendApiError

        api = MagicMock()
        api.list_documents.side_effect = FrontendApiError("x")
        feat.render_document_list(api)

    def test_render_list_unexpected(self, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat

        api = MagicMock()
        api.list_documents.side_effect = RuntimeError("x")
        feat.render_document_list(api)

    def test_delete_document_api_error(self, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat
        from frontend_app.services.api_client import FrontendApiError

        api = MagicMock()
        api.delete_document.side_effect = FrontendApiError("x")
        feat._delete_document(api, {"id": "1"})

    def test_delete_document_unexpected(self, streamlit_stub, reset_modules):
        from frontend_app.features import documents as feat

        api = MagicMock()
        api.delete_document.side_effect = RuntimeError("x")
        feat._delete_document(api, {"id": "1"})


# === features/chat.py ===
class TestChatFeature:
    def test_render_no_input(self, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        streamlit_stub.session_state["messages"] = []
        streamlit_stub.text_input = lambda *a, **k: ""
        streamlit_stub.button = lambda *a, **k: False
        feat.render_chat_interface(MagicMock())

    def test_render_history_with_user_message(self, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        streamlit_stub.session_state["messages"] = [{"role": "user", "content": "historico"}]
        streamlit_stub.text_input = lambda *a, **k: ""
        streamlit_stub.button = lambda *a, **k: False
        feat.render_chat_interface(MagicMock())

    def test_render_with_input_stream(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        streamlit_stub.session_state["messages"] = [{"role": "assistant", "content": "x"}]
        streamlit_stub.session_state["use_stream"] = True
        streamlit_stub.session_state["conversation_id"] = None
        streamlit_stub.text_input = lambda *a, **k: "pergunta"
        streamlit_stub.button = lambda *a, **k: True

        api = MagicMock()
        api.stream_chat_message.return_value = (iter(["- ans | "]), {"conversation_id": "x", "sources": [], "processing_time_ms": 0, "confidence": 0})
        feat.render_chat_interface(api)

    def test_render_with_input_stream_strict_response(self, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        streamlit_stub.session_state["messages"] = []
        streamlit_stub.session_state["use_stream"] = True
        streamlit_stub.session_state["conversation_id"] = None
        streamlit_stub.text_input = lambda *a, **k: "pergunta"
        streamlit_stub.button = lambda *a, **k: True

        api = MagicMock()
        api.stream_chat_message.return_value = (
            iter(['- resposta | Evidência: "trecho"']),
            {
                "conversation_id": "conv-stream",
                "sources": [],
                "processing_time_ms": 20,
                "confidence": 0.8,
                "llm_provider": "openai",
                "llm_fallback_reason": None,
            },
        )

        feat.render_chat_interface(api)
        assert streamlit_stub.session_state["messages"][-1]["role"] == "assistant"

    def test_render_with_input_no_stream(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        streamlit_stub.session_state["messages"] = []
        streamlit_stub.session_state["use_stream"] = False
        streamlit_stub.session_state["conversation_id"] = None
        streamlit_stub.text_input = lambda *a, **k: "pergunta"
        streamlit_stub.button = lambda *a, **k: True

        api = MagicMock()
        api.send_chat_message.return_value = {
            "response": '- ans | Evidência: "abc"',
            "conversation_id": "c",
            "sources": [],
            "processing_time_ms": 100,
            "confidence": 0.5,
        }
        feat.render_chat_interface(api)

    def test_render_chat_handles_api_error(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat
        from frontend_app.services.api_client import FrontendApiError

        streamlit_stub.session_state["messages"] = []
        streamlit_stub.session_state["use_stream"] = False
        streamlit_stub.session_state["conversation_id"] = None
        streamlit_stub.text_input = lambda *a, **k: "pergunta"
        streamlit_stub.button = lambda *a, **k: True

        api = MagicMock()
        api.send_chat_message.side_effect = FrontendApiError("oops")
        feat.render_chat_interface(api)

    def test_render_chat_handles_unexpected(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        streamlit_stub.session_state["messages"] = []
        streamlit_stub.session_state["use_stream"] = False
        streamlit_stub.session_state["conversation_id"] = None
        streamlit_stub.text_input = lambda *a, **k: "pergunta"
        streamlit_stub.button = lambda *a, **k: True

        api = MagicMock()
        api.send_chat_message.side_effect = RuntimeError("oops")
        feat.render_chat_interface(api)

    def test_handle_stream_invalid_response(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        api = MagicMock()
        api.stream_chat_message.return_value = (iter(["livre"]), {"conversation_id": "c"})
        streamlit_stub.session_state["messages"] = []
        streamlit_stub.session_state["use_stream"] = True
        streamlit_stub.session_state["conversation_id"] = None
        feat._handle_stream_response(api, {"message": "x"}, MagicMock())

    def test_validate_invalid_response(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        streamlit_stub.session_state["messages"] = []
        streamlit_stub.session_state["conversation_id"] = None
        feat._validate_and_render_response({"response": "texto livre", "conversation_id": "c"})

    def test_handle_chat_response_payload_without_use_ollama(self, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        streamlit_stub.session_state["use_stream"] = False
        streamlit_stub.session_state["conversation_id"] = "conv-1"

        api = MagicMock()
        api.send_chat_message.return_value = {
            "response": '- ans | Evidência: "abc"',
            "conversation_id": "conv-1",
            "sources": [],
            "processing_time_ms": 10,
            "confidence": 0.3,
            "llm_provider": "openai",
            "llm_fallback_reason": None,
        }

        feat._handle_chat_response(api, "pergunta")

        payload = api.send_chat_message.call_args.args[0]
        assert "use_ollama" not in payload

    def test_notify_status_warning(self, streamlit_stub, reset_modules):
        from frontend_app.features import chat as feat

        feat._notify_response_status("Evidência insuficiente para isso")
        feat._notify_response_status("gerador de linguagem não está disponível")
        feat._notify_response_status("ok normal")

    def test_render_llm_banner_without_openai(self, monkeypatch, reset_modules):
        from frontend_app.features import chat as feat

        monkeypatch.setattr(feat, "detect_available_llm_options", lambda: [("Ollama Local", "ollama")])
        api = MagicMock()
        api.get_runtime_llm_status.return_value = {
            "primary_provider": "ollama",
            "openai_valid": False,
            "health_unavailable": False,
            "detected_llm": "connected",
        }
        feat._render_llm_diagnostic_banner(api)

    def test_render_llm_banner_with_openai(self, monkeypatch, reset_modules):
        from frontend_app.features import chat as feat

        monkeypatch.setattr(
            feat,
            "detect_available_llm_options",
            lambda: [("OpenAI GPT-4o", "openai"), ("Ollama Local", "ollama")],
        )
        api = MagicMock()
        api.get_runtime_llm_status.return_value = {
            "primary_provider": "openai",
            "openai_valid": True,
            "health_unavailable": False,
            "detected_llm": "configured",
        }
        feat._render_llm_diagnostic_banner(api)

    def test_render_llm_banner_health_unavailable(self, monkeypatch, reset_modules):
        from frontend_app.features import chat as feat

        monkeypatch.setattr(feat, "detect_available_llm_options", lambda: [("Ollama Local", "ollama")])
        api = MagicMock()
        api.get_runtime_llm_status.return_value = {
            "primary_provider": "ollama",
            "openai_valid": False,
            "health_unavailable": True,
            "detected_llm": None,
        }
        feat._render_llm_diagnostic_banner(api)

    def test_render_llm_status_variants(self, reset_modules):
        from frontend_app.features import chat as feat

        feat._render_llm_status("ollama", "timeout na OpenAI")
        feat._render_llm_status("ollama", None)
        feat._render_llm_status("openai", None)


# === app.py and streamlit_app.py ===
class TestApp:
    def test_main(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app import app as appmod

        streamlit_stub.button = lambda *a, **k: True
        appmod.main()

    def test_streamlit_entrypoint(self, monkeypatch, reset_modules):
        import runpy

        # main() é chamada se __name__ == "__main__"; aqui só importamos
        try:
            import frontend.streamlit_app as sa  # noqa: F401
        except ModuleNotFoundError:
            import streamlit_app as sa  # noqa: F401

    def test_render_settings_with_external(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app import app as appmod

        monkeypatch.setenv("OPENAI_API_KEY", "x")
        api = MagicMock()
        api.get_runtime_llm_status.return_value = {
            "primary_provider": "openai",
            "openai_valid": True,
            "health_unavailable": False,
            "detected_llm": "configured",
        }
        appmod._render_settings_tab(api)

    def test_render_settings_without_external(self, monkeypatch, streamlit_stub, reset_modules):
        from frontend_app import app as appmod

        for k in ["OPENAI_API_KEY", "AZURE_OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"]:
            monkeypatch.delenv(k, raising=False)
        streamlit_stub.session_state.pop("llm_runtime_status", None)
        api = MagicMock()
        api.get_runtime_llm_status.return_value = {
            "primary_provider": "ollama",
            "openai_valid": False,
            "health_unavailable": False,
            "detected_llm": "connected",
        }
        appmod._render_settings_tab(api)

    def test_render_settings_health_unavailable(self, streamlit_stub, reset_modules):
        from frontend_app import app as appmod

        streamlit_stub.session_state.pop("llm_runtime_status", None)
        api = MagicMock()
        api.get_runtime_llm_status.return_value = {
            "primary_provider": "ollama",
            "openai_valid": False,
            "health_unavailable": True,
            "detected_llm": None,
        }
        appmod._render_settings_tab(api)
