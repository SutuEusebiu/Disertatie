"""nodes/function_call.py — CallFunction and generic function call nodes."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state
from core.plugin_bridge import _bgt, _get_pin_info
from graph.base import (
    _require_selected_graph, _unique_label,
    _set_label, _reg, _spawn_node,
)
from graph.layout import _place_node
from nodes.base import _call_function_node


def add_node_call_function(bp: unreal.Blueprint, func_name: str) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    if func_name not in state.fn_registry.get(bp_name, []):
        raise CommandError(
            f"Function '{func_name}' not found on '{bp_name}'. "
            f"Available: {', '.join(state.fn_registry.get(bp_name, []))}"
        )

    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    except Exception:
        pass

    node = _spawn_node(graph, unreal.K2Node_CallFunction, 0, 0)
    lib = _bgt()
    if lib is not None:
        bp_path = bp.get_path_name()
        package = bp_path.rsplit(".", 1)[0]
        class_path = f"{package}.{bp_name}_C"
        try:
            lib.set_call_function_reference(node, class_path, func_name)
        except Exception as e:
            unreal.log(f"[BP] set_call_function_reference for self func: {e}")

    label = _unique_label(func_name, bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    return label, _get_pin_info(node)


def add_node_generic_function(bp: unreal.Blueprint,
                              class_path_or_alias: str,
                              function_name: str | None = None) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    if function_name is not None:
        class_path = class_path_or_alias
        fn_name = function_name
    else:
        from commands.aliases import resolve_alias
        result = resolve_alias(class_path_or_alias)
        if result is None:
            raise CommandError(
                f"Unknown function alias '{class_path_or_alias}'. "
                f"Use LIST ALIASES to see available functions, "
                f"or use the full form: ADD NODE Function <class_path> <function_name>"
            )
        class_path, fn_name = result

    node = _call_function_node(graph, class_path, fn_name, 0, 0)

    label = _unique_label(fn_name, bp_name, fn_key)
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    unreal.log(f"[BP] Added Function node '{class_path}::{fn_name}' as '{label}'")
    return label, _get_pin_info(node)
