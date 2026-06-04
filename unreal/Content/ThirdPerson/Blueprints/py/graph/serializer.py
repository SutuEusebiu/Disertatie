"""graph/serializer.py — GET GRAPH JSON serialization."""
from __future__ import annotations
import json
import unreal
import core.state as state
from core.plugin_bridge import _bgt


def get_graph_json(bp: unreal.Blueprint, function_name: str | None = None) -> str:
    lib = _bgt()
    if lib is None:
        return json.dumps({"error": "BlueprintGraphTools plugin not loaded"})

    bp_name = bp.get_name()

    if function_name is None:
        function_name = state.selected_fn_name.get(bp_name)
    if function_name is None:
        return json.dumps({"error": "No function selected. Use SELECT FUNCTION first."})

    graph = state.fn_graphs.get(bp_name, {}).get(function_name)
    if graph is None:
        return json.dumps({"error": f"Function '{function_name}' not found."})

    try:
        nodes = list(lib.get_graph_nodes(graph))
    except Exception as e:
        return json.dumps({"error": f"Failed to get graph nodes: {e}"})

    node_list = []
    for idx, node in enumerate(nodes):
        if node is None:
            continue

        title = ""
        class_name = ""
        try:
            title = lib.get_node_title(node)
        except Exception:
            pass
        try:
            class_name = lib.get_node_class_name(node)
        except Exception:
            pass

        x, y = 0, 0
        try:
            x = node.node_pos_x
            y = node.node_pos_y
        except Exception:
            pass

        pins = []
        try:
            raw_pins = list(lib.get_pin_info(node))
            for raw in raw_pins:
                parts = str(raw).split("|", 3)
                if len(parts) == 4:
                    pins.append({
                        "name": parts[0],
                        "direction": "input" if parts[1] == "I" else "output",
                        "type": parts[2],
                        "default": parts[3],
                    })
        except Exception:
            pass

        connections = []
        try:
            raw_conns = list(lib.get_pin_connections(node))
            for raw in raw_conns:
                parts = str(raw).split("|", 2)
                if len(parts) == 3:
                    connections.append({
                        "from_pin": parts[0],
                        "target_node": int(parts[1]),
                        "to_pin": parts[2],
                    })
        except Exception:
            pass

        node_list.append({
            "id": idx,
            "title": title,
            "class": class_name,
            "x": x,
            "y": y,
            "pins": pins,
            "connections": connections,
        })

    return json.dumps({
        "function": function_name,
        "blueprint": bp_name,
        "node_count": len(node_list),
        "nodes": node_list,
    })
