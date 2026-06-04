"""state.py — Shared mutable state for the Blueprint Server."""
from __future__ import annotations
import queue
import unreal

# ── Socket / server ───────────────────────────────────────────
command_queue: queue.Queue  = queue.Queue()
server_running: bool        = False

# ── Blueprint registry ────────────────────────────────────────
blueprints: dict[str, unreal.Blueprint] = {}
selected_bp_name: str | None            = None

# ── Component name mapping ────────────────────────────────────
# { bp_name: { user_name: internal_name } }
comp_name_registry: dict[str, dict[str, str]] = {}

# ── Mesh cache ────────────────────────────────────────────────
# { display_name: "/Game/..." }
mesh_cache: dict[str, str] = {}

# ── Function graph state ──────────────────────────────────────
# { bp_name: fn_name }
selected_fn_name: dict[str, str] = {}

# { bp_name: { fn_name: { node_label: EdGraphNode } } }
fn_nodes: dict[str, dict[str, dict[str, object]]] = {}

# { bp_name: [fn_name, ...] }
fn_registry: dict[str, list[str]] = {}

# { bp_name: { fn_name: EdGraph } }
fn_graphs: dict[str, dict[str, object]] = {}

# { bp_name: { fn_name: K2Node_FunctionEntry } }
fn_entry_nodes: dict[str, dict[str, object]] = {}

# { bp_name: { var_name: type_name } }
bp_variable_types: dict[str, dict[str, str]] = {}

# { bp_name: { fn_name: { node_label: (width, height) } } }
fn_node_sizes: dict[str, dict[str, dict[str, tuple[int, int]]]] = {}

# ── Spawned actors ───────────────────────────────────────────
# { actor_label: unreal.Actor }
spawned_actors: dict[str, object] = {}
