"""Change folders — lightweight change lifecycle for projects."""

from __future__ import annotations

import datetime
import re
import shutil
import textwrap
from pathlib import Path

import yaml

CHANGES_DIRNAME = "changes"
ARCHIVE_DIRNAME = "archive"
PROPOSAL_FILENAME = "proposal.md"
TASKS_FILENAME = "tasks.md"
DELTA_FILENAME = "delta.yaml"
CHANGELOG_FILENAME = "CHANGELOG.md"

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TASK_RE = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s+")
HEADING_RE = re.compile(r"^##\s+(.+?)\s*$")

PROPOSAL_TEMPLATE = """# Change: {slug}

## What
<!-- Concrete behaviour, files, and systems that will change. -->

## Why
<!-- The problem or intent this change addresses. -->

## Verification
<!-- How to verify the change (build, tests, VICE checks). -->
"""

TASKS_TEMPLATE = """# Tasks — {slug}

- [ ] Implement the change
- [ ] Update the spec and documentation
- [ ] Verify with `c64devk build` / `c64devk test`
"""

DELTA_TEMPLATE = """# Optional spec delta for this change.
# `c64devk change archive` promotes it into spec/*.yaml, preserving
# comments in untouched items. Operations:
#   added:    full new definitions
#   modified: partial field updates keyed by name (lists/maps replace)
#   removed:  names to delete
#
# sprites:
#   added:
#     - name: powerup
#       index: 6
#       x: 200
#       y: 100
#       color: 5
#       data_file: "assets/sprites/powerup.spr"
#   modified:
#     - name: player
#       color: 7
#   removed:
#     - legacy_sprite
#
# behaviors:
#   added:
#     - name: spawn_powerup
#       type: on_timer
#       every: 240
#       actions:
#         - enable_sprite: powerup
#   modified:
#     - name: move_player
#       every: 2
#   removed:
#     - legacy_behavior
"""

CHANGELOG_HEADER = """# Changelog

Changes to this project. `c64devk change archive` prepends entries
in the form `## YYYY-MM-DD · slug`.

---
"""


class ChangeError(ValueError):
    """Raised when a change operation cannot be completed."""


def changes_dir(project_dir: Path) -> Path:
    return project_dir / CHANGES_DIRNAME


def archive_dir(project_dir: Path) -> Path:
    return changes_dir(project_dir) / ARCHIVE_DIRNAME


def validate_slug(slug: str) -> str | None:
    """Return an error message if slug is invalid, else None."""
    if not slug or not SLUG_RE.match(slug):
        return (
            f"Invalid change name '{slug}': use lowercase letters, digits, "
            "and hyphens (e.g. add-dark-mode)."
        )
    return None


def active_changes(project_dir: Path) -> list[Path]:
    root = changes_dir(project_dir)
    if not root.is_dir():
        return []
    return sorted(
        p for p in root.iterdir()
        if p.is_dir() and p.name != ARCHIVE_DIRNAME
    )


def archived_changes(project_dir: Path) -> list[Path]:
    root = archive_dir(project_dir)
    if not root.is_dir():
        return []
    return sorted(p for p in root.iterdir() if p.is_dir())


def create_change(project_dir: Path, slug: str) -> Path:
    err = validate_slug(slug)
    if err:
        raise ChangeError(err)
    dest = changes_dir(project_dir) / slug
    if dest.exists():
        raise ChangeError(f"Change '{slug}' already exists at {dest}")
    dest.mkdir(parents=True)
    (dest / PROPOSAL_FILENAME).write_text(PROPOSAL_TEMPLATE.format(slug=slug))
    (dest / TASKS_FILENAME).write_text(TASKS_TEMPLATE.format(slug=slug))
    (dest / DELTA_FILENAME).write_text(DELTA_TEMPLATE.format(slug=slug))
    return dest


def count_tasks(tasks_path: Path) -> tuple[int, int]:
    """Return (done, total) checkbox counts, or (0, 0) if no file."""
    if not tasks_path.exists():
        return (0, 0)
    done = total = 0
    for line in tasks_path.read_text().splitlines():
        m = TASK_RE.match(line)
        if m:
            total += 1
            if m.group(1).lower() == "x":
                done += 1
    return (done, total)


