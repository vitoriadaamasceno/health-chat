"""Document management feature module for the Streamlit frontend."""
from __future__ import annotations

import streamlit as st

from frontend_app.services.api_client import ApiClient, FrontendApiError
from frontend_app.ui.theme import show_toast


def render_document_upload(api_client: ApiClient) -> None:
    """Render the upload form and submit selected files to the backend."""
    st.subheader("📄 Upload de Documentos")
    uploaded_file = st.file_uploader(
        "Selecione um arquivo PDF",
        type=["pdf"],
        accept_multiple_files=False,
    )

    col1, col2 = st.columns(2)
    with col1:
        description = st.text_area("Descrição (opcional)", max_chars=500)

    with col2:
        if uploaded_file is None:
            return
        if st.button("📤 Upload Documento", use_container_width=True):
            _submit_document_upload(api_client, uploaded_file, description)


def _submit_document_upload(api_client: ApiClient, uploaded_file, description: str) -> None:
    with st.spinner("Processando documento..."):
        try:
            response_data = api_client.upload_document(
                file_name=uploaded_file.name,
                file_handle=uploaded_file,
                content_type=uploaded_file.type,
                description=description,
            )
            _notify_upload_stages(response_data)
            _cache_uploaded_document(response_data)
            st.rerun()
        except FrontendApiError as exc:
            show_toast(f"Falha no upload: {exc}", "error")
            st.error(f"Erro no upload: {exc}")
        except Exception as exc:
            show_toast(f"Erro na requisição: {exc}", "error")
            st.error(f"Erro na requisição: {exc}")


def _notify_upload_stages(response_data: dict) -> None:
    for stage in response_data.get("stages", []):
        status = stage.get("status", "info")
        message = stage.get("message", "Etapa concluída")
        show_toast(message, status if status in {"success", "warning", "error"} else "info")

    if response_data.get("indexed"):
        show_toast("Upload concluído com sucesso", "success")
        st.success("✅ Documento recebido, salvo e indexado com sucesso!")
        return

    show_toast("Upload concluído com pendências", "warning")
    st.warning("⚠️ Documento salvo, mas a indexação ficou pendente ou parcial.")


def _cache_uploaded_document(response_data: dict) -> None:
    document_info = response_data.get("document")
    if document_info:
        st.session_state.uploaded_documents.insert(0, document_info)


def render_document_list(api_client: ApiClient) -> None:
    """Render the indexed documents list and deletion actions."""
    st.subheader("📚 Documentos Indexados")
    try:
        documents = api_client.list_documents()
        documents = _merge_cached_documents(documents)
        if not documents:
            st.info("Nenhum documento indexado ainda. Faça upload de um documento para começar!")
            return

        for document in documents:
            _render_document_card(api_client, document)
    except FrontendApiError as exc:
        show_toast(f"Erro ao listar documentos: {exc}", "error")
        st.error(f"Erro ao listar documentos: {exc}")
    except Exception as exc:
        show_toast(f"Erro ao listar documentos: {exc}", "error")
        st.error(f"Erro ao listar documentos: {exc}")


def _merge_cached_documents(documents: list[dict]) -> list[dict]:
    if st.session_state.uploaded_documents:
        existing_ids = {doc.get("id") for doc in documents if isinstance(doc, dict)}
        for cached_document in st.session_state.uploaded_documents:
            if cached_document.get("id") not in existing_ids:
                documents.insert(0, cached_document)
    return documents


def _render_document_card(api_client: ApiClient, document: dict) -> None:
    with st.expander(f"📋 {document.get('filename', 'Documentos sem nome')}"):
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Páginas", document.get("pages", "N/A"))
        with col2:
            st.metric("Tamanho", f"{document.get('file_size', 0) / 1024:.1f} KB")
        with col3:
            st.metric("Data", document.get("created_at", "N/A"))

        if document.get("description"):
            st.write(f"**Descrição:** {document['description']}")

        st.caption(f"Indexado: {'sim' if document.get('is_indexed') else 'não'}")
        if st.button("🗑️ Deletar", key=f"delete_{document['id']}"):
            _delete_document(api_client, document)


def _delete_document(api_client: ApiClient, document: dict) -> None:
    try:
        delete_data = api_client.delete_document(document["id"])
        show_toast("Documento deletado com sucesso", "success")
        warning_message = delete_data.get("warning")
        if warning_message:
            show_toast(warning_message, "warning")

        st.session_state.uploaded_documents = [
            cached_doc
            for cached_doc in st.session_state.uploaded_documents
            if cached_doc.get("id") != document.get("id")
        ]
        st.rerun()
    except FrontendApiError as exc:
        show_toast(f"Erro ao deletar: {exc}", "error")
        st.error(f"Erro ao deletar documento: {exc}")
    except Exception as exc:
        show_toast(f"Erro ao deletar: {exc}", "error")
        st.error(f"Erro ao deletar documento: {exc}")
