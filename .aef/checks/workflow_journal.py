"""NW-3/5/11/12: append-only observations and recoverable publication.

The store must be protected by the installed execution boundary. Hashes detect
corruption against retained references, they do not replace that boundary.
"""

from contextlib import contextmanager
import datetime
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid
import threading
import tempfile

from admission import _json
from change_contract import digest, safe_file


def atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError(f"symlink output: {path}")
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with open(tmp, "xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        if tmp.exists():
            tmp.unlink()


def read_json(path):
    return _json(Path(path).read_text())


def encoded(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def measured_usage(start, result):
    """An unknown outcome never releases a reservation, even on a launch error."""
    if not isinstance(result, dict) or type(result.get("exit_code")) is not int:
        return None
    if any(result.get(k) != start[k] for k in ("execution_id", "request_hash")):
        return None
    usage = result.get("usage")
    if not isinstance(usage, dict) or any(
        type(usage.get(k)) is not int or usage[k] < 0 for k in ("time_ms", "input_tokens", "output_tokens")
    ):
        return None
    return {"time_ms": usage["time_ms"], "tokens": usage["input_tokens"] + usage["output_tokens"]}


def exceeds(start, usage):
    return any(limit is not None and usage[k] > limit for k, limit in start["budget"].items())


class Quota:
    """Project the existing log under the change lock. No reset or separate counter file."""

    def __init__(self, history):
        self.pending = self.level = self.policy = self.subject = None
        self.violation = self.legacy = False
        self.spent = dict(time_ms=0, tokens=0)
        self.limit = dict(time_ms=None, tokens=None)
        completed = {}
        for event in history:
            kind, data = event["kind"], event["data"]
            if kind == "prepared":
                if "quotas" not in data:
                    self.legacy = True
                    continue
                self.level = data["level"]
                self.policy = data["quotas"]
                self.subject = data["quota_subject"]
                for k, value in self.policy[self.level].items():
                    if value is not None:
                        prior = self.limit[k]
                        self.limit[k] = min(prior, value) if prior is not None else value
            elif kind in ("execution-started", "verification-started") and self.policy:
                if self.pending or data["execution_id"] in completed:
                    self.violation = True
                self.pending = data
            elif kind in ("execution-completed", "verification", "verification-aborted") and self.policy:
                eid = data.get("execution_id")
                if eid in completed:
                    if completed[eid] != data:
                        self.violation = True
                    continue
                if not self.pending or eid != self.pending["execution_id"]:
                    continue
                usage = measured_usage(self.pending, data)
                if usage is None:
                    continue
                self.violation |= exceeds(self.pending, usage)
                for name, amount in usage.items():
                    self.spent[name] += amount
                completed[eid] = data
                self.pending = None

    def view(self):
        reserved, available, exhausted = {}, {}, []
        for key, limit in self.limit.items():
            if limit is None:
                reserved[key] = available[key] = None
            else:
                remaining = max(0, limit - self.spent[key])
                reserved[key] = remaining if self.pending else 0
                available[key] = remaining - reserved[key]
                if not remaining:
                    exhausted.append(key)
        return dict(level=self.level, limit=self.limit, spent=self.spent, reserved=reserved,
                    available=available, pending_id=self.pending and self.pending["execution_id"],
                    exhausted=exhausted)

    def budget(self, *, check=False):
        if self.violation or self.legacy or not self.policy or self.pending:
            raise ValueError("quota violation" if self.violation else "quota unresolved")
        quota = self.view()
        if quota["exhausted"]:
            raise ValueError("quota exhausted")
        return dict(quota["available"], tokens=0) if check else quota["available"]


class Store:
    def __init__(self, root, base, change):
        self.root = Path(root).absolute()
        base = Path(base).absolute()
        if base.is_relative_to(self.root):
            raise ValueError("WORKFLOW_STORE must be outside the worktree")
        if not change or "/" in change or change in (".", ".."):
            raise ValueError("invalid task identity")
        common = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "--git-common-dir"], text=True
        ).strip()
        common = (self.root / common).resolve()
        self.repository_id = digest(str(common))
        self.worktree_id = digest(str(self.root.resolve()))
        self.path = base / self.repository_id / self.worktree_id / change
        # Do not traverse a pre-existing symlink in the protected store.
        current = Path(self.path.anchor)
        for part in self.path.parts[1:]:
            current = current / part
            if current.is_symlink():
                raise ValueError(f"symlink store: {current}")
        self.path.mkdir(parents=True, exist_ok=True)
        (self.path / "blobs").mkdir(exist_ok=True)
        self._thread_lock = threading.RLock()
        self._depth = 0
        self._fd = None

    @contextmanager
    def lock(self):
        with self._thread_lock:
            if not self._depth:
                p = self.path / ".lock"
                if p.is_symlink():
                    raise ValueError("symlink lock")
                self._fd = open(p, "a+b")
                fcntl.flock(self._fd, fcntl.LOCK_EX)
            self._depth += 1
            try:
                yield self
            finally:
                self._depth -= 1
                if not self._depth:
                    fcntl.flock(self._fd, fcntl.LOCK_UN)
                    self._fd.close()
                    self._fd = None

    def events(self):
        path = self.path / "events.jsonl"
        if not path.exists():
            return []
        if path.is_symlink():
            raise ValueError("symlink journal")
        events = []
        prev = "0" * 64
        for raw in path.read_bytes().splitlines():
            event = _json(raw.decode())
            data = {k: v for k, v in event.items() if k != "hash"}
            if (
                event.get("seq") != len(events) + 1
                or event.get("prev") != prev
                or event.get("hash") != digest(data)
            ):
                raise ValueError("journal integrity mismatch")
            for h in event.get("blobs", {}).values():
                self.blob(h)
            events.append(event)
            prev = event["hash"]
        return events

    def blob(self, h):
        import re

        if not isinstance(h, str) or not re.fullmatch("[0-9a-f]{64}", h):
            raise ValueError("invalid blob hash")
        p = self.path / "blobs" / h
        if p.is_symlink() or not p.is_file():
            raise ValueError("missing ordinary evidence blob")
        raw = p.read_bytes()
        if digest(raw) != h:
            raise ValueError("evidence blob changed")
        return raw

    def save_blob(self, raw):
        h = digest(raw)
        path = self.path / "blobs" / h
        if path.exists():
            self.blob(h)
        else:
            atomic(path, raw)
        return h

    def observe(self, kind, data, blobs=None):
        with self.lock():
            events = self.events()
            saved = {k: self.save_blob(v) for k, v in (blobs or {}).items()}
            event = {
                "seq": len(events) + 1,
                "prev": events[-1]["hash"] if events else "0" * 64,
                "kind": kind,
                "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "data": data,
                "blobs": saved,
            }
            event["hash"] = digest(event)
            path = self.path / "events.jsonl"
            if path.is_symlink():
                raise ValueError("symlink journal")
            with path.open("ab") as f:
                f.write(encoded(event) + b"\n")
                f.flush()
                os.fsync(f.fileno())
            return {"event_hash": event["hash"], "blobs": saved}

    def verify_receipt(self, receipt, *, actor, inputs_hash):
        events = self.events()
        event = next(
            (e for e in events if e["hash"] == receipt.get("event_hash")), None
        )
        if (
            not event
            or event["kind"] != "execution-completed"
            or receipt.get("blobs") != event["blobs"]
        ):
            raise ValueError("unobserved receipt")
        data = event["data"]
        if data.get("actor") != actor or data.get("inputs_hash") != inputs_hash:
            raise ValueError("foreign or stale receipt")
        return data

    def latest(self, kind):
        return next((e for e in reversed(self.events()) if e["kind"] == kind), None)

    def export(self):
        with self.lock():
            events = self.events()
            head = events[-1]["hash"] if events else "0" * 64
            target = self.path / "exports" / head
            if target.exists():
                ref = read_json(self.path / "export-refs" / (head + ".json"))
                verify_export(ref)
                return ref
            target.mkdir(parents=True)
            files = {}
            # Include protected router records, prompts and observations, not just role summaries.
            for p in sorted(self.path.rglob("*")):
                if (
                    not p.is_file()
                    or p.is_relative_to(self.path / "exports")
                    or p.name == ".lock"
                    or p.name.endswith(".tmp")
                ):
                    continue
                if p.is_symlink():
                    raise ValueError("symlink audit input")
                rel = p.relative_to(self.path)
                dest = target / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                raw = p.read_bytes()
                atomic(dest, raw)
                files[str(rel)] = digest(raw)
            manifest = {
                "version": 1,
                "repository": self.repository_id,
                "worktree": self.worktree_id,
                "head": head,
                "files": files,
            }
            atomic(target / "manifest.json", encoded(manifest))
            ref = {"path": str(target), "manifest_hash": digest(encoded(manifest))}
            atomic(self.path / "export-refs" / (head + ".json"), encoded(ref))
            return ref


    @contextmanager
    def route_workspace(self):
        """Evaluate the existing router on a private copy of its flat files."""
        with tempfile.TemporaryDirectory(dir=self.path.parent, prefix=".route-") as tmp:
            draft = Path(tmp)
            for p in self.path.iterdir():
                if p.is_symlink():
                    raise ValueError("symlink in protected routing state")
                if p.is_file() and p.name not in (".lock", "events.jsonl") and not p.name.endswith(".tmp"):
                    shutil.copyfile(p, draft / p.name)
            yield draft

    def publication_plan(self, draft, explanation):
        """Only controlled router files and, optionally, one public explanation."""
        plan = {}
        for p in sorted(draft.iterdir()):
            if not p.is_file() or p.is_symlink():
                raise ValueError("unexpected route output")
            content = p.read_bytes()
            if p.name == "chain.log" or p.name.endswith(".prompt.md"):
                content = content.replace(os.fsencode(draft), os.fsencode(self.path))
            path = self.path / p.name
            old = digest(path.read_bytes()) if path.exists() else None
            if old != digest(content):
                plan[p.name] = [old, self.save_blob(content)]
        if explanation is not None:
            path, content = explanation
            old = digest(path.read_bytes()) if path.exists() else None
            plan["acceptance.md"] = [old, self.save_blob(content)]
        return plan

    def pending_publication(self):
        for event in reversed(self.events()):
            if event["kind"] == "publication-completed":
                return None
            if event["kind"] == "package-consumed":
                return event if "plan" in event["data"] else None

    def publish(self, event, change):
        """Finish a committed transition, including recovery between file writes."""
        files = []
        for name, (before, after) in event["data"]["plan"].items():
            public = name == "acceptance.md"
            base = change if public else self.path
            path = safe_file(base / name, base, missing=True)
            current = digest(path.read_bytes()) if path.exists() else None
            if current not in (before, after):
                raise ValueError("publication target changed: " + name)
            if current != after:
                files.append((path, self.blob(after)))
        for path, content in files:
            atomic(path, content)
        publication = event["hash"]
        if "acceptance.md" in event["data"]["plan"]:
            last = self.latest("explanation-published")
            if not last or last["data"].get("publication") != publication:
                self.observe("explanation-published", {
                    "execution_id": event["data"]["execution_id"], "publication": publication,
                }, {"explanation": self.blob(event["data"]["plan"]["acceptance.md"][1])})
        self.observe("publication-completed", {"publication": publication})


    def pending_transaction(self):
        return (self.path / "transaction.json").exists()

    def transaction(self, identity, changes, *, fail_after=None):
        """Publish only an already-authorized snapshot, with a recoverable prepare record."""
        with self.lock():
            if self.pending_transaction():
                self.recover_transaction()
            plan = {}
            for filename, new in sorted(changes.items()):
                p = safe_file(Path(filename), self.root, missing=True)
                old = p.read_bytes() if p.exists() else None
                plan[str(p.relative_to(self.root))] = {
                    "old": None if old is None else self.save_blob(old),
                    "new": None if new is None else self.save_blob(new),
                }
            tx = {"identity": identity, "root": str(self.root), "files": plan}
            key = digest(tx)
            if any(
                e["kind"] == "transaction-commit" and e["data"]["id"] == key
                for e in self.events()
            ):
                return
            atomic(self.path / "transaction.json", encoded(dict(tx, id=key)))
            self.observe("transaction-prepare", {"id": key, "identity": identity})
            self._apply_transaction(dict(tx, id=key), fail_after)

    def _apply_transaction(self, tx, fail_after=None):
        if tx["root"] != str(self.root):
            raise ValueError("foreign transaction")
        done = 0
        for rel, item in tx["files"].items():
            p = safe_file(self.root / rel, self.root, missing=True)
            current = digest(p.read_bytes()) if p.exists() else None
            if current not in (item["old"], item["new"]):
                raise ValueError(f"transaction conflict: {rel}")
            if current != item["new"]:
                if item["new"] is None:
                    p.unlink()
                else:
                    atomic(p, self.blob(item["new"]))
            done += 1
            if done == fail_after:
                raise RuntimeError("injected transaction interruption")
        self.observe("transaction-commit", {"id": tx["id"], "identity": tx["identity"]})
        (self.path / "transaction.json").unlink()

    def recover_transaction(self):
        with self.lock():
            if self.pending_transaction():
                self._apply_transaction(read_json(self.path / "transaction.json"))


