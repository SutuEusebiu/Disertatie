"""nodes/flow.py — Control flow nodes: Branch, Sequence, Compare, ForLoop, etc."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state
from core.plugin_bridge import _get_pin_info
from graph.base import (
    _get_node_class, _require_selected_graph, _unique_label,
    _set_label, _reg, _spawn_node,
)
from graph.layout import _place_node
from nodes.base import _call_function_node, _spawn_macro_node


_COMPARE_OPS: dict[str, dict[str, tuple[str, str]]] = {
    "greater":      {"int": ("KismetMathLibrary", "Greater_IntInt"),
                     "float": ("KismetMathLibrary", "Greater_DoubleDouble")},
    "less":         {"int": ("KismetMathLibrary", "Less_IntInt"),
                     "float": ("KismetMathLibrary", "Less_DoubleDouble")},
    "equal":        {"int": ("KismetMathLibrary", "EqualEqual_IntInt"),
                     "float": ("KismetMathLibrary", "EqualEqual_DoubleDouble"),
                     "string": ("KismetMathLibrary", "EqualEqual_StringString"),
                     "bool": ("KismetMathLibrary", "EqualEqual_BoolBool")},
    "notequal":     {"int": ("KismetMathLibrary", "NotEqual_IntInt"),
                     "float": ("KismetMathLibrary", "NotEqual_DoubleDouble")},
    "greaterequal": {"int": ("KismetMathLibrary", "GreaterEqual_IntInt"),
                     "float": ("KismetMathLibrary", "GreaterEqual_DoubleDouble")},
    "lessequal":    {"int": ("KismetMathLibrary", "LessEqual_IntInt"),
                     "float": ("KismetMathLibrary", "LessEqual_DoubleDouble")},
}

_COMPARE_LABELS = {
    "greater": "Greater", "less": "Less", "equal": "Equal",
    "notequal": "NotEqual", "greaterequal": "GreaterEqual",
    "lessequal": "LessEqual",
}


def add_node_branch(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    node_class = _get_node_class("K2Node_IfThenElse")
    if node_class is None:
        raise CommandError("Cannot load K2Node_IfThenElse. Not available in this UE build.")

    node = _spawn_node(graph, node_class, 0, 0)
    label = _unique_label("Branch", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added Branch node as '{label}'")
    return label, _get_pin_info(node)


def add_node_sequence(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    node_class = _get_node_class("K2Node_ExecutionSequence")
    if node_class is None:
        raise CommandError("Cannot load K2Node_ExecutionSequence. Not available in this UE build.")

    node = _spawn_node(graph, node_class, 0, 0)
    label = _unique_label("Sequence", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added Sequence node as '{label}'")
    return label, _get_pin_info(node)


def add_node_compare(bp: unreal.Blueprint, operation: str,
                     value_type: str = "int") -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    op = operation.lower()
    vt = value_type.lower()
    if op not in _COMPARE_OPS:
        raise CommandError(
            f"Unknown comparison '{operation}'. Use: {', '.join(_COMPARE_OPS)}"
        )
    type_map = _COMPARE_OPS[op]
    if vt not in type_map:
        raise CommandError(
            f"Unknown type '{value_type}' for '{operation}'. Use: {', '.join(type_map)}"
        )

    lib_name, fn_name = type_map[vt]
    node = _call_function_node(graph, f"/Script/Engine.{lib_name}", fn_name, 0, 0)

    display = _COMPARE_LABELS.get(op, op.capitalize())
    label = _unique_label(display, bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added {display} comparison node as '{label}'")
    return label, _get_pin_info(node)


def add_node_for_loop(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()
    node, macro_set = _spawn_macro_node(graph, "ForLoop", 0, 0)
    label = _unique_label("ForLoop", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added ForLoop node as '{label}' (macro_set={macro_set})")
    return label, _get_pin_info(node)


def add_node_do_once(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()
    node, macro_set = _spawn_macro_node(graph, "DoOnce", 0, 0)
    label = _unique_label("DoOnce", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added DoOnce node as '{label}' (macro_set={macro_set})")
    return label, _get_pin_info(node)


def add_node_flip_flop(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()
    node, macro_set = _spawn_macro_node(graph, "FlipFlop", 0, 0)
    label = _unique_label("FlipFlop", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added FlipFlop node as '{label}' (macro_set={macro_set})")
    return label, _get_pin_info(node)


def add_node_gate(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()
    node, macro_set = _spawn_macro_node(graph, "Gate", 0, 0)
    label = _unique_label("Gate", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added Gate node as '{label}' (macro_set={macro_set})")
    return label, _get_pin_info(node)


def add_node_while_loop(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()
    node, macro_set = _spawn_macro_node(graph, "WhileLoop", 0, 0)
    label = _unique_label("WhileLoop", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added WhileLoop node as '{label}' (macro_set={macro_set})")
    return label, _get_pin_info(node)


def add_node_do_n(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()
    node, macro_set = _spawn_macro_node(graph, "DoN", 0, 0)
    label = _unique_label("DoN", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added DoN node as '{label}' (macro_set={macro_set})")
    return label, _get_pin_info(node)
