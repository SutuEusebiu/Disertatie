"""blueprint/components.py — Blueprint component operations."""
from __future__ import annotations
import unreal
from core.errors import CommandError
from ioutils.mesh_utils import load_mesh
import core.state as state


def _subsystem() -> unreal.SubobjectDataSubsystem:
    return unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)


def _all_handles(bp: unreal.Blueprint) -> list:
    return _subsystem().k2_gather_subobject_data_for_blueprint(bp)


def _get_obj(data) -> unreal.Object | None:
    return unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)


def _resolve_internal(bp_name: str, user_name: str) -> str:
    return state.comp_name_registry.get(bp_name, {}).get(user_name, user_name)


def _find_handle(bp: unreal.Blueprint, user_name: str):
    internal = _resolve_internal(bp.get_name(), user_name)
    sub      = _subsystem()

    for handle in _all_handles(bp):
        data = sub.k2_find_subobject_data_from_handle(handle)
        obj  = _get_obj(data)
        if obj is not None and obj.get_name() == internal:
            return handle, data

    raise CommandError(
        f"Component '{user_name}' not found in '{bp.get_name()}'. "
        f"Use LIST COMPONENTS to see available names."
    )


def _template(bp: unreal.Blueprint, user_name: str):
    _, data = _find_handle(bp, user_name)
    obj = _get_obj(data)
    if obj is None:
        raise CommandError(f"Could not resolve template for '{user_name}'")
    return obj


def add_static_mesh_component(bp: unreal.Blueprint, comp_name: str):
    sub         = _subsystem()
    root_handle = _all_handles(bp)[0]

    params = unreal.AddNewSubobjectParams(
        parent_handle     = root_handle,
        new_class         = unreal.StaticMeshComponent,
        blueprint_context = bp,
    )
    handle, fail_reason = sub.add_new_subobject(params)
    if not fail_reason.is_empty():
        raise RuntimeError(f"add_new_subobject failed: {fail_reason}")

    sub.rename_subobject(handle, unreal.Text(comp_name))

    data     = sub.k2_find_subobject_data_from_handle(handle)
    obj      = _get_obj(data)
    internal = obj.get_name() if obj is not None else comp_name

    state.comp_name_registry.setdefault(bp.get_name(), {})[comp_name] = internal


def set_mesh(bp: unreal.Blueprint, comp_name: str, name_or_path: str):
    mesh = load_mesh(name_or_path)
    _template(bp, comp_name).set_static_mesh(mesh)


def set_location(bp: unreal.Blueprint, comp_name: str, x: float, y: float, z: float):
    _template(bp, comp_name).set_relative_location(unreal.Vector(x, y, z), False, False)


def set_rotation(bp: unreal.Blueprint, comp_name: str,
                 pitch: float, yaw: float, roll: float):
    _template(bp, comp_name).set_relative_rotation(
        unreal.Rotator(pitch, yaw, roll), False, False
    )


def set_scale(bp: unreal.Blueprint, comp_name: str, x: float, y: float, z: float):
    _template(bp, comp_name).set_relative_scale3d(unreal.Vector(x, y, z))


def delete_component(bp: unreal.Blueprint, comp_name: str):
    handle, _ = _find_handle(bp, comp_name)
    _subsystem().delete_subobject(handle, bp)
    state.comp_name_registry.get(bp.get_name(), {}).pop(comp_name, None)


def list_components(bp: unreal.Blueprint) -> list[str]:
    sub     = _subsystem()
    reverse = {v: k for k, v in state.comp_name_registry.get(bp.get_name(), {}).items()}
    names   = []

    for handle in _all_handles(bp):
        data = sub.k2_find_subobject_data_from_handle(handle)
        obj  = _get_obj(data)
        if obj is not None:
            internal = obj.get_name()
            names.append(reverse.get(internal, internal))

    return names
