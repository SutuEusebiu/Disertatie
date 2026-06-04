"""nodes/variables.py — Variable Get/Set nodes and member variable management."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state
from core.plugin_bridge import _bgt, _get_pin_info
from ioutils.pin_utils import _make_pin_type, _typed_value, _find_pin
from graph.base import (
    _get_node_class, _require_selected_graph, _unique_label,
    _set_label, _reg, _spawn_node,
)
from graph.layout import _place_node


def _load_cdo(bp: unreal.Blueprint):
    bp_path = bp.get_path_name()
    package = bp_path.rsplit(".", 1)[0]
    bp_name = bp.get_name()
    cdo_path = f"{package}.Default__{bp_name}_C"
    try:
        return unreal.load_object(None, cdo_path)
    except Exception:
        return None


def _set_variable_default(bp: unreal.Blueprint, var_name: str,
                          type_name: str, value_str: str) -> str:
    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    except Exception as e:
        return f"FAILED(compile:{e})"

    cdo = _load_cdo(bp)
    if cdo is None:
        return "FAILED(cdo_not_found)"

    try:
        typed = _typed_value(type_name, value_str)
        cdo.set_editor_property(var_name, typed)
        return "OK"
    except Exception as e:
        return f"FAILED(cdo_set:{e})"


def _ensure_variable(bp: unreal.Blueprint, var_name: str,
                     pin_type: unreal.EdGraphPinType):
    lib = _bgt()
    if lib is not None:
        try:
            if var_name in list(lib.get_blueprint_variable_names(bp)):
                return
        except Exception:
            pass
    fn = getattr(unreal.BlueprintEditorLibrary, "get_blueprint_member_variable_names", None)
    if fn is not None:
        try:
            if var_name in [str(n) for n in fn(bp)]:
                return
        except Exception:
            pass
    try:
        unreal.BlueprintEditorLibrary.add_member_variable(bp, var_name, pin_type)
    except Exception as e:
        raise RuntimeError(f"Could not create variable '{var_name}': {e}")


def add_member_variable(bp: unreal.Blueprint, var_name: str,
                        type_name: str, default_value: str | None = None) -> str:
    pin_type = _make_pin_type(type_name)
    _ensure_variable(bp, var_name, pin_type)
    state.bp_variable_types.setdefault(bp.get_name(), {})[var_name] = type_name
    if default_value is not None:
        return _set_variable_default(bp, var_name, type_name, default_value)
    return "no_default"


def _get_generated_class(bp, diag: list[str]):
    bp_path = bp.get_path_name()
    gc_path = bp_path + "_C"
    diag.append(f"gc_path={gc_path}")

    try:
        cls = bp.get_editor_property("generated_class")
        if cls is not None:
            diag.append("gen_cls:A=OK")
            return cls
    except Exception:
        pass

    try:
        cls = unreal.load_class(None, gc_path)
        if cls is not None:
            diag.append("gen_cls:B=OK")
            return cls
    except Exception as e:
        diag.append(f"gen_cls:B=FAIL({e})")

    try:
        obj = unreal.load_object(None, gc_path)
        if obj is not None:
            diag.append("gen_cls:C=OK")
            return obj
    except Exception as e:
        diag.append(f"gen_cls:C=FAIL({e})")

    for attr in ("generated_class", "GeneratedClass"):
        try:
            cls = getattr(bp, attr, None)
            if cls is not None:
                diag.append(f"gen_cls:D({attr})=OK")
                return cls
        except Exception:
            pass

    try:
        cls = unreal.EditorAssetLibrary.load_asset(gc_path)
        if cls is not None:
            diag.append("gen_cls:E=OK")
            return cls
    except Exception:
        pass

    diag.append("gen_cls=NONE")
    return None


def _variable_node(graph: unreal.EdGraph, var_name: str,
                   is_set: bool, x: int, y: int,
                   type_name: str | None = None):
    lib = _bgt()
    diag: list[str] = []

    if lib is None:
        raise CommandError("BlueprintGraphTools plugin not loaded.")

    diag.append(f"var={var_name},set={is_set},type={type_name}")

    bp = None
    try:
        bp = graph.get_outer()
        diag.append(f"bp={bp.get_name()}")
    except Exception as e:
        raise CommandError(f"Cannot get Blueprint from graph: {e}")

    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        diag.append("compile=OK")
    except Exception as e:
        diag.append(f"compile=FAIL({e})")

    gen_class = _get_generated_class(bp, diag)

    cls_name   = "K2Node_VariableSet" if is_set else "K2Node_VariableGet"
    node_class = _get_node_class(cls_name)
    if node_class is None:
        raise CommandError(f"Cannot load {cls_name}. Diag: {' | '.join(diag)}")
    node = _spawn_node(graph, node_class, x, y)
    if node is None:
        raise CommandError(f"Failed to spawn {cls_name}. Diag: {' | '.join(diag)}")
    diag.append("node=OK")

    if gen_class is not None:
        try:
            ok = lib.set_variable_reference(node, gen_class, var_name)
            pins = list(lib.get_node_pin_names(node))
            diag.append(f"ref_class:ok={ok},pins={pins}")
            if pins:
                return node
        except Exception as e:
            diag.append(f"ref_class:err={e}")

    try:
        ok = lib.set_variable_reference(node, None, var_name)
        pins = list(lib.get_node_pin_names(node))
        diag.append(f"ref_self:ok={ok},pins={pins}")
        if pins:
            return node
    except Exception as e:
        diag.append(f"ref_self:err={e}")

    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        pins = list(lib.get_node_pin_names(node))
        diag.append(f"recompile_pins={pins}")
        if pins:
            return node
    except Exception as e:
        diag.append(f"recompile:err={e}")

    if hasattr(lib, "get_graph_nodes"):
        try:
            target = "VariableSet" if is_set else "VariableGet"
            for n in list(lib.get_graph_nodes(graph)):
                try:
                    if target in n.get_class().get_name():
                        p = list(lib.get_node_pin_names(n))
                        if p:
                            diag.append(f"scan:found_pins={p}")
                            return n
                except Exception:
                    pass
            diag.append("scan:no_match")
        except Exception as e:
            diag.append(f"scan:err={e}")

    raise CommandError(
        f"Variable node has NO PINS after all paths. "
        f"Diagnostics: {' | '.join(diag)}"
    )


def add_node_set_variable(bp: unreal.Blueprint,
                          var_name: str, type_name: str, value: str) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    pin_type = _make_pin_type(type_name)
    _ensure_variable(bp, var_name, pin_type)

    node = _variable_node(graph, var_name, is_set=True, x=0, y=0, type_name=type_name)
    pin  = _find_pin(node, var_name)
    if pin:
        try:
            pin.set_editor_property("default_value", str(value))
        except Exception:
            pass

    base = f"Set_{var_name}"
    existing = set(state.fn_nodes.get(bp_name, {}).get(fn_key, {}).keys())
    label = base if base not in existing else next(
        f"{base}_{i}" for i in range(1, 9999) if f"{base}_{i}" not in existing
    )
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    return label, _get_pin_info(node)


def add_node_get_variable(bp: unreal.Blueprint, var_name: str,
                          type_name: str | None = None) -> tuple[str, list[str]]:
    fn_key, graph = _require_selected_graph(bp)
    bp_name = bp.get_name()

    resolved = type_name or state.bp_variable_types.get(bp_name, {}).get(var_name)
    node = _variable_node(graph, var_name, is_set=False, x=0, y=0, type_name=resolved)

    base = f"Get_{var_name}"
    existing = set(state.fn_nodes.get(bp_name, {}).get(fn_key, {}).keys())
    label = base if base not in existing else next(
        f"{base}_{i}" for i in range(1, 9999) if f"{base}_{i}" not in existing
    )
    _set_label(node, label)
    _reg(bp_name, fn_key, label, node)
    _place_node(graph, node, bp_name, fn_key, label)
    return label, _get_pin_info(node)


def delete_member_variable(bp: unreal.Blueprint, var_name: str) -> None:
    bp_name = bp.get_name()

    lib = _bgt()
    if lib is not None:
        try:
            ok = lib.remove_member_variable(bp, var_name)
            if ok:
                unreal.log(f"[BP] DELETE VARIABLE '{var_name}' from '{bp_name}'")
                state.bp_variable_types.get(bp_name, {}).pop(var_name, None)
                return
        except Exception as e:
            unreal.log(f"[BP] Plugin RemoveMemberVariable failed: {e}")

    fn = getattr(unreal.BlueprintEditorLibrary, "remove_member_variable", None)
    if fn is not None:
        try:
            fn(bp, var_name)
            unreal.log(f"[BP] DELETE VARIABLE '{var_name}' from '{bp_name}' (EditorLib)")
            state.bp_variable_types.get(bp_name, {}).pop(var_name, None)
            return
        except Exception as e:
            raise CommandError(f"Failed to delete variable '{var_name}': {e}")

    raise CommandError(
        "Cannot delete variable. "
        "Ensure the BlueprintGraphTools plugin is rebuilt with RemoveMemberVariable."
    )
