#!/usr/bin/env python3
"""Interactive fuzzy picker for g.fish.

Runs entirely in a single Python process so there is zero fork overhead
per keystroke.  Handles raw key input, fuzzy filtering, inline scoring,
ANSI rendering, and finally writes the chosen action to a result file.
"""

from __future__ import annotations

import os
import re
import select
import shutil
import sys
import termios
import tty

# ---------------------------------------------------------------------------
# Colour palette (matches __g_widget.fish)
# ---------------------------------------------------------------------------
C_PATH   = "\033[38;2;75;156;211m"    # #4B9CD3
C_SEL    = "\033[38;2;135;206;235m"  # #87CEEB
C_CMD    = "\033[38;2;255;140;0m"    # #FF8C00 darkorange
C_PARAM  = "\033[38;2;255;165;0m"    # #FFA500 orange
C_DIM    = "\033[38;2;102;102;102m"  # #666666
C_TITLE  = "\033[38;2;135;206;235m"  # #87CEEB
C_STAR   = "\033[38;2;255;215;0m"    # #FFD700 gold
C_BOLD   = "\033[1m"
C_RESET  = "\033[0m"
C_BG_SEL = "\033[48;2;42;42;58m"     # subtle dark blue-gray

FAV_FILE = os.path.expanduser("~/.local/share/g/favorites")

# ---------------------------------------------------------------------------
# Fuzzy / substring scoring
# ---------------------------------------------------------------------------

def fuzzy_score(word: str, haystack: str) -> int:
    """Return a positive score if *word* can be matched against *haystack*
    either as a contiguous substring or as a fuzzy ordered subset.
    Zero means no match.
    """
    w = word.lower()
    h = haystack.lower()

    # Contiguous substring is the strongest signal.
    if w in h:
        return 1000 + len(w) * 20

    lw = len(w)
    lh = len(h)
    fh = 0
    first_hit = -1
    prev_hit = -1
    consecutive = 0

    for ch in w:
        found = False
        while fh < lh:
            if h[fh] == ch:
                if first_hit == -1:
                    first_hit = fh
                if prev_hit != -1 and fh == prev_hit + 1:
                    consecutive += 1
                prev_hit = fh
                fh += 1
                found = True
                break
            fh += 1
        if not found:
            return 0

    span = prev_hit - first_hit + 1
    return 100 + lw * 20 + consecutive * 10 - span * 3 - first_hit * 2


def load_favorites() -> set[str]:
    """Return set of 'path|cmd' strings."""
    if not os.path.isfile(FAV_FILE):
        return set()
    with open(FAV_FILE, "r", encoding="utf-8") as f:
        return {line.strip() for line in f if line.strip()}


def save_favorites(favs: set[str]) -> None:
    os.makedirs(os.path.dirname(FAV_FILE), exist_ok=True)
    with open(FAV_FILE, "w", encoding="utf-8") as f:
        for pair in sorted(favs):
            f.write(pair + "\n")


def _fav_key(path: str, cmd: str) -> str:
    return f"{path}|{cmd}"


def filter_and_score(
    entries: list[tuple[str, str, float]],
    words: list[str],
    favorites: set[str],
) -> list[tuple[str, str]]:
    """Return (path, cmd) pairs sorted by combined score desc.

    Favorites (path|cmd pairs) get a massive fixed score so they never decay.
    """
    scored: list[tuple[float, str, str]] = []
    for path, cmd, frecency in entries:
        hay = f"{path} {cmd}"
        total_match = 0
        ok = True
        for w in words:
            if not w:
                continue
            s = fuzzy_score(w, hay)
            if s == 0:
                ok = False
                break
            total_match += s
        if ok:
            if _fav_key(path, cmd) in favorites:
                # Favorites pin to the top; match quality still breaks ties
                total_score = 1_000_000 + total_match
            else:
                total_score = total_match + frecency
            scored.append((total_score, path, cmd))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [(p, c) for _, p, c in scored]


# ---------------------------------------------------------------------------
# Inline bold highlighting
# ---------------------------------------------------------------------------

