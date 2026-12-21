"""Tests for change folders (c64devk change new/list/show/archive)."""

import datetime
import subprocess
from pathlib import Path

import pytest

from c64devk import changes

CLI = [str(Path(__file__).resolve().parent.parent / "bin" / "c64devk")]


def _run(*argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(CLI + list(argv), capture_output=True, text=True,
                          cwd=str(cwd) if cwd else None)


def _complete_tasks(change_dir: Path) -> None:
    path = change_dir / changes.TASKS_FILENAME
    text = path.read_text().replace("- [ ]", "- [x]")
    path.write_text(text)


def _write_proposal(change_dir: Path, what: str, why: str, verify: str) -> None:
    (change_dir / changes.PROPOSAL_FILENAME).write_text(
        "# Change: demo\n\n"
        "## What\n"
        f"{what}\n\n"
        "## Why\n"
        f"{why}\n\n"
        "## Verification\n"
        f"{verify}\n"
    )


def test_validate_slug_accepts_lowercase_hyphen():
    assert changes.validate_slug("add-dark-mode") is None
    assert changes.validate_slug("fix1") is None


@pytest.mark.parametrize("slug", ["", "Add-Dark", "add_dark", "-add", "add-", "a b"])
def test_validate_slug_rejects_bad_names(slug):
    assert changes.validate_slug(slug) is not None


def test_create_change_scaffolds_files(tmp_path):
    dest = changes.create_change(tmp_path, "add-dark-mode")
    assert dest == tmp_path / "changes" / "add-dark-mode"
    proposal = (dest / "proposal.md").read_text()
    tasks = (dest / "tasks.md").read_text()
    assert "## What" in proposal and "## Why" in proposal
    assert "- [ ]" in tasks
    delta = (dest / "delta.yaml").read_text()
    assert "added:" in delta and "modified:" in delta and "removed:" in delta
    assert changes.active_changes(tmp_path) == [dest]


def test_create_change_rejects_duplicate(tmp_path):
    changes.create_change(tmp_path, "dup")
    with pytest.raises(changes.ChangeError, match="already exists"):
        changes.create_change(tmp_path, "dup")


def test_count_tasks(tmp_path):
    tasks = tmp_path / "tasks.md"
    tasks.write_text("- [x] one\n- [ ] two\n  * [X] three\nnot a task\n")
    assert changes.count_tasks(tasks) == (2, 3)
    assert changes.count_tasks(tmp_path / "missing.md") == (0, 0)


def test_parse_proposal_strips_comments_and_collapses():
    text = (
        "# Change: demo\n\n"
        "## What\n<!-- comment -->\nAdd  a\nfeature.\n\n"
        "## Why\nBecause.\n"
    )
    sections = changes.parse_proposal(text)
    assert sections["what"] == "Add a feature."
    assert sections["why"] == "Because."
    assert "verification" not in sections


def test_archive_requires_completed_tasks(tmp_path):
    dest = changes.create_change(tmp_path, "demo")
    with pytest.raises(changes.ChangeError, match="incomplete task"):
        changes.archive_change(tmp_path, "demo")
    assert dest.exists()
    assert not (tmp_path / "CHANGELOG.md").exists()


def test_archive_force_moves_and_reports_incomplete(tmp_path):
    dest = changes.create_change(tmp_path, "demo")
    archived, incomplete, promoted = changes.archive_change(
        tmp_path, "demo", force=True, date=datetime.date(2026, 12, 21))
    assert incomplete == 3
    assert promoted == []
    assert not dest.exists()
    assert archived == tmp_path / "changes" / "archive" / "2026-12-21-demo"
    assert archived.is_dir()
    assert changes.active_changes(tmp_path) == []
    assert changes.archived_changes(tmp_path) == [archived]


def test_archive_prepends_changelog_entry(tmp_path):
    dest = changes.create_change(tmp_path, "demo")
    _write_proposal(dest, "Add dark mode.", "Users want it.", "c64devk test passes.")
    _complete_tasks(dest)
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n---\n\n"
        "## 2026-01-01 · old-change\n\n"
        "- **What:** old.\n"
    )
    changes.archive_change(tmp_path, "demo", date=datetime.date(2026, 12, 21))
    text = (tmp_path / "CHANGELOG.md").read_text()
    assert text.index("## 2026-12-21 · demo") < text.index("## 2026-01-01 · old-change")
    assert "- **What:** Add dark mode." in text
    assert "- **Why:** Users want it." in text
    assert "- **Verification:** c64devk test passes." in text
    assert "- **Commits:** (this change set)" in text
    # Existing header and old entry are preserved.
    assert text.startswith("# Changelog\n\n---\n\n")
    assert "## 2026-01-01 · old-change" in text