def parse_proposal(text: str) -> dict[str, str]:
    """Extract level-2 sections (What/Why/Verification) from proposal.md."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        m = HEADING_RE.match(line)
        if m:
            current = m.group(1).strip().lower()
            sections[current] = []
        elif line.startswith("# "):
            current = None
        elif current is not None:
            sections[current].append(line)
    return {
        key: _clean_section("\n".join(lines))
        for key, lines in sections.items()
    }


def _clean_section(text: str) -> str:
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    return re.sub(r"\s+", " ", text).strip()


def _bullet(label: str, text: str) -> str:
    return "\n".join(
        textwrap.wrap(
            text,
            width=72,
            initial_indent=f"- **{label}:** ",
            subsequent_indent="  ",
        )
    )


def render_changelog_entry(
    slug: str,
    proposal_text: str,
    date: datetime.date | None = None,
) -> str:
    date = date or datetime.date.today()
    sections = parse_proposal(proposal_text)
    what = sections.get("what") or "(not specified)"
    why = sections.get("why") or "(not specified)"
    verification = sections.get("verification") or "(not specified)"
    lines = [
        f"## {date.isoformat()} · {slug}",
        "",
        _bullet("What", what),
        _bullet("Why", why),
        _bullet("Verification", verification),
        "- **Commits:** (this change set)",
        "",
        "---",
        "",
    ]
    return "\n".join(lines)


def prepend_changelog_entry(project_dir: Path, entry: str) -> Path:
    path = project_dir / CHANGELOG_FILENAME
    if not path.exists():
        path.write_text(CHANGELOG_HEADER + "\n" + entry)
        return path
    text = path.read_text()
    match = re.search(r"^## ", text, flags=re.MULTILINE)
    if match is None:
        sep = "" if text.endswith("\n") else "\n"
        new_text = text + sep + "\n" + entry
    else:
        new_text = text[:match.start()] + entry + "\n" + text[match.start():]
    path.write_text(new_text)
    return path


SPRITE_DELTA_FIELDS = frozenset({
    "name", "index", "x", "y", "color", "multicolor", "multicolor_1",
    "multicolor_2", "enabled", "priority", "expand_x", "expand_y",
    "data_file", "data_files",
})

BEHAVIOR_DELTA_FIELDS = frozenset({
    "name", "type", "actions", "sprites", "collision_sprites", "every",
    "cooldown",
})

DELTA_RESOURCES = {
    "sprites": ("sprites.yaml", SPRITE_DELTA_FIELDS),
    "behaviors": ("behaviors.yaml", BEHAVIOR_DELTA_FIELDS),
}

DELTA_OPS = ("added", "modified", "removed")


def load_delta(path: Path) -> dict:
    """Load a change's delta.yaml. Missing or comment-only files yield {}."""
    if not path.exists():
        return {}
    try:
        data = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise ChangeError(f"{DELTA_FILENAME}: invalid YAML: {e}")
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ChangeError(f"{DELTA_FILENAME}: expected a mapping at top level")
    return data


def _names_from_texts(texts: dict[str, str | None]) -> dict[str, set[str]]:
    names: dict[str, set[str]] = {}
    for resource, (filename, _) in DELTA_RESOURCES.items():
        found: set[str] = set()
        text = texts.get(filename)
        if text:
            try:
                data = yaml.safe_load(text)
            except yaml.YAMLError as e:
                raise ChangeError(f"spec/{filename}: invalid YAML: {e}")
            if isinstance(data, dict):
                items = data.get(resource) or []
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict) and isinstance(item.get("name"), str):
                            found.add(item["name"])
        names[resource] = found
    return names


def load_spec_names(project_dir: Path) -> dict[str, set[str]]:
    """Return the current sprite/behavior names declared under spec/."""
    texts: dict[str, str | None] = {}
    for _, (filename, _) in DELTA_RESOURCES.items():
        path = project_dir / "spec" / filename
        texts[filename] = path.read_text() if path.exists() else None
    return _names_from_texts(texts)


