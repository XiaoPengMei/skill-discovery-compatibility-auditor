from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


FAMILY_LABELS = {
    "claude_command": ".claude/commands/<name>.md",
    "claude_skill": ".claude/skills/<name>/SKILL.md",
    "agent_skill": ".agents/skills/<name>/SKILL.md",
    "agents_instructions": "AGENTS.md / AGENTS.override.md",
}


class AuditError(RuntimeError):
    pass


@dataclass(slots=True)
class Issue:
    code: str
    severity: str
    message: str
    suggestion: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "suggestion": self.suggestion,
        }


@dataclass(slots=True)
class ReportItem:
    path: str
    kind: str
    scope: str
    discovery_status: str
    effective_identity: str
    notable_metadata: dict[str, object] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)
    compatibility_notes: list[str] = field(default_factory=list)

    def is_loadable(self) -> bool:
        return self.discovery_status == "loads"

    def is_flagged(self) -> bool:
        return any(issue.severity in {"warning", "error"} for issue in self.issues)

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "kind": self.kind,
            "scope": self.scope,
            "discoveryStatus": self.discovery_status,
            "effectiveIdentity": self.effective_identity,
            "notableMetadata": self.notable_metadata,
            "issues": [issue.to_dict() for issue in self.issues],
            "compatibilityNotes": self.compatibility_notes,
        }


@dataclass(slots=True)
class FamilySummary:
    family: str
    total: int
    loads: int
    blocked: int
    flagged: int

    def to_dict(self) -> dict[str, object]:
        return {
            "family": self.family,
            "total": self.total,
            "loads": self.loads,
            "blocked": self.blocked,
            "flagged": self.flagged,
        }


@dataclass(slots=True)
class AuditReport:
    target_path: str
    ok: bool
    items: list[ReportItem]
    family_matrix: list[FamilySummary]

    def to_dict(self) -> dict[str, object]:
        return {
            "targetPath": self.target_path,
            "ok": self.ok,
            "familyMatrix": [family.to_dict() for family in self.family_matrix],
            "items": [item.to_dict() for item in self.items],
        }


def audit_path(target: str | Path) -> AuditReport:
    root = Path(target).expanduser().resolve()
    if not root.exists():
        raise AuditError(f"target path does not exist: {target}")
    if not root.is_dir():
        raise AuditError(f"target path is not a directory: {target}")

    claude_skill_items = _discover_skill_tree(root, ".claude/skills", "claude_skill")
    native_claude_skill_names = {
        item.effective_identity
        for item in claude_skill_items
        if item.kind == "claude_skill" and item.discovery_status == "loads"
    }

    items = [
        *_discover_commands(root),
        *claude_skill_items,
        *_discover_skill_tree(root, ".agents/skills", "agent_skill", native_claude_skill_names),
        *_discover_agents_files(root),
    ]
    items.sort(key=lambda item: (item.kind, item.path))

    ok = not any(item.is_flagged() for item in items)
    family_matrix = _build_family_matrix(items)
    return AuditReport(target_path=root.as_posix(), ok=ok, items=items, family_matrix=family_matrix)


def render_human_report(report: AuditReport) -> str:
    lines = [
        (
            f"PASS skill discovery compatibility audit for {report.target_path}"
            if report.ok
            else f"FAIL skill discovery compatibility audit for {report.target_path}"
        ),
        "",
        "Family matrix",
    ]

    for family in report.family_matrix:
        lines.append(
            f"- {family.family}: total={family.total} loads={family.loads} blocked={family.blocked} flagged={family.flagged}"
        )

    lines.extend(["", "Entries"])
    if not report.items:
        lines.append("* No supported discovery-family files were found.")
        return "\n".join(lines)

    for item in report.items:
        lines.append(f"* {item.path}")
        lines.append(f"  kind: {item.kind}")
        lines.append(f"  scope: {item.scope}")
        lines.append(f"  discovery: {item.discovery_status}")
        lines.append(f"  identity: {item.effective_identity}")
        if item.notable_metadata:
            lines.append(f"  metadata: {_render_metadata(item.notable_metadata)}")
        if item.compatibility_notes:
            lines.append("  notes:")
            for note in item.compatibility_notes:
                lines.append(f"    - {note}")
        if item.issues:
            lines.append("  issues:")
            for issue in item.issues:
                detail = f"    - [{issue.severity}] {issue.code}: {issue.message}"
                if issue.suggestion:
                    detail += f" Fix: {issue.suggestion}"
                lines.append(detail)

    return "\n".join(lines)


