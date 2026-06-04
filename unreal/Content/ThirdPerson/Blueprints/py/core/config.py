"""config.py — Central configuration for the Blueprint Server."""
import unreal  # type: ignore

HOST           = "127.0.0.1"
PORT           = 5007
BLUEPRINT_PATH = "/Game/Blueprints"

MESH_STRIP_PREFIXES = ("SM_", "S_", "M_")

BASE_CLASS_MAP: dict[str, type] = {
    "Actor":     unreal.Actor,
    "Pawn":      unreal.Pawn,
    "Character": unreal.Character,
}
