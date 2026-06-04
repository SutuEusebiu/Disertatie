"""graph/layout.py — Node placement (add-time) and compile-time topological layout."""
from __future__ import annotations
from collections import deque
import unreal
import core.state as state
from core.plugin_bridge import _bgt

_PLACE_MARGIN_X = 50    # add-time gap between nodes (horizontal)
_PLACE_MARGIN_Y = 30    # add-time gap between nodes (vertical)

LAYOUT_COL_GAP  = 150   # compile-time gap between columns
LAYOUT_ROW_GAP  = 60    # compile-time gap between rows within a column

_DEFAULT_W = 200
_DEFAULT_H = 100


def _parse_bounds(s: str) -> tuple[int, int, int, int]:
    parts = str(s).split("|", 3)
    if len(parts) == 4:
        try:
            return int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
        except ValueError:
            pass
    return 0, 0, _DEFAULT_W, _DEFAULT_H


def _get_size(lib, node) -> tuple[int, int]:
    """Return (w, h) for node; always prefers live plugin data."""
    try:
        nb = _parse_bounds(lib.get_node_bounds(node))
        w, h = nb[2], nb[3]
        if w > 10 and h > 10:
            return w, h
    except Exception:
        pass
    return _DEFAULT_W, _DEFAULT_H


def _apply_pos(lib, node, x: int, y: int) -> None:
    try:
        lib.set_node_position(node, x, y)
        return
    except Exception:
        pass
    for prop, val in (("node_pos_x", x), ("node_pos_y", y)):
        try:
            node.set_editor_property(prop, val)
        except Exception:
            pass


# ──────────────────────────────────────────────────────────────
#  Add-time placement
# ──────────────────────────────────────────────────────────────

def _place_node(graph: unreal.EdGraph, node,
                bp_name: str = "", fn_key: str = "", label: str = "") -> None:
    lib = _bgt()
    if lib is None:
        return

    # Collect all existing node bounds, excluding the node we just added
    # (plugin typically appends it last)
    existing: list[tuple[int, int, int, int]] = []
    try:
        raw = list(lib.get_all_node_bounds(graph))
        if raw:
            raw = raw[:-1]
        for entry in raw:
            existing.append(_parse_bounds(entry))
    except Exception:
        return

    w, h = _get_size(lib, node)
    if bp_name and fn_key and label:
        state.fn_node_sizes.setdefault(bp_name, {}).setdefault(fn_key, {})[label] = (w, h)

    if label == "Entry":
        _apply_pos(lib, node, 0, 0)
        return

    # Minimum X: right edge of Entry node + margin
    entry_min_x = _DEFAULT_W + _PLACE_MARGIN_X
    if bp_name and fn_key:
        entry_node = state.fn_nodes.get(bp_name, {}).get(fn_key, {}).get("Entry")
        if entry_node is not None:
            try:
                eb = _parse_bounds(lib.get_node_bounds(entry_node))
                entry_min_x = eb[0] + eb[2] + _PLACE_MARGIN_X
            except Exception:
                pass

    if not existing:
        _apply_pos(lib, node, entry_min_x, 0)
        return

    def _hits(x: int, y: int) -> bool:
        for ex, ey, ew, eh in existing:
            if (x < ex + ew + _PLACE_MARGIN_X and x + w > ex - _PLACE_MARGIN_X and
                    y < ey + eh + _PLACE_MARGIN_Y and y + h > ey - _PLACE_MARGIN_Y):
                return True
        return False

    # Start candidate: right of the rightmost existing node
    max_right = max(ex + ew for ex, _, ew, _ in existing)
    start_x   = max(max_right + _PLACE_MARGIN_X, entry_min_x)

    if not _hits(start_x, 0):
        _apply_pos(lib, node, start_x, 0)
        return

    # Grid scan: two columns wide, 16 rows, both above and below
    step_y = h + _PLACE_MARGIN_Y
    for col_x in (start_x, start_x + w + _PLACE_MARGIN_X):
        for row in range(16):
            for sign in (1, -1):
                cy = sign * row * step_y
                if not _hits(col_x, cy):
                    _apply_pos(lib, node, col_x, cy)
                    return

    # Hard fallback: stack below everything
    max_bottom = max(ey + eh for _, ey, _, eh in existing)
    _apply_pos(lib, node, entry_min_x, max_bottom + _PLACE_MARGIN_Y)


