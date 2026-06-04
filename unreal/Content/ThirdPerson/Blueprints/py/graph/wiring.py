"""graph/wiring.py — Node wiring, pin value setting, and node positioning."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state
from core.plugin_bridge import _bgt
from ioutils.pin_utils import _find_pin

_PIN_ALIASES = {
    "Entry":  {"execute": "then"},
    "Return": {"then": "execute"},
}


def connect_nodes(bp: unreal.Blueprint,
                  from_label: str, from_pin: str,
                  to_label: str,   to_pin: str):
    fn_key = state.selected_fn_name.get(bp.get_name())
    if fn_key is None:
        raise CommandError("No function selected.")

    node_map = state.fn_nodes.get(bp.get_name(), {}).get(fn_key, {})

    if from_label not in node_map:
        raise CommandError(f"Node '{from_label}' not found. Use LIST NODES.")
    if to_label not in node_map:
        raise CommandError(f"Node '{to_label}' not found. Use LIST NODES.")

    from_pin = _PIN_ALIASES.get(from_label, {}).get(from_pin, from_pin)
    to_pin   = _PIN_ALIASES.get(to_label, {}).get(to_pin, to_pin)

    lib = _bgt()
    if lib is not None:
        ok = lib.connect_pins_by_name(
            node_map[from_label], from_pin,
            node_map[to_label],   to_pin,
        )
        if not ok:
            raise CommandError(
                f"Connection rejected: '{from_label}.{from_pin}' → "
                f"'{to_label}.{to_pin}'. Check pin names and types."
            )
        return

    try:
        out_pin = _find_pin(node_map[from_label], from_pin)
        in_pin  = _find_pin(node_map[to_label],   to_pin)
        if out_pin is None:
            raise CommandError(f"Pin '{from_pin}' not found on '{from_label}'.")
        if in_pin is None:
            raise CommandError(f"Pin '{to_pin}' not found on '{to_label}'.")
        schema = unreal.EdGraphSchema_K2()
        if not schema.try_create_connection(out_pin, in_pin):
            raise CommandError(
                f"Schema rejected connection '{from_label}.{from_pin}' → "
                f"'{to_label}.{to_pin}'."
            )
    except CommandError:
        raise
    except Exception as e:
        raise CommandError(
            f"CONNECT requires the BlueprintGraphTools plugin. "
            f"Install the plugin at Plugins/BlueprintGraphTools and rebuild. ({e})"
        )


def set_pin_value(bp: unreal.Blueprint, node_label: str,
                  pin_name: str, value: str) -> None:
    fn_key = state.selected_fn_name.get(bp.get_name())
    if fn_key is None:
        raise CommandError("No function selected.")
    bp_name  = bp.get_name()
    node_map = state.fn_nodes.get(bp_name, {}).get(fn_key, {})
    node     = node_map.get(node_label)
    if node is None:
        raise CommandError(f"Node '{node_label}' not found. Use LIST NODES.")

    lib = _bgt()
    plugin_diag = "lib=None"
    if lib is not None:
        has_method = hasattr(lib, "set_pin_default_value")
        plugin_diag = f"lib=OK, has_set_pin={has_method}"
        if has_method:
            try:
                ok = lib.set_pin_default_value(node, pin_name, str(value))
                plugin_diag += f", call_result={ok}"
                if ok:
                    unreal.log(f"[BP] SET PIN {node_label}.{pin_name} = {value}")
                    return
            except Exception as e:
                plugin_diag += f", call_err={e}"

    pin = _find_pin(node, pin_name)
    if pin is not None:
        try:
            pin.set_editor_property("default_value", str(value))
            unreal.log(f"[BP] SET PIN {node_label}.{pin_name} = {value} (Python reflection)")
            return
        except Exception as e:
            unreal.log(f"[BP] Pin found but set failed: {e}")

    known_pins = []
    if lib is not None:
        try:
            known_pins = list(lib.get_node_pin_names(node))
        except Exception:
            pass

    pin_exists = any(p.lower() == pin_name.lower() for p in known_pins)
    if not pin_exists:
        raise CommandError(
            f"Pin '{pin_name}' not found on '{node_label}'. "
            f"Available pins: {', '.join(known_pins) if known_pins else '(unknown)'}"
        )

    raise CommandError(
        f"Pin '{pin_name}' exists on '{node_label}' but could not be set. "
        f"Diag: [{plugin_diag}]. "
        f"Available pins: {', '.join(known_pins)}"
    )


def set_node_position(bp: unreal.Blueprint, node_label: str,
                      x: int, y: int) -> None:
    fn_key = state.selected_fn_name.get(bp.get_name())
    if fn_key is None:
        raise CommandError("No function selected.")
    bp_name  = bp.get_name()
    node_map = state.fn_nodes.get(bp_name, {}).get(fn_key, {})
    node     = node_map.get(node_label)
    if node is None:
        raise CommandError(f"Node '{node_label}' not found. Use LIST NODES.")

    lib = _bgt()
    plugin_diag = "lib=None"
    if lib is not None:
        has_method = hasattr(lib, "set_node_position")
        plugin_diag = f"lib=OK, has_set_pos={has_method}"
        if has_method:
            try:
                ok = lib.set_node_position(node, int(x), int(y))
                plugin_diag += f", call_result={ok}"
                if ok:
                    unreal.log(f"[BP] SET NODE POSITION {node_label} -> ({x}, {y})")
                    return
            except Exception as e:
                plugin_diag += f", call_err={e}"

    for prop_x, prop_y in (("node_pos_x", "node_pos_y"), ("NodePosX", "NodePosY")):
        try:
            node.set_editor_property(prop_x, int(x))
            node.set_editor_property(prop_y, int(y))
            unreal.log(f"[BP] SET NODE POSITION {node_label} -> ({x}, {y}) (Python)")
            return
        except Exception:
            pass

    raise CommandError(f"Cannot set node position. Diag: [{plugin_diag}]")
