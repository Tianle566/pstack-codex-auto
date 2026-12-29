"""Install the pstack skills and Codex integration without changing unrelated files."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parent
SKILLS = ("skills/pstack", "skills/pstack-auto")
ROLES = ("agents/poteto-agent.toml", "agents/comment-sicko.toml")
# The executable bit can be lost when extracting a source ZIP.
EXECUTABLES = {
    "skills/pstack/skills/poteto-mode/scripts/watch-pr/watch-pr",
    "skills/pstack/skills/poteto-mode/scripts/worktree-audit.sh",
    "skills/pstack/skills/show-me-your-work/scripts/log.sh",
    "skills/pstack/skills/statechart/scripts/statechart",
    "skills/pstack/skills/statechart/scripts/test/java.ts",
}
MANIFEST = ".pstack-codex-auto.json"
START = b"<!-- pstack-codex-auto:start -->"
END = b"<!-- pstack-codex-auto:end -->"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_path(path):
    """Reject links, including Windows junctions, even when the target is absent."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError(f"Refusing to follow a link or reparse point: {path}")


def files(path):
    check_path(path)
    if path.is_file():
        yield path
    else:
        require(path.is_dir(), f"Missing package path: {path}")
        for child in sorted(path.iterdir()):
            if child.name not in {".git", "__pycache__", "node_modules", ".DS_Store"}:
                yield from files(child)


def package(root):
    upstream = root / SKILLS[0]
    if not (upstream / "skills").exists() and root.name == "codex-auto":
        upstream = root.parent
    require((upstream / "skills/poteto-mode/SKILL.md").is_file()
            and (upstream / "plugin.json").is_file(), "Missing upstream pstack package")
    payload = {}
    for name in ("skills", "docs", "agents", "assets", ".cursor-plugin",
                 "plugin.json", "README.md", "LICENSE"):
        for path in files(upstream / name):
            payload[f"skills/pstack/{path.relative_to(upstream).as_posix()}"] = path.read_bytes()
    for name in (SKILLS[1], *ROLES):
        for path in files(root / name):
            payload[path.relative_to(root).as_posix()] = path.read_bytes()
    require("skills/pstack-auto/SKILL.md" in payload, "Missing pstack-auto skill")
    return payload


def read(path):
    check_path(path)
    return path.read_bytes() if path.exists() else None


def destination(home, name):
    parts = name.split("/")
    require(name in ROLES or (len(parts) >= 3 and "/".join(parts[:2]) in SKILLS),
            f"Unexpected managed path: {name}")
    path = home
    for part in parts:
        require(part and part == part.rstrip(". ") and not any(c in part for c in ":\\"),
                f"Invalid path: {name}")
        path /= part
        check_path(path)
    return path


def plan(home, root, uninstall):
    state_path = home / MANIFEST
    previous = read(state_path)
    if previous is None and uninstall:
        return []
    state = json.loads(previous) if previous is not None else {}
    if previous is None:
        check_path(home / "skills")
        for name in SKILLS:
            check_path(home / name)
            require(not (home / name).exists(), f"Existing skill directory: {home / name}")
    else:
        require(state["version"] == 1, "Unknown installation state")
        require(isinstance(state["files"], dict) and isinstance(state["block"], str),
                "Invalid installation state")

    old = state.get("files", {})
    new = {} if uninstall else package(root)
    changes = []
    for name in sorted(old.keys() | new.keys()):
        path = destination(home, name)
        content = read(path)
        if name in old:
            require(content is not None and hashlib.sha256(content).hexdigest() == old[name],
                    f"Managed file changed or missing: {path}")
        else:
            require(content is None, f"Existing file: {path}")
        if content != new.get(name):
            changes.append((path, content, new.get(name)))

    guide = home / "AGENTS.md"
    before = read(guide)
    data = before or b""
    data.decode("utf-8")
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    created = state.get("created", before is None)
    if state:
        block = state["block"].encode("utf-8")
        if block not in data:
            # An editor may have converted line endings across the whole file.
            lf = block.replace(b"\r\n", b"\n")
            block = lf if lf in data else lf.replace(b"\n", b"\r\n")
        require(data.count(START) == data.count(END) == 1 and block in data
                and block.lstrip(b"\r\n").startswith(START) and block.rstrip().endswith(END),
                "Managed block in AGENTS.md has changed")
        left, right = data.split(block, 1)
    else:
        require(START not in data and END not in data, "Unmanaged pstack block in AGENTS.md")
        left, right = data, b""
    gap = newline if left and not left.endswith(b"\n") else b""
    if uninstall:
        after = left + (gap if right else b"") + right
        if created and not after:
            after = None
        manifest = None
    else:
        rules = (root / "rules.md").read_text(encoding="utf-8-sig").strip()
        require(rules and START not in rules.encode() and END not in rules.encode(),
                "Empty rules or unexpected markers in rules.md")
        block = gap + newline.join([START, *rules.encode().splitlines(), END, b""])
        after = left + block + right
        manifest = json.dumps({
            "version": 1, "created": created, "block": block.decode(),
            "files": {k: hashlib.sha256(v).hexdigest() for k, v in new.items()},
        }, sort_keys=True, indent=2).encode()
    if after != before:
        changes.append((guide, before, after))
    if previous != manifest:
        changes.append((state_path, previous, manifest))
    return changes


def apply(home, changes):
    undo = []
    created_dirs = []
    try:
        for path, before, after in changes:
            require(read(path) == before, f"Changed during install: {path}")
            if after is None:
                path.unlink()
                undo.append((path, before))
            else:
                missing = []
                parent = path.parent
                while not parent.exists():
                    missing.append(parent)
                    parent = parent.parent
                for folder in reversed(missing):
                    folder.mkdir()
                    created_dirs.append(folder)
                with path.open("xb" if before is None else "wb") as out:
                    undo.append((path, before))
                    out.write(after)
                if os.name == "posix" and path.relative_to(home).as_posix() in EXECUTABLES:
                    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    except Exception:
        for path, before in reversed(undo):
            if before is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(before)
        for folder in reversed(created_dirs):
            folder.rmdir()
        raise
    # Remove only empty directories below the two managed skill roots.
    parents = {p for path, _, after in changes if after is None for p in path.parents}
    for path in sorted(parents, key=lambda p: len(p.parts), reverse=True):
        if any(path.is_relative_to(home / skill) for skill in SKILLS):
            try:
                path.rmdir()
            except OSError:
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-home", type=Path,
                        default=os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check installation against this copy")
    mode.add_argument("--uninstall", action="store_true", help="Remove managed files and rules")
    args = parser.parse_args()
    home = args.codex_home.expanduser().resolve()
    try:
        if not args.uninstall and (read(home / "AGENTS.override.md") or b"").strip():
            print("Warning: AGENTS.override.md takes precedence over AGENTS.md. "
                  "Review rules.md to enable automatic routing in your override.",
                  file=sys.stderr)
        changes = plan(home, ROOT, args.uninstall)
        if args.check:
            require(not changes, "Not installed or out of date")
            print(f"Installation verified at {home}")
        else:
            if not args.dry_run:
                apply(home, changes)
            action = "Uninstall" if args.uninstall else "Install"
            print(f"{action}{' preview' if args.dry_run else ''} at {home}: {len(changes)} file changes")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"pstack-codex-auto: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
