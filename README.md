# g.fish

A **frecency-based directory jumper** for Fish shell with a built-in fuzzy
picker.

`g` learns where you work and gets you there in a keystroke. Type a few
characters, pick from the list, and you're there.

---

## Installation

### With [Fisher](https://github.com/jorgebucaran/fisher)

```fish
fisher install your-username/g.fish
```

### Manual

```bash
git clone https://github.com/your-username/g.fish.git ~/.config/fish/conf.d/g.fish.d
# or copy the files:
#   functions/*.fish  → ~/.config/fish/functions/
#   conf.d/g.fish     → ~/.config/fish/conf.d/
#   completions/g.fish → ~/.config/fish/completions/
```

Then start a new shell or run:

```fish
source ~/.config/fish/conf.d/g.fish
```

---

## Usage

### Interactive Picker

Press **Ctrl+G** (or your configured keybind) to open the picker.

| Invocation | Opens |
|---|---|
| `g` | Full history, no filter |
| `g <query>` | Pre-filtered to `<query>` |

Inside the picker:

```
  g › cons
  ──────────────────────────────────────────────────────────
  /home/you/project/packages/my-app ▶ pnpm dev │
  /tmp                             ▶ ls -la
  ──────────────────────────────────────────────────────────
  1/12  Enter: run │ Tab: insert │ ⌥⌫: word │ ⌃U: clear │ Esc: cancel
```

#### Picker keys

| Key | Action |
|---|---|
| `↑` / `↓` | Navigate (wraps around) |
| `Enter` | `cd` into directory **and** run the saved command |
| `Tab` | `cd` into directory and **insert** the command into the prompt (doesn't run) |
| `*` | Toggle the selected directory as a **favorite** |
| `Type` | Live fuzzy-filter the list |
| `Esc` | Cancel |
| `Alt+Backspace` | Delete last word from the filter |
| `Ctrl+U` | Clear the entire filter |
| `Delete` | Clear the entire filter |

#### Favorites

Press `*` on any row to star or unstar that **directory + command** pair.
Favorites:

- Are marked with a gold star in the list
- **Never decay** — they stay pinned at the top regardless of how long ago you visited
- Still participate in fuzzy matching when you type a filter

Favorites are stored in `~/.local/share/g/favorites` as `path|cmd` pairs.

#### How matching works

- **Fuzzy** — each word you type is matched character-by-character in order
  (e.g. `consle` matches `console`)
- **Substring bonus** — contiguous matches rank higher
- **Frecency-aware** — better matches + more-visited directories sort to the top
- **Bold highlights** — matched characters are bold on every row
- **Selected row** — full-row subtle background + brighter cyan + `▶` / `◀︎` frame

#### Why no sub-picker?

Everything lives in one flat list. Every directory you've visited is shown
alongside the command you last ran there. Pick a row, hit `Enter`, and both
`cd` + command run automatically. No Tab-sub-picker needed.

---

### Direct Dispatch (Command Line)

```fish
g <query> [cmd...]
```

`g` greedily matches the longest leading token sequence as a directory query.
Once matched, remaining tokens are executed as a command in that directory.

```fish
g console pnpm dev
# Finds the best directory matching "console pnpm",
# then runs `pnpm dev` inside it
```

If the directory's frecency score is below `G_AUTORUN_THRESHOLD`, you are
prompted for confirmation.

#### Explicit delimiter

Force the split between query and command with `--`:

```fish
g console -- pnpm dev
```

#### cd-only mode

End your query with `-` to jump without running a command:

```fish
g console -
```

---

## Configuration

Set these in your `config.fish` **before** the plugin loads (or re-source
`conf.d/g.fish` after changing them):

| Variable | Default | Description |
|---|---|---|
| `G_AUTORUN_THRESHOLD` | `20` | Frecency score below which direct dispatch asks for confirmation |
| `G_DB_MAX` | `2000` | Maximum tracked directories |
| `G_CMD_DB_MAX` | `5000` | Maximum tracked commands |
| `G_BIND_WIDGET` | `\cG` | Key sequence that opens the interactive picker (default: **Ctrl+G**) |

### Changing the keybind

Run this to find your terminal's key sequence:

```fish
fish_key_reader
```

Press your desired combo, then set it:

```fish
set -g G_BIND_WIDGET \e[27\;6\;71~
```

> Note: some terminals cannot distinguish `Ctrl+G` from `Ctrl+Shift+G`.
> iTerm2 and WezTerm usually can; Terminal.app cannot.

---

## How It Works

### Tracking

Every time Fish prints a prompt, the current directory is recorded with a
**frecency** score:

- Recent visits boost the score
- Score decays exponentially with time: `score × e^(−λ × age_hours)`

### Command Tracking

Every command you run is saved per-directory (commands starting with `g` are
excluded). The next time you open the picker for that directory, your most-used
command appears beside it.

### Git Boost

Directories inside a Git repository decay at **1/3** the normal rate, so active
repos stay near the top.

### Favorites

Starred **directory + command** pairs bypass decay entirely and receive a
massive fixed score, keeping them pinned at the top of the list indefinitely.
You can still filter them with fuzzy search. Favorites are toggled with `*`
inside the picker.

### Picker Architecture

The interactive loop runs in a **single Python process** (`__g_widget.py`).
Fish only builds the entry list once, then hands control to Python until you
make a choice. This eliminates the fork-per-keystroke overhead that would make
typing feel laggy.

---

## Data Files

| File | Format |
|---|---|
| `~/.local/share/g/db` | `path\|score\|last_visit_epoch\|is_git` |
| `~/.local/share/g/cmd_db` | `directory\|command\|count\|last_run_epoch` |
| `~/.local/share/g/favorites` | `path\|command` — one starred pair per line |
| `~/.local/share/g/queue/` | Transient git-detection staging |

---

## Requirements

- **Fish** 4.x+
- **Python 3** (for the interactive picker widget)

---

## License

MIT
