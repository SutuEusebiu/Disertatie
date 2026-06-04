"""nodes/utility.py — PrintString, Return, Math, AI Controller, Delay, List."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state
from core.plugin_bridge import _bgt, _get_pin_info
from graph.base import (
    _get_node_class, _require_selected_graph, _unique_label,
    _set_label, _reg, _spawn_node,
    _all_nodes, _load_auto_node, _find_result_node,
)
from graph.layout import _parse_bounds, _place_node
from nodes.base import _call_function_node


_MATH_OPS: dict[str, dict[str, tuple[str, str]]] = {
    "add":      {"int": ("KismetMathLibrary", "Add_IntInt"),
                 "float": ("KismetMathLibrary", "Add_DoubleDouble")},
    "subtract": {"int": ("KismetMathLibrary", "Subtract_IntInt"),
                 "float": ("KismetMathLibrary", "Subtract_DoubleDouble")},
    "multiply": {"int": ("KismetMathLibrary", "Multiply_IntInt"),
                 "float": ("KismetMathLibrary", "Multiply_DoubleDouble")},
    "divide":   {"int": ("KismetMathLibrary", "Divide_IntInt"),
                 "float": ("KismetMathLibrary", "Divide_DoubleDouble")},
}


def add_node_print_string(bp: unreal.Blueprint, message: str) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    node = _call_function_node(
        graph, "/Script/Engine.KismetSystemLibrary", "PrintString", 0, 0
    )

    if not message.startswith("$"):
        lib = _bgt()
        if lib is not None:
            try:
                lib.set_pin_default_value(node, "InString", message)
            except Exception:
                pass

    label = _unique_label("PrintString", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    return label, _get_pin_info(node)


def add_node_return(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    existing = state.fn_nodes.get(bp_name, {}).get(fn_key, {}).get("Return")
    if existing is not None:
        return "Return", _get_pin_info(existing)

    auto_result = _load_auto_node(graph, "K2Node_FunctionResult")
    if auto_result is not None:
        _set_label(auto_result, "Return")
        _reg(bp_name, fn_key, "Return", auto_result)
        return "Return", _get_pin_info(auto_result)

    scan = _find_result_node(graph)
    if scan is not None:
        _set_label(scan, "Return")
        _reg(bp_name, fn_key, "Return", scan)
        return "Return", _get_pin_info(scan)

    cls = _get_node_class("K2Node_FunctionResult")
    if cls is None:
        raise CommandError(
            "Cannot add Return node: K2Node_FunctionResult is not accessible "
            "in this Unreal Engine build."
        )
    try:
        node = _spawn_node(graph, cls, 0, 0)
        _set_label(node, "Return")
        _reg(bp_name, fn_key, "Return", node)
        _place_node(graph, node, bp_name, fn_key, "Return")
        return "Return", _get_pin_info(node)
    except Exception as e:
        raise RuntimeError(f"Failed to add Return node: {e}")


def add_node_math(bp: unreal.Blueprint, operation: str,
                  value_type: str = "int") -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    op = operation.lower()
    vt = value_type.lower()
    if op not in _MATH_OPS:
        raise CommandError(
            f"Unknown math operation '{operation}'. "
            f"Use: {', '.join(_MATH_OPS)}"
        )
    type_map = _MATH_OPS[op]
    if vt not in type_map:
        raise CommandError(
            f"Unknown type '{value_type}' for '{operation}'. "
            f"Use: {', '.join(type_map)}"
        )

    lib_name, fn_name = type_map[vt]
    node = _call_function_node(
        graph, f"/Script/Engine.{lib_name}", fn_name, 0, 0
    )

    label = _unique_label(op.capitalize(), bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    return label, _get_pin_info(node)


def add_node_get_ai_controller(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    node = _call_function_node(
        graph,
        "/Script/AIModule.AIBlueprintHelperLibrary",
        "GetAIController",
        0, 0,
    )

    label = _unique_label("GetAIController", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    return label, _get_pin_info(node)


def add_node_delay(bp: unreal.Blueprint) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    node = _call_function_node(
        graph, "/Script/Engine.KismetSystemLibrary", "Delay", 0, 0
    )

    label = _unique_label("Delay", bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added Delay node as '{label}'")
    return label, _get_pin_info(node)


def list_nodes(bp: unreal.Blueprint) -> list[str]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    tracked = list(state.fn_nodes.get(bp_name, {}).get(fn_key, {}).keys())
    if tracked:
        return tracked

    names = []
    for node in _all_nodes(graph):
        try:
            comment = node.get_editor_property("node_comment")
            names.append(str(comment) if comment else node.get_class().get_name())
        except Exception:
            names.append("(unknown)")
    return names


def list_nodes_positions(bp: unreal.Blueprint) -> list[str]:
    fn_key, _ = _require_selected_graph(bp)
    bp_name = bp.get_name()
    node_map = state.fn_nodes.get(bp_name, {}).get(fn_key, {})
    if not node_map:
        return []

    lib = _bgt()
    results = []
    for label, node in node_map.items():
        x, y, w, h = 0, 0, 0, 0
        if lib is not None:
            try:
                x, y, w, h = _parse_bounds(lib.get_node_bounds(node))
            except Exception:
                pass
        else:
            try:
                x = node.get_editor_property("node_pos_x")
                y = node.get_editor_property("node_pos_y")
            except Exception:
                pass
            cached = state.fn_node_sizes.get(bp_name, {}).get(fn_key, {}).get(label)
            if cached:
                w, h = cached
        results.append(f"{label}  x={x}  y={y}  w={w}  h={h}")
    return results