def _discover_commands(root: Path) -> list[ReportItem]:
    command_root = root / ".claude" / "commands"
    if not command_root.exists() or not command_root.is_dir():
        return []

    items: list[ReportItem] = []
    for path in sorted(command_root.iterdir(), key=lambda candidate: candidate.name):
        if not path.is_file() or path.suffix.lower() != ".md":
            continue
        title, description = _read_doc_metadata(path)
        issues = _description_issues(description, "command")
        items.append(
            ReportItem(
                path=_rel(root, path),
                kind="claude_command",
                scope="repo-scoped command discovery",
                discovery_status="loads",
                effective_identity=path.stem,
                notable_metadata={
                    "title": title or path.stem,
                    "description": description,
                    "family": FAMILY_LABELS["claude_command"],
                },
                issues=issues,
                compatibility_notes=["Should load natively as a Claude command."],
            )
        )
    return items


def _discover_skill_tree(
    root: Path,
    relative_root: str,
    kind: str,
    native_claude_skill_names: set[str] | None = None,
) -> list[ReportItem]:
    skill_root = root / Path(relative_root)
    if not skill_root.exists() or not skill_root.is_dir():
        return []

    items: list[ReportItem] = []
    for candidate in sorted(skill_root.iterdir(), key=lambda entry: entry.name):
        if candidate.is_file():
            if candidate.suffix.lower() == ".md":
                items.append(
                    ReportItem(
                        path=_rel(root, candidate),
                        kind=kind,
                        scope=_skill_scope(kind),
                        discovery_status="blocked",
                        effective_identity=candidate.stem,
                        notable_metadata={"family": FAMILY_LABELS[kind]},
                        issues=[
                            Issue(
                                code="wrong_file_shape",
                                severity="error",
                                message=(
                                    f"{FAMILY_LABELS[kind]} requires a directory named after the skill with an exact SKILL.md file."
                                ),
                                suggestion=f"Move this doc to `{candidate.stem}/SKILL.md` under `{relative_root}`.",
                            )
                        ],
                        compatibility_notes=[_native_note(kind)],
                    )
                )
            continue

        if not candidate.is_dir():
            continue

        child_files = [path for path in candidate.iterdir() if path.is_file()]
        exact_skill = next((path for path in child_files if path.name == "SKILL.md"), None)
        case_variants = [path for path in child_files if path.name.lower() == "skill.md" and path.name != "SKILL.md"]
        if exact_skill is not None:
            title, description = _read_doc_metadata(exact_skill)
            issues = _description_issues(description, "skill")
            notes = [_native_note(kind)]
            if kind == "agent_skill":
                if native_claude_skill_names and candidate.name in native_claude_skill_names:
                    notes.append("A matching native `.claude/skills` projection exists for Claude Code discovery.")
                else:
                    issues.append(
                        Issue(
                            code="missing_claude_projection",
                            severity="warning",
                            message="Portable `.agents/skills` content is present without a matching native `.claude/skills` projection.",
                            suggestion=f"Add `.claude/skills/{candidate.name}/SKILL.md` if Claude Code should load this skill natively.",
                        )
                    )
                    notes.append("Portable source is present, but Claude Code will not discover it as a native skill until projected.")
            items.append(
                ReportItem(
                    path=_rel(root, exact_skill),
                    kind=kind,
                    scope=_skill_scope(kind),
                    discovery_status="loads",
                    effective_identity=candidate.name,
                    notable_metadata={
                        "title": title or candidate.name,
                        "description": description,
                        "family": FAMILY_LABELS[kind],
                    },
                    issues=issues,
                    compatibility_notes=notes,
                )
            )
            continue

        if case_variants:
            wrong_case_path = case_variants[0]
            items.append(
                ReportItem(
                    path=_rel(root, wrong_case_path),
                    kind=kind,
                    scope=_skill_scope(kind),
                    discovery_status="blocked",
                    effective_identity=candidate.name,
                    notable_metadata={"family": FAMILY_LABELS[kind]},
                    issues=[
                        Issue(
                            code="wrong_skill_casing",
                            severity="error",
                            message="Skill discovery expects the filename to be exactly `SKILL.md`.",
                            suggestion=f"Rename `{wrong_case_path.name}` to `SKILL.md`.",
                        )
                    ],
                    compatibility_notes=[_native_note(kind)],
                )
            )
            continue

        items.append(
            ReportItem(
                path=_rel(root, candidate),
                kind=kind,
                scope=_skill_scope(kind),
                discovery_status="blocked",
                effective_identity=candidate.name,
                notable_metadata={"family": FAMILY_LABELS[kind]},
                issues=[
                    Issue(
                        code="wrong_file_shape",
                        severity="error",
                        message="Skill directory is missing the exact `SKILL.md` document required by this discovery family.",
                        suggestion=f"Add `{_rel(root, candidate / 'SKILL.md')}`.",
                    )
                ],
                compatibility_notes=[_native_note(kind)],
            )
        )
    return items


