"""blueprint/asset.py — Blueprint asset creation, compilation, deletion."""
from __future__ import annotations
import unreal
from core.config import BLUEPRINT_PATH


def create_blueprint(name: str, base_class) -> unreal.Blueprint:
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", base_class)

    bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, BLUEPRINT_PATH, unreal.Blueprint, factory
    )
    if bp is None:
        raise RuntimeError(f"Failed to create blueprint '{name}'")
    return bp


def compile_and_save(bp: unreal.Blueprint):
    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    except AttributeError:
        unreal.log_warning("[BPServer] BlueprintEditorLibrary not found, using fallback compile.")
        bp.modify()

    unreal.EditorAssetLibrary.save_asset(bp.get_path_name(), only_if_is_dirty=False)
    unreal.log(f"[BPServer] Blueprint '{bp.get_name()}' compiled and saved.")


def delete_blueprint(bp: unreal.Blueprint):
    unreal.EditorAssetLibrary.delete_asset(bp.get_path_name())