def highlight(text: str, words: list[str], base_colour: str) -> str:
    """Bold contiguous substring matches, re-applying *base_colour* after."""
    if not words:
        return text
    lower = text.lower()
    tl = len(text)
    hl = [0] * tl

    for w in words:
        if not w:
            continue
        lw = len(w)
        lw_lower = w.lower()
        j = 0
        while j <= tl - lw:
            if lower[j:j + lw] == lw_lower:
                for k in range(j, j + lw):
                    hl[k] = 1
                j += lw
            else:
                j += 1

    out: list[str] = []
    in_bold = False
    for i, ch in enumerate(text):
        if hl[i]:
            if not in_bold:
                out.append(C_BOLD)
                in_bold = True
        else:
            if in_bold:
                out.append(C_RESET)
                out.append(base_colour)
                in_bold = False
        out.append(ch)
    if in_bold:
        out.append(C_RESET)
    return "".join(out)


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render(
    rows: list[tuple[str, str]],
    sel_idx: int,
    filter_str: str,
    term_width: int,
    favorites: set[str],
    visible_count: int = 7,
) -> None:
    """Paint the picker to stdout (which is the alternate-screen TTY)."""
    buf: list[str] = []
    buf.append("\033[H\033[J")

    if filter_str:
        buf.append(f"{C_TITLE}  g > {filter_str}{C_SEL}|{C_RESET}\n")
    else:
        buf.append(f"{C_TITLE}  g{C_SEL}|{C_RESET}\n")
    buf.append(f"{C_DIM}{'─' * term_width}{C_RESET}\n")

    count = len(rows)
    if count == 0:
        count = 1
        sel_idx = 1
    sel_idx = max(1, min(sel_idx, count))

    if count > visible_count:
        start = max(1, sel_idx - 3)
        end = min(count, start + visible_count - 1)
        if end - start + 1 < visible_count:
            start = max(1, end - visible_count + 1)
    else:
        start, end = 1, count

    visible = rows[start - 1 : end]
    # Compute column layout from ALL rows so it never shifts during scroll
    all_max_plen = max((len(r[0]) for r in rows), default=0)
    any_fav = any(_fav_key(r[0], r[1]) in favorites for r in rows)
    pad = 3 if any_fav else 2
    cmd_col = all_max_plen + pad + 2
    cmd_col_max = max(40, term_width - 22)
    if cmd_col > cmd_col_max:
        cmd_col = cmd_col_max

    for rel_i, (path, cmd) in enumerate(visible):
        i = start + rel_i
        is_selected = i == sel_idx
        is_fav = _fav_key(path, cmd) in favorites

        # Truncate path to fit left of cmd_col
        display_path = path
        if len(display_path) > cmd_col:
            idx = len(display_path) - cmd_col + 2
            display_path = "…" + display_path[idx:]

        base_colour = C_SEL if is_selected else C_PATH
        if filter_str:
            display_path = highlight(display_path, filter_str.split(), base_colour)

        if is_selected:
            buf.append(C_BG_SEL)

        if is_fav:
            # ⭐ is 2 cols wide; 1 space before it = 3 total indent
            buf.append(f" {C_STAR}⭐{C_RESET}{base_colour}{display_path}")
        elif any_fav:
            # Non-fav row when favorites exist: 3-space indent for alignment
            buf.append(f"   {base_colour}{display_path}")
        else:
            buf.append(f"  {base_colour}{display_path}")

        buf.append(f"\033[K\033[{cmd_col}G")

        if cmd:
            m = re.match(r"^([^ ]+)(.*)", cmd)
            if m:
                c_cmd_word, c_args = m.group(1), m.group(2).lstrip()
            else:
                c_cmd_word, c_args = cmd, ""

            prefix = "▶ " if is_selected else "  "
            buf.append(f"{prefix}{C_CMD}{c_cmd_word}")
            if c_args:
                buf.append(f"{C_PARAM} {c_args}")
            if is_selected:
                buf.append(f" {C_SEL}◀︎")

        buf.append(f"\033[K{C_RESET}\n")

    shown = len(visible)
    filler = visible_count - shown
    for _ in range(filler + 2):
        buf.append("\n")

    footer = f"{sel_idx}/{count}   Enter: run │ Tab: insert │ *: fav │ ⌥⌫: word │ ⌃U: clear │ Esc: cancel"
    buf.append(f"{C_DIM}{footer}{C_RESET}\n")

    sys.stdout.write("".join(buf))
    sys.stdout.flush()


# ---------------------------------------------------------------------------
# Raw key reader (same protocol as __g_key_reader.py)
# ---------------------------------------------------------------------------