def _discover_agents_files(root: Path) -> list[ReportItem]:
    candidates = sorted(
        [path for path in root.rglob("AGENTS.md")] + [path for path in root.rglob("AGENTS.override.md")],
        key=lambda path: (len(path.relative_to(root).parts), path.as_posix()),
    )
    if not candidates:
        return []

    directory_map: dict[Path, list[Path]] = {}
    for candidate in candidates:
        directory_map.setdefault(candidate.parent, []).append(candidate)

    items: list[ReportItem] = []
    for candidate in candidates:
        ancestor_paths = [
            path
            for parent, paths in directory_map.items()
            if parent in candidate.parent.parents and parent != candidate.parent
            for path in paths
        ]
        same_directory_peers = [peer for peer in directory_map[candidate.parent] if peer != candidate]

        issues: list[Issue] = []
        notes = [
            (
                f"Should load as directory-scoped instructions for `{_scope_target(root, candidate.parent)}`."
                if candidate.name == "AGENTS.md"
                else f"Should load as override instructions for `{_scope_target(root, candidate.parent)}`."
            )
        ]

        if ancestor_paths or same_directory_peers:
            stack = [_rel(root, path) for path in sorted({*ancestor_paths, *same_directory_peers}, key=lambda path: path.as_posix())]
            issues.append(
                Issue(
                    code="nested_agents_layering",
                    severity="warning",
                    message="This instruction file participates in a layered AGENTS stack, which can change effective guidance by directory.",
                    suggestion="Flatten or document the intended AGENTS layering if you need one consistent instruction surface.",
                )
            )
            notes.append(f"Layered with: {', '.join(stack)}")

        items.append(
            ReportItem(
                path=_rel(root, candidate),
                kind="agents_instructions",
                scope=f"directory-scoped instructions for `{_scope_target(root, candidate.parent)}`",
                discovery_status="loads",
                effective_identity=candidate.name,
                notable_metadata={
                    "directory": _scope_target(root, candidate.parent),
                    "layerDepth": len(candidate.parent.relative_to(root).parts),
                    "family": FAMILY_LABELS["agents_instructions"],
                },
                issues=issues,
                compatibility_notes=notes,
            )
        )
    return items


def _build_family_matrix(items: list[ReportItem]) -> list[FamilySummary]:
    matrix: list[FamilySummary] = []
    for kind in ("claude_command", "claude_skill", "agent_skill", "agents_instructions"):
        family_items = [item for item in items if item.kind == kind]
        matrix.append(
            FamilySummary(
                family=FAMILY_LABELS[kind],
                total=len(family_items),
                loads=sum(item.is_loadable() for item in family_items),
                blocked=sum(not item.is_loadable() for item in family_items),
                flagged=sum(item.is_flagged() for item in family_items),
            )
        )
    return matrix


def _render_metadata(metadata: dict[str, object]) -> str:
    ordered = [f"{key}={value!r}" for key, value in sorted(metadata.items()) if value not in (None, "")]
    return ", ".join(ordered) if ordered else "none"


def _read_doc_metadata(path: Path) -> tuple[str | None, str | None]:
    text = path.read_text(encoding="utf-8")
    title: str | None = None
    description: str | None = None
    in_code_block = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block or not line:
            continue
        if title is None and line.startswith("# "):
            title = line[2:].strip() or None
            continue
        if line.startswith("#"):
            continue
        description = line
        break
    return title, description


def _description_issues(description: str | None, doc_kind: str) -> list[Issue]:
    if description is None:
        return [
            Issue(
                code="missing_description",
                severity="warning",
                message=f"The {doc_kind} document does not include a meaningful description near the top.",
                suggestion="Add a one-line description below the heading describing what should load and why.",
            )
        ]
    words = [word for word in description.split() if word]
    if len(words) < 4 or len(description) < 24:
        return [
            Issue(
                code="weak_description",
                severity="warning",
                message=f"The {doc_kind} description is present but too weak to explain discovery intent clearly.",
                suggestion="Expand the opening description into one specific sentence about the command or skill purpose.",
            )
        ]
    return []


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _scope_target(root: Path, directory: Path) -> str:
    if directory == root:
        return "."
    return directory.relative_to(root).as_posix()


def _skill_scope(kind: str) -> str:
    if kind == "claude_skill":
        return "repo-scoped Claude skill discovery"
    return "portable repo-scoped agent skill discovery"


def _native_note(kind: str) -> str:
    if kind == "claude_skill":
        return "Should load natively as a Claude skill when the directory shape is exact."
    return "Should load as a portable agent skill source when the directory shape is exact."