# ──────────────────────────────────────────────────────────────
#  Compile-time full-graph layout (Sugiyama-style)
# ──────────────────────────────────────────────────────────────

def layout_graph(bp: unreal.Blueprint, fn_key: str) -> str:
    lib = _bgt()
    if lib is None:
        return "(no plugin — layout skipped)"

    bp_name  = bp.get_name()
    node_map = state.fn_nodes.get(bp_name, {}).get(fn_key, {})
    if not node_map:
        return "(no nodes)"

    graph = state.fn_graphs.get(bp_name, {}).get(fn_key)
    if graph is None:
        return "(no graph)"

    # ── 1. Fresh sizes (always query live — never trust add-time cache) ──
    sizes: dict[str, tuple[int, int]] = {}
    for lbl, node in node_map.items():
        w, h = _get_size(lib, node)
        sizes[lbl] = (w, h)
        state.fn_node_sizes.setdefault(bp_name, {}).setdefault(fn_key, {})[lbl] = (w, h)

    # ── 2. Build directed graph (virtual representation) ─────────
    # get_pin_connections returns BOTH incoming and outgoing connections
    # for a node. We must filter to outgoing-only by checking whether
    # src_pin is an OUTPUT pin of the current node, otherwise backward
    # edges corrupt the BFS layer assignment.
    graph_nodes  = list(lib.get_graph_nodes(graph))
    obj_to_label = {id(v): k for k, v in node_map.items()}
    idx_to_label: dict[int, str] = {}
    for gi, gn in enumerate(graph_nodes):
        if gn is not None:
            lbl = obj_to_label.get(id(gn))
            if lbl:
                idx_to_label[gi] = lbl

    edges: dict[str, list[tuple[str, bool]]] = {lbl: [] for lbl in node_map}
    for lbl, node in node_map.items():
        # Classify every pin as input/output and whether it is exec
        out_pins:      set[str] = set()   # all output pin names
        out_exec_pins: set[str] = set()   # output exec pin names
        try:
            for pi in lib.get_pin_info(node):
                pp = str(pi).split("|", 3)
                if len(pp) >= 3 and pp[1] == "O":   # "O" = output direction
                    out_pins.add(pp[0].lower())
                    if pp[2] == "exec":
                        out_exec_pins.add(pp[0].lower())
        except Exception:
            pass

        try:
            raw_conns = list(lib.get_pin_connections(node))
        except Exception:
            continue

        for entry in raw_conns:
            parts = str(entry).split("|", 2)
            if len(parts) != 3:
                continue
            src_pin, tgt_idx_s, _ = parts
            src_lower = src_pin.lower()

            # Skip incoming connections (src_pin is an input pin on this node)
            if out_pins and src_lower not in out_pins:
                continue

            try:
                tgt_idx = int(tgt_idx_s)
            except ValueError:
                continue
            tgt_label = idx_to_label.get(tgt_idx)
            if tgt_label is None or tgt_label == lbl:
                continue

            is_exec = src_lower in out_exec_pins if out_pins else False
            edges[lbl].append((tgt_label, is_exec))

    # ── 3. BFS layer assignment along exec spine ─────────────────
    layers: dict[str, int] = {}
    max_layer_cap = len(node_map) + 1

    if "Entry" in node_map:
        layers["Entry"] = 0
        queue: deque = deque([("Entry", 0)])
        while queue:
            cur, cur_layer = queue.popleft()
            for tgt, is_exec in edges.get(cur, []):
                if not is_exec:
                    continue
                new_layer = cur_layer + 1
                if new_layer > max_layer_cap:
                    continue
                if layers.get(tgt, -1) < new_layer:
                    layers[tgt] = new_layer
                    queue.append((tgt, new_layer))

    # Any exec-connected node not yet reached gets layer 1
    for lbl in node_map:
        if lbl not in layers and any(ie for _, ie in edges.get(lbl, [])):
            layers[lbl] = 1

    # ── 4. Data-only node layer assignment (3 passes for chains) ─
    feeds_into:  dict[str, list[str]] = {lbl: [] for lbl in node_map}
    consumed_by: dict[str, list[str]] = {lbl: [] for lbl in node_map}
    for src, targets in edges.items():
        for tgt, _ in targets:
            feeds_into[src].append(tgt)
            consumed_by[tgt].append(src)

    for _ in range(3):
        for lbl in node_map:
            if lbl in layers:
                continue
            # Sit just before the earliest exec node this data feeds into
            consumer_layers = [layers[t] for t in feeds_into.get(lbl, []) if t in layers]
            if consumer_layers:
                layers[lbl] = min(consumer_layers) - 1
                continue
            # Sit just after the latest exec node that feeds into this data
            source_layers = [layers[s] for s in consumed_by.get(lbl, []) if s in layers]
            if source_layers:
                layers[lbl] = max(source_layers) + 1

    # Anything still unassigned → layer 0
    for lbl in node_map:
        if lbl not in layers:
            layers[lbl] = 0

    # Normalize: shift so minimum layer == 0
    min_l = min(layers.values())
    if min_l != 0:
        for lbl in layers:
            layers[lbl] -= min_l

    # ── 5. Group and order nodes within each column ───────────────
    layer_groups: dict[int, list[str]] = {}
    for lbl, layer in layers.items():
        layer_groups.setdefault(layer, []).append(lbl)

    exec_nodes: set[str] = set()
    for src, targets in edges.items():
        for tgt, is_exec in targets:
            if is_exec:
                exec_nodes.add(src)
                exec_nodes.add(tgt)

    anchor = {"Entry", "Return"}
    for li in layer_groups:
        spine = [n for n in layer_groups[li] if n in exec_nodes or n in anchor]
        data  = [n for n in layer_groups[li] if n not in spine]
        layer_groups[li] = spine + data

    # ── 6. Compute column X positions ────────────────────────────
    max_layer = max(layer_groups.keys()) if layer_groups else 0

    layer_x: dict[int, int] = {}
    cur_x = 0
    for li in range(max_layer + 1):
        layer_x[li] = cur_x
        nodes_in = layer_groups.get(li, [])
        col_w = max((sizes[n][0] for n in nodes_in), default=_DEFAULT_W)
        cur_x += col_w + LAYOUT_COL_GAP

    # ── 7. Compute Y positions ────────────────────────────────────
    #  Exec-spine nodes: centered on Y=0 (keeping the execution path horizontal)
    #  Data nodes in same column: stacked above the spine block
    positions: dict[str, tuple[int, int]] = {}
    for li in range(max_layer + 1):
        nodes_in = layer_groups.get(li, [])
        if not nodes_in:
            continue

        spine = [n for n in nodes_in if n in exec_nodes or n in anchor]
        data  = [n for n in nodes_in if n not in spine]

        # Spine: centered at Y=0
        if spine:
            total_spine_h = sum(sizes[n][1] for n in spine)
            total_spine_h += LAYOUT_ROW_GAP * (len(spine) - 1)
            y = -(total_spine_h // 2)
            for n in spine:
                positions[n] = (layer_x[li], y)
                y += sizes[n][1] + LAYOUT_ROW_GAP
            top_spine_y = -(total_spine_h // 2)
        else:
            top_spine_y = 0

        # Data: stacked directly above the spine block
        if data:
            total_data_h = sum(sizes[n][1] for n in data)
            total_data_h += LAYOUT_ROW_GAP * (len(data) - 1)
            y = top_spine_y - LAYOUT_ROW_GAP - total_data_h
            for n in data:
                positions[n] = (layer_x[li], y)
                y += sizes[n][1] + LAYOUT_ROW_GAP

    # ── 8. Pin Entry to (0, 0) and rigidly shift everything ──────
    if "Entry" in positions:
        ex, ey = positions["Entry"]
        if ex != 0 or ey != 0:
            for lbl in positions:
                ox, oy = positions[lbl]
                positions[lbl] = (ox - ex, oy - ey)

    # Guarantee all non-Entry nodes are right of Entry's right edge
    if "Entry" in node_map:
        entry_right = sizes.get("Entry", (_DEFAULT_W, _DEFAULT_H))[0] + LAYOUT_COL_GAP
        non_entry_xs = [positions[l][0] for l in positions if l != "Entry"]
        if non_entry_xs and min(non_entry_xs) < entry_right:
            nudge = entry_right - min(non_entry_xs)
            for lbl in list(positions):
                if lbl != "Entry":
                    ox, oy = positions[lbl]
                    positions[lbl] = (ox + nudge, oy)

    # ── 9. Apply ──────────────────────────────────────────────────
    moved = 0
    for lbl, (px, py) in positions.items():
        node = node_map.get(lbl)
        if node is None:
            continue
        try:
            lib.set_node_position(node, px, py)
            moved += 1
        except Exception:
            pass

    return f"(laid out {moved} nodes across {max_layer + 1} layers)"
