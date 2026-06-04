"""commands/hints.py — Contextual command hints for better UX."""
from __future__ import annotations


def after_create_blueprint(bp_name: str) -> str:
    return (
        f"Hint: ADD MEMBER VARIABLE <name> <type> | "
        f"CREATE FUNCTION <name> | "
        f"SELECT FUNCTION __EventGraph__"
    )


def after_create_function(bp_name: str, fn_name: str) -> str:
    return (
        f"Hint: ADD INPUT {fn_name} <param> <type> | "
        f"ADD OUTPUT {fn_name} <param> <type> | "
        f"ADD NODE <type>"
    )


def after_select_function(fn_name: str) -> str:
    return "Hint: ADD NODE <type> | LIST NODES | LIST ALIASES"


def after_add_variable(var_name: str, type_name: str) -> str:
    return (
        f"Hint: ADD NODE GetVariable {var_name} | "
        f"ADD NODE SetVariable {var_name} {type_name} <value>"
    )


def after_add_node(label: str, pins: list[tuple[str, str]]) -> str:
    if not pins:
        return ""
    names    = [n for n, _ in pins]
    exec_in  = [n for n in names if n.lower() == "execute"]
    exec_out = [n for n in names if n.lower() in ("then", "then_0")]
    data_in  = [n for n in names if n not in exec_in + exec_out]

    parts = []
    if exec_in:
        parts.append(f"CONNECT <prev_node> then {label} execute")
    if exec_out:
        out = exec_out[0]
        parts.append(f"CONNECT {label} {out} <next_node> execute")
    if data_in:
        for p in data_in[:2]:
            parts.append(f"SET PIN {label} {p} <value>")

    if parts:
        return "Hint: " + " | ".join(parts)
    return ""


def after_connect() -> str:
    return ""


def after_compile(bp_name: str) -> str:
    return "Hint: SPAWN <x> <y> <z> to place in level"


def after_spawn(actor_label: str) -> str:
    return f"Hint: DELETE ACTOR {actor_label} | LIST ACTORS"