def validate_delta(delta: dict, existing: dict[str, set[str]]) -> list[str]:
    """Validate delta structure and references against current spec names."""
    errors: list[str] = []
    if not isinstance(delta, dict):
        return [f"{DELTA_FILENAME}: expected a mapping at top level"]

    for section in delta:
        if section not in DELTA_RESOURCES:
            errors.append(
                f"{DELTA_FILENAME}: unknown section '{section}' "
                "(allowed: sprites, behaviors)"
            )

    for resource, (filename, allowed_fields) in DELTA_RESOURCES.items():
        section = delta.get(resource)
        if section is None:
            continue
        if not isinstance(section, dict):
            errors.append(f"{DELTA_FILENAME}: '{resource}' must be a mapping")
            continue
        for op in section:
            if op not in DELTA_OPS:
                errors.append(
                    f"{DELTA_FILENAME}: '{resource}.{op}' unknown operation "
                    "(allowed: added, modified, removed)"
                )

        seen: dict[str, str] = {}

        def claim(name, op: str, loc: str) -> str | None:
            if not isinstance(name, str) or not name.strip():
                errors.append(f"{DELTA_FILENAME}: {loc} needs a non-empty string 'name'")
                return None
            if name in seen:
                if seen[name] == op:
                    errors.append(f"{DELTA_FILENAME}: duplicate {resource} '{name}' in {op}")
                else:
                    errors.append(
                        f"{DELTA_FILENAME}: {resource} '{name}' appears in "
                        f"both {seen[name]} and {op}"
                    )
                return None
            seen[name] = op
            return name

        added = section.get("added")
        if added is not None:
            if not isinstance(added, list):
                errors.append(f"{DELTA_FILENAME}: '{resource}.added' must be a list")
            else:
                for idx, item in enumerate(added):
                    loc = f"'{resource}.added[{idx}]'"
                    if not isinstance(item, dict):
                        errors.append(f"{DELTA_FILENAME}: {loc} must be a mapping")
                        continue
                    name = claim(item.get("name"), "added", loc)
                    unknown = sorted(set(item) - allowed_fields)
                    if unknown:
                        errors.append(
                            f"{DELTA_FILENAME}: {loc} has unknown field(s): "
                            + ", ".join(unknown)
                        )
                    if name and name in existing.get(resource, set()):
                        errors.append(
                            f"{DELTA_FILENAME}: {resource} '{name}' already exists "
                            f"in spec/{filename} (use modified or removed)"
                        )

        modified = section.get("modified")
        if modified is not None:
            if not isinstance(modified, list):
                errors.append(f"{DELTA_FILENAME}: '{resource}.modified' must be a list")
            else:
                for idx, item in enumerate(modified):
                    loc = f"'{resource}.modified[{idx}]'"
                    if not isinstance(item, dict):
                        errors.append(f"{DELTA_FILENAME}: {loc} must be a mapping")
                        continue
                    name = claim(item.get("name"), "modified", loc)
                    unknown = sorted(set(item) - allowed_fields)
                    if unknown:
                        errors.append(
                            f"{DELTA_FILENAME}: {loc} has unknown field(s): "
                            + ", ".join(unknown)
                        )
                    if name:
                        fields = [k for k in item if k != "name"]
                        if not fields:
                            errors.append(
                                f"{DELTA_FILENAME}: {resource} '{name}' modified "
                                "entry has no fields to change"
                            )
                        if name not in existing.get(resource, set()):
                            errors.append(
                                f"{DELTA_FILENAME}: {resource} '{name}' not found "
                                f"in spec/{filename} (cannot modify)"
                            )

        removed = section.get("removed")
        if removed is not None:
            if not isinstance(removed, list):
                errors.append(f"{DELTA_FILENAME}: '{resource}.removed' must be a list")
            else:
                for idx, entry in enumerate(removed):
                    loc = f"'{resource}.removed[{idx}]'"
                    if isinstance(entry, str):
                        name = entry
                    else:
                        errors.append(
                            f"{DELTA_FILENAME}: {loc} must be a name string"
                        )
                        continue
                    name = claim(name, "removed", loc)
                    if name and name not in existing.get(resource, set()):
                        errors.append(
                            f"{DELTA_FILENAME}: {resource} '{name}' not found "
                            f"in spec/{filename} (cannot remove)"
                        )

    return errors


class _IndentDumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def _find_key_line(lines: list[str], key: str) -> int | None:
    pattern = re.compile(rf"^{re.escape(key)}:\s*(?:#.*)?$")
    for i, line in enumerate(lines):
        if pattern.match(line):
            return i
    return None


def _section_bounds(lines: list[str], key: str) -> tuple[int | None, int | None]:
    key_idx = _find_key_line(lines, key)
    if key_idx is None:
        return None, None
    sec_end = len(lines)
    for i in range(key_idx + 1, len(lines)):
        line = lines[i]
        if line and not line[0].isspace() and not line.startswith("#"):
            sec_end = i
            break
    return key_idx, sec_end


