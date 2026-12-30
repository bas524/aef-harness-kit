"""NW-9/13: strict binding of a project to execution and human-input adapters.

No provider or stack is built into the workflow. A capability claim is not a
protection probe. The controller owns the commands, observations and receipts.
"""

import copy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

from admission import _json, safe_path
from change_contract import digest, safe_file, native_env


PROJECT_SETTINGS = (".claude/settings.json", ".claude/settings.local.json")


def check_stop_hooks(root):
    for name in PROJECT_SETTINGS:
        try:
            path = safe_file(root / name, root, missing=True)
            # exists() can hide permission errors. Only absence is optional.
            try:
                path.stat()
            except FileNotFoundError:
                continue
            settings = _json(path.read_text())
        except OSError as exc:
            raise ValueError(f"{name}: cannot read project settings") from exc
        hooks = settings.get("hooks", {}) if isinstance(settings, dict) else None
        if not isinstance(hooks, dict):
            raise ValueError(f"{name}: expected a hooks object")
        for event in ("Stop", "SubagentStop"):
            if event in hooks and hooks[event] != []:
                raise ValueError(f"{name}: remove project {event} hooks before starting a native session")


def require(ok, path, message):
    if not ok:
        raise ValueError(f"{path}: {message}")


def obj(v, keys, path):
    require(
        type(v) is dict and set(v) == set(keys),
        path,
        "expected exactly " + ",".join(keys),
    )


def string(v, path):
    require(
        type(v) is str and bool(v) and v == v.strip() and "\0" not in v,
        path,
        "nonempty trimmed string required",
    )


def strings(v, path, nonempty=True):
    require(type(v) is list and (bool(v) or not nonempty), path, "array required")
    for i, x in enumerate(v):
        string(x, f"{path}[{i}]")
    require(len(v) == len(set(v)), path, "duplicate values")


def argv(v, path):
    require(
        type(v) is list
        and bool(v)
        and all(type(a) is str and "\0" not in a for a in v),
        path,
        "argv array required",
    )
    require(
        bool(v[0])
        and Path(v[0]).is_absolute()
        and Path(v[0]).is_file()
        and os.access(v[0], os.X_OK),
        path,
        "absolute executable file required",
    )


def roots(v, path, root=None, nonempty=True):
    strings(v, path, nonempty)
    for x in v:
        if root is None:
            require(
                Path(x).is_absolute()
                and "\\" not in x
                and all(c not in ("", ".", "..") for c in x.split("/")[1:]),
                path,
                "absolute safe directory required",
            )
            require(Path(x).is_dir(), path, "directory missing")
            cur = Path("/")
            for part in Path(x).parts[1:]:
                cur = cur / part
                require(not cur.is_symlink(), path, "symlink root")
        else:
            require(safe_path(x), path, "relative safe directory required")
            safe_file(Path(root) / x, root, directory=True, missing=True)


def validate_identity(policy):
    obj(policy, ("bindings", "different_families"), "model_identity")
    require(type(policy["different_families"]) is bool, "different_families", "boolean required")
    table = policy["bindings"]
    require(type(table) is dict and table, "model_identity.bindings", "nonempty object required")
    families = {}
    for name, binding in table.items():
        string(name, "model_identity.bindings")
        obj(binding, ("id", "family"), name)
        for key, value in binding.items():
            string(value, name + "." + key)
            require(re.fullmatch(r"[a-z0-9][a-z0-9._-]*", value), name, "invalid " + key)
        family = families.setdefault(binding["id"], binding["family"])
        require(family == binding["family"], name, "one model cannot have multiple families")


def model_evidence(result, binding):
    """Only the trusted adapter may report observations, never the role's stdout."""
    observation = result.get("model_observation", {"status": "declared"})
    if observation == {"status": "declared"}:
        return {"model_identity": "declared"}
    if observation == {"status": "observed", "id": binding["id"]}:
        return {"model_identity": "observed"}
    reason = "invalid model observation"
    if observation == {"status": "conflict"}:
        reason = "adapter reported a model conflict"
    elif isinstance(observation, dict) and observation.get("status") == "observed":
        reason = "model observation does not match the binding"
    return {"model_identity": "conflict", "reason": reason}


