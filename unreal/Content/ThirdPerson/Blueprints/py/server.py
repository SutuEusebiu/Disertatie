"""
server.py — Entry point. Run this from the Unreal Python console:
 
  import unreal
  unreal.SystemLibrary.execute_console_command(None, 'py "D:/YourProject/Content/Python/bp_server/server.py"')
 
  or simply via the Unreal Python REPL:
  exec(open("D:/YourProject/.../bp_server/server.py").read())
"""
import socket
import sys
import os
import threading
import importlib
import unreal # type: ignore
 
# ── Ensure all sibling modules are importable ──────────────────
# This must happen before any local imports so Python can find
# interpreter.py, state.py, etc. regardless of Unreal's sys.path.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# ── Force-reload all modules in dependency order ───────────────
# Ensures any file edited on disk is picked up without restarting Unreal.
_MODULES = [
    "core.errors",
    "core.config",
    "core.state",
    "core.plugin_bridge",
    "ioutils.pin_utils",
    "ioutils.mesh_utils",
    "ioutils.level_utils",
    "ioutils",
    "graph.base",
    "graph.layout",
    "graph.crud",
    "graph.wiring",
    "graph.serializer",
    "graph",
    "nodes.base",
    "nodes.utility",
    "nodes.flow",
    "nodes.function_call",
    "nodes.variables",
    "nodes.events",
    "nodes",
    "blueprint.asset",
    "blueprint.components",
    "blueprint",
    "commands.hints",
    "commands.aliases",
    "commands.dispatcher",
    "commands",
]

for _mod_name in _MODULES:
    if _mod_name in sys.modules:
        importlib.reload(sys.modules[_mod_name])
        unreal.log(f"[BPServer] Reloaded module: {_mod_name}")

from commands.dispatcher import interpret
from core.config         import HOST, PORT
from core.state          import command_queue


# ──────────────────────────────────────────────
#  Background thread — accepts connections
# ──────────────────────────────────────────────

def _socket_thread():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(5)
    srv.settimeout(1.0)

    unreal.log(f"[BPServer] Listening on {HOST}:{PORT}")

    while True:
        try:
            conn, _ = srv.accept()
            data    = conn.recv(4096).decode("utf-8").strip()
            unreal.log(f"[BPServer] <- {data}")
            command_queue.put((data, conn))
        except socket.timeout:
            continue
        except Exception as e:
            unreal.log_warning(f"[BPServer] Socket error: {e}")


# ──────────────────────────────────────────────
#  Main-thread tick — processes queued commands
# ──────────────────────────────────────────────

def _process_commands(delta_time: float):
    while not command_queue.empty():
        data, conn = command_queue.get()
        response   = interpret(data)
        unreal.log(f"[BPServer] -> {response}")
        try:
            conn.send(response.encode("utf-8"))
        except Exception as e:
            unreal.log_warning(f"[BPServer] Send error: {e}")
        finally:
            conn.close()


# ──────────────────────────────────────────────
#  Bootstrap
# ──────────────────────────────────────────────

unreal.register_slate_post_tick_callback(_process_commands)

_thread = threading.Thread(target=_socket_thread, daemon=True)
_thread.start()

unreal.log("[BPServer] Ready — send START to begin accepting commands")