def _item_spans(lines: list[str], key: str):
    key_idx, sec_end = _section_bounds(lines, key)
    if key_idx is None:
        return None, None, []
    item_re = re.compile(r"^(\s+)-\s+")
    item_indent = None
    starts: list[int] = []
    for i in range(key_idx + 1, sec_end):
        m = item_re.match(lines[i])
        if not m:
            continue
        indent = len(m.group(1))
        if item_indent is None:
            item_indent = indent
        if indent == item_indent:
            starts.append(i)
    spans = []
    for idx, start in enumerate(starts):
        bound = starts[idx + 1] if idx + 1 < len(starts) else sec_end
        end = bound - 1
        while end > start and (
            not lines[end].strip() or lines[end].lstrip().startswith("#")
        ):
            end -= 1
        spans.append((start, end))
    return key_idx, sec_end, spans


def _parse_item(lines: list[str], start: int, end: int) -> dict:
    block = textwrap.dedent("\n".join(lines[start:end + 1]))
    try:
        data = yaml.safe_load(block)
    except yaml.YAMLError as e:
        raise ChangeError(f"spec YAML: invalid list item: {e}")
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return data[0]
    raise ChangeError("spec YAML: expected a list item mapping")


def _find_item(lines: list[str], key: str, name: str):
    key_idx, sec_end, spans = _item_spans(lines, key)
    if key_idx is None:
        raise ChangeError(f"spec/{key}.yaml: missing top-level '{key}:' section")
    for idx, (start, end) in enumerate(spans):
        item = _parse_item(lines, start, end)
        if item.get("name") == name:
            return key_idx, sec_end, spans, idx, start, end, item
    raise ChangeError(f"spec/{key}.yaml: {key} '{name}' not found")


def _dump_item_lines(item: dict) -> list[str]:
    text = yaml.dump(
        [item], Dumper=_IndentDumper, sort_keys=False, default_flow_style=False
    )
    return text.rstrip("\n").splitlines()


def _add_item(text: str, key: str, item: dict) -> str:
    lines = text.splitlines()
    block = _dump_item_lines(item)
    key_idx, _ = _section_bounds(lines, key)
    if key_idx is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append(f"{key}:")
        lines.extend("  " + line for line in block)
        return "\n".join(lines) + "\n"

    _, _, spans = _item_spans(lines, key)
    if spans:
        last_start, last_end = spans[-1]
        item_indent = len(lines[last_start]) - len(lines[last_start].lstrip())
        insert_at = last_end + 1
        lines[insert_at:insert_at] = [""] + [
            " " * item_indent + line for line in block
        ]
    else:
        lines[key_idx + 1:key_idx + 1] = ["  " + line for line in block]
    return "\n".join(lines) + "\n"


def _modify_item(text: str, key: str, name: str, fields: dict) -> str:
    for field, value in fields.items():
        lines = text.splitlines()
        _, _, _, _, start, end, _ = _find_item(lines, key, name)
        field_indent = None
        for i in range(start + 1, end + 1):
            m = re.match(r"^(\s+)([A-Za-z_][A-Za-z0-9_-]*):(?:\s|$)", lines[i])
            if m:
                field_indent = len(m.group(1))
                break
        if field_indent is None:
            item_indent = len(lines[start]) - len(lines[start].lstrip())
            field_indent = item_indent + 2

        dumped = yaml.dump(
            {field: value}, Dumper=_IndentDumper, sort_keys=False,
            default_flow_style=False,
        ).rstrip("\n")
        rendered = [" " * field_indent + line for line in dumped.splitlines()]

        key_pattern = re.compile(
            rf"^{' ' * field_indent}{re.escape(field)}:(?:\s|$)"
        )
        key_line = None
        for i in range(start + 1, end + 1):
            if key_pattern.match(lines[i]):
                key_line = i
                break

        if key_line is not None:
            stop = key_line + 1
            while stop <= end:
                line = lines[stop]
                if not line.strip():
                    break
                indent = len(line) - len(line.lstrip())
                if indent <= field_indent:
                    break
                stop += 1
            lines[key_line:stop] = rendered
        else:
            lines[end + 1:end + 1] = rendered
        text = "\n".join(lines) + "\n"
    return text


def _remove_item(text: str, key: str, name: str) -> str:
    lines = text.splitlines()
    _, _, _, _, start, end, _ = _find_item(lines, key, name)
    del lines[start:end + 1]
    return "\n".join(lines) + "\n"