def _limit(value, path):
    require(type(value) is int and 1 <= value <= 2147483647, path, "expected integer 1..2147483647")
    return value


def quota_policy(config, capabilities=None):
    """Resolve the installation snapshot. Never infer a budget from current usage."""
    if "quotas" not in config:
        raise ValueError("quotas: configure time and token limits before activation")
    limits = {level: {"tokens": None, **row} for level, row in config["quotas"].items()}
    if capabilities is not None:
        require(type(capabilities.get("version")) is int and capabilities["version"] == 1
                and all(capabilities.get(k) is True for k in ("hard_time", "hard_tokens", "observe_usage")),
                "quota-capabilities", "need version 1, hard_time, hard_tokens and observe_usage")
    source = "manual"
    if limits["R2"]["tokens"] is None:
        key = "quotas.R2.tokens"
        default = (capabilities or {}).get("r2_default")
        require(isinstance(default, dict) and set(default) == {"source", "scope", "unit", "tokens"}
                and default["source"] in ("account", "session", "platform")
                and default["scope"] == "change" and default["unit"] == "input_plus_output",
                key, "no confirmed per-change default, set the token limit manually")
        limits["R2"]["tokens"] = _limit(default["tokens"], key)
        source = default["source"]
    return {"quotas": limits, "r2_source": source}


