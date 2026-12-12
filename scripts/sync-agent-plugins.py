"""Install the repository's approved plugins for Claude and Copilot."""

import json
import shutil
import subprocess
import sys
from pathlib import Path


root = Path(__file__).resolve().parent.parent
lock = json.loads((root / "plugins-lock.json").read_text())
apply = "--apply" in sys.argv
failed: list[str] = []


def run(command: list[str]) -> None:
    print("$ " + " ".join(command))
    if apply and subprocess.run(command, check=False).returncode != 0:
        failed.append(" ".join(command))


skills_lock = json.loads((root / "skills-lock.json").read_text())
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
