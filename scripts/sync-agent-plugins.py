"""Sync this repository's AGENTS.md, standalone skills and plugins to the local machine.

Works from a clone or straight from GitHub (no clone needed):
    uv run https://raw.githubusercontent.com/good-riverdeer/dotagents/main/scripts/sync-agent-plugins.py --apply
"""

import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path


RAW = "https://raw.githubusercontent.com/good-riverdeer/dotagents/main/"
root = Path(__file__).resolve().parent.parent
apply = "--apply" in sys.argv
failed: list[str] = []


def read(name: str) -> str:
    """Read a repo file from the local clone, else from GitHub main."""
    if (root / name).is_file():
        return (root / name).read_text()
    with urllib.request.urlopen(RAW + name, timeout=30) as response:
        return response.read().decode()


lock = json.loads(read("plugins-lock.json"))


def run(command: list[str]) -> None:
    print("$ " + " ".join(command))
    if apply and subprocess.run(command, check=False).returncode != 0:
        failed.append(" ".join(command))


agents_md = read(".agents/AGENTS.md")
print("[agents-md]")
for target in (
    Path.home() / ".agents/AGENTS.md",
    Path.home() / ".claude/CLAUDE.md",
    Path.home() / ".codex/AGENTS.md",
):
    print(f"copy AGENTS.md -> {target}")
    if not apply:
        continue
    target.parent.mkdir(parents=True, exist_ok=True)
    # symlink는 가리키는 파일에 그대로 써지므로 백업 대상이 아니다.
    if target.is_file() and not target.is_symlink() and target.read_text() != agents_md:
        shutil.copy2(target, target.with_name(target.name + ".bak"))
    target.write_text(agents_md)

skills_lock = json.loads(read("skills-lock.json"))
if skills_lock["skills"] and shutil.which("npx"):
    print("[standalone-skills]")
    for name, skill in skills_lock["skills"].items():
        run([
            "npx",
            "skills",
            "add",
            f"{skill['source']}@{name}",
            "-g",
            "-a",
            "*",
            "-y",
        ])


for agent in ("claude", "copilot"):
    cli = shutil.which(agent)
    if not cli:
        print(f"SKIP {agent}: CLI not installed")
        continue

    print(f"[{agent}]")
    if agent == "claude":
        marketplaces = {
            p["marketplace"]: p["source"]
            for p in lock["plugins"][agent]
            if p.get("marketplace") and p["marketplace"] != "claude-plugins-official"
        }
        for source in marketplaces.values():
            run([cli, "plugin", "marketplace", "add", source])

    for plugin in lock["plugins"][agent]:
        if agent == "claude":
            run([cli, "plugin", "install", plugin["id"]])
            run([cli, "plugin", "enable", plugin["id"]])
        elif plugin.get("marketplace"):
            run([cli, "plugin", "install", plugin["id"]])
        else:
            run([cli, "plugin", "install", plugin["source"]])

if failed:
    print("FAILED:\n" + "\n".join(failed), file=sys.stderr)
    sys.exit(1)
