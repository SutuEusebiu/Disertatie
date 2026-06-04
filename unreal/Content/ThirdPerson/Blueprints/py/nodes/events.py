"""nodes/events.py — Event Graph retrieval and event node creation."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state
from core.plugin_bridge import _bgt, _get_pin_info
from graph.base import (
    _get_node_class, _spawn_node, _set_label, _reg,
)
from graph.layout import _place_node


EVENT_GRAPH_KEY = "__EventGraph__"


def _get_event_graph(bp: unreal.Blueprint) -> unreal.EdGraph:
    bp_name = bp.get_name()
    cached = state.fn_graphs.get(bp_name, {}).get(EVENT_GRAPH_KEY)
    if cached is not None:
        return cached

    graph = None
    diag = []

    lib = _bgt()
    if lib is not None:
        try:
            g = lib.get_event_graph(bp)
            if g is not None:
                graph = g
                diag.append("plugin=OK")
        except Exception as e:
            diag.append(f"plugin:{e}")

    if graph is None:
        for prop in ("ubergraph_pages", "UbergraphPages"):
            try:
                pages = bp.get_editor_property(prop)
                if pages and len(pages) > 0:
                    graph = pages[0]
                    diag.append(f"{prop}=OK")
                    break
            except Exception as e:
                diag.append(f"{prop}:{e}")

    if graph is None:
        try:
            bp_path = bp.get_path_name()
            for graph_name in ("EventGraph", "UbergraphPage", f"{bp.get_name()}"):
                try:
                    g = unreal.load_object(None, f"{bp_path}.{graph_name}")
                    if g is not None:
                        graph = g
                        diag.append(f"load_object({graph_name})=OK")
                        break
                except Exception:
                    pass
            if graph is None:
                diag.append("load_object=FAIL")
        except Exception as e:
            diag.append(f"load_object:err={e}")

    if graph is None:
        for prop in ("function_graphs", "FunctionGraphs"):
            try:
                fn_graphs = bp.get_editor_property(prop)
                if fn_graphs:
                    for g in fn_graphs:
                        try:
                            gname = g.get_name()
                            if "eventgraph" in gname.lower() or "ubergraph" in gname.lower():
                                graph = g
                                diag.append(f"{prop}({gname})=OK")
                                break
                        except Exception:
                            pass
            except Exception as e:
                diag.append(f"{prop}:{e}")

    if graph is None:
        unreal.log_warning(f"[BP] Event Graph not found. Diag: {' | '.join(diag)}")
        raise CommandError(
            f"Cannot find Event Graph for '{bp_name}'. "
            f"Diag: {' | '.join(diag)}"
        )

    state.fn_graphs.setdefault(bp_name, {})[EVENT_GRAPH_KEY] = graph
    state.fn_registry.setdefault(bp_name, [])
    if EVENT_GRAPH_KEY not in state.fn_registry[bp_name]:
        state.fn_registry[bp_name].append(EVENT_GRAPH_KEY)
    unreal.log(f"[BP] Event Graph found for '{bp_name}' ({' | '.join(diag)})")
    return graph


def select_event_graph(bp: unreal.Blueprint) -> None:
    _get_event_graph(bp)
    state.selected_fn_name[bp.get_name()] = EVENT_GRAPH_KEY


def add_node_event(bp: unreal.Blueprint, event_name: str) -> tuple[str, list[str]]:
    bp_name = bp.get_name()
    graph = _get_event_graph(bp)

    old_fn = state.selected_fn_name.get(bp_name)
    state.selected_fn_name[bp_name] = EVENT_GRAPH_KEY

    try:
        fn_key = EVENT_GRAPH_KEY

        _EVENT_MAP = {
            "beginplay": "ReceiveBeginPlay",
            "tick":      "ReceiveTick",
        }
        ue_fn_name = _EVENT_MAP.get(event_name.lower())
        if ue_fn_name is None:
            raise CommandError(f"Unknown event '{event_name}'. Use: BeginPlay, Tick")

        label = event_name

        existing = state.fn_nodes.get(bp_name, {}).get(fn_key, {}).get(label)
        if existing is not None:
            unreal.log(f"[BP] {event_name} event node already registered")
            return label, _get_pin_info(existing)

        lib = _bgt()

        if lib is not None and hasattr(lib, "find_event_node"):
            try:
                node = lib.find_event_node(graph, ue_fn_name)
                if node is not None:
                    _set_label(node, label)
                    _reg(bp_name, fn_key, label, node)
                    unreal.log(f"[BP] Found existing {event_name} event via C++ FindEventNode")
                    return label, _get_pin_info(node)
            except Exception as e:
                unreal.log(f"[BP] FindEventNode failed: {e}")

        node_class = _get_node_class("K2Node_Event")
        if node_class is not None:
            node = _spawn_node(graph, node_class, 0, 0)
            if node is not None:
                if lib is not None and hasattr(lib, "set_event_reference"):
                    try:
                        ok = lib.set_event_reference(
                            node, "/Script/Engine.Actor", ue_fn_name
                        )
                        if ok:
                            unreal.log(f"[BP] Configured {event_name} via SetEventReference")
                        else:
                            unreal.log(f"[BP] SetEventReference returned false for {event_name}")
                    except Exception as e:
                        unreal.log(f"[BP] SetEventReference failed: {e}")
                else:
                    unreal.log_warning(f"[BP] set_event_reference not available in plugin")

                _set_label(node, label)
                _reg(bp_name, fn_key, label, node)
                _place_node(graph, node, bp_name, fn_key, label)
                unreal.log(f"[BP] Added {event_name} event node as '{label}'")
                return label, _get_pin_info(node)

        raise CommandError(
            f"Cannot create {event_name} event node. "
            f"K2Node_Event class not found in this UE build."
        )
    finally:
        if old_fn is not None:
            state.selected_fn_name[bp_name] = old_fn
        else:
            state.selected_fn_name.pop(bp_name, None)