def validate_config(config, root):
    c = copy.deepcopy(config)
    # Legacy configurations remain readable for audits and upgrade diagnostics.
    identity_keys = ("model_identity",) if isinstance(c, dict) and "model_identity" in c else ()
    obj(
        c,
        (
            "schema_version",
            "sandbox",
            "decision_source",
            "authorities",
            "profiles",
            "exceptions",
            *identity_keys,
            *(("quotas",) if isinstance(c, dict) and "quotas" in c else ()),
        ),
        "config",
    )
    if "quotas" in c:
        obj(c["quotas"], ("R1", "R2", "R3"), "quotas")
        for level, row in c["quotas"].items():
            path = "quotas." + level
            require(type(row) is dict and "time_ms" in row and set(row) <= {"time_ms", "tokens"},
                    path, "expected time_ms and optionally tokens")
            for key, value in row.items():
                _limit(value, path + "." + key)
    if "model_identity" in c:
        validate_identity(c["model_identity"])
    require(
        type(c["schema_version"]) is int and c["schema_version"] == 1,
        "schema_version",
        "unsupported version",
    )
    for name in ("sandbox", "decision_source"):
        a = c[name]
        keys = ["protocol", "argv", "executable_sha256"] + (
            ["transport_id", "roots"] if name == "decision_source" else []
        )
        obj(a, keys, name)
        require(
            type(a["protocol"]) is int and a["protocol"] == 1,
            name + ".protocol",
            "unsupported protocol",
        )
        argv(a["argv"], name + ".argv")
        require(
            type(a["executable_sha256"]) is str
            and bool(re.fullmatch("[0-9a-f]{64}", a["executable_sha256"])),
            name + ".executable_sha256",
            "SHA-256 required",
        )
        require(
            digest(Path(a["argv"][0]).read_bytes()) == a["executable_sha256"],
            name,
            "executable changed",
        )
        if name == "decision_source":
            string(a["transport_id"], name + ".transport_id")
            roots(a["roots"], name + ".roots")
    require(
        type(c["authorities"]) is list and bool(c["authorities"]),
        "authorities",
        "nonempty array required",
    )
    identities = set()
    for i, a in enumerate(c["authorities"]):
        p = f"authorities[{i}]"
        obj(a, ("owner_id", "author_id", "transport_id", "actions"), p)
        for k in ("owner_id", "author_id", "transport_id"):
            string(a[k], p + "." + k)
        strings(a["actions"], p + ".actions")
        require(
            set(a["actions"])
            <= {"architecture", "resume", "accept", "activate", "exception"},
            p + ".actions",
            "unknown action",
        )
        key = (a["transport_id"], a["author_id"])
        require(key not in identities, p, "duplicate identity")
        identities.add(key)
        require(
            a["transport_id"] == c["decision_source"]["transport_id"],
            p,
            "unregistered transport",
        )
    obj(c["profiles"], ("product", "harness", "research"), "profiles")
    for name, p in c["profiles"].items():
        where = "profiles." + name
        require(
            type(p) is dict and type(p.get("enabled")) is bool,
            where,
            "enabled boolean required",
        )
        if not p["enabled"]:
            obj(p, ("enabled",), where)
            continue
        keys = [
            "enabled",
            "prepare",
            "build",
            "checks",
            "write_roots",
            "research_roots",
            "gates",
        ]
        if not p.get("prepare") or not p.get("build"):
            keys.append("no_build_reason")
        obj(p, keys, where)
        if "no_build_reason" in p:
            string(p["no_build_reason"], where + ".no_build_reason")
        for key in ("prepare", "build"):
            require(type(p[key]) is list, where + "." + key, "command array required")
            for n, a in enumerate(p[key]):
                argv(a, f"{where}.{key}[{n}]")
            require(
                len({tuple(a) for a in p[key]}) == len(p[key]),
                where + "." + key,
                "duplicate command",
            )
        require(
            type(p["checks"]) is list and bool(p["checks"]),
            where + ".checks",
            "nonempty checks required",
        )
        seen = set()
        for n, check in enumerate(p["checks"]):
            loc = f"{where}.checks[{n}]"
            obj(check, ("requirement_ids", "argv"), loc)
            strings(check["requirement_ids"], loc + ".requirement_ids")
            argv(check["argv"], loc + ".argv")
            h = digest(check)
            require(h not in seen, loc, "duplicate check")
            seen.add(h)
        roots(p["write_roots"], where + ".write_roots", root)
        roots(
            p["research_roots"],
            where + ".research_roots",
            root,
            nonempty=name == "research",
        )
        require(
            name == "research" or p["research_roots"] == [],
            where + ".research_roots",
            "only research may use these roots",
        )
        if name == "research":
            require(
                set(p["write_roots"]) <= set(p["research_roots"]),
                where,
                "research writing outside research roots",
            )
            product = c["profiles"]["product"]
            for a in p["write_roots"]:
                for b in product.get("write_roots", []):
                    require(
                        not (Path(a).is_relative_to(b) or Path(b).is_relative_to(a)),
                        where,
                        "research overlaps product",
                    )
        for a in p["write_roots"]:
            require(
                not any(
                    Path(a).is_relative_to(b) or Path(b).is_relative_to(a)
                    for b in (".git", "openspec", "handoffs", ".aef", "adapters/claude")
                ),
                where,
                "protected write root",
            )
        obj(p["gates"], ("nfr", "conformance", "security"), where + ".gates")
        for gate, g in p["gates"].items():
            require(
                type(g) is dict and type(g.get("required")) is bool,
                where + ".gates." + gate,
                "required boolean",
            )
            obj(
                g,
                ("required",) if g["required"] else ("required", "reason"),
                where + ".gates." + gate,
            )
            if not g["required"]:
                string(g["reason"], where + ".gates." + gate + ".reason")
    require(type(c["exceptions"]) is list, "exceptions", "array required")
    seen = set()
    for i, e in enumerate(c["exceptions"]):
        p = f"exceptions[{i}]"
        obj(e, ("requirement_id", "action", "owner_id", "conditions", "debt_ref"), p)
        for k in ("requirement_id", "action", "owner_id", "debt_ref"):
            string(e[k], p + "." + k)
        require(
            e["action"] in ("merge", "release", "archive"),
            p + ".action",
            "unknown action",
        )
        strings(e["conditions"], p + ".conditions")
        key = (e["requirement_id"], e["action"])
        require(key not in seen, p, "competing exception")
        seen.add(key)
        require(
            any(
                a["owner_id"] == e["owner_id"] and "exception" in a["actions"]
                for a in c["authorities"]
            ),
            p,
            "owner lacks exception authority",
        )
    bindings = native_env(root)
    pattern = bindings.get("REQ_ID_PATTERN", "")
    try:
        rx = re.compile(pattern)
    except re.error as exc:
        raise ValueError("REQ_ID_PATTERN is invalid") from exc
    require(
        bool(pattern) and "{{" not in pattern, "REQ_ID_PATTERN", "must be configured"
    )
    for name, p in c["profiles"].items():
        if not p["enabled"]:
            continue
        known = {rid for check in p["checks"] for rid in check["requirement_ids"]}
        for rid in known:
            require(
                rx.fullmatch(rid) is not None,
                "profiles." + name + ".checks",
                "invalid requirement ID",
            )
    for e in c["exceptions"]:
        require(
            rx.fullmatch(e["requirement_id"]) is not None,
            "exceptions",
            "invalid requirement ID",
        )
        require(
            any(
                set(e["conditions"])
                <= {
                    rid
                    for check in p.get("checks", [])
                    for rid in check["requirement_ids"]
                }
                for p in c["profiles"].values()
                if p["enabled"]
            ),
            "exceptions.conditions",
            "unregistered condition",
        )
    return c


