"""mesh_utils.py — Mesh discovery and loading utilities."""
import unreal  # type: ignore
import core.state as state
from core.config import MESH_STRIP_PREFIXES
from core.errors import CommandError


def scan_meshes(search_path: str = "/Game") -> list[str]:
    registry  = unreal.AssetRegistryHelpers.get_asset_registry()
    ar_filter = unreal.ARFilter(
        class_names       = ["StaticMesh"],
        package_paths     = [search_path],
        recursive_paths   = True,
        recursive_classes = False,
    )

    display_names: list[str] = []

    for asset_data in registry.get_assets(ar_filter):
        original  = str(asset_data.asset_name)
        full_path = str(asset_data.package_name)

        display = original
        for prefix in MESH_STRIP_PREFIXES:
            if original.upper().startswith(prefix.upper()):
                display = original[len(prefix):]
                break

        state.mesh_cache[display]  = full_path
        state.mesh_cache[original] = full_path

        if display not in display_names:
            display_names.append(display)

    unreal.log(f"[BPServer] Mesh cache: {len(display_names)} meshes from '{search_path}'")
    return sorted(display_names)


def resolve_mesh_path(name_or_path: str) -> str:
    if name_or_path.startswith("/"):
        leaf = name_or_path.split("/")[-1]
        return name_or_path.rsplit(".", 1)[0] if "." in leaf else name_or_path

    if name_or_path in state.mesh_cache:
        return state.mesh_cache[name_or_path]

    if not any(v.startswith("/Engine") for v in state.mesh_cache.values()):
        scan_meshes("/Engine")
        if name_or_path in state.mesh_cache:
            return state.mesh_cache[name_or_path]

    raise CommandError(
        f"Mesh '{name_or_path}' not found in cache. "
        f"Available: {', '.join(sorted(set(k for k in state.mesh_cache.keys())))}"
    )


def load_mesh(name_or_path: str) -> unreal.StaticMesh:
    path = resolve_mesh_path(name_or_path)
    mesh = unreal.EditorAssetLibrary.load_asset(path)
    if mesh is None:
        raise CommandError(
            f"Could not load '{path}'. "
            f"Verify it exists in the Content Browser."
        )
    return mesh
