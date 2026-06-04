"""graph/crud.py — Function graph CRUD and parameter management."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state
from core.plugin_bridge import _bgt
from ioutils.pin_utils import _make_pin_type
from graph.base import (
    _get_graph, _get_node_class, _load_auto_node,
    _reg, _spawn_node,
)
from graph.layout import _parse_bounds


def create_function(bp: unreal.Blueprint, fn_name: str):
    bp_name = bp.get_name()
    if fn_name in state.fn_registry.get(bp_name, []):
        raise CommandError(f"Function '{fn_name}' already exists.")

    graph = unreal.BlueprintEditorLibrary.add_function_graph(bp, fn_name)
    if graph is None:
        raise RuntimeError(f"add_function_graph returned None for '{fn_name}'.")

    state.fn_graphs.setdefault(bp_name, {})[fn_name] = graph
    state.fn_registry.setdefault(bp_name, []).append(fn_name)
    state.selected_fn_name[bp_name] = fn_name

    entry = _load_auto_node(graph, "K2Node_FunctionEntry")
    if entry is not None:
        state.fn_entry_nodes.setdefault(bp_name, {})[fn_name] = entry
        _reg(bp_name, fn_name, "Entry", entry)
        lib = _bgt()
        if lib is not None:
            try:
                nb = _parse_bounds(lib.get_node_bounds(entry))
                state.fn_node_sizes.setdefault(bp_name, {}).setdefault(fn_name, {})["Entry"] = (nb[2], nb[3])
            except Exception:
                pass

    return graph


def delete_function(bp: unreal.Blueprint, fn_name: str):
    bp_name = bp.get_name()
    graph   = _get_graph(bp, fn_name)
    try:
        unreal.BlueprintEditorLibrary.remove_graph(bp, graph)
    except Exception as e:
        raise RuntimeError(f"Failed to remove graph: {e}")
    state.fn_graphs.get(bp_name, {}).pop(fn_name, None)
    fns = state.fn_registry.get(bp_name, [])
    if fn_name in fns:
        fns.remove(fn_name)
    if state.selected_fn_name.get(bp_name) == fn_name:
        state.selected_fn_name.pop(bp_name, None)
    state.fn_nodes.get(bp_name, {}).pop(fn_name, None)
    state.fn_node_sizes.get(bp_name, {}).pop(fn_name, None)


def list_functions(bp: unreal.Blueprint) -> list[str]:
    return list(state.fn_registry.get(bp.get_name(), []))


def select_function(bp: unreal.Blueprint, fn_name: str):
    _get_graph(bp, fn_name)
    state.selected_fn_name[bp.get_name()] = fn_name


def add_input(bp: unreal.Blueprint, fn_name: str,
              param_name: str, type_name: str):
    _get_graph(bp, fn_name)
    pin_type = _make_pin_type(type_name)

    lib = _bgt()
    if lib is not None:
        bp_name = bp.get_name()
        entry = state.fn_entry_nodes.get(bp_name, {}).get(fn_name)
        if entry is not None:
            if lib.add_function_input(entry, param_name, pin_type, 1):
                return

    fn = getattr(unreal.BlueprintEditorLibrary, "add_function_input", None)
    if fn is not None:
        try:
            fn(bp, fn_name, param_name, pin_type)
            return
        except Exception as e:
            raise RuntimeError(f"add_function_input failed: {e}")

    bp_name = bp.get_name()
    entry = state.fn_entry_nodes.get(bp_name, {}).get(fn_name)

    if entry is None:
        raise CommandError(
            f"Cannot add function inputs: 'add_function_input' is not available and "
            f"the entry node for '{fn_name}' was not found. "
            f"Try CREATE FUNCTION {fn_name} again before ADD INPUT."
        )

    _cm = getattr(entry, "call_method", None)
    if _cm is None:
        raise CommandError(
            "Cannot add function inputs: entry node has no call_method. "
            "This UE build does not expose K2Node UFunctions to Python."
        )

    for args in (
        (param_name, pin_type, 1),
        (param_name, pin_type),
    ):
        try:
            _cm("CreateUserDefinedPin", args)
            return
        except Exception as e:
            if "Failed to find function" not in str(e):
                raise CommandError(f"ADD INPUT failed during CreateUserDefinedPin: {e}")
            continue

    from blueprint.variables import _ensure_variable
    from nodes.variables import add_node_get_variable
    bp_name = bp.get_name()
    old_fn = state.selected_fn_name.get(bp_name)
    state.selected_fn_name[bp_name] = fn_name
    try:
        _ensure_variable(bp, param_name, pin_type)
        add_node_get_variable(bp, param_name)
    except Exception as e:
        raise CommandError(
            f"ADD INPUT: could not create fallback variable/node for '{param_name}': {e}"
        )
    finally:
        if old_fn is not None:
            state.selected_fn_name[bp_name] = old_fn
        else:
            state.selected_fn_name.pop(bp_name, None)


def add_output(bp: unreal.Blueprint, fn_name: str,
               param_name: str, type_name: str):
    graph    = _get_graph(bp, fn_name)
    pin_type = _make_pin_type(type_name)

    lib = _bgt()
    if lib is not None:
        result = _load_auto_node(graph, "K2Node_FunctionResult")
        if result is None:
            cls = _get_node_class("K2Node_FunctionResult")
            if cls is not None:
                result = lib.add_node_to_graph(graph, cls, 600, 0)
        if result is not None and lib.add_function_input(result, param_name, pin_type, 0):
            state.fn_nodes.setdefault(bp.get_name(), {}).setdefault(fn_name, {}).setdefault("Return", result)
            return

    fn = getattr(unreal.BlueprintEditorLibrary, "add_function_output", None)
    if fn is not None:
        try:
            fn(bp, fn_name, param_name, pin_type)
            return
        except Exception as e:
            raise RuntimeError(f"add_function_output failed: {e}")

    raise CommandError(
        "Cannot add function outputs: 'add_function_output' is not available "
        "in this Unreal Engine build."
    )
