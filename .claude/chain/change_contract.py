"""Native OpenSpec reader. NW-1/2/6: logical fields, never a generated SDD file."""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

import admission

INT_FIELDS = (
    "Цель",
    "Ограничения",
    "Критерии успеха",
    "Критерии отмены",
    "Ожидаемый бизнес-эффект",
)
SDD_FILES = {
    "proposal.md": ("Problem", "Outcome", "Constraints", "Owner"),
    "design.md": ("Architecture", "Rollback", "Entity inventory"),
    "tasks.md": ("Autonomy Level", "Stop-conditions", "Evidence"),
}
META = ("Version", "Review Date", "Examples", "Machine Readability", "Cross References")


def digest(value):
    if not isinstance(value, bytes):
        value = json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    return hashlib.sha256(value).hexdigest()


def safe_file(path, root, *, directory=False, missing=False):
    """Check each lexical component before dereferencing symlinks."""
    path = Path(path)
    root = Path(root).absolute()
    if not path.is_absolute():
        path = root / path
    if any(p in (".", "..") for p in path.parts) or not path.is_relative_to(root):
        raise ValueError(f"path outside root: {path}")
    current = root
    if root.is_symlink():
        raise ValueError(f"symlink root: {root}")
    for part in path.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"symlink input: {current}")
    if missing and not path.exists():
        return path
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f"not an ordinary input: {path}")
    return path


def sections(text):
    original = text.splitlines()
    # Keep offsets in the original for fences and multiline comments.
    masked = re.sub(
        r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S
    )
    visible = admission.text_lines(masked)
    starts = [
        (i, m.group(1))
        for i, l in enumerate(visible)
        if (m := admission.SECTION.match(l))
    ]
    result = {}
    for n, (i, name) in enumerate(starts):
        if name in result:
            raise ValueError(f"duplicate field: {name}")
        end = starts[n + 1][0] if n + 1 < len(starts) else len(original)
        result[name] = "\n".join(original[i + 1 : end]).strip()
    return result


def filled(value, name):
    visible = "\n".join(admission.text_lines(value)).strip()
    if not visible or re.fullmatch(
        r"(TODO|TBD|[-—]|<[^>]*>|\{\{.*\}\})\.?", visible, re.I
    ):
        raise ValueError(f"empty or placeholder field: {name}")
    return value


def task_projection(text):
    lines = text.splitlines(keepends=True)
    visible = admission.text_lines(text)
    part = ""
    out = []
    for i, line in enumerate(lines):
        m = admission.SECTION.match(visible[i]) if i < len(visible) else None
        if m:
            part = m.group(1)
            if part not in ("Results", "Owner decisions"):
                out.append(line)
            continue
        if part in ("Results", "Owner decisions"):
            continue
        if part == "Work":
            line = re.sub(r"^(\s*[-*+]\s+)\[[ xX]\]", r"\1[ ]", line)
        out.append(line)
    return "".join(out)


@dataclass(frozen=True)
class ContractSnapshot:
    path: Path
    fields: dict
    intent: dict
    requirements: list
    sources: list
    files: dict
    contract_hash: str
    material_hash: str
    text: str
    metadata: dict
    coordinates: dict