def read_key() -> str:
    fd = sys.stdin.fileno()
    old: termios.struct_termios | None = None
    try:
        old = termios.tcgetattr(fd)
        tty.setcbreak(fd)
    except (OSError, termios.error):
        pass

    try:
        ch = os.read(fd, 1).decode("latin-1")
        if ch == "\x1b":
            ready, _, _ = select.select([fd], [], [], 0.2)
            if ready:
                extra = b""
                for _ in range(4):
                    r2, _, _ = select.select([fd], [], [], 0.05)
                    if r2:
                        b = os.read(fd, 1)
                        if b:
                            extra += b
                        else:
                            break
                    else:
                        break
                ch += extra.decode("latin-1")
    except KeyboardInterrupt:
        ch = "\x03"
    finally:
        if old is not None:
            try:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
            except (OSError, termios.error):
                pass

    mapping = {
        "\x1b[A": "up",
        "\x1b[B": "down",
        "\x1b[C": "right",
        "\x1b[D": "left",
        "\x1b[3~": "delete",
        "\x1b\x7f": "alt-backspace",
        "\x15": "ctrl-u",
        "\n": "shift-enter",
        "\r": "enter",
        "\t": "insert",
        "\x7f": "backspace",
        "\x04": "escape",
        "\x03": "escape",
        "\x1b": "escape",
    }
    return mapping.get(ch, ch)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    if len(sys.argv) < 4:
        print("Usage: __g_widget.py <query> <entries_file> <result_file>", file=sys.stderr)
        return 1

    initial_query = sys.argv[1]
    entries_file = sys.argv[2]
    result_file = sys.argv[3]

    entries: list[tuple[str, str, float]] = []
    with open(entries_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            parts = line.split("|")
            if len(parts) >= 4:
                path, cmd = parts[0], parts[1]
                try:
                    score = float(parts[2]) + float(parts[3])
                except ValueError:
                    score = 0.0
                entries.append((path, cmd, score))

    if not entries:
        with open(result_file, "w", encoding="utf-8") as out:
            out.write("CANCEL||\n")
        return 1

    try:
        term_width = shutil.get_terminal_size().columns
    except Exception:
        term_width = 80

    filter_str = initial_query
    sel = 1
    visible_count = 7
    favorites = load_favorites()

    sys.stdout.write("\033[?1049h\033[H\033[?7l")
    sys.stdout.flush()

    try:
        while True:
            words = filter_str.strip().split()
            rows = filter_and_score(entries, words, favorites)
            count = len(rows)
            if count == 0:
                rows = [(entries[0][0], entries[0][1])]
                count = 1
                sel = 1

            sel = max(1, min(sel, count))
            render(rows, sel, filter_str, term_width, favorites, visible_count)

            key = read_key()

            if key == "enter":
                path, cmd = rows[sel - 1]
                with open(result_file, "w", encoding="utf-8") as out:
                    out.write(f"RUN|{path}|{cmd}\n")
                return 0

            if key == "insert":
                path, cmd = rows[sel - 1]
                with open(result_file, "w", encoding="utf-8") as out:
                    out.write(f"INSERT|{path}|{cmd}\n")
                return 0

            if key == "escape":
                with open(result_file, "w", encoding="utf-8") as out:
                    out.write("CANCEL||\n")
                return 1

            if key == "up":
                sel -= 1
                if sel < 1:
                    sel = count
                continue

            if key == "down":
                sel += 1
                if sel > count:
                    sel = 1
                continue

            if key == "backspace":
                filter_str = filter_str[:-1]
                sel = 1
                continue

            if key == "alt-backspace":
                # Delete trailing spaces, then delete the word before them
                filter_str = filter_str.rstrip(" ")
                if " " in filter_str:
                    filter_str = filter_str.rsplit(" ", 1)[0].rstrip(" ")
                else:
                    filter_str = ""
                sel = 1
                continue

            if key in ("delete", "ctrl-u"):
                filter_str = ""
                sel = 1
                continue

            if key == "*":
                path, cmd = rows[sel - 1]
                key_fav = _fav_key(path, cmd)
                if key_fav in favorites:
                    favorites.discard(key_fav)
                else:
                    favorites.add(key_fav)
                save_favorites(favorites)
                continue

            if key in ("left", "right"):
                continue

            if key == "":
                continue

            if len(key) == 1 and key.isprintable():
                filter_str += key
                sel = 1
    finally:
        sys.stdout.write("\033[?1049l\033[?7h")
        sys.stdout.flush()


if __name__ == "__main__":
    raise SystemExit(main())
