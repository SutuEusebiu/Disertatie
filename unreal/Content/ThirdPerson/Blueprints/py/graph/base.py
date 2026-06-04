"""graph/base.py — Shared low-level helpers used by all graph submodules."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state
from core.plugin_bridge import _bgt


def _get_node_class(cls_name: str):
    cls = getattr(unreal, cls_name, None)
    if cls is not None:
        return cls
    try:
        cls = unreal.find_class(cls_name)
        if cls is not None:
            return cls
    except Exception:
        pass
    for pkg in ("BlueprintGraph", "UnrealEd", "KismetCompiler"):
        try:
            cls = unreal.load_class(None, f"/Script/{pkg}.{cls_name}")
            if cls is not None:
                return cls
        except Exception:
            pass
    return None


def _get_graph(bp: unreal.Blueprint, fn_name: str) -> unreal.EdGraph:
    graph = state.fn_graphs.get(bp.get_name(), {}).get(fn_name)
    if graph is None:
        raise CommandError(
            f"Function '{fn_name}' not found in '{bp.get_name()}'. "
            f"Use LIST FUNCTIONS to see available functions."
        )
    return graph


def _require_selected_graph(bp: unreal.Blueprint) -> tuple[str, unreal.EdGraph]:
    fn_name = state.selected_fn_name.get(bp.get_name())
    if fn_name is None:
        raise CommandError(
            "No function selected. "
            "Use CREATE FUNCTION or SELECT FUNCTION first."
        )
    return fn_name, _get_graph(bp, fn_name)


def _all_nodes(graph: unreal.EdGraph) -> list[unreal.EdGraphNode]:
    for getter in (
        lambda: list(graph.get_editor_property("nodes")),
        lambda: list(graph.nodes),
    ):
        try:
            nodes = getter()
            if nodes:
                return nodes
        except Exception:
            pass
    return []


def _find_result_node(graph: unreal.EdGraph):
    for node in _all_nodes(graph):
        try:
            cls_name = node.get_class().get_name()
            if "FunctionResult" in cls_name or "ReturnNode" in cls_name:
                return node
        except Exception:
            continue
    return None


def _load_auto_node(graph, class_name: str):
    try:
        base = graph.get_path_name()
    except Exception:
        return None
    for n in range(8):
        try:
            node = unreal.load_object(None, f"{base}.{class_name}_{n}")
            if node is not None:
                return node
        except Exception:
            pass
    return None


def _unique_label(prefix: str, bp_name: str, fn_key: str) -> str:
    existing = set(state.fn_nodes.get(bp_name, {}).get(fn_key, {}).keys())
    i = 0
    while f"{prefix}_{i}" in existing:
        i += 1
    return f"{prefix}_{i}"


def _set_label(node: unreal.EdGraphNode, label: str):
    try:
        node.set_editor_property("node_comment", label)
    except Exception:
        pass


def _reg(bp_name: str, fn_key: str, label: str, node):
    state.fn_nodes.setdefault(bp_name, {}).setdefault(fn_key, {})[label] = node


def _spawn_node(graph: unreal.EdGraph, node_class, x: int = 0, y: int = 0):
    if node_class is None:
        raise RuntimeError("node_class is None — class not found in this UE build.")

    lib = _bgt()
    if lib is not None:
        node = lib.add_node_to_graph(graph, node_class, x, y)
        if node is not None:
            return node

    try:
        node = unreal.new_object(node_class, graph)
    except Exception as e:
        raise RuntimeError(f"new_object failed for '{node_class}': {e}")
    for prop, val in (("node_pos_x", x), ("node_pos_y", y)):
        try:
            node.set_editor_property(prop, val)
        except Exception:
            pass
    return node