def _has_delta_ops(section) -> bool:
    return isinstance(section, dict) and bool(
        section.get("added") or section.get("modified") or section.get("removed")
    )


def _render_resource(resource: str, filename: str, text: str | None,
                     section: dict) -> str:
    if text is None:
        text = f"{resource}:\n"
    for name in section.get("removed") or []:
        text = _remove_item(text, resource, name)
    for item in section.get("modified") or []:
        fields = {k: v for k, v in item.items() if k != "name"}
        text = _modify_item(text, resource, item["name"], fields)
    for item in section.get("added") or []:
        text = _add_item(text, resource, item)
    try:
        parsed = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ChangeError(f"spec/{filename}: delta produced invalid YAML: {e}")
    if not isinstance(parsed, dict) or not isinstance(parsed.get(resource), list):
        raise ChangeError(
            f"spec/{filename}: delta produced an unexpected YAML structure"
        )
    return text


def _render_delta(project_dir: Path, delta: dict,
                  texts: dict[str, str | None]) -> dict[str, str]:
    rendered: dict[str, str] = {}
    for resource, (filename, _) in DELTA_RESOURCES.items():
        section = delta.get(resource)
        if not _has_delta_ops(section):
            continue
        rendered[filename] = _render_resource(
            resource, filename, texts.get(filename), section)
    return rendered


def effective_spec_texts(project_dir: Path) -> dict[str, str | None]:
    """Return spec file texts with active change deltas overlaid in memory.

    Canonical files on disk are not modified. Active deltas are validated
    and applied in sorted change-name order.
    """
    texts: dict[str, str | None] = {}
    for _, (filename, _) in DELTA_RESOURCES.items():
        path = project_dir / "spec" / filename
        texts[filename] = path.read_text() if path.exists() else None
    for change_dir in active_changes(project_dir):
        delta = load_delta(change_dir / DELTA_FILENAME)
        if not delta:
            continue
        errors = validate_delta(delta, _names_from_texts(texts))
        if errors:
            raise ChangeError(
                f"changes/{change_dir.name}: invalid delta.yaml:\n  "
                + "\n  ".join(errors)
            )
        texts.update(_render_delta(project_dir, delta, texts))
    return texts


def apply_delta(project_dir: Path, delta: dict) -> list[str]:
    """Promote a validated delta into spec/*.yaml, preserving comments.

    Returns the list of updated spec file paths (relative to project_dir).
    """
    texts: dict[str, str | None] = {}
    for _, (filename, _) in DELTA_RESOURCES.items():
        path = project_dir / "spec" / filename
        texts[filename] = path.read_text() if path.exists() else None
    rendered = _render_delta(project_dir, delta, texts)
    for filename, text in rendered.items():
        path = project_dir / "spec" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return [f"spec/{filename}" for filename in rendered]


def archive_change(
    project_dir: Path,
    slug: str,
    force: bool = False,
    date: datetime.date | None = None,
) -> tuple[Path, int, list[str]]:
    """Archive an active change, promoting its delta and updating CHANGELOG.

    Returns (destination, incomplete_task_count, promoted_spec_paths).
    """
    err = validate_slug(slug)
    if err:
        raise ChangeError(err)
    src = changes_dir(project_dir) / slug
    if not src.is_dir():
        raise ChangeError(f"Change '{slug}' not found in {changes_dir(project_dir)}")

    done, total = count_tasks(src / TASKS_FILENAME)
    incomplete = total - done
    if incomplete > 0 and not force:
        raise ChangeError(
            f"Change '{slug}' has {incomplete} incomplete task(s). "
            "Complete them or pass --force."
        )

    date = date or datetime.date.today()
    dest_root = archive_dir(project_dir)
    dest = dest_root / f"{date.isoformat()}-{slug}"
    if dest.exists():
        raise ChangeError(f"Archive destination already exists: {dest}")

    delta = load_delta(src / DELTA_FILENAME)
    errors = validate_delta(delta, load_spec_names(project_dir))
    if errors:
        raise ChangeError(
            "Cannot archive: invalid delta.yaml:\n  " + "\n  ".join(errors)
        )

    proposal_path = src / PROPOSAL_FILENAME
    proposal_text = proposal_path.read_text() if proposal_path.exists() else ""
    entry = render_changelog_entry(slug, proposal_text, date)

    promoted = apply_delta(project_dir, delta)
    dest_root.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))
    prepend_changelog_entry(project_dir, entry)
    return dest, incomplete, promoted
