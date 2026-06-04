"""level_utils.py — Spawn, delete, and list actors in the level."""
from __future__ import annotations
import unreal
from core.errors import CommandError
import core.state as state


def spawn_actor(bp_name: str, x: float, y: float, z: float) -> str:
    if bp_name not in state.blueprints:
        raise CommandError(f"Blueprint '{bp_name}' not found. Use LIST BLUEPRINTS.")
    bp = state.blueprints[bp_name]

    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    except Exception as e:
        unreal.log(f"[BP] compile before spawn: {e}")

    bp_path    = bp.get_path_name()
    class_path = bp_path + "_C"
    actor_class = None
    for loader in (
        lambda p: unreal.load_class(None, p),
        lambda p: unreal.load_object(None, p),
    ):
        try:
            actor_class = loader(class_path)
            if actor_class is not None:
                break
        except Exception:
            continue

    if actor_class is None:
        raise CommandError(f"Could not load class for '{bp_name}' at '{class_path}'.")

    location = unreal.Vector(x, y, z)
    rotator  = unreal.Rotator(0, 0, 0)
    actor    = None

    for method_name in ("spawn_actor_from_class", "spawn_actor_from_object"):
        fn = getattr(unreal.EditorLevelLibrary, method_name, None)
        if fn is None:
            continue
        try:
            actor = fn(actor_class, location, rotator)
            if actor is not None:
                break
        except Exception as e:
            unreal.log(f"[BP] {method_name} failed: {e}")

    if actor is None:
        raise CommandError(
            f"Could not spawn actor for '{bp_name}'. "
            f"EditorLevelLibrary spawn methods failed."
        )

    existing = state.spawned_actors
    if bp_name not in existing:
        label = bp_name
    else:
        idx = 1
        while f"{bp_name}_{idx}" in existing:
            idx += 1
        label = f"{bp_name}_{idx}"

    state.spawned_actors[label] = actor
    return label


def delete_actor(actor_label: str) -> None:
    if actor_label not in state.spawned_actors:
        raise CommandError(f"Actor '{actor_label}' not found. Use LIST ACTORS.")
    actor = state.spawned_actors[actor_label]
    try:
        unreal.EditorLevelLibrary.destroy_actor(actor)
    except Exception as e:
        raise CommandError(f"Failed to destroy actor '{actor_label}': {e}")
    del state.spawned_actors[actor_label]


def list_actors() -> list[str]:
    return list(state.spawned_actors.keys())