def adapter_call(adapter, request, *, cwd, timeout=120):
    require(
        digest(Path(adapter["argv"][0]).read_bytes()) == adapter["executable_sha256"],
        "adapter",
        "executable changed",
    )
    # Credentials belong to the installed wrapper, never to the request or audit.
    env = {
        k: os.environ[k]
        for k in ("PATH", "LANG", "LC_ALL", "TMPDIR")
        if k in os.environ
    }
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    r = subprocess.run(
        adapter["argv"],
        input=json.dumps(request).encode(),
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    if r.returncode:
        raise ValueError(
            f'adapter exit {r.returncode}: {r.stderr.decode(errors="replace")[:300]}'
        )
    try:
        result = _json(r.stdout.decode())
    except (ValueError, UnicodeError) as e:
        raise ValueError("adapter did not return one JSON object") from e
    if not isinstance(result, dict):
        raise ValueError("adapter response is not an object")
    return result


def resolve_decision(config, ref, card, root):
    from workflow_policy import validate_decision

    if not isinstance(ref, str) or not ref.strip():
        raise ValueError("decision requires a source reference, not a record")
    result = adapter_call(
        config["decision_source"],
        {
            "protocol": 1,
            "operation": "resolve-decision",
            "ref": ref,
            "roots": config["decision_source"]["roots"],
            "transport_id": config["decision_source"]["transport_id"],
        },
        cwd=root,
    )
    record = validate_decision(result, card, config["authorities"])
    return record


def run_protected(
    config,
    command,
    request,
    *,
    root,
    write_files,
    output_dir,
    protected,
    read_denied=(),
    attempt=None,
):
    """The adapter supplies OS containment, the controller observes its child result."""
    if "budget" in request:
        attempt = dict(execution_id=request["execution_id"], request_hash=digest(request),
                       budget=request["budget"])
    timeout = min(3600, attempt["budget"]["time_ms"] / 1000) if attempt else 3600
    return adapter_call(
        config["sandbox"],
        {
            "protocol": 1,
            "operation": "run",
            **(attempt or {}),
            "command": command,
            "request": request,
            "write_files": write_files,
            "output_dir": str(output_dir),
            "protected_paths": list(map(str, protected)),
            "read_denied_paths": list(map(str, read_denied)),
            "read_exception_files": [
                str(Path(a))
                for a in command
                if Path(a).is_absolute() and Path(a).is_file()
            ],
            "network": False,
            "root": str(root),
        },
        cwd=root,
        timeout=timeout,
    )


def resolve_debt(config, ref, root):
    if not isinstance(ref, str) or not ref.strip():
        raise ValueError("debt requires a source reference")
    record = adapter_call(
        config["decision_source"],
        {
            "protocol": 1,
            "operation": "resolve-debt",
            "ref": ref,
            "roots": config["decision_source"]["roots"],
            "transport_id": config["decision_source"]["transport_id"],
        },
        cwd=root,
    )
    require(
        record.get("ref") == ref and record.get("status") == "open",
        "debt",
        "open original debt record required",
    )
    for key in ("record_id", "revision", "owner_id", "text"):
        string(record.get(key), "debt." + key)
    return record


def journal_source(request):
    """Protocol-1 source for a trusted local JSONL journal, never a caller-supplied record.

    Reference: absolute/path.jsonl#record-id@sha256-of-exact-line.
    The installation must prevent agents and their descendants writing the journal.
    """
    obj(request, ("protocol", "operation", "ref", "roots", "transport_id"), "request")
    require(
        type(request["protocol"]) is int and request["protocol"] == 1,
        "protocol",
        "unsupported",
    )
    require(
        request["operation"] in ("resolve-decision", "resolve-debt"),
        "operation",
        "unsupported",
    )
    roots(request["roots"], "roots")
    string(request["transport_id"], "transport_id")
    ref = request["ref"]
    string(ref, "ref")
    match = re.fullmatch(r"([^#]+)#([^@#]+)@([0-9a-f]{64})", ref)
    require(match is not None, "ref", "expected path#record-id@sha256")
    filename, record_id, revision = match.groups()
    path = Path(filename)
    candidates = [Path(r) for r in request["roots"] if path.is_relative_to(r)]
    require(bool(candidates), "ref", "outside registered roots")
    data = safe_file(path, candidates[0]).read_bytes()
    found = []
    for line in data.splitlines():
        row = _json(line.decode())
        if row.get("record_id") == record_id:
            found.append((row, line))
    require(len(found) == 1, "ref", "record missing or ambiguous")
    row, line = found[0]
    require(
        __import__("hashlib").sha256(line).hexdigest() == revision,
        "ref",
        "revision mismatch",
    )
    require(
        row.get("transport_id") == request["transport_id"],
        "transport_id",
        "unregistered source",
    )
    if request["operation"] == "resolve-decision":
        require(
            row.get("role") == "user" and row.get("provenance") == "user",
            "source",
            "not original human input",
        )
    else:
        require(row.get("kind") == "debt", "source", "not a debt record")
        row = dict(row, ref=ref)
    return dict(row, revision=revision)


if __name__ == "__main__":
    try:
        if sys.argv[1:] != ["--journal-source"]:
            raise ValueError("expected --journal-source")
        print(json.dumps(journal_source(_json(sys.stdin.read())), ensure_ascii=False))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)


