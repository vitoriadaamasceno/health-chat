"""Optional LangGraph orchestration for chat retrieval/generation.

This module is designed to degrade gracefully when langgraph is unavailable.
"""
from __future__ import annotations

import asyncio
from typing import Any, Callable, Dict, List, TypedDict


class GraphState(TypedDict, total=False):
    query: str
    rewritten_query: str
    context: List[str]
    answer: str


class LangGraphFlow:
    """Builds and runs a minimal retrieval/generation graph."""

    def __init__(
        self,
        rewrite_fn: Callable[[str, List[str]], str],
        retrieve_fn: Callable[[str], List[str]],
        generate_fn: Callable[[str, List[str]], str],
    ):
        self.rewrite_fn = rewrite_fn
        self.retrieve_fn = retrieve_fn
        self.generate_fn = generate_fn

    def run(self, query: str, history: List[str]) -> Dict[str, Any]:
        """Run with LangGraph if available, fallback to sequential pipeline."""
        try:
            from langgraph.graph import END, START, StateGraph

            def rewrite_node(state: GraphState) -> GraphState:
                rewritten = self.rewrite_fn(state["query"], history)
                return {"rewritten_query": rewritten}

            def retrieve_node(state: GraphState) -> GraphState:
                rewritten = state.get("rewritten_query") or state["query"]
                context = self.retrieve_fn(rewritten)
                return {"context": context}

            def generate_node(state: GraphState) -> GraphState:
                rewritten = state.get("rewritten_query") or state["query"]
                answer = self.generate_fn(rewritten, state.get("context") or [])
                return {"answer": answer}

            graph = StateGraph(GraphState)
            graph.add_node("rewrite_query", rewrite_node)
            graph.add_node("retrieve", retrieve_node)
            graph.add_node("generate", generate_node)
            graph.add_edge(START, "rewrite_query")
            graph.add_edge("rewrite_query", "retrieve")
            graph.add_edge("retrieve", "generate")
            graph.add_edge("generate", END)
            app = graph.compile()
            state = app.invoke({"query": query})
            return {
                "query": state.get("rewritten_query") or query,
                "context": state.get("context") or [],
                "answer": state.get("answer") or "",
            }
        except Exception:
            rewritten = self.rewrite_fn(query, history)
            context = self.retrieve_fn(rewritten)
            answer = self.generate_fn(rewritten, context)
            return {"query": rewritten, "context": context, "answer": answer}

    async def run_async(self, query: str, history: List[str]) -> Dict[str, Any]:
        """Async pipeline variant — aguarda callables que retornam corrotinas.

        Tenta usar LangGraph com ``ainvoke`` quando disponível; caso contrário
        executa rewrite → retrieve → generate sequencialmente de forma assíncrona.
        """

        async def _call(fn: Callable, *args: Any) -> Any:
            result = fn(*args)
            if asyncio.iscoroutine(result):
                return await result
            return result

        try:
            from langgraph.graph import END, START, StateGraph

            async def rewrite_node(state: GraphState) -> GraphState:
                rewritten = await _call(self.rewrite_fn, state["query"], history)
                return {"rewritten_query": rewritten}

            async def retrieve_node(state: GraphState) -> GraphState:
                rewritten = state.get("rewritten_query") or state["query"]
                context = await _call(self.retrieve_fn, rewritten)
                return {"context": context}

            async def generate_node(state: GraphState) -> GraphState:
                rewritten = state.get("rewritten_query") or state["query"]
                answer = await _call(self.generate_fn, rewritten, state.get("context") or [])
                return {"answer": answer}

            graph = StateGraph(GraphState)
            graph.add_node("rewrite_query", rewrite_node)
            graph.add_node("retrieve", retrieve_node)
            graph.add_node("generate", generate_node)
            graph.add_edge(START, "rewrite_query")
            graph.add_edge("rewrite_query", "retrieve")
            graph.add_edge("retrieve", "generate")
            graph.add_edge("generate", END)
            app = graph.compile()
            state = await app.ainvoke({"query": query})
            return {
                "query": state.get("rewritten_query") or query,
                "context": state.get("context") or [],
                "answer": state.get("answer") or "",
            }
        except Exception:
            rewritten = await _call(self.rewrite_fn, query, history)
            context = await _call(self.retrieve_fn, rewritten)
            answer = await _call(self.generate_fn, rewritten, context)
            return {"query": rewritten, "context": context, "answer": answer}
