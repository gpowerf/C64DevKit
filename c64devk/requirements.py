"""Requirements registry and test traceability validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


class RequirementError(ValueError):
    """Raised when spec/requirements.yaml is malformed."""


@dataclass
class Scenario:
    id: str
    text: str = ""


@dataclass
class Requirement:
    id: str
    text: str = ""
    scenarios: list[Scenario] = field(default_factory=list)


def ref_list(value) -> list[str]:
    """Normalize a requirement/scenario/covers value to a list of IDs."""
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    if isinstance(value, (list, tuple)):
        result = []
        for item in value:
            if item is None:
                continue
            text = str(item).strip()
            if text:
                result.append(text)
        return result
    return [str(value).strip()]


def load_requirements(path: Path) -> list[Requirement]:
    """Load and validate spec/requirements.yaml (returns [] if absent)."""
    if not path.exists():
        return []
    try:
        data = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise RequirementError(f"requirements.yaml: invalid YAML: {e}")
    if data is None:
        return []
    if not isinstance(data, dict):
        raise RequirementError("requirements.yaml: expected a mapping at top level")
    raw = data.get("requirements")
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise RequirementError("requirements.yaml: 'requirements' must be a list")

    errors: list[str] = []
    seen: dict[str, str] = {}
    requirements: list[Requirement] = []

    for i, item in enumerate(raw):
        loc = f"requirements.yaml: requirements[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{loc} must be a mapping")
            continue
        rid = item.get("id")
        if not isinstance(rid, str) or not rid.strip():
            errors.append(f"{loc} needs a non-empty string 'id'")
            continue
        rid = rid.strip()
        if rid in seen:
            errors.append(f"requirements.yaml: duplicate id '{rid}'")
        seen[rid] = "requirement"
        text = item.get("text", "")
        if text is None:
            text = ""
        if not isinstance(text, str):
            errors.append(f"{loc} ({rid}): 'text' must be a string")
            text = str(text)

        raw_scenarios = item.get("scenarios")
        scenarios: list[Scenario] = []
        if raw_scenarios is not None:
            if not isinstance(raw_scenarios, list):
                errors.append(f"{loc} ({rid}): 'scenarios' must be a list")
            else:
                for j, sc in enumerate(raw_scenarios):
                    sloc = f"requirements.yaml: {rid}.scenarios[{j}]"
                    if not isinstance(sc, dict):
                        errors.append(f"{sloc} must be a mapping")
                        continue
                    sid = sc.get("id")
                    if not isinstance(sid, str) or not sid.strip():
                        errors.append(f"{sloc} needs a non-empty string 'id'")
                        continue
                    sid = sid.strip()
                    if sid in seen:
                        errors.append(
                            f"requirements.yaml: duplicate id '{sid}' "
                            f"(already used by {seen[sid]})"
                        )
                    seen[sid] = f"scenario of {rid}"
                    stext = sc.get("text", "")
                    if stext is None:
                        stext = ""
                    if not isinstance(stext, str):
                        errors.append(f"{sloc} ({sid}): 'text' must be a string")
                        stext = str(stext)
                    scenarios.append(Scenario(sid, stext))
        requirements.append(Requirement(rid, text, scenarios))

    if errors:
        raise RequirementError("\n".join(errors))
    return requirements


def validate_links(
    requirements: list[Requirement],
    tests_path: Path,
) -> tuple[list[str], list[str]]:
    """Validate test links against the requirements registry.

    Returns (errors, warnings). Errors cover malformed tests.yaml and unknown
    requirement/scenario references. Warnings cover uncovered requirements
    and scenarios.
    """
    errors: list[str] = []
    warnings: list[str] = []

    raw_tests: list = []
    if tests_path.exists():
        try:
            data = yaml.safe_load(tests_path.read_text()) or {}
        except yaml.YAMLError as e:
            return ([f"tests.yaml: invalid YAML: {e}"], [])
        if not isinstance(data, dict):
            return (["tests.yaml: expected a mapping at top level"], [])
        raw_tests = data.get("tests") or []
        if not isinstance(raw_tests, list):
            return (["tests.yaml: 'tests' must be a list"], [])

    req_map = {r.id: r for r in requirements}
    scen_map: dict[str, Scenario] = {}
    for req in requirements:
        for sc in req.scenarios:
            scen_map[sc.id] = sc

    covered_reqs: set[str] = set()
    covered_scens: set[str] = set()
    linked_any = False

    for test in raw_tests:
        if not isinstance(test, dict):
            continue
        name = test.get("name", "unnamed")
        req_refs = ref_list(test.get("requirement", test.get("requirements")))
        scen_refs = ref_list(test.get("scenario", test.get("scenarios")))
        covers = ref_list(test.get("covers"))

        for rid in req_refs:
            linked_any = True
            if rid not in req_map:
                errors.append(
                    f"tests.yaml: test '{name}' references unknown requirement '{rid}'"
                )
            else:
                covered_reqs.add(rid)
        for sid in scen_refs:
            linked_any = True
            if sid not in scen_map:
                errors.append(
                    f"tests.yaml: test '{name}' references unknown scenario '{sid}'"
                )
            else:
                covered_scens.add(sid)
        for ref in covers:
            linked_any = True
            if ref in req_map:
                covered_reqs.add(ref)
            elif ref in scen_map:
                covered_scens.add(ref)
            else:
                errors.append(
                    f"tests.yaml: test '{name}' references unknown "
                    f"requirement/scenario '{ref}'"
                )

    if linked_any and not requirements:
        errors.append(
            "spec/requirements.yaml is missing or empty but spec/tests.yaml "
            "links requirement/scenario IDs"
        )

    for req in requirements:
        covered_scenarios = [
            sc for sc in req.scenarios if sc.id in covered_scens
        ]
        direct = req.id in covered_reqs
        if not direct and not covered_scenarios:
            warnings.append(f"requirement '{req.id}' has no linked test")
        else:
            for sc in req.scenarios:
                if sc.id not in covered_scens:
                    warnings.append(
                        f"scenario '{sc.id}' ({req.id}) has no linked test"
                    )

    return errors, warnings