def freeze_controller(source, destination):
    """Installer operation, before role execution. Never silently follows a changing candidate."""
    import shutil

    source = Path(source).resolve()
    destination = Path(destination).absolute()
    if destination.exists():
        raise ValueError("controller destination must not exist")
    # A target nested in the candidate checkout is not an independent controller.
    repo = subprocess.run(
        ["git", "-C", str(source), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
    )
    if repo.returncode == 0 and destination.is_relative_to(Path(repo.stdout.strip())):
        raise ValueError("controller must be outside the candidate repository")
    safe_file(destination, destination.parent, directory=True, missing=True)
    files = {
        str(p.relative_to(source)): p.read_bytes()
        for p in source.rglob("*")
        if p.is_file() and p.suffix in (".py", ".md") and "__pycache__" not in p.parts
    }
    destination.mkdir(parents=True)
    for name, raw in files.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        target.chmod(0o444)
    manifest = {name: digest(raw) for name, raw in files.items()}
    (destination / "controller-manifest.json").write_text(
        json.dumps(manifest, sort_keys=True)
    )
    (destination / "controller-manifest.json").chmod(0o444)
    for directory in sorted(
        [p for p in destination.rglob("*") if p.is_dir()],
        key=lambda p: len(p.parts),
        reverse=True,
    ):
        directory.chmod(0o555)
    destination.chmod(0o555)
    return {
        "controller": str(destination / "aef.py"),
        "manifest_hash": digest(manifest),
    }
