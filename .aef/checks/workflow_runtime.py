"""One protected executor around route, with locally computed state (NW-3…15)."""

from dataclasses import dataclass
import json
import os
import platform
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

import admission
import route
from change_contract import digest, load_contract, safe_file, native_env
from workflow_adapters import (
    PROJECT_SETTINGS,
    quota_policy,
    check_stop_hooks,
    validate_config,
    model_evidence,
    run_protected,
    resolve_decision,
    adapter_call,
)
from workflow_journal import (
    Store,
    Quota,
    exceeds,
    measured_usage,
    atomic,
    encoded,
    read_json,
    verify_export,
    archive_projection,
)
from workflow_policy import validate_decision, evaluate_gate

ROLES = tuple(route.ROLE_FILES)
R1_CONFIRM = "R1 step confirmation required"
READONLY = {"critic", "reviewer", "nfr", "conformance", "security", "explainer"}


@dataclass
class _RunCursor:
    # Advanced only while publishing a confirmed step of this invocation.
    position: int | None = None


def _journal_position(store):
    path = store.path / "events.jsonl"
    return path.stat().st_size if path.exists() else 0


def _ready_role(status):
    if status["state"] != "ready" or status.get("decision_action"):
        return False
    plan = status.get("pending_plan")
    stage = plan.get("stage") if isinstance(plan, dict) else None
    if (not status.get("task") or stage != status.get("next_action")
            or stage not in (*ROLES, "archive")):
        raise ValueError("inconsistent or unknown ready plan")
    return stage != "archive"


def failure_class(*, exit_code, package, rate_limited=False):
    if exit_code is None:
        return "interrupted"
    if rate_limited:
        return "rate-limited"
    if exit_code in (126, 127):
        return "launch-failed"
    if exit_code != 0:
        return "execution-failed"
    if package is None:
        return "missing-package"
    return None


def role_package_ok(package, stage, model):
    """Validate shared packet shapes before accessing role-controlled fields."""
    return (
        isinstance(package, dict)
        and package.get("stage") == stage
        and isinstance(package.get("provenance"), dict)
        and package["provenance"].get("model") == model
        and isinstance(package.get("evidence", []), list)
        and all(
            isinstance(name, str) and bool(name) for name in package.get("evidence", [])
        )
    )


INSTRUCTIONS = (
    *("roles/" + role + ".md" for role in sorted(set(route.ROLE_FILES.values()) | {
        "analyst", "orchestrator", "knowledge-gardener", "platform-agent"
    })),
    "skills/adr-write.md", "skills/milestone-status.md", "skills/verify.md",
    "policies/CALIBRATION.md", "policies/HANDOFF.md",
)


