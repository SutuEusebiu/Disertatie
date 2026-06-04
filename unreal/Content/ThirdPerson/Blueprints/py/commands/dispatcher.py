"""commands/dispatcher.py — Command parser and dispatcher."""
from __future__ import annotations
import unreal
from core.config import BASE_CLASS_MAP, BLUEPRINT_PATH
from core.errors import CommandError
import core.state as state
from ioutils.mesh_utils import scan_meshes
from ioutils.level_utils import spawn_actor, delete_actor, list_actors
from blueprint.asset import create_blueprint, compile_and_save, delete_blueprint
from blueprint.components import (
    add_static_mesh_component, set_mesh, set_location,
    set_rotation, set_scale, delete_component, list_components,
)
from graph.crud import (
    create_function, delete_function, list_functions,
    select_function, add_input, add_output,
)
from graph.wiring import connect_nodes, set_pin_value, set_node_position
from graph.serializer import get_graph_json
from graph.layout import layout_graph
from nodes.utility import list_nodes, list_nodes_positions
from nodes.variables import add_node_get_variable, add_node_set_variable, add_member_variable, delete_member_variable
from nodes.utility import add_node_print_string, add_node_return, add_node_math, add_node_get_ai_controller, add_node_delay
from nodes.flow import (
    add_node_branch, add_node_sequence, add_node_compare,
    add_node_for_loop, add_node_do_once, add_node_flip_flop,
    add_node_gate, add_node_while_loop, add_node_do_n,
)
from nodes.function_call import add_node_call_function, add_node_generic_function
from nodes.events import add_node_event, select_event_graph, EVENT_GRAPH_KEY
from core.plugin_bridge import _bgt
from commands.hints import (
    after_create_blueprint, after_create_function, after_select_function,
    after_add_variable, after_add_node, after_compile, after_spawn,
)


# ──────────────────────────────────────────────
#  Parsing helpers
# ──────────────────────────────────────────────

def _extract_in_function(parts: list[str]) -> tuple[list[str], "str | None"]:
    if len(parts) >= 2 and parts[-2].upper() == "IN":
        return parts[:-2], parts[-1]
    return parts, None


def _part(parts: list[str], idx: int) -> str:
    return parts[idx].upper() if idx < len(parts) else ""


def _require(parts: list[str], idx: int, label: str) -> str:
    if idx >= len(parts):
        raise CommandError(f"Missing argument: {label}")
    return parts[idx]


def _floats(parts: list[str], start: int, count: int) -> tuple:
    if len(parts) < start + count:
        raise CommandError(f"Expected {count} numbers at position {start}")
    try:
        return tuple(float(parts[start + i]) for i in range(count))
    except ValueError:
        raise CommandError("Arguments must be numeric")


def _need_bp() -> unreal.Blueprint:
    if state.selected_bp_name is None:
        raise CommandError(
            "No blueprint selected. "
            "Use CREATE BLUEPRINT or SELECT BLUEPRINT first."
        )
    return state.blueprints[state.selected_bp_name]


def _assert_exists(name: str):
    if name not in state.blueprints:
        raise CommandError(
            f"Blueprint '{name}' not found. "
            f"Use LIST BLUEPRINTS to see available ones."
        )


def _unpack(result) -> tuple[str, list[str]]:
    if isinstance(result, tuple):
        return result[0], result[1]
    return result, []


def _node_resp(msg: str, label: str, pins: list[tuple[str, str]]) -> str:
    pin_str = f" Pins: [{', '.join(f'{n}({t})' for n, t in pins)}]" if pins else ""
    hint     = after_add_node(label, pins)
    hint_str = f" {hint}" if hint else ""

    size_str = ""
    bp_name = state.selected_bp_name
    if bp_name:
        fn_key = state.selected_fn_name.get(bp_name)
        if fn_key:
            size = state.fn_node_sizes.get(bp_name, {}).get(fn_key, {}).get(label)
            if size:
                size_str = f" Size: {size[0]}x{size[1]}"

    return f"{msg}.{pin_str}{size_str}{hint_str}"


