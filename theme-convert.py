#!/usr/bin/env python3
"""Export between kitty and Ghostty theme formats, plus omp (Tern) JSON.

Running with no arguments also refreshes ~/.omp/agent/themes/kitty-{light,dark}.json
in place from the current kitty themes, preserving hand-tuned omp tokens.

Outputs (run with no args to regenerate everything):

  exports/ghostty/kitty-light     kitty theme-light.conf -> Ghostty format
  exports/ghostty/kitty-dark      kitty theme-dark.conf  -> Ghostty format
  exports/kitty/cyberdream-light.conf   Ghostty cyberdream-light -> kitty
  exports/kitty/cyberdream.conf         Ghostty cyberdream       -> kitty
  exports/omp/cyberdream-light.json     Ghostty cyberdream-light -> omp theme (Tern)
  exports/omp/cyberdream-dark.json      Ghostty cyberdream       -> omp theme (Tern)

kitty themes authored in OKLCH are resolved to hex via kitty_colors.parse_color.
Ghostty themes are parsed leniently (quoted or bare values, extra spacing).
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from kitty_colors import load_kitty_theme  # noqa: E402

REPO = os.path.dirname(os.path.realpath(__file__))
KITTY_THEMES = os.path.join(REPO, "themes")
GHOSTTY_THEMES = os.path.expanduser("~/.config/ghostty/themes")
OUT = os.path.join(REPO, "exports")

# ---------- shared helpers ----------


def read_ghostty(path):
    colors, palette = {}, {}
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            # ghostty themes put '#' inside the value; comments are whole-line only
            key, _, val = line.partition("=")
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if key == "palette":
                idx, _, col = val.partition("=")
                if idx.strip().isdigit():
                    palette[int(idx.strip())] = col.strip().lower()
            elif key in ("background", "foreground", "cursor-color", "cursor-text",
                         "selection-background", "selection-foreground"):
                if len(val.lstrip("#")) in (3, 6, 8):
                    colors[key] = val if val.startswith("#") else "#" + val
    return colors, palette


def palette16(palette):
    missing = [i for i in range(16) if i not in palette]
    if missing:
        raise SystemExit(f"ghostty theme missing palette entries: {missing}")
    return [palette[i] for i in range(16)]


def hex6(c):
    c = c.lstrip("#").lower()
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return "#" + c[:6]


# ---------- kitty -> ghostty ----------

def kitty_to_ghostty(mode, out_path):
    k = load_kitty_theme(mode, "theme-convert")

    def col(key):
        v = k.get(key)
        return hex6(v) if v else None

    bg, fg = col("background"), col("foreground")
    lines = [
        f"# kitty-{mode} — exported from kitty themes/theme-{mode}.conf (do not hand-edit)",
        f"# Regenerate: kitty-config/theme-convert.py",
        "",
        f"background = {bg}",
        f"foreground = {fg}",
    ]
    cur, cur_text = col("cursor"), col("cursor_text_color")
    if cur:
        lines.append(f"cursor-color = {cur}")
    if cur_text:
        lines.append(f"cursor-text = {cur_text}")
    sel_bg, sel_fg = col("selection_background"), col("selection_foreground")
    if sel_bg:
        lines.append(f"selection-background = {sel_bg}")
    if sel_fg:
        lines.append(f"selection-foreground = {sel_fg}")
    lines.append("")
    for i in range(16):
        lines.append(f"palette = {i}={col(f'color{i}')}")
    lines.append("")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return out_path


# ---------- ghostty -> kitty ----------

def ghostty_to_kitty(src_path, out_path, name):
    colors, palette = read_ghostty(src_path)
    p16 = palette16(palette)
    lines = [
        f"# {name} — exported from ghostty theme '{os.path.basename(src_path)}' (do not hand-edit)",
        "# Regenerate: kitty-config/theme-convert.py",
        f"background {hex6(colors['background'])}",
        f"foreground {hex6(colors['foreground'])}",
    ]
    if "selection-background" in colors:
        lines.append(f"selection_background {hex6(colors['selection-background'])}")
    if "selection-foreground" in colors:
        lines.append(f"selection_foreground {hex6(colors['selection-foreground'])}")
    if "cursor-color" in colors:
        lines.append(f"cursor {hex6(colors['cursor-color'])}")
    if "cursor-text" in colors:
        lines.append(f"cursor_text_color {hex6(colors['cursor-text'])}")
    lines.append("")
    for i in range(16):
        lines.append(f"color{i} {hex6(p16[i])}")
    lines.append("")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return out_path


# ---------- ghostty -> omp (Tern) JSON ----------

# Which omp `vars` key each kitty/ghostty palette slot feeds. Kept deliberately
# close to the hand-authored kitty-*.json themes: same var names, cyberdream hues.
def ghostty_to_omp(src_path, out_path, name, mode):
    colors, palette = read_ghostty(src_path)
    p = [hex6(c) for c in palette16(palette)]
    bg, fg = hex6(colors["background"]), hex6(colors["foreground"])
    sel = hex6(colors.get("selection-background", p[3]))
    cur = hex6(colors.get("cursor-color", p[4]))
    dark = mode == "dark"

    if dark:
        surface, raised = "#252525", "#333333"
        muted, dim = "#999999", "#555555"
    else:
        surface, raised = "#f7f7f7", "#eeeeee"
        muted, dim = "#7d8697", "#aaaaaa"

    variables = {
        "bg": bg,
        "surface": surface,
        "surfaceRaised": raised,
        "fg": fg,
        "muted": muted,
        "dim": dim,
        "accent": cur,
        "selection": sel,
        "red": p[1],
        "green": p[2],
        "yellow": p[3],
        "blue": p[4],
        "magenta": p[5],
        "cyan": p[6],
        "redBright": p[9],
        "greenBright": p[10],
        "orange": p[11],
        "blueStrong": p[12],
        "magentaBright": p[13],
        "teal": p[14],
        "white": p[15],
    }
    if dark:
        variables["violet"] = p[12]
    else:
        variables["pink"] = cur
        variables["pinkBright"] = p[9]

    accent = "accent"
    theme = {
        "name": name,
        "vars": variables,
        "colors": {
            "accent": "accent",
            "border": "surfaceRaised",
            "borderAccent": "accent",
            "borderMuted": "dim",
            "success": "green",
            "error": "red",
            "warning": "yellow",
            "muted": "muted",
            "dim": "dim",
            "text": "fg",
            "thinkingText": "muted",
            "selectedBg": "selection",
            "userMessageBg": "surface",
            "userMessageText": "fg",
            "customMessageBg": "surfaceRaised",
            "customMessageText": "fg",
            "customMessageLabel": "magenta",
            "toolPendingBg": "surface",
            "toolSuccessBg": "#19331f" if dark else "#e8f7ed",
            "toolErrorBg": "#3a1927" if dark else "#ffebee",
            "toolTitle": "fg",
            "toolOutput": "muted",
            "mdHeading": "accent",
            "mdLink": "blue",
            "mdLinkUrl": "cyan",
            "mdCode": "greenBright" if dark else "magenta",
            "mdCodeBlock": "fg",
            "mdCodeBlockBorder": "dim",
            "mdQuote": "muted",
            "mdQuoteBorder": "magenta",
            "mdHr": "dim",
            "mdListBullet": "accent",
            "toolDiffAdded": "green",
            "toolDiffRemoved": "redBright" if dark else "red",
            "toolDiffContext": "muted",
            "syntaxComment": "dim",
            "syntaxKeyword": "magentaBright" if dark else "magenta",
            "syntaxFunction": "blue",
            "syntaxVariable": "fg",
            "syntaxString": "green",
            "syntaxNumber": "orange",
            "syntaxType": "cyan",
            "syntaxOperator": variables.get("violet", "magenta"),
            "syntaxPunctuation": "muted",
            "thinkingOff": "dim",
            "thinkingMinimal": "muted",
            "thinkingLow": "blue",
            "thinkingMedium": "cyan",
            "thinkingHigh": variables.get("violet", "magenta"),
            "thinkingXhigh": "magentaBright",
            "thinkingMax": "red",
            "bashMode": "teal",
            "pythonMode": variables.get("violet", "magenta"),
            "statusLineBg": "surface",
            "statusLineSep": "dim",
            "statusLineModel": "magentaBright",
            "statusLinePath": "blue",
            "statusLineGitClean": "green",
            "statusLineGitDirty": "orange",
            "statusLineContext": "cyan",
            "statusLineSpend": "blue",
            "statusLineStaged": "greenBright",
            "statusLineDirty": "yellow",
            "statusLineUntracked": "red",
            "statusLineOutput": "fg",
            "statusLineCost": "yellow" if dark else "orange",
            "statusLineSubagents": variables.get("violet", "magenta"),
            "btwMode": "accent",
        },
        "export": {"pageBg": "bg", "cardBg": "surface", "infoBg": "surfaceRaised"},
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(theme, fh, indent=2)
        fh.write("\n")
    return out_path


# ---------- kitty -> omp (in-place update of existing hand-authored themes) ----------

# var -> palette role in the kitty theme. Matches the author's original mapping
# (kept stable across the light-theme palette retune).
KITTY_OMP_VAR_MAP = {
    "light": {
        "red": "color9", "redSoft": "color1",
        "green": "color2", "greenBright": "color10",
        "yellow": "color3", "orange": "color11",
        "blue": "color4", "blueStrong": "color12",
        "magenta": "color5", "pink": "cursor", "pinkBright": "color13",
        "cyan": "color6", "teal": "color14",
        "muted": "color7", "dim": "color15",
        "bg": "background", "fg": "foreground", "selection": "selection_background",
    },
    "dark": {
        "red": "color1", "redBright": "color9",
        "green": "color2", "greenBright": "color10",
        "yellow": "color3", "orange": "color11",
        "blue": "color4", "violet": "color12",
        "magenta": "color5", "magentaBright": "color13",
        "cyan": "color6", "teal": "color14", "white": "color15",
        "bg": "background", "fg": "foreground",
    },
}


def kitty_omp_update(mode, existing_json, out_json):
    """Refresh the palette-derived vars of an existing omp theme from the
    current kitty theme, preserving hand-tuned vars and the colors section."""
    k = load_kitty_theme(mode, "theme-convert")
    with open(existing_json, encoding="utf-8") as fh:
        theme = json.load(fh)
    changed = {}
    for var, role in KITTY_OMP_VAR_MAP[mode].items():
        if var not in theme.get("vars", {}) or role not in k:
            continue
        new = k[role]
        if theme["vars"][var] != new:
            changed[var] = (theme["vars"][var], new)
            theme["vars"][var] = new
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(theme, fh, indent=2)
        fh.write("\n")
    return changed


def main():
    os.makedirs(f"{OUT}/ghostty", exist_ok=True)
    os.makedirs(f"{OUT}/kitty", exist_ok=True)
    os.makedirs(f"{OUT}/omp", exist_ok=True)
    written = []
    for mode in ("light", "dark"):
        written.append(kitty_to_ghostty(mode, f"{OUT}/ghostty/kitty-{mode}"))
    written.append(ghostty_to_kitty(f"{GHOSTTY_THEMES}/cyberdream-light", f"{OUT}/kitty/cyberdream-light.conf", "Cyberdream Light"))
    written.append(ghostty_to_kitty(f"{GHOSTTY_THEMES}/cyberdream", f"{OUT}/kitty/cyberdream.conf", "Cyberdream"))
    written.append(ghostty_to_omp(f"{GHOSTTY_THEMES}/cyberdream-light", f"{OUT}/omp/cyberdream-light.json", "cyberdream-light", "light"))
    written.append(ghostty_to_omp(f"{GHOSTTY_THEMES}/cyberdream", f"{OUT}/omp/cyberdream-dark.json", "cyberdream-dark", "dark"))
    # Refresh the live omp/Tern themes from the current kitty themes.
    home = os.path.expanduser("~")
    for mode in ("light", "dark"):
        live = f"{home}/.omp/agent/themes/kitty-{mode}.json"
        changed = kitty_omp_update(mode, live, live)
        print(f"omp kitty-{mode}.json: {len(changed)} vars updated")
        for var, (old, new) in changed.items():
            print(f"    {var}: {old} -> {new}")
    for w in written:
        print(w)


if __name__ == "__main__":
    main()