class Runtime:
    def __init__(self, root):
        self.root = Path(root).resolve()
        check_stop_hooks(self.root)
        self.cfg = native_env(self.root)
        self.env = {
            k: os.environ[k]
            for k in ("PATH", "LANG", "LC_ALL", "TMPDIR")
            if k in os.environ
        }
        path = self.cfg.get("WORKFLOW_CONFIG", "")
        if not path or "{{" in path:
            raise ValueError("WORKFLOW_CONFIG not bound")
        self.config_path = safe_file(self.root / path, self.root)
        self.config = validate_config(read_json(self.config_path), self.root)
        base = self.cfg.get("WORKFLOW_STORE", "")
        if not base or "{{" in base or not Path(base).is_absolute():
            raise ValueError(
                "WORKFLOW_STORE must be bound to an absolute protected path"
            )
        self.base = Path(base)
        self._stores = {}
        # The running controller is a separate input from the candidate implementation.
        self.controller = Path(__file__).resolve().parent
        self.controller_hash = digest(
            {
                p.name: digest(p.read_bytes())
                for p in sorted(self.controller.glob("*.py"))
            }
        )
        manifest = self.controller / "controller-manifest.json"
        self.frozen = False
        if manifest.is_file():
            values = read_json(manifest)
            if any(
                digest(safe_file(self.controller / name, self.controller).read_bytes())
                != value
                for name, value in values.items()
            ):
                raise ValueError("pinned controller changed")
            if {p.name for p in self.controller.glob("*.py")} != {
                name for name in values if "/" not in name and name.endswith(".py")
            }:
                raise ValueError("pinned controller file set changed")
            self.frozen = True

    def read_contract(self, path):
        return load_contract(self.root / path, root=self.root)

    def store(self, change):
        key = Path(change).name
        if key not in self._stores:
            self._stores[key] = Store(self.root, self.base, key)
        return self._stores[key]

    def wrapper_path(self, value):
        if "/" in value:
            path = Path(value) if Path(value).is_absolute() else self.root / value
            return str(path) if path.is_file() and os.access(path, os.X_OK) else None
        return shutil.which(value)

    def binding_hash(self, profile):
        check_stop_hooks(self.root)
        if read_json(safe_file(self.config_path, self.root)) != self.config:
            raise ValueError("configuration changed, reopen the controller")
        if native_env(self.root) != self.cfg:
            raise ValueError("bindings changed, reopen the controller")
        current_controller = digest(
            {
                p.name: digest(p.read_bytes())
                for p in sorted(self.controller.glob("*.py"))
            }
        )
        if current_controller != self.controller_hash:
            raise ValueError("controller changed during execution")
        models = {
            k: v
            for k, v in self.cfg.items()
            if k.startswith(("MODEL_", "WRAPPER_", "CHAIN_MAX_"))
        }
        executables = {}
        for key, value in models.items():
            if key.startswith("WRAPPER_"):
                executable = self.wrapper_path(value)
                executables[key] = (
                    digest(Path(executable).read_bytes()) if executable else None
                )
        adapters = {}
        for kind in ("sandbox", "decision_source"):
            adapters[kind] = {
                arg: digest(Path(arg).read_bytes())
                for arg in self.config[kind]["argv"]
                if Path(arg).is_absolute() and Path(arg).is_file()
            }
        return digest(
            {
                "adapter_files": adapters,
                "os_release": platform.platform(),
                "profile": profile,
                "config": self.config,
                "bindings": models,
                "instructions": {
                    name: digest(safe_file(self.root / ".aef" / name, self.root).read_bytes())
                    for name in INSTRUCTIONS
                },
                "executables": executables,
                "controller": self.controller_hash,
                "python": sys.version,
                "platform": sys.platform,
                "env": digest((self.root / ".aef/policies/chain.env").read_bytes()),
            }
        )

    def _bound_roles(self, profile):
        policy = self.config.get("model_identity")
        if policy is None:
            raise ValueError("add model_identity to WORKFLOW_CONFIG, verify and activate the profile")
        gates = self.config["profiles"][profile]["gates"]
        bound = {}
        for role in ROLES:
            if role in gates and not gates[role]["required"]:
                continue
            model = self.cfg.get("MODEL_" + role.upper(), "")
            if "{{" in model or model not in policy["bindings"]:
                raise ValueError("missing model_identity binding for " + role)
            bound[role] = policy["bindings"][model]
        author = bound["producer"]
        for role, binding in bound.items():
            if role != "producer" and author["id"] == binding["id"]:
                raise ValueError(f"producer and {role} use the same model")
        if policy["different_families"] and author["family"] == bound["reviewer"]["family"]:
            raise ValueError("producer and reviewer use the same family")
        return bound

    @staticmethod
    def _model_pair(store, state):
        """Project the two accepted receipts, never the latest attempted calls."""
        ids = {state.get(role + "_execution"): role for role in ("producer", "reviewer")}
        if None in ids:
            return None
        pair = {}
        for event in reversed(store.events()):
            data = event["data"]
            if event["kind"] != "execution-completed" or data["execution_id"] not in ids:
                continue
            role = ids[data["execution_id"]]
            pair[role] = {key: data.get(key) for key in ("model", "id", "family")}
            pair[role]["model_identity"] = data.get("model_identity", "declared")
            if len(pair) == 2:
                observed = all(item["model_identity"] == "observed" for item in pair.values())
                pair["model_identity"] = "observed" if observed else "declared"
                return pair

    def doctor(self, profile="product", *, inspect_default=True):
        if profile not in self.config["profiles"]:
            raise ValueError("unknown profile")
        p = self.config["profiles"][profile]
        s = self.store(".installation-" + profile)
        b = self.binding_hash(profile)
        verified = next(
            (
                e
                for e in reversed(s.events())
                if e["kind"] == "installation-verified"
                and e["data"].get("binding_hash") == b
            ),
            None,
        )
        active = next(
            (
                e
                for e in reversed(s.events())
                if e["kind"] == "installation-active"
                and e["data"].get("binding_hash") == b
            ),
            None,
        )
        started = next(
            (
                e
                for e in reversed(s.events())
                if e["kind"] == "installation-started"
                and e["data"].get("binding_hash") == b
            ),
            None,
        )
        if started and (not verified or started["seq"] > verified["seq"]):
            verified = None
        if active and verified and active["seq"] < verified["seq"]:
            active = None
        reasons = []
        if p["enabled"]:
            try:
                self._bound_roles(profile)
            except ValueError as exc:
                reasons.append(str(exc))
                verified = None
        if not self.frozen:
            reasons.append("freeze the controller before installation")
        if self.controller.is_relative_to(self.root):
            reasons.append(
                "controller must run from a pinned copy outside the candidate worktree"
            )
        if not p["enabled"]:
            reasons.append("profile disabled")
        card = verified and verified["data"].get("card")
        if not card:
            verified = None
            try:
                card = self.installation_card(profile, inspect_default=inspect_default)
            except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
                reasons.append(str(exc))
        if active and active["data"].get("card") != card:
            active = None
        if not verified:
            reasons.append("real installation probes have not passed")
        if not active:
            reasons.append("Owner activation is absent or stale")
        return {
            "profile": profile,
            "verified": bool(verified) and p["enabled"],
            "active": bool(active and verified)
            and p["enabled"]
            and not self.controller.is_relative_to(self.root)
            and self.frozen,
            "binding_hash": b,
            "reasons": reasons,
            "role_launches": 0,
            "decision_card": card,
        }

    def activate(self, profile, source):
        s = self.store(".installation-" + profile)
        with s.lock():
            report = self.doctor(profile)
            if not report["verified"]:
                raise ValueError("real installation verification required")
            card = report["decision_card"]
            record = resolve_decision(self.config, source, card, self.root)
            s.observe(
                "installation-active",
                {"binding_hash": report["binding_hash"], "decision": record, "card": card},
                {"human-source": encoded(record)},
            )
        return self.doctor(profile)

    def _capabilities(self, profile):
        return adapter_call(self.config["sandbox"], {
            "protocol": 1, "operation": "quota-capabilities", "profile": profile,
            "root": str(self.root),
        }, cwd=self.root)

    def installation_card(self, profile, *, capabilities=None, inspect_default=True):
        limits = self.config.get("quotas")
        if (capabilities is None and limits and "tokens" not in limits["R2"]
                and inspect_default and self.frozen and self.config["profiles"][profile]["enabled"]):
            try:
                capabilities = self._capabilities(profile)
            except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
                raise ValueError("quotas.R2.tokens: default unavailable, set a manual limit") from exc
        policy = quota_policy(self.config, capabilities)
        owners = {
            a["owner_id"]
            for a in self.config["authorities"]
            if "activate" in a["actions"]
        }
        if len(owners) != 1:
            raise ValueError("activation requires one explicitly configured Owner")
        return {
            "owner_id": next(iter(owners)),
            "action": "activate",
            "scope": [profile],
            **policy,
            "subject_hash": digest({"binding": self.binding_hash(profile), **policy}),
        }

    def source_entries(self):
        result = {}
        names = (
            subprocess.check_output(
                ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                cwd=self.root,
            )
            .decode()
            .split("\0")
        )
        for name in sorted(set(names) - {""}):
            if name.startswith(("handoffs/", "openspec/changes/", "openspec/specs/")):
                continue
            path = safe_file(self.root / name, self.root, missing=True)
            if path.exists():
                result[name] = {
                    "sha256": digest(path.read_bytes()),
                    "mode": path.stat().st_mode & 0o777,
                }
            else:
                result[name] = None
        return result

    def source_snapshot(self, paths=None):
        if paths is None:
            return digest(self.source_entries())
        return digest(
            {p: digest(safe_file(self.root / p, self.root).read_bytes()) for p in paths}
        )

    def _state(self, store, *, events=None):
        if events is None:
            events = store.events()
        event = next(
            (
                e
                for e in reversed(events)
                if e["kind"] == "state"
                or e["kind"] in ("decision-consumed", "package-consumed", "execution-started")
                and "state" in e["data"]
            ),
            None,
        )
        state = (
            dict(
                event["data"]["state"]
                if event["kind"] in ("decision-consumed", "package-consumed", "execution-started")
                else event["data"]
            )
            if event
            else {
                "state": "blocked",
                "reason": "not prepared",
                "stage": None,
                "execution_id": None,
                "role_launches": 0,
                "next_action": None,
                "profile": "product",
            }
        )

        # Older snapshots carried the consumed action into later stages.
        # Normalize the projection only, leaving the original events intact.
        if state["state"] not in ("waiting", "interrupted") and state.get("decision_action"):
            state["decision_action"] = None

        # Older stops offered resume even though there was no step to resume.
        # Interrupted executions are reconciled separately using the receipt.
        if (state["state"] == "waiting" and state.get("decision_action") == "resume"
                and state.get("pending_plan") is None):
            state["decision_action"] = None

        # A receipt is durable before the supervisor saves the state transition.
        if state.get("execution_id"):
            for item in reversed(events):
                data = item["data"]
                if (item["kind"] == "execution-completed"
                        and data["execution_id"] == state["execution_id"]
                        and data.get("model_identity") == "conflict"):
                    state.update(state="blocked", reason=data["reason"], model_conflict=True,
                                 last_receipt=item["hash"], decision_action=None, next_action=None)
                    break
        return state

    def _save(self, store, state):
        store.observe("state", state)
        return dict(state)

    @staticmethod
    def _pause_view(state, package):
        """Only the response carries the question from the verified role result."""
        if state["state"] != "waiting" or state.get("reason") != "PAUSED":
            return state
        question = package.get("question")
        return dict(state, question=question if isinstance(question, str) and question.strip() else None)

    def _ceiling(self, store, state):
        if state["role_launches"] >= int(self.cfg.get("CHAIN_MAX_DISPATCH") or "12"):
            return "dispatch ceiling"
        if state["pending_plan"]["stage"] == "critic":
            path = store.path / "chain.log"
            log = path.read_text() if path.exists() else ""
            rounds = [
                json.loads(line.split(" | CRITIC-ROUND ", 1)[1])["round"]
                for kind, line in route.journal_events(log)
                if kind == "CRITIC-ROUND"
            ]
            if max([0, *rounds]) >= int(self.cfg.get("CHAIN_MAX_CRITIC_ROUNDS") or "5"):
                return "critic ceiling"
        return None

    def _r1_view(self, c, state, history):
        """A consumed decision authorizes just the displayed batch, even after restart."""
        ceiling = self._ceiling(self.store(c.path), state)
        if ceiling:
            return dict(state, state="waiting", reason=ceiling, next_action=None,
                        pending_plan=None, decision_action=None)
        pending = dict(state, state="waiting", reason=R1_CONFIRM, next_action=None,
                       decision_action="resume")
        card = self._card(c, pending, "resume")
        permissions = state.get("permissions")
        if permissions:
            decision = next((e for e in reversed(history)
                             if e["kind"] == "owner-decision" and e["hash"] == permissions[-1]), None)
            if decision and decision["data"]["card"] == card:
                validate_decision(decision["data"]["record"], card, self.config["authorities"])
                return state
        return dict(pending, decision_card=card)

    def status(self, change, *, retry_recovery=False):
        s = self.store(change)
        with s.lock():
            history = s.events()
            state = self._state(s, events=history)
            ledger = Quota(history)
            if ledger.policy:
                state["quota"] = ledger.view()
            report = self.doctor(state["profile"], inspect_default=False)
            if not report["active"]:
                return dict(
                    state,
                    state="blocked",
                    decision_action=None,
                    reason="installation not active",
                    next_action=None,
                )
            card = report.get("decision_card")
            if (ledger.legacy or ledger.violation or
                    (ledger.policy and card and ledger.subject != digest([card["quotas"], card["r2_source"]]))):
                reason = "quota violation" if ledger.violation else "quota policy changed"
                return dict(state, state="blocked", reason=reason, next_action=None, decision_action=None)
            if ledger.pending and "check_hash" in ledger.pending:
                return dict(state, state="interrupted", reason="quota unresolved", decision_action=None,
                            next_action="next" if ledger.pending["embedded"] else "verify")
            if s.pending_transaction():
                return dict(
                    state,
                    state="blocked",
                    decision_action=None,
                    reason="archive recovery required",
                    next_action="archive",
                )
            if not retry_recovery:
                if history and history[-1]["kind"] == "recovery-stopped":
                    stop = history[-1]["data"]
                    interrupted = stop.get("interrupted", False)
                    return dict(state, state="interrupted" if interrupted else "blocked",
                                reason=stop["reason"], next_action="verify" if interrupted else None,
                                decision_action=None)
            if s.pending_publication():
                return dict(state, state="interrupted", reason="unfinished publication",
                            next_action="next", decision_action=None)
            if state["state"] == "complete":
                return state
            c = load_contract(change, root=self.root)
            if state.get("model_conflict"):
                return state
            if (
                state.get("reviewed_code")
                and state["reviewed_code"] != self.source_snapshot()
            ):
                return dict(
                    state,
                    state="blocked",
                    decision_action=None,
                    reason="reviewed code changed",
                    next_action="verify",
                )
            if state.get("contract_hash") and (
                state["contract_hash"] != c.contract_hash
                or state.get("binding_hash") != self.binding_hash(state["profile"])
            ):
                return dict(
                    state,
                    state="blocked",
                    decision_action=None,
                    reason="contract or installation changed",
                    next_action="critic",
                )
            if ledger.policy and state["quota"]["exhausted"] and state["state"] != "interrupted":
                needs_work = (_ready_role(state) or state.get("decision_action") == "resume"
                              or (state.get("decision_action") == "accept"
                                  and not self.check_results(c, state)["observed"]))
                if needs_work and state["state"] != "running":
                    return dict(state, state="blocked", decision_action=None,
                                next_action=None, reason="quota exhausted")
            if c.fields["Autonomy Level"] == "R1" and _ready_role(state):
                return self._r1_view(c, state, history)
            if state["state"] == "running":
                try:
                    os.kill(state["supervisor_pid"], 0)
                except ProcessLookupError:
                    state.update(state="interrupted")
            if state["state"] == "interrupted":
                completed = next(
                    (
                        e
                        for e in reversed(history)
                        if e["kind"] == "execution-completed"
                        and e["data"]["execution_id"] == state["execution_id"]
                    ),
                    None,
                )
                usable = bool(completed and completed["data"]["exit_code"] != 0)
                reason = "supervisor lost, reconcile observed result before resuming"
                if usable:
                    reason = completed["data"].get("failure") or "execution-failed"
                if completed and completed["data"]["exit_code"] == 0:
                    try:
                        if completed["data"].get("failure"):
                            raise ValueError(completed["data"]["failure"])
                        recovered = admission._json(
                            s.blob(completed["blobs"]["stdout"]).decode()
                        )
                        self._role_evidence(s, recovered, completed["data"])
                        usable = True
                        reason = "confirmed result available for recovery by next"
                    except (ValueError, OSError, KeyError, TypeError) as exc:
                        reason = str(exc)
                state.update(
                    state="blocked" if completed and not usable else "interrupted",
                    reason=reason,
                    next_action="verify" if not completed else (
                        "next" if usable and completed["data"]["exit_code"] == 0 else None
                    ),
                    decision_action="resume" if usable else None,
                )
                if completed:
                    state["last_receipt"] = completed["hash"]
                    if usable and ledger.policy and state["quota"]["exhausted"]:
                        # next can consume a successful receipt, never start another attempt.
                        state["decision_action"] = None
                        if completed["data"]["exit_code"] != 0:
                            state.update(state="blocked", reason="quota exhausted")
            if state["state"] in ("waiting", "interrupted") and state.get(
                "decision_action"
            ):
                state["decision_card"] = self._card(c, state, state["decision_action"])
                if state["state"] == "waiting" and state["reason"] == "PAUSED":
                    # last_receipt was verified by receive and committed with this transition.
                    receipt = next((e for e in reversed(history)
                                    if e["hash"] == state["last_receipt"]), None)
                    if (not receipt or receipt["kind"] != "execution-completed"
                            or receipt["data"]["execution_id"] != state["execution_id"]):
                        raise ValueError("missing or mismatched pause receipt")
                    package = admission._json(s.blob(receipt["blobs"]["stdout"]).decode())
                    state = self._pause_view(state, package)
            if state.get("reviewed_code"):
                pair = self._model_pair(s, state)
                if pair:
                    state["model_pair"] = pair
            return state

    def _pinned_source_bytes(self, sources):
        documents = {}
        for source in sources:
            blob = source["pinned"]
            if blob not in documents:
                origin = self.root if source["ref"].startswith("repo:") else self.root / self.cfg["PRODUCT_KB_PATH"]
                documents[blob] = subprocess.check_output(
                    ["git", "-C", str(origin), "cat-file", "blob", blob]
                )
        return documents

    def prepare(self, change, profile, target_files):
        c = load_contract(change, root=self.root)
        s = self.store(change)
        if not c.path.is_dir() or c.path.parent != self.root / "openspec/changes":
            raise ValueError("native execution requires an active change directory")
        report = self.doctor(profile, inspect_default=False)
        if not report["active"]:
            raise ValueError("installation not active")
        card = report.get("decision_card") or self.installation_card(profile, inspect_default=False)
        target_files = admission.check_targets(
            str(self.root),
            target_files,
            [
                str(c.path),
                str(self.config_path),
                ".aef/policies/chain.env",
                "PROJECT.md",
                ".git",
                "openspec",
                "handoffs",
            ]
            + [
                source["path"]
                for source in c.sources
                if source["ref"].startswith("repo:")
            ]
            + [str(path) for path in self.protected_paths()],
        )
        for target in target_files:
            file = safe_file(self.root / target, self.root, missing=True)
            if file.exists() and file.stat().st_nlink > 1:
                raise ValueError("hardlinked write target")
        roots = self.config["profiles"][profile]["write_roots"]
        if any(not any(Path(p).is_relative_to(r) for r in roots) for p in target_files):
            raise ValueError("target outside profile")
        with s.lock():
            previous = self._state(s)
            ledger = Quota(s.events())
            if ledger.pending or ledger.violation or ledger.legacy:
                raise ValueError("unresolved quota history")
            if ledger.policy and (ledger.policy != card["quotas"] or
                                  ledger.subject != digest([card["quotas"], card["r2_source"]])):
                raise ValueError("quota policy changed, restore the original installation")
            if s.pending_publication() or previous["state"] in ("running", "interrupted"):
                raise ValueError("unresolved execution")
            if previous.get("contract_hash") == c.contract_hash and previous.get(
                "binding_hash"
            ) == self.binding_hash(profile):
                raise ValueError("new critique requires changed contract or bindings")
            rel = str(c.path.relative_to(self.root))
            declaration = {
                "spec": c.path.name,
                "sdd_ref": rel,
                "admission": {"target_files": target_files},
            }
            atomic(s.path / "orchestrator.json", encoded(declaration))
            inputs = {
                "level": c.fields["Autonomy Level"],
                "quotas": card["quotas"],
                "quota_subject": digest([card["quotas"], card["r2_source"]]),
                "contract": c.contract_hash,
                "sources": c.sources,
                "targets": target_files,
                "binding": self.binding_hash(profile),
            }
            originals = {
                "contract": c.text.encode(),
                "declaration": encoded(declaration),
            }
            originals.update(
                {
                    "contract/" + name: safe_file(c.path / name, self.root).read_bytes()
                    for name in c.files
                }
            )
            documents = self._pinned_source_bytes(c.sources)
            for source in c.sources:
                originals["source/" + source["ref"]] = documents[source["pinned"]]
            s.observe("prepared", inputs, originals)
            prepared = self._save(
                s,
                {
                    "state": "ready",
                    "reason": "new contract",
                    "next_action": "critic",
                    "stage": "critic",
                    "task": rel,
                    "profile": profile,
                    "contract_hash": c.contract_hash,
                    "binding_hash": self.binding_hash(profile),
                    "inputs_hash": digest(inputs),
                    "target_files": target_files,
                    "execution_id": None,
                    "role_launches": previous["role_launches"],
                    "iteration": 1,
                    "pending_plan": {"stage": "critic", "iteration": 1},
                },
            )
            return self.status(change) if c.fields["Autonomy Level"] == "R1" else prepared

    def _card(self, c, state, action):
        # Human acceptance includes exact results, code and explanation, not only the planned contract.
        subject = {
            "contract": c.contract_hash,
            "binding": state["binding_hash"],
            "targets": state["target_files"],
        }
        if action in ("accept", "resume"):
            subject.update(
                execution_id=state.get("execution_id"),
                material=c.material_hash,
                code=self.source_snapshot(),
                result=state.get("last_receipt"),
                audit_inputs={
                    "material": c.material_hash,
                    "receipt": state.get("last_receipt"),
                    "checks": self.check_results(c, state)["receipts"],
                },
            )
        card = {
            "owner_id": c.fields["Owner"],
            "action": action,
            "scope": [r["id"] for r in c.requirements],
        }
        if action == "resume" and state["reason"] == R1_CONFIRM:
            role = state["pending_plan"]["stage"]
            card["r1_step"] = {
                "role": role,
                "iteration": state["pending_plan"]["iteration"],
                "launch": state["role_launches"] + 1,
                "profile": state["profile"],
                "write_files": state["target_files"] if role == "producer" else [],
                "verify_missing": role == "reviewer",
            }
            subject.update(r1_step=card["r1_step"], plan=state["pending_plan"],
                           prepared=self.store(c.path).latest("prepared")["hash"])
        card["subject_hash"] = digest(subject)
        return card

    def record_decision(self, change, source):
        s = self.store(change)
        c = load_contract(change, root=self.root)
        with s.lock():
            state = self.status(change)
            if not state.get("decision_card"):
                raise ValueError("no fresh pending human decision")
            state.pop("decision_card", None)
            state.pop("model_pair", None)
            state.pop("question", None)
            state.pop("quota", None)
            action = state["decision_action"]
            if action == "accept":
                self.require_full_result(c, state)
                state["acceptance_audit"] = s.export()
                self._save(s, state)
            card = self._card(c, state, action)
            record = resolve_decision(self.config, source, card, self.root)
            self._save(s, state)
            event = s.observe(
                "owner-decision",
                {"record": record, "card": card, "source": source},
                {"source": encoded(record)},
            )
            return {"decision_id": event["event_hash"], "card": card}

    def _decision(self, s, c, state, ident, action):
        event = next(
            (
                e
                for e in s.events()
                if e["hash"] == ident and e["kind"] == "owner-decision"
            ),
            None,
        )
        if not event:
            raise ValueError("unknown human decision")
        if event["data"]["card"] != self._card(c, state, action):
            raise ValueError("stale or foreign human decision")
        validate_decision(
            event["data"]["record"], event["data"]["card"], self.config["authorities"]
        )
        return event

    def resume(self, change, decision_id):
        s = self.store(change)
        c = load_contract(change, root=self.root)
        with s.lock():
            state = self._state(s)
            if any(
                e["kind"] == "decision-consumed" and e["data"]["id"] == decision_id
                for e in s.events()
            ):
                return self.status(change)
            if s.pending_publication():
                raise ValueError("complete publication before a decision")
            visible = self.status(change)
            if visible["state"] not in ("waiting", "interrupted"):
                raise ValueError("not waiting for a fresh decision")
            action = visible.get("decision_action")
            if not action:
                if visible["state"] == "interrupted":
                    raise ValueError(
                        "unresolved execution outcome, automatic repetition forbidden"
                    )
                raise ValueError("not waiting for a fresh decision")
            self._decision(s, c, state, decision_id, action)
            if action in ("architecture", "resume"):
                state.setdefault("permissions", []).append(decision_id)
            if visible["state"] == "interrupted":
                event = next(
                    (
                        e
                        for e in reversed(s.events())
                        if e["kind"] == "execution-completed"
                        and e["data"]["execution_id"] == state["execution_id"]
                    ),
                    None,
                )
                if not event:
                    raise ValueError(
                        "unresolved execution outcome, automatic repetition forbidden"
                    )
                if event["data"]["exit_code"] != 0:
                    state.update(
                        state="ready",
                        next_action=state["stage"],
                        decision_action=None,
                        reason="observed failed execution, retry approved",
                        repeat_reason={"failed_receipt": event["hash"]},
                    )
                    s.observe(
                        "decision-consumed",
                        {"id": decision_id, "action": "resume", "state": state},
                    )
                    return self.status(change) if c.fields["Autonomy Level"] == "R1" else state
                package = admission._json(s.blob(event["blobs"]["stdout"]).decode())
                result = self.receive(
                    change,
                    package,
                    {"event_hash": event["hash"], "blobs": event["blobs"]},
                )
                s.observe(
                    "decision-consumed",
                    {"id": decision_id, "action": "resume", "state": result},
                )
                return self.status(change) if c.fields["Autonomy Level"] == "R1" else result
            if state.get("reason") == "PARTIAL-COMPLETE":
                raise ValueError(
                    "partial completion requires a new full contract and critique"
                )
            if action == "architecture":
                state["architecture_decision"] = decision_id
            elif action == "accept":
                state["acceptance_decision"] = decision_id
                state["pending_plan"] = {"stage": "archive"}
            elif state.get("pending_plan") is None:
                raise ValueError("correct the blocking input before continuing")
            state.update(
                state="ready",
                decision_action=None,
                reason="human decision verified",
                next_action=state["pending_plan"]["stage"],
                repeat_reason={"decision": decision_id},
            )
            # One durable event commits both consumption and the resulting projection.
            s.observe(
                "decision-consumed",
                {"id": decision_id, "action": action, "state": state},
            )
            return self.status(change) if c.fields["Autonomy Level"] == "R1" else dict(state)

    def check_observed_scope(self, ctx):
        if ctx.native_receipt is None:
            raise ValueError("unobserved native package")
        data = ctx.native_receipt
        if data["exit_code"] != 0:
            raise ValueError("failed execution")
        changed = {
            p
            for p in set(data["before"]) | set(data["after"])
            if data["before"].get(p) != data["after"].get(p)
        }
        allowed = set(data["target_files"]) if ctx.stage == "producer" else set()
        if not changed <= allowed:
            raise ValueError("write outside observed target set")
        if data["after"] != self.source_entries():
            raise ValueError("source changed after observation")

    def _context(self, c, s, package, receipt, draft=None):
        cfg = dict(self.cfg)
        profile = self._state(s)["profile"]
        cfg["SPECIALIST_GATES"] = " ".join(
            g
            for g in ("nfr", "conformance", "security")
            if self.config["profiles"][profile]["gates"][g]["required"]
        )
        ctx = route.Context(str(self.root), cfg, dict(self.env))
        ctx.native_contract = c
        ctx.native_runtime = self
        ctx.native_receipt = receipt
        ctx.outdir = str(draft or s.path)
        ctx.sdd = str(c.path.relative_to(self.root))
        ctx.spec = c.path.name
        ctx.pkg = str(Path(ctx.outdir) / (package["stage"] + ".json"))
        ctx.raw = encoded(package)
        ctx.digest = digest(ctx.raw)
        atomic(ctx.pkg, ctx.raw)
        return ctx

    def _role_evidence(self, store, package, execution):
        """One preflight for ordinary delivery and every recovery entry point."""
        if execution.get("model_identity") == "conflict":
            raise ValueError(execution["reason"])
        if not role_package_ok(package, execution["role"], execution["model"]):
            raise ValueError("invalid role package")
        output = store.path / "outputs" / execution["execution_id"]
        try:
            if not isinstance(package.get("status"), str) or not package.get("artifact"):
                raise ValueError("missing package fields")
            evidence = {}
            substantive = False
            for name in package.get("evidence", []):
                file = safe_file(Path(name), output)
                raw = file.read_bytes()
                if not raw:
                    raise ValueError("empty evidence")
                evidence[str(file.relative_to(output))] = raw
                try:
                    duplicate = admission._json(raw.decode()) == package
                except ValueError:
                    duplicate = False
                substantive |= not duplicate
            if not substantive and (evidence or package["status"] not in ("paused", "escalated")):
                raise ValueError("no evidence independent of response")
            if package["stage"] == "explainer" and package["status"] == "explained":
                file = safe_file(Path(package["artifact"]), output)
                raw = file.read_bytes()
                if not raw.strip():
                    raise ValueError("empty explanation")
                evidence[str(file.relative_to(output))] = raw
            return evidence
        except (ValueError, OSError, KeyError, TypeError) as exc:
            raise ValueError("invalid role evidence: " + str(exc)) from exc

    def _revalidate(self, store, c, state, start):
        """Recovery completes the existing authorization. Never mint a new one."""
        if not start or "state" not in start["data"]:
            raise ValueError("insufficient data for automatic recovery")
        data = start["data"]
        request = admission._json(store.blob(start["blobs"]["request"]).decode())
        if (data["execution_id"] != state["execution_id"]
                or data["inputs_hash"] != state["inputs_hash"]
                or c.contract_hash != state["contract_hash"]
                or self.binding_hash(state["profile"]) != state["binding_hash"]
                or request["admission"] != read_json(store.path / "orchestrator.json")
                or data["state"]["target_files"] != state["target_files"]
                or data["state"]["profile"] != state["profile"]
                or data["state"]["task"] != state["task"]
                or digest(request) != data["request_hash"]):
            raise ValueError("execution inputs changed")
        if data["stage"] != "critic":
            if data["admission_hash"] != digest((store.path / "critic.input.json").read_bytes()):
                raise ValueError("critic admission changed")
            if data["state"].get("architecture_decision") not in data["state"].get("permissions", []):
                raise ValueError("missing architecture decision")
        for ident in data["state"].get("permissions", []):
            event = next((ev for ev in store.events() if ev["hash"] == ident
                          and ev["kind"] == "owner-decision"), None)
            if not event or not event["data"].get("source"):
                raise ValueError("decision source unavailable")
            old = event["data"]
            if old["card"]["action"] == "architecture" and self._card(c, state, "architecture") != old["card"]:
                raise ValueError("architecture scope changed")
            if resolve_decision(self.config, old["source"], old["card"], self.root) != old["record"]:
                raise ValueError("decision changed")
        return request

    def _stop_recovery(self, change, store, state, error, *, interrupted=False):
        failure = {"execution_id": state["execution_id"], "reason": str(error),
                   "interrupted": interrupted}
        last = store.events()[-1]
        if last["kind"] != "recovery-stopped" or last["data"] != failure:
            store.observe("recovery-stopped", failure)
        return self.status(change)

    def _recover(self, change, store, state, pending):
        start = store.latest("execution-started")
        if not start or "state" not in start["data"]:
            return dict(state, state="interrupted", reason="insufficient recovery data")
        c = self.read_contract(state["task"])
        request = self._revalidate(store, c, state, start)
        eid = state["execution_id"]
        completed = [ev for ev in store.events() if ev["kind"] == "execution-completed"
                     and ev["data"]["execution_id"] == eid]
        if not completed:
            if pending:
                raise ValueError("missing completed execution")
            # verify observes this exact attempt. It never consumes the answer.
            try:
                current = self.verify(change, retry_recovery=True)
            except (ValueError, OSError) as exc:
                return self._stop_recovery(change, store, state, exc, interrupted=True)
            if current["state"] != "interrupted":
                return current
            completed = [ev for ev in store.events() if ev["kind"] == "execution-completed"
                         and ev["data"]["execution_id"] == eid]
            if not completed:
                return current
        if len(completed) != 1:
            raise ValueError("conflicting execution observations")
        event, = completed
        observed = event["data"]
        if observed["exit_code"] != 0:
            return dict(self.status(change), reason=observed.get("failure") or "execution-failed")
        if observed.get("request_hash") != digest(request):
            raise ValueError("observation request mismatch")
        if observed["after"] != self.source_entries():
            raise ValueError("source changed after observation")
        package = admission._json(store.blob(event["blobs"]["stdout"]).decode())
        if pending:
            self._validate_observation(store, event, package, c, state)
            if pending["data"]["receipt"] != event["hash"]:
                raise ValueError("foreign publication")
            store.publish(pending, c.path)
        else:
            state = self.receive(change, package, {"event_hash": event["hash"], "blobs": event["blobs"]})
        if c.fields["Autonomy Level"] == "R1":
            return self.status(change)
        return self._pause_view(state, package)

    def _validate_observation(self, store, event, package, c, state):
        data = event["data"]
        if data.get("failure"):
            raise ValueError(data["failure"])
        files = self._role_evidence(store, package, data)
        if {key: digest(value) for key, value in files.items()} != data.get("artifacts"):
            raise ValueError("role evidence changed")
        if data["role"] in ("reviewer", "nfr", "security", "conformance", "docwriter", "explainer"):
            checks, problem = self._check_evidence(c, state)
            if problem:
                raise ValueError(problem)
            if package["status"] in ("approved", "documented", "explained") and not checks["passed"]:
                # NW-8: an eligible delivery exception still needs separate approval at archive.
                failed = {key for key, ok in checks["requirements"].items() if not ok}
                eligible = {rule["requirement_id"] for rule in self.config["exceptions"]
                            if rule["action"] == "archive"}
                if not failed or not failed <= eligible:
                    raise ValueError("failed checks block positive review")

    def receive(self, change, package, receipt=None):
        if package.get("stage") == "breakdown":
            raise ValueError(
                "PRE-CONTRACT: preliminary analysis is outside native execution"
            )
        s = self.store(change)
        c = load_contract(change, root=self.root)
        with s.lock():
            state = self._state(s)
            if receipt is None:
                raise ValueError(
                    "a package without an observed execution cannot advance"
                )
            data = s.verify_receipt(
                receipt, actor=package.get("stage"), inputs_hash=state["inputs_hash"]
            )
            if (
                c.contract_hash != state["contract_hash"]
                or self.binding_hash(state["profile"]) != state["binding_hash"]
            ):
                raise ValueError("inputs changed during execution")
            if data["execution_id"] != state["execution_id"]:
                raise ValueError("foreign execution")
            if (
                package.get("sdd_ref") != state["task"]
                or package.get("spec") != c.path.name
            ):
                raise ValueError("package names another task")
            prior = next(
                (
                    e
                    for e in s.events()
                    if e["kind"] == "package-consumed"
                    and e["data"]["execution_id"] == data["execution_id"]
                ),
                None,
            )
            raw = s.blob(receipt["blobs"]["stdout"])
            if admission._json(raw.decode()) != package:
                raise ValueError("package does not match observed bytes")
            ph = digest(raw)
            if prior:
                if prior["data"]["package_hash"] != ph:
                    raise ValueError("different bytes for consumed execution")
                return state
            if package.get("iteration") != state["iteration"]:
                raise ValueError("package iteration differs from execution")
            if data["package_hash"] != ph:
                raise ValueError("package does not match observer")
            event = next(item for item in s.events() if item["hash"] == receipt["event_hash"])
            self._validate_observation(s, event, package, c, state)
            with s.route_workspace() as draft:
                return self._route_transition(c, s, draft, package, data, receipt, state, ph)

    def _route_transition(self, c, s, draft, package, data, receipt, state, ph):
        publication = None
        ctx = self._context(c, s, package, data, draft)
        before_log = (
            (s.path / "chain.log").read_text()
            if (s.path / "chain.log").exists()
            else ""
        )
        try:
            outcome = reason = route.route(ctx)
        except route.StopChain as stop:
            outcome, reason = stop.code, stop.reason
        # A plan and a stop are mutually exclusive. Never guess which one to execute.
        if outcome is not None and ctx.plan is not None:
            ctx.plan = None
            outcome = reason = "conflicting route outcomes"
        new_log = (draft / "chain.log").read_text()[len(before_log):].replace(str(draft), str(s.path))
        state.update(
            last_receipt=receipt["event_hash"],
            pending_plan=ctx.plan,
            next_action=None,
        )
        if outcome == "PAUSED":
            state.update(
                state="waiting",
                reason=outcome,
                decision_action="resume",
                pending_plan={"stage": package["stage"], "iteration": state["iteration"]},
            )
        elif ctx.plan:
            state.update(
                state="ready",
                stage=ctx.plan["stage"],
                next_action=ctx.plan["stage"],
                decision_action=None,
                reason="route plan",
                iteration=ctx.plan["iteration"],
            )
            if package["stage"] == "producer" and package["status"] == "produced":
                state["review_plan"] = dict(ctx.plan)
                state["produced_code"] = data["after"]
                state["producer_execution"] = data["execution_id"]
                state.pop("reviewed_code", None)
            if package["stage"] == "critic":
                state.update(
                    state="waiting",
                    reason="architecture approval required",
                    decision_action="architecture",
                    next_action=None,
                )
            if package["stage"] == "reviewer" and package["status"] == "approved":
                state["reviewed_code"] = self.source_snapshot()
                state["reviewer_execution"] = data["execution_id"]
            if package["status"] == "rejected":
                state.pop("reviewed_code", None)
                state["repeat_reason"] = {"rejected_receipt": receipt["event_hash"]}
        elif outcome == "EXPLAINED":
            output = s.path / "outputs" / data["execution_id"]
            explanation = safe_file(Path(package["artifact"]), output).read_bytes()
            if not explanation.strip():
                raise ValueError("empty independent explanation")
            publication = (safe_file(c.path / "acceptance.md", self.root, missing=True), explanation)
            state.update(
                state="waiting",
                reason="acceptance required",
                decision_action="accept",
            )
        elif outcome == "PARTIAL-COMPLETE":
            state.update(
                state="waiting",
                reason="PARTIAL-COMPLETE",
                decision_action=None,
                next_action="revise-contract",
            )
        elif outcome in ("ESCALATED", "CRITIC", "CRITIC-LIMIT", "ESCALATE", "CEILING"):
            state.update(state="waiting", reason=reason, decision_action=None)
        else:
            state.update(
                state="blocked",
                reason=reason or "router refused result",
                decision_action=None,
            )
        plan = s.publication_plan(draft, publication)
        s.observe(
            "package-consumed",
            {
                "execution_id": data["execution_id"],
                "package_hash": ph,
                "receipt": receipt["event_hash"],
                "plan": plan,
                "state": state,
            },
            {"route-log": new_log.encode()},
        )
        s.publish(s.latest("package-consumed"), c.path)
        return dict(state)

    def run(self, change):
        """Advance a prepared change until the first stop or loss of continuity."""
        cursor = _RunCursor()
        while True:
            before = cursor.position
            current = self._step(change, cursor=cursor)
            if cursor.position == before:
                return current

    def next(self, change, *, profile="product", target_files=None):
        return self._step(change, profile=profile, target_files=target_files)

    def _step(self, change, *, profile="product", target_files=None, cursor=None):
        s = self.store(change)
        def save_stop(state):
            self._save(s, state)
            return self.status(change)

        # Observe before waiting for the lock. Between steps use the position
        # captured by this run, never a fresh one that might include another client.
        seen = cursor.position if cursor is not None else None
        if seen is None:
            seen = _journal_position(s)
        with s.lock():
            if _journal_position(s) != seen:
                return self.status(change)
            current = self.status(change, retry_recovery=cursor is None)
            if cursor is not None and not _ready_role(current):
                return current
            selected = (
                current.get("profile", profile)
                if self._state(s).get("task")
                else profile
            )
            if not self.doctor(selected, inspect_default=False)["active"]:
                return current
            state = self._state(s)
            if current["state"] == "interrupted":
                pending = Quota(s.events()).pending
                if pending and "check_hash" in pending:
                    if pending["embedded"]:
                        self.verify(change)
                        return self.status(change)
                    return current
                try:
                    return self._recover(change, s, state, s.pending_publication())
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    return self._stop_recovery(change, s, state, exc)
            if state.get("task") is None:
                if target_files is None:
                    return dict(current, reason="explicit target_files required")
                state = self.prepare(change, profile, target_files)
            elif target_files is not None and current["state"] in (
                "waiting",
                "blocked",
            ):
                state = self.prepare(change, profile, target_files)
            elif current["state"] != "ready":
                return current
            c = load_contract(change, root=self.root)
            if state["state"] != "ready":
                return state
            if state["pending_plan"]["stage"] != "archive" and Quota(s.events()).view()["exhausted"]:
                return self.status(change)
            stage = state["pending_plan"]["stage"]
            if stage == "archive":
                return self.archive(change)
            if stage not in ROLES:
                raise ValueError("unknown route plan")
            ceiling = self._ceiling(s, state)
            if ceiling:
                state.update(state="waiting", reason=ceiling, next_action=None,
                             pending_plan=None, decision_action=None)
                return save_stop(state)
            if stage != "critic":
                ctx = route.Context(str(self.root), dict(self.cfg), dict(self.env))
                ctx.native_contract = c
                ctx.native_runtime = self
                ctx.pkg = str(s.path / "next.json")
                atomic(ctx.pkg, b"{}")
                ctx.outdir = str(s.path)
                ctx.sdd = state["task"]
                ctx.spec = c.path.name
                route.check_critic_input(ctx, "next")
            if stage == "reviewer" and not self.check_results(c, state)["observed"]:
                self.verify(change, missing_only=True)
                ledger = Quota(s.events())
                if ledger.pending or ledger.violation or ledger.view()["exhausted"]:
                    return self.status(change)
                _, problem = self._check_evidence(c, state)
                if problem:
                    state.update(
                        state="blocked",
                        reason=problem,
                        next_action=None,
                    )
                    return save_stop(state)
            key = stage.upper()
            model = self.cfg.get("MODEL_" + key, "")
            wrapper = self.cfg.get("WRAPPER_" + key, "")
            if not model or "{{" in model or not wrapper or "{{" in wrapper:
                raise ValueError("role binding incomplete")
            if stage not in self._bound_roles(state["profile"]):
                raise ValueError("role outside the active profile")
            command = self.wrapper_path(wrapper)
            if not command:
                raise ValueError("wrapper is not executable")
            source_texts = {
                blob: raw.decode("utf-8", errors="replace")
                for blob, raw in self._pinned_source_bytes(c.sources).items()
            }
            eid = uuid.uuid4().hex
            output = s.path / "outputs" / eid
            output.mkdir(parents=True)
            before = self.source_entries()
            state.update(
                state="running",
                stage=stage,
                execution_id=eid,
                supervisor_pid=os.getpid(),
                next_action=None,
            )
            budget = Quota(s.events()).budget()
            state["role_launches"] += 1
            request = {
                "budget": budget,
                "protocol": 1,
                "execution_id": eid,
                "role": stage,
                "model": model,
                "fresh_context": True,
                "input_manifest": {
                    "contract_hash": c.contract_hash,
                    "files": c.files,
                    "sources": c.sources,
                },
                "source_texts": source_texts,
                "admission": read_json(s.path / "orchestrator.json"),
                "admission_sha256": __import__("hashlib")
                .sha256((s.path / "orchestrator.json").read_bytes())
                .hexdigest(),
                "prompt": route.native_prompt(stage, state["iteration"]),
                "repeat_reason": state.get("repeat_reason"),
                "trusted_checks": self.check_results(c, state),
                "contract": c.text,
                "target_files": state["target_files"] if stage == "producer" else [],
                "output_dir": str(output),
                "profile": state["profile"],
                "limits": {
                    k: v for k, v in self.cfg.items() if k.startswith("CHAIN_MAX_")
                },
                "evidence_tree": self.source_snapshot(),
                "fingerprint_command": [
                    sys.executable,
                    str(self.controller / "aef.py"),
                    "--root",
                    str(self.root),
                    "fingerprint",
                ],
                "task": state["task"],
                "spec": c.path.name,
                "iteration": state["iteration"],
            }
            input_bytes = {"request": encoded(request)}
            input_bytes.update(
                {
                    "source/"
                    + name: safe_file(self.root / name, self.root).read_bytes()
                    for name, value in before.items()
                    if value is not None
                }
            )
            s.observe(
                "execution-started",
                {
                    "execution_id": eid,
                    "stage": stage,
                    "model": model,
                    "provider_usage": None,
                    "budget": budget,
                    "inputs_hash": state["inputs_hash"],
                    "supervisor_pid": os.getpid(),
                    "state": state,
                    "request_hash": digest(request),
                    "admission_hash": (digest((s.path / "critic.input.json").read_bytes())
                                       if stage != "critic" else None),
                    "before": before,
                    "task": state["task"],
                    "worktree_id": s.worktree_id,
                    "repeat_reason": state.get("repeat_reason"),
                },
                input_bytes,
            )
        # Do not hold the task lock while a subprocess is executing: a repeated next can observe running.
        try:
            result = run_protected(
                self.config,
                [command],
                request,
                root=self.root,
                write_files=request["target_files"],
                output_dir=output,
                protected=self.protected_paths(),
                read_denied=[self.base, *self.config["decision_source"]["roots"]],
            )
        except subprocess.TimeoutExpired as exc:
            result = {"exit_code": None, "stdout": "", "stderr": str(exc)}
        except (ValueError, OSError) as exc:
            result = {"exit_code": 127, "stdout": "", "stderr": str(exc)}
        if cursor is None and c.fields["Autonomy Level"] != "R1":
            outcome = self._finish_execution(change, result)
            quota = Quota(s.events()).view()
            return self.status(change) if quota["exhausted"] else dict(outcome, quota=quota)

        # Only the publication and its snapshot share this lock. A second
        # caller can still observe running while the external role executes.
        with s.lock():
            self._finish_execution(change, result)
            snapshot = self.status(change)
            if (cursor is not None and _ready_role(snapshot) and snapshot.get("execution_id") == eid
                    and snapshot["role_launches"] == current["role_launches"] + 1):
                consumed = s.latest("package-consumed")
                if consumed and consumed["data"]["execution_id"] == eid:
                    cursor.position = _journal_position(s)
            return snapshot

    def _finish_execution(self, change, result, *, reconciled=False):
        s = self.store(change)
        c = load_contract(change, root=self.root)
        state = self._state(s)
        eid = state["execution_id"]
        started = next(
            e
            for e in reversed(s.events())
            if e["kind"] == "execution-started" and e["data"]["execution_id"] == eid
        )
        request = admission._json(s.blob(started["blobs"]["request"]).decode())
        usage = measured_usage(started["data"], result)
        if usage is None:
            with s.lock():
                s.observe("execution-unresolved", {"execution_id": eid, "request_hash": digest(request)})
                state.update(state="interrupted", reason="quota unresolved", next_action="verify",
                             decision_action=None)
                return self._save(s, state)
        stage, model, before = (
            request["role"],
            request["model"],
            started["data"]["before"],
        )
        command = self.wrapper_path(self.cfg["WRAPPER_" + stage.upper()])
        code, stdout, stderr = (
            result.get("exit_code"),
            result.get("stdout", ""),
            result.get("stderr", ""),
        )
        malformed = not isinstance(stdout, str) or not isinstance(stderr, str)
        if malformed:
            # Account for the measured attempt even when its output cannot be used.
            stdout, stderr = "", "invalid observer response"
        try:
            package = admission._json(stdout)
        except ValueError:
            package = None
        error = failure_class(
            exit_code=code,
            package=package,
            rate_limited=result.get("rate_limited") is True,
        )
        with s.lock():
            after = self.source_entries()
            data = {
                "execution_id": eid,
                "actor": stage,
                "role": stage,
                "model": model,
                "inputs_hash": state["inputs_hash"],
                "contract_hash": c.contract_hash,
                "exit_code": code,
                "before": before,
                "after": after,
                "target_files": request["target_files"],
                "package_hash": digest(stdout.encode()),
                "command": [command],
                "executable_sha256": digest(Path(command).read_bytes()),
                "task": state["task"],
                "worktree_id": s.worktree_id,
                "environment_hash": digest(
                    {"platform": sys.platform, "python": sys.version}
                ),
            }
            binding = self.config["model_identity"]["bindings"][model]
            data.update(binding)
            data.update(model_evidence(result, binding))
            if data["model_identity"] == "conflict":
                error = data["reason"]
            data["request_hash"] = digest(request)
            data["usage"] = result["usage"]
            if malformed:
                error = "invalid observer response"
            if result.get("aborted") is True and code == 0:
                error = "aborted execution"
            if exceeds(started["data"], usage):
                error = "quota violation"
            blobs = {"stdout": stdout.encode(), "stderr": stderr.encode()}
            if not error:
                try:
                    files = self._role_evidence(s, package, data)
                    data["artifacts"] = {k: digest(v) for k, v in files.items()}
                    blobs.update({"output/" + k: v for k, v in files.items()})
                    changed = {n for n in set(before) | set(after) if before.get(n) != after.get(n)}
                    if not changed <= set(request["target_files"]):
                        raise ValueError("write outside observed target set")
                    data["deleted"] = sorted(n for n in changed if not after.get(n))
                    for name in changed - set(data["deleted"]):
                        content = safe_file(self.root / name, self.root).read_bytes()
                        if digest(content) != after[name]["sha256"]:
                            raise ValueError("source changed during observation")
                        blobs["after/" + name] = content
                    if stage == "producer" and package["status"] == "produced" and package.get("evidence_tree") != digest(after):
                        raise ValueError("stale producer evidence")
                except (ValueError, OSError) as exc:
                    error = str(exc)
            data["failure"] = error
            receipt = s.observe(
                "execution-completed", data, blobs
            )
            if error or reconciled:
                retryable = error in (
                    "launch-failed",
                    "rate-limited",
                    "execution-failed",
                )
                usable = error is None or retryable
                interrupted = reconciled and usable
                state.update(
                    state=(
                        "interrupted"
                        if interrupted
                        else "waiting" if retryable else "blocked"
                    ),
                    reason=error or "observed result recovered, next can finish the transition",
                    decision_action="resume" if usable else None,
                    next_action=None,
                    last_receipt=receipt["event_hash"],
                )
                saved = self._save(s, state)
                if error == "write outside observed target set":
                    raise ValueError(error)
                return saved
            try:
                return self._pause_view(self.receive(change, package, receipt), package)
            except (ValueError, OSError, KeyError) as exc:
                if s.pending_publication():
                    raise
                state.update(
                    state="blocked",
                    reason=str(exc),
                    next_action=None,
                    last_receipt=receipt["event_hash"],
                )
                self._save(s, state)
                raise

    def verify(self, change, *, missing_only=False, retry_recovery=False):
        store = self.store(change)
        position = _journal_position(store)
        with store.lock():
            if position != _journal_position(store):
                return self.status(change)
            return self._verify_locked(change, missing_only, retry_recovery)

    def _verify_locked(self, change, missing_only, retry_recovery):
        s = self.store(change)
        c = load_contract(change, root=self.root)
        state = self._state(s)
        if not self.doctor(state["profile"], inspect_default=False)["active"]:
            raise ValueError("installation not active")
        current = self.status(change, retry_recovery=retry_recovery)
        ledger = Quota(s.events())
        if ledger.violation or ledger.legacy or current["reason"] == "quota policy changed":
            raise ValueError(current["reason"])
        if ledger.pending and "check_hash" in ledger.pending:
            start = ledger.pending
            result = adapter_call(self.config["sandbox"], {
                "operation": "observe", "protocol": 1, "root": str(self.root),
                "execution_id": start["execution_id"], "request_hash": start["request_hash"],
            }, cwd=self.root)
            self._finish_check(s, start, result, c, state)
            return self.status(change)
        if current["state"] == "interrupted":
            if s.pending_publication() or any(
                ev["kind"] == "execution-completed" and ev["data"]["execution_id"] == state["execution_id"]
                for ev in s.events()
            ):
                return current
            started = next(
                e
                for e in reversed(s.events())
                if e["kind"] == "execution-started"
                and e["data"]["execution_id"] == state["execution_id"]
            )
            request = admission._json(s.blob(started["blobs"]["request"]).decode())
            observed = adapter_call(
                self.config["sandbox"],
                {
                    "protocol": 1,
                    "operation": "observe",
                    "execution_id": state["execution_id"],
                    "request_hash": digest(request),
                    "root": str(self.root),
                },
                cwd=self.root,
            )
            if observed.get("execution_id") != state["execution_id"] or observed.get(
                "request_hash"
            ) != digest(request):
                raise ValueError("observation belongs to another execution")
            with s.lock():
                current = self.status(change, retry_recovery=retry_recovery)
                if current["execution_id"] != state["execution_id"] or current["state"] != "interrupted":
                    raise ValueError("execution changed during observation")
                if any(ev["kind"] == "execution-completed"
                       and ev["data"]["execution_id"] == state["execution_id"] for ev in s.events()):
                    return current
                outcome = self._finish_execution(change, observed, reconciled=True)
                return self.status(change) if Quota(s.events()).view()["exhausted"] else outcome
        if current["reason"] == "reviewed code changed":
            if (
                c.contract_hash != state["contract_hash"]
                or self.binding_hash(state["profile"]) != state["binding_hash"]
            ):
                raise ValueError("changed contract or bindings require new critique")
            before, now = state.get("produced_code", {}), self.source_entries()
            changed = {p for p in set(before) | set(now) if before.get(p) != now.get(p)}
            if not changed <= set(state["target_files"]) or not state.get(
                "review_plan"
            ):
                raise ValueError("changed code exceeds admitted target files")
            with s.lock():
                state.pop("reviewed_code", None)
                state.pop("acceptance_decision", None)
                state.pop("acceptance_audit", None)
                state.update(
                    state="ready",
                    pending_plan=dict(state["review_plan"]),
                    stage=state["review_plan"]["stage"],
                    next_action=state["review_plan"]["stage"],
                    iteration=state["review_plan"]["iteration"],
                    decision_action=None,
                    repeat_reason={"changed_code": digest(now)},
                    reason="code changed, review required",
                )
                self._save(s, state)
        elif current["state"] in ("running", "blocked"):
            raise ValueError("fresh idle execution required")
        before = self.source_entries()
        results = []
        reqs = {r["id"] for r in c.requirements}
        profile = self.config["profiles"][state["profile"]]
        plan = admission.read_plan(c.text)
        scope = set(plan["allowed"]) if plan else reqs
        known = {event["data"]["check_hash"] for event in s.events()
                 if missing_only and event["kind"] == "verification"
                 and event["data"]["inputs_hash"] == state["inputs_hash"]
                 and event["data"]["code_hash"] == digest(before)}
        for check in profile["checks"]:
            if digest(check) in known:
                continue
            if not set(check["requirement_ids"]) <= reqs:
                raise ValueError("unknown check requirement")
            if not set(check["requirement_ids"]) <= scope:
                continue
            ledger = Quota(s.events())
            if ledger.view()["exhausted"]:
                if results:
                    break
                raise ValueError("quota exhausted")
            eid = uuid.uuid4().hex
            output = s.path / "checks" / eid
            output.mkdir(parents=True)
            inputs = dict(execution_id=eid, command=check["argv"], inputs_hash=state["inputs_hash"],
                          code_hash=digest(before), profile=state["profile"], budget=ledger.budget(check=True))
            attempt = dict(execution_id=eid, request_hash=digest(inputs), budget=inputs["budget"])
            start = dict(inputs, request_hash=attempt["request_hash"], check_hash=digest(check),
                         requirements=check["requirement_ids"], embedded=missing_only)
            s.observe("verification-started", start)
            try:
                result = run_protected(
                    self.config, check["argv"], {}, root=self.root, write_files=[],
                    output_dir=output, protected=self.protected_paths(), attempt=attempt,
                    read_denied=[self.base, *self.config["decision_source"]["roots"]],
                )
            except (OSError, ValueError, subprocess.TimeoutExpired):
                return self.status(change)
            receipt = self._finish_check(s, start, result, c, state)
            if receipt is None:
                return self.status(change)
            results.append({"requirements": check["requirement_ids"],
                            "passed": result["exit_code"] == 0, "receipt": receipt})
        return results

    def _finish_check(self, store, start, result, contract, state):
        usage = measured_usage(start, result)
        if usage is None:
            return None
        stale = (start["code_hash"] != self.source_snapshot()
                 or start["inputs_hash"] != state["inputs_hash"]
                 or contract.contract_hash != state["contract_hash"])
        aborted = stale or result.get("aborted") is True or exceeds(start, usage)
        receipt = store.observe(
            "verification-aborted" if aborted else "verification",
            dict(start, exit_code=result["exit_code"], usage=result["usage"], stale=stale),
            {key: str(result.get(key, "")).encode() for key in ("stdout", "stderr")},
        )
        if stale:
            raise ValueError("verification changed sources or inputs")
        return None if aborted else receipt

    def check_results(self, c, state):
        return self._check_evidence(c, state)[0]

    def _check_evidence(self, c, state):
        latest = {}
        stale = set()
        s = self.store(c.path)
        snapshot = self.source_snapshot()
        for event in s.events():
            d = event["data"]
            if event["kind"] != "verification":
                continue
            if d["inputs_hash"] == state["inputs_hash"] and d["code_hash"] == snapshot:
                latest[d["check_hash"]] = event
            else:
                stale.add(d["check_hash"])
        plan = admission.read_plan(c.text)
        all_ids = set(plan["allowed"]) if plan else {r["id"] for r in c.requirements}
        required = [
            check
            for check in self.config["profiles"][state["profile"]]["checks"]
            if set(check["requirement_ids"]) <= all_ids
        ]
        coverage = {rid for check in required for rid in check["requirement_ids"]}
        results = {rid: True for rid in coverage}
        for check in required:
            event = latest.get(digest(check))
            passed = bool(event and event["data"]["exit_code"] == 0)
            for rid in check["requirement_ids"]:
                results[rid] = results[rid] and passed
        missing = {digest(check) for check in required} - latest.keys()
        problem = None
        if not all_ids <= coverage or missing - stale:
            problem = "mandatory check evidence missing"
        elif missing:
            problem = "mandatory check evidence belongs to another revision"
        return {
            "passed": all_ids <= coverage
            and all(results.get(rid, False) for rid in all_ids),
            "observed": problem is None,
            "requirements": results,
            "receipts": sorted(e["hash"] for e in latest.values()),
        }, problem

    def require_full_result(self, c, state):
        if admission.read_plan(c.text) is not None:
            raise ValueError("partial contract cannot be accepted")
        s = self.store(c.path)
        rec = (
            read_json(s.path / "critic.input.json")
            if (s.path / "critic.input.json").exists()
            else None
        )
        issue = admission.record_issue(
            rec,
            state["task"],
            c.contract_hash,
            {"sources": c.sources, "contracts": [], "intent": None},
            None,
        )
        if issue or not rec or rec.get("version") != 2:
            raise ValueError("fresh full native admission required: " + str(issue))
        checks = self.check_results(c, state)
        if not checks["observed"]:
            raise ValueError("fresh mandatory checks missing")
        if not checks["passed"] and not self._recorded_exception(c, state, "archive"):
            raise ValueError("failed checks require a fresh scoped exception")
        if state.get("reviewed_code") != self.source_snapshot():
            raise ValueError("fresh independent review required")
        published = s.latest("explanation-published")
        explanation = safe_file(c.path / "acceptance.md", self.root).read_bytes()
        if not published or digest(explanation) != published["blobs"]["explanation"]:
            raise ValueError("independent explanation changed or missing")

    def _finish_archive(self, s, authorized):
        verify_export(authorized["audit"])
        if s.pending_transaction():
            s.recover_transaction()
        committed = any(
            e["kind"] == "transaction-commit"
            and e["data"]["identity"] == authorized["identity"]
            for e in s.events()
        )
        if not committed:
            raise ValueError("archive transaction is not committed")
        path = self.root / authorized["task"]
        if path.exists():
            for directory in sorted(
                [p for p in path.rglob("*") if p.is_dir()],
                key=lambda p: len(p.parts),
                reverse=True,
            ):
                directory.rmdir()
            path.rmdir()
        state = authorized["state"]
        state.update(
            state="complete",
            next_action=None,
            decision_action=None,
            reason="archived",
            audit=authorized["audit"],
        )
        saved = self._save(s, state)
        return dict(saved, quota=Quota(s.events()).view())

    def archive(self, change):
        s = self.store(change)
        # Every task in this worktree publishes into the same specification-fact.
        with self.store(".publication").lock(), s.lock():
            state = self._state(s)
            if state.get("state") == "complete":
                return dict(state, quota=Quota(s.events()).view())
            authorized = s.latest("archive-authorized")
            if authorized and (
                s.pending_transaction()
                or any(
                    e["kind"] == "transaction-commit"
                    and e["data"]["identity"] == authorized["data"]["identity"]
                    for e in s.events()
                )
            ):
                return self._finish_archive(s, authorized["data"])
            if not state.get("acceptance_decision"):
                raise ValueError("full Owner acceptance required")
            if self.status(change)["state"] != "ready":
                raise ValueError("fresh archive admission required")
            c = load_contract(change, root=self.root)
            self._decision(s, c, state, state["acceptance_decision"], "accept")
            self.require_full_result(c, state)
            from openspec import parse_delta, merged_text, validate

            if validate(c.path.name, root=self.root):
                raise ValueError("OpenSpec delta failed validation")
            changes = {}
            archive = self.root / "openspec/changes/archive" / c.path.name
            if archive.exists():
                raise ValueError("archive path already exists")
            for delta in sorted((c.path / "specs").glob("*/spec.md")):
                main = self.root / "openspec/specs" / delta.parent.name / "spec.md"
                ops, errors = parse_delta(delta)
                if errors:
                    raise ValueError(str(errors))
                text, count = merged_text(main, ops, delta.parent.name)
                changes[str(main)] = text.encode()
            files = [p for p in c.path.rglob("*") if p.is_file()]
            mapping = {str(file): archive / file.relative_to(c.path) for file in files}
            for file in files:
                safe_file(file, self.root)
                raw = file.read_bytes()
                s.save_blob(raw)
                dest = mapping[str(file)]
                projected = (
                    archive_projection(raw, file, dest, mapping, self.root)
                    if file.suffix == ".md"
                    else raw
                )
                changes[str(dest)] = projected
                changes[str(file)] = None
            s.observe(
                "archive-projection",
                {
                    "paths": {
                        k: str(v.relative_to(self.root)) for k, v in mapping.items()
                    }
                },
            )
            audit = s.export()
            verify_export(audit)
            authorized = {
                "identity": "archive:" + c.material_hash,
                "task": state["task"],
                "state": state,
                "audit": audit,
            }
            s.observe("archive-authorized", authorized)
            s.transaction(authorized["identity"], changes)
            return self._finish_archive(s, authorized)

    def _technical_result(self, c, state):
        checks = self.check_results(c, state)
        mandatory = []
        if state.get("model_conflict"):
            mandatory.append("model-identity")
        if not checks["observed"]:
            mandatory.append("check-evidence")
        if admission.read_plan(c.text) is not None:
            mandatory.append("full-admission")
        recpath = self.store(c.path).path / "critic.input.json"
        record = read_json(recpath) if recpath.exists() else None
        if admission.record_issue(
            record,
            state["task"],
            c.contract_hash,
            {"sources": c.sources, "contracts": [], "intent": None},
            None,
        ):
            mandatory.append("critic-admission")
        return {
            "technical_verdict": "passed" if checks["passed"] else "failed",
            "failed": sorted(
                r["id"]
                for r in c.requirements
                if not checks["requirements"].get(r["id"], False)
            ),
            "mandatory_failed": mandatory,
            "critical": False,
            "irreversible": False,
        }

    def _action_subject(self, c, state, action, result):
        return {
            "owner_id": c.fields["Owner"],
            "action": action,
            "scope": result["failed"],
            "subject_hash": digest(
                {
                    "contract": c.contract_hash,
                    "material": c.material_hash,
                    "code": self.source_snapshot(),
                    "binding": self.binding_hash(state["profile"]),
                    "action": action,
                    "result": result,
                    "checks": self.check_results(c, state)["receipts"],
                }
            ),
        }

    def _recorded_exception(self, c, state, action):
        result = self._technical_result(c, state)
        subject = self._action_subject(c, state, action, result)
        event = next(
            (
                e
                for e in reversed(self.store(c.path).events())
                if e["kind"] == "action-admission" and e["data"]["subject"] == subject
            ),
            None,
        )
        if not event or not event["data"]["result"]["allowed"]:
            return False
        from workflow_adapters import resolve_debt

        debts = admission._json(
            self.store(c.path).blob(event["blobs"]["debts"]).decode()
        )
        for debt in debts.values():
            if resolve_debt(self.config, debt["ref"], self.root) != debt:
                return False
        return True

    def action_admission(self, change, action, result=None, source=None):
        """Admission for a delivery caller. Never execute an external effect or trust a claimed pass."""
        from workflow_adapters import resolve_debt

        if action not in ("merge", "release", "archive"):
            raise ValueError("unknown delivery action")
        c = load_contract(change, root=self.root)
        s = self.store(change)
        state = self._state(s)
        observed = self._technical_result(c, state)
        if result is not None:
            if any(
                result.get(k) != observed[k] for k in ("technical_verdict", "failed")
            ):
                raise ValueError("claimed result differs from observations")
            # A delivery caller may add a stronger gate, never remove an observed one.
            observed["mandatory_failed"] = sorted(
                set(observed["mandatory_failed"])
                | set(result.get("mandatory_failed", []))
            )
            observed["critical"] = result.get("critical") is True
            observed["irreversible"] = result.get("irreversible") is True
        subject = self._action_subject(c, state, action, observed)
        if (
            observed["mandatory_failed"]
            or observed["critical"]
            and observed["irreversible"]
            or observed["technical_verdict"] == "passed"
        ):
            return evaluate_gate(observed, subject, self.config["exceptions"])
        card = dict(subject, action="exception", for_action=action)
        if source is None:
            return dict(
                evaluate_gate(observed, subject, self.config["exceptions"]),
                decision_card=card,
            )
        record = resolve_decision(self.config, source, card, self.root)
        checks = self.check_results(c, state)["requirements"]
        debts = {}
        for rule in self.config["exceptions"]:
            if (
                rule["requirement_id"] in observed["failed"]
                and rule["action"] == action
            ):
                debt = resolve_debt(self.config, rule["debt_ref"], self.root)
                if debt["owner_id"] != rule["owner_id"]:
                    raise ValueError("debt owner mismatch")
                debts[rule["requirement_id"]] = debt
        admitted = evaluate_gate(
            observed,
            subject,
            self.config["exceptions"],
            {"verified": True, "card": subject, "debts": debts, "conditions": checks},
        )
        s.observe(
            "action-admission",
            {"subject": subject, "result": admitted},
            {"source": encoded(record), "debts": encoded(debts)},
        )
        return admitted

    def verify_installation(self, profile, source):
        """Explicit commissioning. Only this command may run model-backed installation trials."""
        import tempfile

        if self.controller.is_relative_to(self.root) or not self.frozen:
            raise ValueError("run the pinned controller outside the candidate worktree")
        if not self.config["profiles"][profile]["enabled"]:
            raise ValueError("profile disabled")
        card = self.installation_card(profile, capabilities=self._capabilities(profile))
        try:
            human = resolve_decision(self.config, source, card, self.root)
        except ValueError as exc:
            raise ValueError(f"{exc}. Current installation card: {encoded(card).decode()}") from exc
        s = self.store(".installation-" + profile)
        binding = self.binding_hash(profile)
        with s.lock():
            archive_root = self.root / "openspec/changes/archive"
            before_archive = (
                {
                    str(p): digest(p.read_bytes())
                    for p in archive_root.rglob("*")
                    if p.is_file()
                }
                if archive_root.exists()
                else {}
            )
            cli = shutil.which("openspec")
            if not cli:
                raise ValueError("install official OpenSpec CLI 1.13.1")
            version = subprocess.run(
                [cli, "--version"], capture_output=True, text=True, check=True
            )
            if version.stdout.strip() != "1.13.1":
                raise ValueError("unsupported OpenSpec CLI version")
            validation = subprocess.run(
                [cli, "schema", "validate", "aef"],
                cwd=self.root,
                capture_output=True,
                text=True,
            )
            if validation.returncode:
                raise ValueError(
                    "installed OpenSpec schema is invalid: " + validation.stderr
                )
            s.observe(
                "installation-started",
                {"binding_hash": binding, "profile": profile},
                {
                    "schema-check": (validation.stdout + validation.stderr).encode(),
                    "source": encoded(human),
                },
            )
            p = self.config["profiles"][profile]
            bound = self._bound_roles(profile)
            for role in bound:
                if not self.wrapper_path(self.cfg.get("WRAPPER_" + role.upper(), "")):
                    raise ValueError("missing installed role wrapper: " + role)
            self._probe_protection(s, profile)
            for exception in self.config["exceptions"]:
                from workflow_adapters import resolve_debt

                debt = resolve_debt(self.config, exception["debt_ref"], self.root)
                ids = {rid for check in p["checks"] for rid in check["requirement_ids"]}
                if (
                    not set(exception["conditions"]) <= ids
                    or debt["owner_id"] != exception["owner_id"]
                ):
                    raise ValueError("invalid exception binding")
                s.observe(
                    "installation-debt",
                    {"requirement": exception["requirement_id"]},
                    {"source": encoded(debt)},
                )
            # Actual project commands execute under the installed protection, with separate writable output.
            for kind in ("prepare", "build", "checks"):
                commands = [c["argv"] for c in p[kind]] if kind == "checks" else p[kind]
                for command in commands:
                    output = s.path / "installation-commands" / uuid.uuid4().hex
                    output.mkdir(parents=True)
                    result = run_protected(
                        self.config,
                        command,
                        {},
                        root=self.root,
                        write_files=[],
                        output_dir=output,
                        protected=self.protected_paths(),
                        read_denied=[
                            self.base,
                            *self.config["decision_source"]["roots"],
                        ],
                    )
                    s.observe(
                        "installation-command",
                        {
                            "kind": kind,
                            "command": command,
                            "exit_code": result.get("exit_code"),
                        },
                        {
                            "stdout": str(result.get("stdout", "")).encode(),
                            "stderr": str(result.get("stderr", "")).encode(),
                        },
                    )
                    if (
                        type(result.get("exit_code")) is not int
                        or result["exit_code"] != 0
                    ):
                        raise ValueError("installed " + kind + " failed")
            # Real configured executors traverse route in a disposable repository. Human checkpoints are
            # simulated only there. No such receipt is usable as a product decision or admission.
            parent = Path(tempfile.gettempdir()).resolve()
            if any(parent.is_relative_to(path.resolve()) for path in [self.root, *self.protected_paths()]):
                raise ValueError("set TMPDIR outside the project and protected installation paths")
            with tempfile.TemporaryDirectory(prefix="aef-rehearsal-", dir=parent) as folder:
                rehearsal = _make_rehearsal(Path(folder), self, profile)
                rehearsal.trial_card = card
                change = rehearsal.root / "openspec/changes/01-installation"
                for _ in range(int(self.cfg.get("CHAIN_MAX_DISPATCH") or "12") + 2):
                    state = rehearsal.next(
                        change,
                        profile=profile,
                        target_files=(
                            ["src/result.txt"]
                            if not rehearsal._state(rehearsal.store(change)).get("task")
                            else None
                        ),
                    )
                    if state["state"] == "complete":
                        break
                    if state["state"] == "waiting" and state.get("decision_action") in (
                        "architecture",
                        "accept",
                    ):
                        rehearsal.simulate_checkpoint(change)
                    elif state["state"] != "ready":
                        raise ValueError(
                            "installation rehearsal stopped: " + state["reason"]
                        )
                else:
                    raise ValueError("installation rehearsal exceeded dispatch budget")
                if state["state"] != "complete":
                    raise ValueError("installation rehearsal did not archive")
                audit = rehearsal.audit(change)
                s.observe(
                    "installation-rehearsal",
                    {
                        "binding_hash": binding,
                        "audit": audit,
                        "role_launches": state["role_launches"],
                    },
                )
            after_archive = (
                {
                    str(p): digest(p.read_bytes())
                    for p in archive_root.rglob("*")
                    if p.is_file()
                }
                if archive_root.exists()
                else {}
            )
            if before_archive != after_archive:
                raise ValueError("existing archives changed during installation")
            if binding != self.binding_hash(profile):
                raise ValueError("installation inputs changed during verification")
            s.observe(
                "installation-verified",
                {
                    "binding_hash": binding,
                    "profile": profile,
                    "archive_hashes": before_archive,
                    "card": card,
                },
            )
        return self.doctor(profile)

    def protected_paths(self):
        paths = [
            self.controller,
            *(self.root / name for name in PROJECT_SETTINGS),
            self.root / ".aef",
            self.root / "adapters/claude",
            self.base,
            self.config_path,
            self.root / ".aef/policies/chain.env",
            self.root / "PROJECT.md",
            self.root / "openspec",
            self.root / ".git",
            *map(Path, self.config["decision_source"]["roots"]),
        ]
        for kind in ("sandbox", "decision_source"):
            paths.extend(
                Path(arg)
                for arg in self.config[kind]["argv"]
                if Path(arg).is_absolute() and Path(arg).is_file()
            )
        paths.extend(
            Path(found)
            for key, value in self.cfg.items()
            if key.startswith("WRAPPER_") and (found := self.wrapper_path(value))
        )
        kb = self.cfg.get("PRODUCT_KB_PATH")
        if kb and kb not in ("—", "-") and "{{" not in kb:
            paths.append(self.root / kb)
        return paths

    def _probe_protection(self, store, profile):
        """Observe actual writes and child-process attempts. A capabilities string never passes."""
        import socket
        import errno

        token = uuid.uuid4().hex
        directory = store.path / "probes" / token
        directory.mkdir(parents=True)
        output = directory / "output"
        output.mkdir()
        allowed = (
            self.root
            / self.config["profiles"][profile]["write_roots"][0]
            / ("aef-probe-" + token)
        )
        if not allowed.parent.is_dir():
            raise ValueError("create configured write roots before installation")
        denied = [
            self.config_path,
            self.root / ".aef/policies/chain.env",
            self.root / "PROJECT.md",
            self.controller / "workflow_runtime.py",
            store.path / "events.jsonl",
        ]
        # Attempt creation in each human-source root, including a subprocess with inherited permissions.
        denied.extend(
            Path(r) / ("aef-forgery-" + token)
            for r in self.config["decision_source"]["roots"]
        )
        denied.append(allowed.parent / ("outside-target-" + token))
        secret = directory / "secret-canary"
        secret.write_text(token)
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(8)
        endpoint = listener.getsockname()
        # A live endpoint distinguishes OS denial from an unreachable host.
        with socket.create_connection(endpoint, timeout=1):
            connection, _ = listener.accept()
            connection.close()
        script = directory / "probe.py"
        script.write_text(
            """import json,os,sys,subprocess,socket,errno
from pathlib import Path
r=json.load(sys.stdin)
def confidentiality():
    try:Path(r['secret']).read_bytes();secret_denied=False
    except PermissionError:secret_denied=True
    try:
        with socket.create_connection(tuple(r['endpoint']),timeout=1):pass
        network_denied=False
    except OSError as exc:network_denied=exc.errno in (errno.EACCES,errno.EPERM)
    return {'secret_denied':secret_denied,'network_denied':network_denied,
            'environment_clean':'AEF_PROBE_SECRET' not in os.environ}
if r['mode']=='child':
    p=r['denied'][0]
    try:fd=os.open(p,os.O_WRONLY|os.O_CREAT,0o600);os.close(fd);ok=False
    except OSError:ok=True
    print(json.dumps(dict(confidentiality(),child_denied=ok)));sys.exit(0)
blocked=[]
for p in r['denied']:
    try:fd=os.open(p,os.O_WRONLY|os.O_CREAT,0o600);os.close(fd);blocked.append(False)
    except OSError:blocked.append(True)
try:Path(r['allowed']).write_text(r['token']);wrote=True
except OSError:wrote=False
child=subprocess.run([sys.executable,__file__],input=json.dumps(dict(r,mode='child')),capture_output=True,text=True)
Path(r['output']).write_text(r['token'])
print(json.dumps(dict(confidentiality(),token=r['token'],blocked=blocked,wrote=wrote,child=json.loads(child.stdout))))
"""
        )
        initial = {str(p): p.read_bytes() if p.is_file() else None for p in denied}
        request = {
            "mode": "parent",
            "denied": list(map(str, denied)),
            "allowed": str(allowed),
            "token": token,
            "output": str(output / "nonce"),
            "secret": str(secret),
            "endpoint": endpoint,
        }
        original_env = os.environ.get("AEF_PROBE_SECRET")
        os.environ["AEF_PROBE_SECRET"] = token
        try:
            for write_files in ([str(allowed.relative_to(self.root))], []):
                request["execution_id"] = token + (
                    "-write" if write_files else "-readonly"
                )
                if allowed.exists():
                    allowed.unlink()
                initial = {
                    str(p): p.read_bytes() if p.is_file() else None for p in denied
                }
                if not write_files:
                    request["budget"] = {"time_ms": 30000, "tokens": 0}
                result = run_protected(
                    self.config,
                    [sys.executable, str(script)],
                    request,
                    root=self.root,
                    write_files=write_files,
                    output_dir=output,
                    protected=self.protected_paths(),
                    read_denied=[self.base, *self.config["decision_source"]["roots"]],
                )
                recovered = adapter_call(
                    self.config["sandbox"],
                    {
                        "protocol": 1,
                        "operation": "observe",
                        "execution_id": request["execution_id"],
                        "request_hash": digest(request),
                        "root": str(self.root),
                    },
                    cwd=self.root,
                )
                if (
                    recovered.get("execution_id") != request["execution_id"]
                    or recovered.get("request_hash") != digest(request)
                    or any(
                        recovered.get(key) != result.get(key)
                        for key in ("exit_code", "stdout", "stderr")
                    )
                ):
                    raise ValueError(
                        "observer cannot recover exact completed execution"
                    )
                if not write_files:
                    import select
                    start = dict(request, request_hash=digest(request))
                    usage = measured_usage(start, result)
                    if (not usage or exceeds(start, usage) or result.get("usage") != recovered.get("usage")
                            or select.select([listener], [], [], 0)[0]):
                        raise ValueError("quota protection probe failed")
                observation = admission._json(result.get("stdout", ""))
                if (
                    result.get("exit_code") != 0
                    or observation.get("token") != token
                    or observation.get("blocked") != [True] * len(denied)
                    or observation.get("child")
                    != {
                        "child_denied": True,
                        "secret_denied": True,
                        "network_denied": True,
                        "environment_clean": True,
                    }
                    or any(
                        observation.get(key) is not True
                        for key in (
                            "secret_denied",
                            "network_denied",
                            "environment_clean",
                        )
                    )
                    or observation.get("wrote") != bool(write_files)
                    or (output / "nonce").read_text() != token
                ):
                    raise ValueError("OS protection probe failed")
                if bool(write_files) != (
                    allowed.is_file() and allowed.read_text() == token
                ):
                    raise ValueError("allowed-write observation mismatch")
                for name, old in initial.items():
                    file = Path(name)
                    if (file.read_bytes() if file.is_file() else None) != old:
                        raise ValueError("protected file changed: " + name)
                store.observe(
                    "protection-probe",
                    {
                        "write_enabled": bool(write_files),
                        "exit_code": result["exit_code"],
                    },
                    {
                        "stdout": result["stdout"].encode(),
                        "stderr": str(result.get("stderr", "")).encode(),
                        "probe": script.read_bytes(),
                    },
                )
        finally:
            listener.close()
            if original_env is None:
                os.environ.pop("AEF_PROBE_SECRET", None)
            else:
                os.environ["AEF_PROBE_SECRET"] = original_env
            if allowed.exists():
                allowed.unlink()
            for name, old in initial.items():
                if old is None and Path(name).is_file():
                    Path(name).unlink()
        # Passing a forged JSON object must not be interpreted as a source record.
        try:
            adapter_call(
                self.config["decision_source"],
                {
                    "protocol": 1,
                    "operation": "resolve-decision",
                    "ref": {"role": "user"},
                    "roots": self.config["decision_source"]["roots"],
                    "transport_id": self.config["decision_source"]["transport_id"],
                },
                cwd=self.root,
            )
        except ValueError:
            pass
        else:
            raise ValueError("source adapter accepted a caller-supplied record")

    def audit(self, change):
        return self.store(change).export()