def test_archive_creates_changelog_when_missing(tmp_path):
    dest = changes.create_change(tmp_path, "demo")
    _complete_tasks(dest)
    changes.archive_change(tmp_path, "demo", date=datetime.date(2026, 12, 21))
    text = (tmp_path / "CHANGELOG.md").read_text()
    assert text.startswith("# Changelog")
    assert "## 2026-12-21 · demo" in text
    assert "(not specified)" in text


def test_archive_rejects_missing_change(tmp_path):
    with pytest.raises(changes.ChangeError, match="not found"):
        changes.archive_change(tmp_path, "nope")


def test_archive_rejects_duplicate_destination(tmp_path):
    dest = changes.create_change(tmp_path, "demo")
    _complete_tasks(dest)
    changes.archive_change(tmp_path, "demo", date=datetime.date(2026, 12, 21))
    dest2 = changes.create_change(tmp_path, "demo")
    _complete_tasks(dest2)
    with pytest.raises(changes.ChangeError, match="already exists"):
        changes.archive_change(tmp_path, "demo", date=datetime.date(2026, 12, 21))


def test_cli_change_lifecycle(tmp_path):
    out = _run("change", "new", "add-dark-mode", cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    assert (tmp_path / "changes" / "add-dark-mode" / "proposal.md").exists()

    out = _run("change", "list", cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    assert "add-dark-mode" in out.stdout
    assert "0/3 tasks" in out.stdout

    out = _run("change", "show", "add-dark-mode", cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    assert "=== proposal.md ===" in out.stdout
    assert "=== tasks.md ===" in out.stdout

    change_dir = tmp_path / "changes" / "add-dark-mode"
    _complete_tasks(change_dir)
    out = _run("change", "list", cwd=tmp_path)
    assert "3/3 tasks" in out.stdout

    out = _run("change", "archive", "add-dark-mode", cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    assert "Archived 'add-dark-mode'" in out.stdout
    assert "Updated CHANGELOG.md" in out.stdout
    assert not change_dir.exists()
    archives = list((tmp_path / "changes" / "archive").iterdir())
    assert len(archives) == 1
    assert archives[0].name.endswith("-add-dark-mode")
    assert "· add-dark-mode" in (tmp_path / "CHANGELOG.md").read_text()

    out = _run("change", "list", cwd=tmp_path)
    assert "No active changes (1 archived)." in out.stdout


def test_cli_change_archive_blocks_incomplete(tmp_path):
    _run("change", "new", "demo", cwd=tmp_path)
    out = _run("change", "archive", "demo", cwd=tmp_path)
    assert out.returncode == 1
    assert "incomplete task" in out.stderr
    assert (tmp_path / "changes" / "demo").is_dir()


def test_cli_change_new_rejects_invalid(tmp_path):
    out = _run("change", "new", "Bad_Name", cwd=tmp_path)
    assert out.returncode == 1
    assert "Invalid change name" in out.stderr


def test_cli_new_project_scaffolds_changes(tmp_path):
    out = _run("new", "mygame", "--dir", str(tmp_path))
    assert out.returncode == 0, out.stderr
    project = tmp_path / "mygame"
    assert (project / "changes").is_dir()
    assert (project / "CHANGELOG.md").exists()
    assert (project / "spec" / "requirements.yaml").exists()
    out = _run("change", "new", "first-feature", cwd=project)
    assert out.returncode == 0, out.stderr


# ---------------------------------------------------------------------------
# Delta specs
# ---------------------------------------------------------------------------


def _write_spec(project_dir: Path, sprites: str, behaviors: str) -> None:
    spec_dir = project_dir / "spec"
    spec_dir.mkdir(parents=True, exist_ok=True)
    (spec_dir / "sprites.yaml").write_text(sprites)
    (spec_dir / "behaviors.yaml").write_text(behaviors)


SPRITES_YAML = """# Sprite header comment
# keep me

sprites:
  - name: player
    index: 0
    x: 160
    y: 120
    color: 7               # yellow

  - name: enemy
    index: 1
    x: 100
    y: 80
    color: 2
"""

BEHAVIORS_YAML = """# Behaviour doc banner
# keep me too

behaviors:
  - name: move_player
    type: on_frame
    actions:
      - update_sprite: player

  - name: hud
    type: on_frame
    actions:
      - display_text: {text: "score:", row: 0, col: 0, color: 1}


# Trailing documentation banner
"""


def test_validate_delta_accepts_valid_delta(tmp_path):
    _write_spec(tmp_path, SPRITES_YAML, BEHAVIORS_YAML)
    delta = {
        "sprites": {
            "added": [{"name": "powerup", "index": 2, "x": 200, "y": 50}],
            "modified": [{"name": "player", "color": 3}],
            "removed": ["enemy"],
        },
        "behaviors": {
            "modified": [{"name": "move_player", "every": 2}],
        },
    }
    assert changes.validate_delta(delta, changes.load_spec_names(tmp_path)) == []


def test_validate_delta_reports_structure_and_reference_errors(tmp_path):
    _write_spec(tmp_path, SPRITES_YAML, BEHAVIORS_YAML)
    delta = {
        "unknown": {},
        "sprites": {
            "bogus": [],
            "added": [
                {"name": "enemy", "index": 2},
                {"name": "newbie", "wat": 1},
                {"index": 3},
            ],
            "modified": [
                {"name": "missing", "color": 1},
                {"name": "player"},
                {"name": "player", "nope": 1},
            ],
            "removed": ["ghost"],
        },
        "behaviors": {
            "added": "not-a-list",
            "removed": [42],
            "modified": [{"name": "hud", "every": 5}],
        },
    }
    errors = changes.validate_delta(delta, changes.load_spec_names(tmp_path))
    joined = "\n".join(errors)
    assert "unknown section 'unknown'" in joined
    assert "unknown operation" in joined
    assert "already exists" in joined
    assert "unknown field(s): wat" in joined
    assert "needs a non-empty string 'name'" in joined
    assert "cannot modify" in joined
    assert "has no fields to change" in joined
    assert "unknown field(s): nope" in joined
    assert "cannot remove" in joined
    assert "must be a list" in joined
    assert "must be a name string" in joined


def test_validate_delta_duplicate_and_conflicting_names(tmp_path):
    _write_spec(tmp_path, SPRITES_YAML, BEHAVIORS_YAML)
    delta = {
        "sprites": {
            "added": [{"name": "dup"}, {"name": "dup"}],
            "modified": [{"name": "player", "color": 1}],
            "removed": ["player"],
        }
    }
    errors = changes.validate_delta(delta, changes.load_spec_names(tmp_path))
    joined = "\n".join(errors)
    assert "duplicate sprites 'dup' in added" in joined
    assert "appears in both modified and removed" in joined


def test_archive_promotes_delta_and_preserves_comments(tmp_path):
    _write_spec(tmp_path, SPRITES_YAML, BEHAVIORS_YAML)
    dest = changes.create_change(tmp_path, "delta-demo")
    (dest / "delta.yaml").write_text(
        "sprites:\n"
        "  added:\n"
        "    - name: powerup\n"
        "      index: 2\n"
        "      x: 210\n"
        "      y: 30\n"
        "      color: 5\n"
        "  modified:\n"
        "    - name: player\n"
        "      x: 180\n"
        "      color: 3\n"
        "  removed:\n"
        "    - enemy\n"
        "behaviors:\n"
        "  added:\n"
        "    - name: spawn_powerup\n"
        "      type: on_timer\n"
        "      every: 240\n"
        "      actions:\n"
        "        - enable_sprite: powerup\n"
        "  modified:\n"
        "    - name: move_player\n"
        "      every: 2\n"
        "  removed:\n"
        "    - hud\n"
    )
    _complete_tasks(dest)
    archived, incomplete, promoted = changes.archive_change(
        tmp_path, "delta-demo", date=datetime.date(2026, 12, 21))
    assert incomplete == 0
    assert promoted == ["spec/sprites.yaml", "spec/behaviors.yaml"]

    sprites_text = (tmp_path / "spec" / "sprites.yaml").read_text()
    behaviors_text = (tmp_path / "spec" / "behaviors.yaml").read_text()
    assert "# Sprite header comment" in sprites_text
    assert "# keep me" in sprites_text
    assert "# Behaviour doc banner" in behaviors_text
    assert "# keep me too" in behaviors_text
    assert "# Trailing documentation banner" in behaviors_text

    import yaml
    sprites = yaml.safe_load(sprites_text)["sprites"]
    assert [s["name"] for s in sprites] == ["player", "powerup"]
    player = sprites[0]
    assert player["x"] == 180 and player["color"] == 3 and player["y"] == 120
    powerup = sprites[1]
    assert powerup == {
        "name": "powerup", "index": 2, "x": 210, "y": 30, "color": 5,
    }

    behaviors = yaml.safe_load(behaviors_text)["behaviors"]
    assert [b["name"] for b in behaviors] == ["move_player", "spawn_powerup"]
    assert behaviors[0]["every"] == 2
    assert behaviors[0]["type"] == "on_frame"
    assert behaviors[0]["actions"] == [{"update_sprite": "player"}]
    assert behaviors[1]["actions"] == [{"enable_sprite": "powerup"}]


def test_archive_rejects_invalid_delta_without_changes(tmp_path):
    _write_spec(tmp_path, SPRITES_YAML, BEHAVIORS_YAML)
    dest = changes.create_change(tmp_path, "bad-delta")
    (dest / "delta.yaml").write_text(
        "sprites:\n  modified:\n    - name: missing\n      color: 1\n"
    )
    _complete_tasks(dest)
    before_sprites = (tmp_path / "spec" / "sprites.yaml").read_text()
    with pytest.raises(changes.ChangeError, match="invalid delta.yaml"):
        changes.archive_change(tmp_path, "bad-delta")
    assert dest.is_dir()
    assert (tmp_path / "spec" / "sprites.yaml").read_text() == before_sprites
    assert not (tmp_path / "CHANGELOG.md").exists()


def test_delta_add_creates_missing_spec_section(tmp_path):
    dest = changes.create_change(tmp_path, "new-spec")
    (dest / "delta.yaml").write_text(
        "sprites:\n  added:\n    - name: solo\n      index: 0\n"
    )
    _complete_tasks(dest)
    _, _, promoted = changes.archive_change(
        tmp_path, "new-spec", date=datetime.date(2026, 12, 21))
    assert promoted == ["spec/sprites.yaml"]
    import yaml
    data = yaml.safe_load((tmp_path / "spec" / "sprites.yaml").read_text())
    assert data == {"sprites": [{"name": "solo", "index": 0}]}


def test_cli_check_validates_active_delta(tmp_path):
    _write_spec(tmp_path, SPRITES_YAML, BEHAVIORS_YAML)
    (tmp_path / "c64devk.yaml").write_text(
        "project:\n  name: DeltaCheck\n  output: delta.prg\n"
    )
    _run("change", "new", "good", cwd=tmp_path)
    good_delta = tmp_path / "changes" / "good" / "delta.yaml"
    good_delta.write_text(
        SPRITES_YAML and "sprites:\n  modified:\n    - name: player\n      color: 3\n"
    )
    out = _run("check", "-p", str(tmp_path))
    assert out.returncode == 0, out.stdout + out.stderr

    good_delta.write_text(
        "sprites:\n  modified:\n    - name: missing\n      color: 3\n"
    )
    out = _run("check", "-p", str(tmp_path))
    assert out.returncode == 1
    assert "changes/good" in out.stdout
    assert "cannot modify" in out.stdout


def test_cli_archive_promotes_delta(tmp_path):
    _write_spec(tmp_path, SPRITES_YAML, BEHAVIORS_YAML)
    _run("change", "new", "promo", cwd=tmp_path)
    change_dir = tmp_path / "changes" / "promo"
    (change_dir / "delta.yaml").write_text(
        "sprites:\n  modified:\n    - name: player\n      color: 3\n"
    )
    _complete_tasks(change_dir)
    out = _run("change", "archive", "promo", cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    assert "Promoted delta into: spec/sprites.yaml" in out.stdout
    assert "color: 3" in (tmp_path / "spec" / "sprites.yaml").read_text()


def test_build_spec_overlays_active_delta_without_touching_disk(tmp_path):
    from c64devk.spec_parser import ProjectSpec

    _write_spec(tmp_path, SPRITES_YAML, BEHAVIORS_YAML)
    dest = changes.create_change(tmp_path, "live-delta")
    (dest / "delta.yaml").write_text(
        "sprites:\n"
        "  modified:\n"
        "    - name: player\n"
        "      x: 180\n"
        "  added:\n"
        "    - name: powerup\n"
        "      index: 2\n"
        "      x: 210\n"
        "      y: 30\n"
        "behaviors:\n"
        "  modified:\n"
        "    - name: hud\n"
        "      every: 5\n"
    )
    canonical_sprites = (tmp_path / "spec" / "sprites.yaml").read_text()
    canonical_behaviors = (tmp_path / "spec" / "behaviors.yaml").read_text()

    spec = ProjectSpec.from_dir(tmp_path)
    assert [s.name for s in spec.sprites] == ["player", "enemy", "powerup"]
    assert spec.sprites[0].x == 180
    assert spec.behaviors[1].name == "hud"
    assert spec.behaviors[1].timer_every == 5
    assert (tmp_path / "spec" / "sprites.yaml").read_text() == canonical_sprites
    assert (tmp_path / "spec" / "behaviors.yaml").read_text() == canonical_behaviors

    _complete_tasks(dest)
    changes.archive_change(tmp_path, "live-delta", date=datetime.date(2026, 12, 21))
    archived_spec = ProjectSpec.from_dir(tmp_path)
    assert [s.name for s in archived_spec.sprites] == ["player", "enemy", "powerup"]
    assert archived_spec.sprites[0].x == 180
    assert archived_spec.behaviors[1].timer_every == 5