def _probe_plugin_methods() -> str:
    lib = _bgt()
    if lib is None:
        return "BlueprintGraphTools plugin NOT loaded."
    methods = [m for m in dir(lib) if not m.startswith("_")]
    return f"Plugin loaded. Methods: {', '.join(methods)}"


# ──────────────────────────────────────────────
#  Main dispatcher
# ──────────────────────────────────────────────

def interpret(line: str) -> str:
    parts = line.strip().split()
    if not parts:
        return "ERROR Empty command"

    cmd = parts[0].upper()

    try:
        if cmd == "START":
            state.server_running = True
            return "OK Server started"

        if cmd == "STOP":
            state.server_running = False
            return "OK Server stopped"

        if not state.server_running:
            return "ERROR Server is stopped — send START first"

        if cmd == "GET" and _part(parts, 1) == "MESHES":
            search = parts[2] if len(parts) > 2 else "/Game"
            names  = scan_meshes(search)
            return (f"OK (no meshes found under '{search}')" if not names
                    else "OK " + ", ".join(names))

        if cmd == "CREATE" and _part(parts, 1) == "BLUEPRINT":
            name       = _require(parts, 2, "blueprint name")
            class_name = parts[3] if len(parts) > 3 else "Actor"
            base_class = BASE_CLASS_MAP.get(class_name)
            if base_class is None:
                return (f"ERROR Unknown base class '{class_name}'. "
                        f"Use: {', '.join(BASE_CLASS_MAP)}")
            bp = create_blueprint(name, base_class)
            state.blueprints[name] = bp
            state.selected_bp_name = name
            hint = after_create_blueprint(name)
            return f"OK Blueprint '{name}' created ({class_name}) → {BLUEPRINT_PATH}/{name}. {hint}"

        if cmd == "SELECT" and _part(parts, 1) == "BLUEPRINT":
            name = _require(parts, 2, "blueprint name")
            _assert_exists(name)
            state.selected_bp_name = name
            return f"OK Selected blueprint '{name}'"

        if cmd == "DELETE" and _part(parts, 1) == "BLUEPRINT":
            name = _require(parts, 2, "blueprint name")
            _assert_exists(name)
            delete_blueprint(state.blueprints[name])
            del state.blueprints[name]
            if state.selected_bp_name == name:
                state.selected_bp_name = None
            return f"OK Blueprint '{name}' deleted"

        if cmd == "LIST" and _part(parts, 1) == "BLUEPRINTS":
            return ("OK (no blueprints)" if not state.blueprints
                    else "OK " + ", ".join(state.blueprints.keys()))

        if cmd == "INFO":
            if state.selected_bp_name is None:
                return "OK No blueprint selected"
            fn = state.selected_fn_name.get(state.selected_bp_name, "(none)")
            return (f"OK Blueprint: '{state.selected_bp_name}'  "
                    f"Path: {BLUEPRINT_PATH}/{state.selected_bp_name}  "
                    f"Active function: {fn}")

        if cmd == "PROBE" and _part(parts, 1) == "PLUGIN":
            return f"OK {_probe_plugin_methods()}"

        if cmd == "LIST" and _part(parts, 1) == "ACTORS":
            names = list_actors()
            return ("OK (no actors)" if not names
                    else "OK " + ", ".join(names))

        if cmd == "DELETE" and _part(parts, 1) == "ACTOR":
            actor_label = _require(parts, 2, "actor label")
            delete_actor(actor_label)
            return f"OK Actor '{actor_label}' deleted"

        bp = _need_bp()

        if cmd == "SPAWN":
            x, y, z = _floats(parts, 1, 3)
            actor_label = spawn_actor(state.selected_bp_name, x, y, z)
            hint = after_spawn(actor_label)
            return (f"OK Spawned '{state.selected_bp_name}' at ({x}, {y}, {z}) "
                    f"as '{actor_label}'. {hint}")

        if cmd == "ADD" and _part(parts, 1) == "COMPONENT":
            comp_type = _require(parts, 2, "component type (e.g. StaticMesh)")
            comp_name = _require(parts, 3, "component name")
            if comp_type == "StaticMesh":
                add_static_mesh_component(bp, comp_name)
                return f"OK StaticMeshComponent '{comp_name}' added to '{state.selected_bp_name}'"
            return f"ERROR Unsupported component type '{comp_type}'"

        if cmd == "SET" and _part(parts, 1) == "MESH":
            comp_name    = _require(parts, 2, "component name")
            name_or_path = _require(parts, 3, "mesh name or /Game/... path")
            set_mesh(bp, comp_name, name_or_path)
            return f"OK Mesh '{name_or_path}' set on '{comp_name}'"

        if cmd == "SET" and _part(parts, 1) == "LOCATION":
            comp_name = _require(parts, 2, "component name")
            x, y, z   = _floats(parts, 3, 3)
            set_location(bp, comp_name, x, y, z)
            return f"OK Location ({x}, {y}, {z}) set on '{comp_name}'"

        if cmd == "SET" and _part(parts, 1) == "ROTATION":
            comp_name        = _require(parts, 2, "component name")
            pitch, yaw, roll = _floats(parts, 3, 3)
            set_rotation(bp, comp_name, pitch, yaw, roll)
            return f"OK Rotation ({pitch}, {yaw}, {roll}) set on '{comp_name}'"

        if cmd == "SET" and _part(parts, 1) == "SCALE":
            comp_name = _require(parts, 2, "component name")
            x, y, z   = _floats(parts, 3, 3)
            set_scale(bp, comp_name, x, y, z)
            return f"OK Scale ({x}, {y}, {z}) set on '{comp_name}'"

        if cmd == "SET" and _part(parts, 1) == "PIN":
            parts_inner, target_fn = _extract_in_function(parts)
            bp_name_key = state.selected_bp_name
            old_fn_sel  = state.selected_fn_name.get(bp_name_key) if bp_name_key else None
            if target_fn is not None and bp_name_key is not None:
                if target_fn not in state.fn_graphs.get(bp_name_key, {}):
                    return f"ERROR Function '{target_fn}' not found. Use LIST FUNCTIONS."
                state.selected_fn_name[bp_name_key] = target_fn
            try:
                node_label = _require(parts_inner, 2, "node label")
                pin_name   = _require(parts_inner, 3, "pin name")
                value      = _require(parts_inner, 4, "value")
                set_pin_value(bp, node_label, pin_name, value)
                return f"OK Pin '{pin_name}' on '{node_label}' set to '{value}'"
            finally:
                if target_fn is not None and bp_name_key:
                    if old_fn_sel is not None:
                        state.selected_fn_name[bp_name_key] = old_fn_sel
                    else:
                        state.selected_fn_name.pop(bp_name_key, None)

        if cmd == "SET" and _part(parts, 1) == "NODE" and _part(parts, 2) == "POSITION":
            parts_inner, target_fn = _extract_in_function(parts)
            bp_name_key = state.selected_bp_name
            old_fn_sel  = state.selected_fn_name.get(bp_name_key) if bp_name_key else None
            if target_fn is not None and bp_name_key is not None:
                if target_fn not in state.fn_graphs.get(bp_name_key, {}):
                    return f"ERROR Function '{target_fn}' not found. Use LIST FUNCTIONS."
                state.selected_fn_name[bp_name_key] = target_fn
            try:
                node_label = _require(parts_inner, 3, "node label")
                x, y       = _floats(parts_inner, 4, 2)
                set_node_position(bp, node_label, int(x), int(y))
                return f"OK Node '{node_label}' moved to ({int(x)}, {int(y)})"
            finally:
                if target_fn is not None and bp_name_key:
                    if old_fn_sel is not None:
                        state.selected_fn_name[bp_name_key] = old_fn_sel
                    else:
                        state.selected_fn_name.pop(bp_name_key, None)

        if cmd == "DELETE" and _part(parts, 1) == "COMPONENT":
            comp_name = _require(parts, 2, "component name")
            delete_component(bp, comp_name)
            return f"OK Component '{comp_name}' deleted from '{state.selected_bp_name}'"

        if cmd == "DELETE" and _part(parts, 1) == "VARIABLE":
            var_name = _require(parts, 2, "variable name")
            delete_member_variable(bp, var_name)
            return f"OK Variable '{var_name}' deleted from '{state.selected_bp_name}'"

        if cmd == "LIST" and _part(parts, 1) == "COMPONENTS":
            names = list_components(bp)
            return ("OK (no components)" if not names
                    else "OK " + ", ".join(names))

        if cmd == "CREATE" and _part(parts, 1) == "FUNCTION":
            fn_name = _require(parts, 2, "function name")
            create_function(bp, fn_name)
            hint = after_create_function(state.selected_bp_name, fn_name)
            return f"OK Function '{fn_name}' created in '{state.selected_bp_name}' and selected. {hint}"

        if cmd == "SELECT" and _part(parts, 1) == "FUNCTION":
            fn_name = _require(parts, 2, "function name")
            if fn_name == EVENT_GRAPH_KEY:
                select_event_graph(bp)
                return "OK Selected Event Graph"
            select_function(bp, fn_name)
            hint = after_select_function(fn_name)
            return f"OK Selected function '{fn_name}'. {hint}"

        if cmd == "DELETE" and _part(parts, 1) == "FUNCTION":
            fn_name = _require(parts, 2, "function name")
            delete_function(bp, fn_name)
            return f"OK Function '{fn_name}' deleted"

        if cmd == "LIST" and _part(parts, 1) == "FUNCTIONS":
            names = list_functions(bp)
            return ("OK (no functions)" if not names
                    else "OK " + ", ".join(names))

        if cmd == "ADD" and _part(parts, 1) == "MEMBER" and _part(parts, 2) == "VARIABLE":
            var_name  = _require(parts, 3, "variable name")
            type_name = _require(parts, 4, "type (bool/int/float/string/vector)")
            default   = parts[5] if len(parts) > 5 else None
            diag = add_member_variable(bp, var_name, type_name, default)
            suffix = f" = {default}" if default is not None else ""
            hint = after_add_variable(var_name, type_name)
            return (f"OK Variable '{var_name}: {type_name}'{suffix} added to "
                    f"'{state.selected_bp_name}' [default: {diag}]. {hint}")

        if cmd == "ADD" and _part(parts, 1) == "INPUT":
            fn_name    = _require(parts, 2, "function name")
            param_name = _require(parts, 3, "parameter name")
            type_name  = _require(parts, 4, "type (bool/int/float/string/vector)")
            add_input(bp, fn_name, param_name, type_name)
            return f"OK Input '{param_name}: {type_name}' added to '{fn_name}'"

        if cmd == "ADD" and _part(parts, 1) == "OUTPUT":
            fn_name    = _require(parts, 2, "function name")
            param_name = _require(parts, 3, "parameter name")
            type_name  = _require(parts, 4, "type (bool/int/float/string/vector)")
            add_output(bp, fn_name, param_name, type_name)
            return f"OK Output '{param_name}: {type_name}' added to '{fn_name}'"

        if cmd == "ADD" and _part(parts, 1) == "NODE":
            parts, target_fn = _extract_in_function(parts)
            bp_name_key = state.selected_bp_name
            old_fn_sel  = state.selected_fn_name.get(bp_name_key) if bp_name_key else None
            if target_fn is not None and bp_name_key is not None:
                if target_fn not in state.fn_graphs.get(bp_name_key, {}):
                    return f"ERROR Function '{target_fn}' not found. Use LIST FUNCTIONS."
                state.selected_fn_name[bp_name_key] = target_fn
            try:
                node_type = _require(
                    parts, 2,
                    "node type (PrintString/SetVariable/GetVariable/Return/"
                    "Add/Subtract/Multiply/Divide/GetAIController)"
                ).upper()

                if node_type == "PRINTSTRING":
                    message = parts[3] if len(parts) > 3 else "Hello"
                    label, pins = _unpack(add_node_print_string(bp, message))
                    return _node_resp(f"OK PrintString node added as '{label}'", label, pins)

                if node_type == "RETURN":
                    label, pins = _unpack(add_node_return(bp))
                    return _node_resp(f"OK Return node added as '{label}'", label, pins)

                if node_type == "SETVARIABLE":
                    var_name  = _require(parts, 3, "variable name")
                    type_name = _require(parts, 4, "type")
                    value     = _require(parts, 5, "default value")
                    label, pins = _unpack(add_node_set_variable(bp, var_name, type_name, value))
                    return _node_resp(f"OK SetVariable node added as '{label}'", label, pins)

                if node_type == "GETVARIABLE":
                    var_name  = _require(parts, 3, "variable name")
                    type_name = parts[4] if len(parts) > 4 else None
                    label, pins = _unpack(add_node_get_variable(bp, var_name, type_name))
                    return _node_resp(f"OK GetVariable node added as '{label}'", label, pins)

                if node_type in ("ADD", "SUBTRACT", "MULTIPLY", "DIVIDE"):
                    value_type = parts[3] if len(parts) > 3 else "int"
                    label, pins = _unpack(add_node_math(bp, node_type.lower(), value_type))
                    return _node_resp(f"OK {node_type.capitalize()} node added as '{label}'", label, pins)

                if node_type == "GETAICONTROLLER":
                    label, pins = _unpack(add_node_get_ai_controller(bp))
                    return _node_resp(f"OK GetAIController node added as '{label}'", label, pins)

                if node_type == "CALLFUNCTION":
                    func_name = _require(parts, 3, "function_name")
                    label, pins = _unpack(add_node_call_function(bp, func_name))
                    return _node_resp(f"OK CallFunction '{func_name}' node added as '{label}'", label, pins)

                if node_type in ("BEGINPLAY", "TICK"):
                    event_name = "BeginPlay" if node_type == "BEGINPLAY" else "Tick"
                    label, pins = _unpack(add_node_event(bp, event_name))
                    return _node_resp(f"OK {event_name} event node added as '{label}'", label, pins)

                if node_type == "BRANCH":
                    label, pins = _unpack(add_node_branch(bp))
                    return _node_resp(f"OK Branch node added as '{label}'", label, pins)

                if node_type == "SEQUENCE":
                    label, pins = _unpack(add_node_sequence(bp))
                    return _node_resp(f"OK Sequence node added as '{label}'", label, pins)

                if node_type == "FUNCTION":
                    arg1 = _require(parts, 3, "alias or class path")
                    if arg1.startswith("/"):
                        func_name = _require(parts, 4, "function name")
                        label, pins = _unpack(add_node_generic_function(bp, arg1, func_name))
                        return _node_resp(f"OK Function '{arg1}::{func_name}' node added as '{label}'", label, pins)
                    else:
                        bp_name = state.selected_bp_name or ""
                        if arg1 in state.fn_registry.get(bp_name, []):
                            return (
                                f"ERROR '{arg1}' is a function on this Blueprint. "
                                f"Use 'ADD NODE CallFunction {arg1}' to call it, or use the full "
                                f"form 'ADD NODE Function <class_path> {arg1}' for a library function."
                            )
                        label, pins = _unpack(add_node_generic_function(bp, arg1))
                        return _node_resp(f"OK Function '{arg1}' node added as '{label}'", label, pins)

                if node_type == "DELAY":
                    label, pins = _unpack(add_node_delay(bp))
                    return _node_resp(f"OK Delay node added as '{label}'", label, pins)

                if node_type == "FORLOOP":
                    label, pins = _unpack(add_node_for_loop(bp))
                    return _node_resp(f"OK ForLoop node added as '{label}'", label, pins)

                if node_type == "DOONCE":
                    label, pins = _unpack(add_node_do_once(bp))
                    return _node_resp(f"OK DoOnce node added as '{label}'", label, pins)

                if node_type == "FLIPFLOP":
                    label, pins = _unpack(add_node_flip_flop(bp))
                    return _node_resp(f"OK FlipFlop node added as '{label}'", label, pins)

                if node_type == "GATE":
                    label, pins = _unpack(add_node_gate(bp))
                    return _node_resp(f"OK Gate node added as '{label}'", label, pins)

                if node_type == "WHILELOOP":
                    label, pins = _unpack(add_node_while_loop(bp))
                    return _node_resp(f"OK WhileLoop node added as '{label}'", label, pins)

                if node_type == "DON":
                    label, pins = _unpack(add_node_do_n(bp))
                    return _node_resp(f"OK DoN node added as '{label}'", label, pins)

                _CMP_NAMES = {
                    "GREATER": "Greater", "LESS": "Less", "EQUAL": "Equal",
                    "NOTEQUAL": "NotEqual", "GREATEREQUAL": "GreaterEqual",
                    "LESSEQUAL": "LessEqual",
                }
                if node_type in _CMP_NAMES:
                    value_type = parts[3] if len(parts) > 3 else "int"
                    label, pins = _unpack(add_node_compare(bp, node_type.lower(), value_type))
                    return _node_resp(f"OK {_CMP_NAMES[node_type]} node added as '{label}'", label, pins)

                return (
                    f"ERROR Unknown node type '{node_type}'. "
                    f"Use: PrintString, SetVariable, GetVariable, Return, "
                    f"Add, Subtract, Multiply, Divide, GetAIController, "
                    f"CallFunction, Function, Delay, ForLoop, "
                    f"DoOnce, FlipFlop, Gate, WhileLoop, DoN, "
                    f"BeginPlay, Tick, Branch, Sequence, "
                    f"Greater, Less, Equal, NotEqual, GreaterEqual, LessEqual"
                )
            finally:
                if target_fn is not None and bp_name_key:
                    if old_fn_sel is not None:
                        state.selected_fn_name[bp_name_key] = old_fn_sel
                    else:
                        state.selected_fn_name.pop(bp_name_key, None)

        if cmd == "CONNECT":
            parts, target_fn = _extract_in_function(parts)
            bp_name_key = state.selected_bp_name
            old_fn_sel  = state.selected_fn_name.get(bp_name_key) if bp_name_key else None
            if target_fn is not None and bp_name_key is not None:
                if target_fn not in state.fn_graphs.get(bp_name_key, {}):
                    return f"ERROR Function '{target_fn}' not found. Use LIST FUNCTIONS."
                state.selected_fn_name[bp_name_key] = target_fn
            try:
                from_label = _require(parts, 1, "from node label")
                from_pin   = _require(parts, 2, "from pin name")
                to_label   = _require(parts, 3, "to node label")
                to_pin     = _require(parts, 4, "to pin name")
                connect_nodes(bp, from_label, from_pin, to_label, to_pin)
                return f"OK Connected '{from_label}.{from_pin}' → '{to_label}.{to_pin}'"
            finally:
                if target_fn is not None and bp_name_key:
                    if old_fn_sel is not None:
                        state.selected_fn_name[bp_name_key] = old_fn_sel
                    else:
                        state.selected_fn_name.pop(bp_name_key, None)

        if cmd == "LIST" and _part(parts, 1) == "NODES":
            if _part(parts, 2) == "POSITIONS":
                entries = list_nodes_positions(bp)
                return ("OK (no nodes)" if not entries
                        else "OK\n" + "\n".join(entries))
            names = list_nodes(bp)
            return ("OK (no nodes)" if not names
                    else "OK " + ", ".join(names))

        if cmd == "LIST" and _part(parts, 1) == "PINS":
            parts, target_fn = _extract_in_function(parts)
            node_label  = _require(parts, 2, "node label")
            bp_name_key = state.selected_bp_name or ""
            old_fn_sel  = state.selected_fn_name.get(bp_name_key)
            if target_fn is not None:
                state.selected_fn_name[bp_name_key] = target_fn
            try:
                fn_key   = state.selected_fn_name.get(bp_name_key) or ""
                node_map = state.fn_nodes.get(bp_name_key, {}).get(fn_key, {})
                node     = node_map.get(node_label)
                if node is None:
                    return f"ERROR Node '{node_label}' not found. Use LIST NODES."
                lib = _bgt()
                if lib is None:
                    return "ERROR BlueprintGraphTools plugin not loaded."
                pins = list(lib.get_node_pin_names(node))
                return f"OK Pins on '{node_label}': {', '.join(pins) if pins else '(none)'}"
            finally:
                if target_fn is not None:
                    if old_fn_sel is not None:
                        state.selected_fn_name[bp_name_key] = old_fn_sel
                    else:
                        state.selected_fn_name.pop(bp_name_key, None)

        if cmd == "LIST" and _part(parts, 1) == "COMPATIBLE":
            parts, target_fn = _extract_in_function(parts)
            node_label  = _require(parts, 2, "node label")
            pin_name    = _require(parts, 3, "pin name")
            bp_name_key = state.selected_bp_name or ""
            old_fn_sel  = state.selected_fn_name.get(bp_name_key)
            if target_fn is not None:
                state.selected_fn_name[bp_name_key] = target_fn
            try:
                fn_key   = state.selected_fn_name.get(bp_name_key) or ""
                node_map = state.fn_nodes.get(bp_name_key, {}).get(fn_key, {})
                node     = node_map.get(node_label)
                if node is None:
                    return f"ERROR Node '{node_label}' not found. Use LIST NODES."
                lib = _bgt()
                if lib is None:
                    return "ERROR BlueprintGraphTools plugin not loaded."
                raw = list(lib.get_compatible_pins(node, pin_name))
                if not raw:
                    return f"OK No compatible pins found for '{node_label}'.'{pin_name}'."
                graph = state.fn_graphs.get(bp_name_key, {}).get(fn_key)
                idx_to_label = {}
                if graph is not None:
                    try:
                        graph_nodes  = list(lib.get_graph_nodes(graph))
                        obj_to_label = {id(v): k for k, v in node_map.items()}
                        for gi, gn in enumerate(graph_nodes):
                            if gn is not None:
                                idx_to_label[gi] = obj_to_label.get(id(gn))
                    except Exception:
                        pass
                lines = []
                for entry in raw:
                    p = str(entry).split("|", 4)
                    if len(p) == 5:
                        idx   = int(p[0])
                        label = idx_to_label.get(idx) or p[1]
                        lines.append(f"{label}.{p[2]}")
                    else:
                        lines.append(str(entry))
                return f"OK Compatible with '{node_label}'.'{pin_name}': " + " | ".join(lines)
            finally:
                if target_fn is not None:
                    if old_fn_sel is not None:
                        state.selected_fn_name[bp_name_key] = old_fn_sel
                    else:
                        state.selected_fn_name.pop(bp_name_key, None)

        if cmd == "LIST" and _part(parts, 1) == "ALIASES":
            from commands.aliases import list_aliases
            aliases = list_aliases()
            if not aliases:
                return "OK (no aliases defined)"
            return "OK " + " | ".join(aliases)

        if cmd == "GET" and _part(parts, 1) == "GRAPH":
            fn_name = parts[2] if len(parts) > 2 else None
            return "OK " + get_graph_json(bp, fn_name)

        if cmd == "COMPILE":
            bp_name = bp.get_name()
            layout_diag = []
            for fn_key in list(state.fn_registry.get(bp_name, [])):
                if fn_key == EVENT_GRAPH_KEY:
                    continue
                try:
                    result = layout_graph(bp, fn_key)
                    layout_diag.append(f"{fn_key}{result}")
                except Exception as e:
                    layout_diag.append(f"{fn_key}(err:{e})")
            if layout_diag:
                unreal.log(f"[BP] Layout: {' | '.join(layout_diag)}")

            compile_and_save(bp)
            hint = after_compile(state.selected_bp_name)
            return (f"OK Blueprint '{state.selected_bp_name}' compiled and saved "
                    f"→ {BLUEPRINT_PATH}/{state.selected_bp_name}. {hint}")

        return f"ERROR Unknown command '{cmd}'"

    except CommandError as e:
        return f"ERROR {e}"
    except Exception as e:
        return f"ERROR (exception) {e}"