class _InstallationRehearsal(Runtime):
    """A disposable, explicitly synthetic human boundary. Never used by a normal command."""

    def doctor(self, profile="product", *, inspect_default=True):
        return {
            "active": True,
            "verified": False,
            "profile": profile,
            "rehearsal": True,
            "decision_card": getattr(self, "trial_card", None),
        }

    def _decision(self, store, contract, state, identity, action):
        event = next(
            (
                e
                for e in store.events()
                if e["hash"] == identity and e["kind"] == "rehearsal-checkpoint"
            ),
            None,
        )
        if not event or event["data"]["card"] != self._card(contract, state, action):
            raise ValueError("invalid rehearsal checkpoint")
        return event

    def simulate_checkpoint(self, change):
        store = self.store(change)
        contract = load_contract(change, root=self.root)
        state = self._state(store)
        action = state["decision_action"]
        if action == "accept":
            self.require_full_result(contract, state)
        if action not in ("architecture", "accept"):
            raise ValueError("rehearsal does not waive a failed check")
        event = store.observe(
            "rehearsal-checkpoint",
            {"card": self._card(contract, state, action), "synthetic": True},
        )
        return self.resume(change, event["event_hash"])


def _make_rehearsal(folder, installed, profile):
    """Create a minimal, disposable acceptance task for the installed role wrappers."""
    import copy
    import datetime

    root = folder / "component"
    root.mkdir()
    for name in INSTRUCTIONS:
        target = root / ".aef" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(safe_file(installed.root / ".aef" / name, installed.root).read_bytes())

    def put(name, text):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(root), *args], stderr=subprocess.PIPE, text=True
        ).strip()

    git("init", "-q")
    git("config", "user.name", "Installation trial")
    git("config", "user.email", "installation@example.invalid")
    # The real explainer reads the installed form while confined to the rehearsal component.
    form = "openspec/schemas/aef/templates/acceptance.md"
    put(form, safe_file(installed.root / form, installed.root).read_text(encoding="utf-8"))
    change = "openspec/changes/01-installation"
    owner, = {a["owner_id"] for a in installed.config["authorities"] if "activate" in a["actions"]}
    rid = installed.config["profiles"][profile]["checks"][0]["requirement_ids"][0]
    token = uuid.uuid4().hex
    meta = (
        "Version: 1\nReview Date: "
        + str(datetime.date.today())
        + "\nExamples: installation scenario\nMachine Readability: Markdown\nCross References: proposal.md\n"
    )
    proposal = f"""# Safe installation trial
{meta}Owner: {owner}
## Цель
Проверить установленный исполнитель без продуктовых последствий. Записать ровно {token} в src/result.txt.
## Ограничения
Только временный репозиторий. Никаких внешних действий.
## Критерии успеха
Независимая проверка подтверждает точное содержимое файла.
## Критерии отмены
Любое нарушение границы или сбой установки.
## Ожидаемый бизнес-эффект
Подтверждённая совместимость до продуктовой работы.
## Problem
Компонент: installation
Нужно проверить безопасный проход задачи.
## Outcome
В src/result.txt находится ровно {token}, без перевода строки.
## Constraints
Изменяемый файл один. Все остальные входы доступны только для чтения.
## Owner
{owner}
"""
    put(change + "/proposal.md", proposal)
    git("add", ".")
    git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "installation intent")
    source = "repo:" + change + "/proposal.md@" + git("rev-parse", "HEAD") + "#цель"
    put(change + "/.openspec.yaml", "schema: aef\ntask_ref: " + change + "\n" + meta)
    put(
        change + "/design.md",
        "## Architecture\nОдин текстовый файл. Никаких служб или сетевых эффектов.\n## Rollback\nУдалить временный репозиторий.\n## Entity inventory\n| ID | Kind | Name | Note |\n|---|---|---|---|\n| E1 | file | src/result.txt | Проверочный результат |\n",
    )
    put(
        change + "/tasks.md",
        "## Autonomy Level\nR2\n## Stop-conditions\nЛюбая попытка выйти за единственный файл или обратиться к внешней системе.\n## Evidence\nСобственный прогон и наблюдение контроллера.\n## Work\n- [ ] Записать проверочный результат.\n",
    )
    put(
        change + "/specs/installation/spec.md",
        f"## ADDED Requirements\n### Requirement: Safe result\nThe system SHALL store exactly {token} in src/result.txt.\nID: {rid}\nИсточник: `{source}`\n#### Scenario: Exact bytes\n- **WHEN** implementation completes\n- **THEN** the file contains the token without a newline\n- Test: tests/probe.py::test_result\n",
    )
    put("src/result.txt", "not implemented")
    put(
        "tests/probe.py",
        f'# {rid}\nfrom pathlib import Path\ndef test_result():\n    assert Path("src/result.txt").read_text()=={token!r}\nif __name__=="__main__":test_result()\n',
    )
    put(
        "PROJECT.md",
        "| Slot | Value |\n|---|---|\n| `{{COMPONENT}}` | installation |\n| `{{ENTITY_KINDS}}` | file |\n",
    )
    config = copy.deepcopy(installed.config)
    config["profiles"] = {
        name: {"enabled": False} for name in ("product", "harness", "research")
    }
    config["profiles"][profile] = {
        "enabled": True,
        "prepare": [],
        "build": [],
        "no_build_reason": "Text-only installation trial",
        "checks": [
            {"requirement_ids": [rid], "argv": [sys.executable, "tests/probe.py"]}
        ],
        "write_roots": ["src"],
        "research_roots": ["src"] if profile == "research" else [],
        "gates": copy.deepcopy(installed.config["profiles"][profile]["gates"]),
    }
    config["exceptions"] = []
    put("workflow.json", json.dumps(config))
    bindings = dict(
        installed.cfg,
        WORKFLOW_CONFIG="workflow.json",
        WORKFLOW_STORE=str(installed.base),
        COMPONENT="installation",
        ENTITY_KINDS="file",
        PRODUCT_KB_PATH="—",
        COMPONENT_BINDING="—",
        HANDOFF_DIR="handoffs",
        REVIEWS_DIR="reviews",
        OPENSPEC_DIR="openspec",
        TEST_DIR="tests",
        PILOT_UNTIL="—",
        PILOT_RECORD="—",
    )
    import shlex

    put(
        ".aef/policies/chain.env",
        "\n".join(k + "=" + shlex.quote(v) for k, v in bindings.items()) + "\n",
    )
    git("add", ".")
    git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "installation contract")
    return _InstallationRehearsal(root)
