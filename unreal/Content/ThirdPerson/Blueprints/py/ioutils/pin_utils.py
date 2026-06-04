"""pin_utils.py — Pin type construction, pin lookup, and typed value conversion."""
from __future__ import annotations
import unreal
from core.errors import CommandError

_TYPE_CATEGORY = {
    "bool":   "bool",
    "int":    "int",
    "float":  "real",
    "string": "string",
    "vector": "struct",
}


def _make_pin_type(type_name: str) -> unreal.EdGraphPinType:
    key = type_name.lower()
    if key not in _TYPE_CATEGORY:
        raise CommandError(
            f"Unknown type '{type_name}'. "
            f"Supported: {', '.join(sorted(_TYPE_CATEGORY))}"
        )

    try:
        result = unreal.BlueprintEditorLibrary.get_basic_type_by_name(key)
        if isinstance(result, tuple):
            pt, found = result
            if found and pt is not None:
                return pt
        elif result is not None:
            return result
    except Exception:
        pass

    pt = unreal.EdGraphPinType()
    category = _TYPE_CATEGORY[key]
    for setter in (
        lambda: setattr(pt, "pin_category", category),
        lambda: pt.set_editor_property("pin_category", category),
    ):
        try:
            setter()
            break
        except Exception:
            pass

    if key == "vector":
        try:
            struct_obj = unreal.load_object(None, "/Script/CoreUObject.Vector")
            for s in (
                lambda: setattr(pt, "pin_sub_category_object", struct_obj),
                lambda: pt.set_editor_property("pin_sub_category_object", struct_obj),
            ):
                try:
                    s()
                    break
                except Exception:
                    pass
        except Exception:
            pass

    return pt


def _find_pin(node: unreal.EdGraphNode, pin_name: str):
    for prop in ("pins", "Pins"):
        try:
            for pin in node.get_editor_property(prop):
                if str(pin.get_editor_property("pin_name")).lower() == pin_name.lower():
                    return pin
        except Exception:
            pass

    try:
        base = node.get_path_name()
        for suffix in (pin_name, pin_name.lower(), pin_name.upper()):
            try:
                pin = unreal.load_object(None, f"{base}.{suffix}")
                if pin is not None:
                    return pin
            except Exception:
                pass
    except Exception:
        pass

    for attr in ("pins", "Pins"):
        try:
            pins_list = getattr(node, attr, None)
            if pins_list is not None:
                for pin in pins_list:
                    if str(getattr(pin, "pin_name", "")).lower() == pin_name.lower():
                        return pin
        except Exception:
            pass

    return None


def _typed_value(type_name: str, value_str: str) -> object:
    key = type_name.lower()
    if key == "int":
        return int(value_str)
    if key == "float":
        return float(value_str)
    if key == "bool":
        return value_str.lower() in ("true", "1", "yes")
    return value_str
