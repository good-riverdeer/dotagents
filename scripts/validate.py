"""Validate repo layout: plugin manifests, skill frontmatter, symlinks, JSON files, leaked tokens.

Run: uv run --with pyyaml scripts/validate.py
"""
import json
import re
import sys
from pathlib import Path

import yaml

root = Path(__file__).resolve().parent.parent
errors: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


# standalone skills (.agents/skills) plus skills bundled in this repo's plugins
standalone = sorted(p for p in (root / ".agents/skills").iterdir() if p.is_dir())
skills = standalone + sorted(p for p in root.glob("plugins/*/skills/*") if p.is_dir())
for d in skills:
    f = d / "SKILL.md"
    if not f.is_file():
        err(f"{d.name}: SKILL.md missing")
        continue
    m = re.match(r"---\n(.*?)\n---\n", f.read_text(), re.S)
    if not m:
        err(f"{d.name}: no frontmatter")
        continue
    fm = yaml.safe_load(m.group(1)) or {}
    if fm.get("name") != d.name:
        err(f"{d.name}: frontmatter name {fm.get('name')!r} != directory name")
    desc = fm.get("description")
    if not isinstance(desc, str) or not desc.strip():
        err(f"{d.name}: description missing")
    elif len(desc) > 1024:
        err(f"{d.name}: description {len(desc)} chars > 1024")

# every standalone skill must be reachable from .claude/skills, and links must resolve
links = root / ".claude/skills"
for d in standalone:
    link = links / d.name
    if not link.is_symlink() or link.resolve() != d.resolve():
        err(f".claude/skills/{d.name}: missing or wrong symlink")
for link in links.iterdir():
    if not link.exists():
        err(f".claude/skills/{link.name}: dangling symlink")

for name in (".claude/settings.json", ".claude-plugin/marketplace.json", "skills-lock.json", "plugins-lock.json"):
    try:
        json.loads((root / name).read_text())
    except Exception as e:  # noqa: BLE001
        err(f"{name}: invalid JSON ({e})")

marketplace = json.loads((root / ".claude-plugin/marketplace.json").read_text())
local_ids = set()
for entry in marketplace["plugins"]:
    manifest = root / entry["source"] / ".claude-plugin/plugin.json"
    if not manifest.is_file():
        err(f"marketplace.json: {entry['name']} has no {manifest.relative_to(root)}")
    elif json.loads(manifest.read_text()).get("name") != entry["name"]:
        err(f"{manifest.relative_to(root)}: name != marketplace entry {entry['name']!r}")
    local_ids.add(f"{entry['name']}@{marketplace['name']}")

lock = json.loads((root / "skills-lock.json").read_text())["skills"]
for name in lock:
    if not (root / ".agents/skills" / name).is_dir():
        err(f"skills-lock.json: {name} has no directory")

plugin_lock = json.loads((root / "plugins-lock.json").read_text())["plugins"]
if set(plugin_lock) != {"claude", "copilot"}:
    err("plugins-lock.json: expected claude and copilot plugin lists")
    plugin_lock = {"claude": [], "copilot": []}

claude_settings = json.loads((root / ".claude/settings.json").read_text())
enabled = claude_settings.get("enabledPlugins", {})
claude_ids = {p["id"] for p in plugin_lock["claude"]}
if not local_ids <= claude_ids:
    err(f"plugins-lock.json: missing local plugins {sorted(local_ids - claude_ids)}")
enabled_ids = {name for name, active in enabled.items() if active}
if enabled_ids != claude_ids:
    err(
        "plugins-lock.json: Claude enabledPlugins mismatch "
        f"(lock={sorted(claude_ids)}, settings={sorted(enabled_ids)})"
    )

for agent, plugins in plugin_lock.items():
    for plugin in plugins:
        for field in ("id", "source"):
            if not isinstance(plugin.get(field), str) or not plugin[field]:
                err(f"plugins-lock.json: {agent} plugin missing {field}")

for plugin in plugin_lock["claude"]:
    # local plugins ship from this repo, so a pinned commit would always be stale
    fields = ("marketplace", "version") if plugin.get("id") in local_ids else ("marketplace", "version", "gitCommitSha")
    for field in fields:
        if not isinstance(plugin.get(field), str) or not plugin[field]:
            err(f"plugins-lock.json: Claude {plugin.get('id')} missing {field}")

# SonarQube tokens (sqa_/sqp_/squ_) must never be committed
token = re.compile(r"\bsq[apu]_[0-9a-f]{40}\b")
for p in root.rglob("*"):
    if p.is_file() and ".git" not in p.parts and p.stat().st_size < 1_000_000:
        try:
            if token.search(p.read_text()):
                err(f"{p.relative_to(root)}: looks like a SonarQube token")
        except UnicodeDecodeError:
            pass

if errors:
    print("\n".join(f"FAIL {e}" for e in errors))
    sys.exit(1)
print(f"ok: {len(skills)} skills")
