"""nodes/base.py — Shared node-creation helpers."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state
from core.plugin_bridge import _bgt
from graph.base import _get_node_class, _spawn_node


_STANDARD_MACROS_PATHS = (
    "/Engine/BlueprintCore/Macros/StandardMacros",
    "/Engine/EditorBlueprintResources/StandardMacros",
)


def _call_function_node(graph: unreal.EdGraph,
                        class_path: str, fn_name: str, x: int, y: int):
    for method in ("add_function_call_to_graph", "add_call_function_to_graph"):
        fn = getattr(unreal.BlueprintEditorLibrary, method, None)
        if fn is None:
            continue
        try:
            node = fn(graph, class_path, fn_name, unreal.Vector2D(x, y))
            if node is not None:
                return node
        except Exception:
            continue

    try:
        node = _spawn_node(graph, unreal.K2Node_CallFunction, x, y)
        lib = _bgt()
        if lib is not None:
            lib.set_call_function_reference(node, class_path, fn_name)
        return node
    except Exception as e:
        raise RuntimeError(f"Could not create CallFunction node '{fn_name}': {e}")


def _spawn_macro_node(graph, macro_name: str, x: int, y: int) -> tuple:
    node_class = _get_node_class("K2Node_MacroInstance")
    if node_class is None:
        raise CommandError(
            "Cannot load K2Node_MacroInstance. Not available in this UE build."
        )

    node = _spawn_node(graph, node_class, x, y)

    macro_set = False
    macro_bp = None
    for path in _STANDARD_MACROS_PATHS:
        try:
            macro_bp = unreal.load_asset(path)
            if macro_bp is not None:
                break
        except Exception:
            continue

    if macro_bp is not None:
        macro_graph = None
        try:
            graphs = list(macro_bp.get_editor_property("macro_graphs"))
            for g in graphs:
                if g.get_name() == macro_name:
                    macro_graph = g
                    break
        except Exception:
            pass

        if macro_graph is not None:
            try:
                node.set_editor_property("macro_graph", macro_graph)
                macro_set = True
            except Exception as e:
                unreal.log(f"[BP] {macro_name}: set macro_graph via property failed: {e}")

        if not macro_set:
            lib = _bgt()
            if lib is not None:
                for method_name in ("set_macro_instance_reference",
                                    "set_macro_graph_reference"):
                    fn = getattr(lib, method_name, None)
                    if fn is not None:
                        try:
                            fn(node, macro_bp, macro_name)
                            macro_set = True
                            break
                        except Exception as e:
                            unreal.log(f"[BP] {macro_name}: {method_name} failed: {e}")
    else:
        unreal.log(f"[BP] {macro_name}: could not load StandardMacros from any path")

    if not macro_set:
        unreal.log(
            f"[BP] WARNING: {macro_name} node created but macro reference was not set. "
            "Pins may be missing."
        )

    return node, macro_set
