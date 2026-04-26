"""Cobertura de app.services.langgraph_flow."""
import sys
import types

from app.services.langgraph_flow import LangGraphFlow


def _build_flow():
    return LangGraphFlow(
        rewrite_fn=lambda q, h: q + "?",
        retrieve_fn=lambda q: [f"ctx-{q}"],
        generate_fn=lambda q, ctx: f"answer:{q}|ctx={len(ctx)}",
    )


def test_run_with_fake_langgraph(monkeypatch):
    """Stub langgraph.graph para cobrir o caminho com langgraph disponível."""
    fake_pkg = types.ModuleType("langgraph")
    fake_graph_mod = types.ModuleType("langgraph.graph")

    START = "__start__"
    END = "__end__"

    class StateGraph:
        def __init__(self, schema):
            self.nodes = {}
            self.edges = []

        def add_node(self, name, fn):
            self.nodes[name] = fn

        def add_edge(self, a, b):
            self.edges.append((a, b))

        def compile(self):
            nodes = self.nodes
            edges = self.edges

            class App:
                def invoke(_self, initial):
                    state = dict(initial)
                    # ordem topológica simples a partir de START
                    current = START
                    visited = set()
                    while True:
                        nxts = [
                            b for a, b in edges if a == current and b not in visited
                        ]
                        if not nxts:
                            break
                        nxt = nxts[0]
                        visited.add(nxt)
                        if nxt == END:
                            break
                        out = nodes[nxt](state)
                        if out:
                            state.update(out)
                        current = nxt
                    return state

            return App()

    fake_graph_mod.START = START
    fake_graph_mod.END = END
    fake_graph_mod.StateGraph = StateGraph
    monkeypatch.setitem(sys.modules, "langgraph", fake_pkg)
    monkeypatch.setitem(sys.modules, "langgraph.graph", fake_graph_mod)

    flow = _build_flow()
    out = flow.run("oi", history=[])
    assert out["query"] == "oi?"
    assert out["context"] == ["ctx-oi?"]
    assert out["answer"].startswith("answer:oi?")


def test_run_fallback_when_langgraph_missing(monkeypatch):
    """Forçar fallback simulando ausência de langgraph."""
    monkeypatch.setitem(sys.modules, "langgraph", None)
    monkeypatch.setitem(sys.modules, "langgraph.graph", None)

    flow = _build_flow()
    out = flow.run("teste", history=["a", "b"])
    assert out["query"] == "teste?"
    assert out["context"] == ["ctx-teste?"]
    assert out["answer"].startswith("answer:teste?")
