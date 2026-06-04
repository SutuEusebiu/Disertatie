"""plugin_bridge.py — BlueprintGraphTools C++ plugin access."""
from __future__ import annotations
import unreal


def _bgt():
    """Return BlueprintGraphToolsLibrary if the plugin is loaded, else None."""
    return getattr(unreal, "BlueprintGraphToolsLibrary", None)


def _get_pin_names(node) -> list[str]:
    lib = _bgt()
    if lib is None:
        return []
    try:
        return list(lib.get_node_pin_names(node))
    except Exception:
        return []


def _get_pin_info(node) -> list[tuple[str, str]]:
    """Return [(name, type), ...] using GetPinInfo. type is 'exec','bool','int','float','string','struct'."""
    lib = _bgt()
    if lib is None:
        return []
    try:
        raw = list(lib.get_pin_info(node))
        _HIDDEN = {"self", "worldcontextobject"}
        result = []
        for entry in raw:
            parts = entry.split("|")
            if len(parts) >= 3 and parts[0].lower() not in _HIDDEN:
                result.append((parts[0], parts[2]))
        return result
    except Exception:
        return []


def probe_plugin_methods() -> str:
    lib = _bgt()
    if lib is None:
        return "BlueprintGraphToolsLibrary not found"
    methods = [m for m in dir(lib) if not m.startswith("_") and callable(getattr(lib, m, None))]
    return f"Plugin methods ({len(methods)}): {', '.join(methods)}"