def verify_export(ref):
    path = Path(ref["path"])
    raw = safe_file(path / "manifest.json", path).read_bytes()
    if digest(raw) != ref["manifest_hash"]:
        raise ValueError("audit manifest mismatch")
    manifest = _json(raw.decode())
    actual = {
        str(p.relative_to(path))
        for p in path.rglob("*")
        if p.is_file() and p != path / "manifest.json"
    }
    if actual != set(manifest["files"]):
        raise ValueError("audit file set mismatch")
    for name, h in manifest["files"].items():
        if digest(safe_file(path / name, path).read_bytes()) != h:
            raise ValueError(f"audit changed: {name}")
    return True


def archive_projection(raw, source, destination, mapping, root):
    """Rebase ordinary Markdown links while preserving the reviewed original blob."""
    import re
    from urllib.parse import unquote

    text = raw.decode("utf-8")

    def link(match):
        address = match.group(1)
        if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", address) or address.startswith("#"):
            return match.group(0)
        path, sep, fragment = address.partition("#")
        path = unquote(path.strip("<>"))
        target = (source.parent / path).resolve()
        if not target.is_relative_to(root):
            raise ValueError(f"archive link outside repository: {address}")
        safe_file(target, root, directory=target.is_dir())
        mapped = mapping.get(str(target), target)
        relative = os.path.relpath(mapped, destination.parent)
        if " " in relative:
            relative = "<" + relative + ">"
        return "](" + relative + (sep + fragment if sep else "") + ")"

    return re.sub(r"\]\(([^)\n]+)\)", link, text).encode()