def load_contract(path, root=None):
    from trace import (
        metadata_errors,
        requirement_sources,
        requirements,
        resolve_source,
        kb_read,
        kb_commit,
        kb_dir,
    )

    path = Path(path).absolute()
    if root is None:
        r = subprocess.run(
            [
                "git",
                "-C",
                str(path if path.is_dir() else path.parent),
                "rev-parse",
                "--show-toplevel",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            raise ValueError("contract requires a repository root")
        root = Path(r.stdout.strip())
    root = Path(root).absolute()
    historical = path.is_relative_to(root / "openspec/changes/archive")
    safe_file(path, root, directory=path.is_dir())
    if path.is_file():
        text = path.read_text()
        fields = sections(text)
        for names in SDD_FILES.values():
            for name in names:
                filled(fields.get(name, ""), name)
        criteria = fields.get("Acceptance Criteria", "")
        sources, errors = requirement_sources(path, admission.text_lines(criteria))
        if errors:
            raise ValueError("; ".join(errors))
        records = [
            {"name": n, "id": i, "scenarios": s}
            for n, i, s in requirements(admission.text_lines(criteria))
        ]
        h = digest(text.encode())
        return ContractSnapshot(
            path, fields, {}, records, sources, {str(path): h}, h, h, text, {}, {}
        )
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", path.name):
        raise ValueError("invalid native change name")
    ensure_fact_consistent(root)
    raw = {}
    fields = {}
    coords = {}
    for filename, names in SDD_FILES.items():
        p = safe_file(path / filename, root)
        raw[filename] = p.read_text()
        ss = sections(raw[filename])
        if filename == "tasks.md":
            filled(ss.get("Work", ""), "tasks.md/Work")
        if filename != "proposal.md" and set(ss) & set(INT_FIELDS):
            raise ValueError(f"misplaced INT field in {filename}")
        for name in names:
            fields[name] = filled(ss.get(name, ""), f"{filename}/{name}")
            coords[name] = filename
        for name in ss:
            if name in set(sum(SDD_FILES.values(), ())) - set(names):
                raise ValueError(f"misplaced field {filename}/{name}")
    meta_text = safe_file(path / ".openspec.yaml", root).read_text()
    raw[".openspec.yaml"] = meta_text
    metadata = {}
    for l in meta_text.splitlines():
        if not l.strip() or l.lstrip().startswith("#"):
            continue
        k, sep, v = l.partition(":")
        if not sep or k in metadata:
            raise ValueError("invalid or duplicate metadata")
        metadata[k] = v.strip().strip("\"'")
    expected_ref = (
        str(path.relative_to(root))
        if not historical
        else "openspec/changes/" + path.name
    )
    if metadata.get("schema") != "aef" or metadata.get("task_ref") != expected_ref:
        raise ValueError("metadata requires schema=aef and exact task_ref")
    mt = (
        "\n".join(f'{k}: {metadata.get(k, "")}' for k in META)
        + "\nOwner: "
        + fields["Owner"]
        + "\n"
    )
    errors = metadata_errors(mt)
    if errors and not historical:
        raise ValueError(", ".join(errors))
    env_path = root / ".claude/chain/chain.env"
    cfg = {}
    if env_path.is_file():
        cfg = native_env(root)
    project = safe_file(root / "PROJECT.md", root).read_text()
    for key in ("COMPONENT", "ENTITY_KINDS"):
        if key not in cfg:
            found = re.findall(
                r"^\|\s*`?\{\{" + key + r"\}\}`?\s*\|\s*([^|]+)\|", project, re.M
            )
            if len(found) == 1:
                cfg[key] = found[0].strip().replace("·", " ")
    kb_value = cfg.get("PRODUCT_KB_PATH", "—")
    kb_root = (
        root / kb_value
        if kb_value not in ("—", "-", "") and "{{" not in kb_value
        else None
    )
    component = re.findall(r"^Компонент:\s*`?([^`\s]+)`?\s*$", fields["Problem"], re.M)
    if len(component) != 1 or not historical and component[0] != cfg.get("COMPONENT"):
        raise ValueError("Problem requires exactly the installed component")
    if fields["Autonomy Level"] not in ("R1", "R2", "R3"):
        raise ValueError("Autonomy Level must be R1/R2/R3")
    kinds = set(re.split(r"[,\s]+", cfg.get("ENTITY_KINDS", ""))) - {""}
    if not kinds or any("{{" in x for x in kinds):
        raise ValueError("ENTITY_KINDS not configured")
    rows = [l.strip() for l in fields["Entity inventory"].splitlines() if l.strip()]
    if len(rows) < 3 or [x.strip() for x in rows[0].strip("|").split("|")] != [
        "ID",
        "Kind",
        "Name",
        "Note",
    ]:
        raise ValueError("Entity inventory requires ID/Kind/Name/Note table")
    if not re.fullmatch(r"[|:\-\s]+", rows[1]):
        raise ValueError("invalid inventory separator")
    ids = set()
    for row in rows[2:]:
        cells = [x.strip().strip("`") for x in row.strip("|").split("|")]
        if (
            len(cells) != 4
            or not all(cells[:3])
            or cells[0] in ids
            or cells[1] not in kinds
        ):
            raise ValueError("invalid inventory row")
        ids.add(cells[0])
    proposal = sections(raw["proposal.md"])
    intent = {}
    intent_source = None
    refs = re.findall(r"^Намерение:\s*`?([^`\s]+)`?\s*$", raw["proposal.md"], re.M)
    if refs:
        if len(refs) != 1 or any(n in proposal for n in INT_FIELDS):
            raise ValueError("shared INT must not have a local copy")
        intent_source = resolve_source(path / "proposal.md", refs[0], kb_root=kb_root)
        origin, ident_rev = refs[0].split(":", 1)
        ident, rev = ident_rev.split("@")
        rev = rev.split("#")[0]
        kb = root if origin == "repo" else kb_root
        if kb is None:
            raise ValueError("PRODUCT_KB_PATH is not configured")
        shared = kb_read(kb, kb_commit(kb, rev), intent_source["path"])
        if shared is None:
            raise ValueError("unreadable shared INT")
        errors = metadata_errors(shared)
        if errors:
            raise ValueError(", ".join(errors))
        proposal = sections(shared)
    for name in INT_FIELDS:
        intent[name] = filled(proposal.get(name, ""), name)
    specroot = safe_file(path / "specs", root, directory=True)
    files = sorted(specroot.rglob("*.md"))
    if not files:
        raise ValueError("empty specs")
    criteria = []
    records = []
    sources = []
    reqids = set()
    for p in files:
        safe_file(p, root)
        rel = p.relative_to(path)
        if len(rel.parts) != 3 or rel.name != "spec.md":
            raise ValueError(f"unexpected spec: {rel}")
        body = p.read_text()
        raw[str(rel)] = body
        lines = admission.text_lines(body)
        if any(
            re.match(r"^###\s*Requirement\b", line, re.I)
            and not admission.REQ_HDR.match(line)
            for line in lines
        ):
            raise ValueError("malformed Requirement heading")
        blocks = admission.requirement_blocks(lines)
        names = [name for name, _, _ in blocks]
        if len(set(names)) != len(names):
            raise ValueError("duplicate requirement name in capability")
        for name, start, end in blocks:
            if (
                sum(bool(admission.ID_LINE.match(line)) for line in lines[start:end])
                != 1
            ):
                raise ValueError("requirement needs exactly one ID: " + name)
        found = requirements(lines)
        if not found:
            raise ValueError(f"no requirements: {rel}")
        src, errors = requirement_sources(p, lines, kb_root=kb_root)
        if errors:
            raise ValueError(", ".join(errors))
        sources.extend(src)
        from trace import test_exists, test_texts

        test_dir = root / cfg.get("TEST_DIR", "tests")
        texts = test_texts(test_dir) if not historical else {}
        for name, rid, scenarios in found:
            if (
                not rid
                or rid in reqids
                or not re.fullmatch(cfg.get("REQ_ID_PATTERN", "(?!)"), rid)
            ):
                raise ValueError(f"invalid/duplicate requirement ID: {rid}")
            if not scenarios or any(not t for _, t in scenarios):
                raise ValueError(f"missing scenario/Test: {rid}")
            for _, test in scenarios:
                if test.split()[0] == "manual":
                    if len(test.split()) < 2:
                        raise ValueError("manual Test requires a reason")
                elif not historical and not test_exists(test, texts, root=root):
                    raise ValueError("unresolved Test: " + test)
            blocks = admission.requirement_blocks(lines)
            block = next(lines[a:b] for n, a, b in blocks if n == name)
            if not any(re.search(r"\b(SHALL|MUST)\b", l) for l in block):
                raise ValueError(f"missing normative statement: {rid}")
            for a, b in [(a, b) for n, a, b in blocks if n == name]:
                criteria.extend(lines[a:b])
            reqids.add(rid)
            records.append(
                {"name": name, "id": rid, "scenarios": scenarios, "path": str(rel)}
            )
    if intent_source:
        sources.append(intent_source)
    unique = {s["ref"]: s for s in sources}
    sources = list(unique.values())
    for s in [] if historical else sources:
        if s["pinned"] != s["head"]:
            raise ValueError(f'source changed: {s["ref"]}')
        if s["ref"].startswith("repo:"):
            source = safe_file(root / s["path"], root)
            blob = subprocess.check_output(
                ["git", "hash-object", str(source)], cwd=root, text=True
            ).strip()
            if blob != s["pinned"]:
                raise ValueError(f'uncommitted source drift: {s["path"]}')
    fields["Acceptance Criteria"] = "\n".join(criteria)
    text = (
        mt
        + "\n"
        + "\n".join(f"## {k}\n{v}\n" for k, v in [*intent.items(), *fields.items()])
    )
    admission.read_plan(text)
    hashes = {k: digest(v.encode()) for k, v in raw.items()}
    projected = dict(hashes)
    projected["tasks.md"] = digest(task_projection(raw["tasks.md"]).encode())
    acceptance = path / "acceptance.md"
    if acceptance.exists():
        hashes["acceptance.md"] = digest(safe_file(acceptance, root).read_bytes())
    return ContractSnapshot(
        path,
        fields,
        intent,
        records,
        sources,
        hashes,
        digest(projected),
        digest(hashes),
        text,
        metadata,
        coords,
    )


def native_env(root):
    """Native configuration is literal data. Never execute candidate chain.env in the controller."""
    import shlex

    path = safe_file(Path(root) / ".claude/chain/chain.env", root)
    config = {}
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"([A-Z][A-Z0-9_]*)=(.*)", line)
        if not match or match[1] in config:
            raise ValueError(f"chain.env:{number}: expected one literal binding")
        value = match[2]
        if "$" in value or "`" in value:
            raise ValueError(f"chain.env:{number}: evaluation is forbidden")
        words = shlex.split(value, comments=True)
        if len(words) != 1:
            raise ValueError(f"chain.env:{number}: quote the literal value")
        config[match[1]] = words[0]
    return config


def ensure_fact_consistent(root):
    """Readers refuse a fact projection while an authorized publication is unfinished."""
    root = Path(root).resolve()
    if not (root / ".claude/chain/chain.env").exists():
        return
    cfg = native_env(root)
    base = cfg.get("WORKFLOW_STORE", "")
    if not base or "{{" in base:
        return
    common = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "--git-common-dir"], text=True
    ).strip()
    namespace = Path(base) / digest(str((root / common).resolve())) / digest(str(root))
    if namespace.is_dir():
        for tx in namespace.glob("*/transaction.json"):
            if tx.is_symlink():
                raise ValueError("invalid publication record")
            raise ValueError(
                "specification-fact publication is incomplete, recover archive first"
            )
