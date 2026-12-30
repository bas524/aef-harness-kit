#!/usr/bin/env python3
"""SDD 0005: executable criteria, committed before implementation.

Temporary repositories only. Synthetic roles prove orchestration, never model quality.
Negative cases change one input from a valid control. Provider activation is separate.
"""
import copy
import datetime
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT / ".aef/checks"))


def git(root, *args):
    return (
        subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)
        .decode()
        .strip()
    )


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def meta():
    return (
        "Version: 1\nReview Date: "
        + str(datetime.date.today())
        + "\nExamples: scenarios\nMachine Readability: Markdown\nCross References: proposal.md\n"
    )


class Fixture:
    def __init__(self, folder, *, installed_config=None):
        folder = Path(folder).resolve()
        self.root = Path(folder) / "component"
        if not installed_config:
            self.root.mkdir()
            for name in ("roles", "skills", "policies"):
                shutil.copytree(KIT / ".aef" / name, self.root / ".aef" / name)
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "Fixture")
        git(self.root, "config", "user.email", "fixture@example.invalid")
        self.change = self.root / "openspec/changes/01-feature"
        self.proposal = put(
            self.change / "proposal.md",
            "# Feature\n"
            + meta()
            + """Owner: Owner One

## Цель
Пользователь получает подтверждённый результат.
## Ограничения
Один компонент.
## Критерии успеха
Вызов возвращает результат.
## Критерии отмены
Потребность отпала.
## Ожидаемый бизнес-эффект
Меньше ручной работы.
## Problem
Компонент: demo
Нет результата.
## Outcome
Результат доступен.
## Constraints
Нет внешних последствий.
## Owner
Owner One
""",
        )
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "business source")
        self.source = (
            "repo:openspec/changes/01-feature/proposal.md@"
            + git(self.root, "rev-parse", "HEAD")
            + "#цель"
        )
        put(
            self.change / ".openspec.yaml",
            "schema: aef\ntask_ref: openspec/changes/01-feature\n" + meta(),
        )
        self.design = put(
            self.change / "design.md",
            """# Design
## Architecture
Один обработчик возвращает заданный результат.
## Rollback
Откат изменения.
## Entity inventory
| ID | Kind | Name | Note |
|---|---|---|---|
| E1 | module | src/feature.py | Обработчик |
""",
        )
        self.tasks = put(
            self.change / "tasks.md",
            """# Tasks
## Autonomy Level
R2
## Stop-conditions
При расширении границы остановиться.
## Evidence
Собственные прогоны сохраняются в аудите.
## Work
- [ ] Добавить обработчик.
""",
        )
        self.spec = put(
            self.change / "specs/feature/spec.md",
            """## ADDED Requirements

### Requirement: Return result
The system SHALL return the specified result.
ID: REQ-1
Источник: `"""
            + self.source
            + """`
#### Scenario: Success
- **WHEN** called
- **THEN** result is returned
- Test: tests/feature.py::test_result
""",
        )
        put(
            self.root / "PROJECT.md",
            "| Slot | Value |\n|---|---|\n| `{{COMPONENT}}` | demo |\n| `{{ENTITY_KINDS}}` | module, type, config, test-suite |\n",
        )
        put(self.root / "src/feature.py", "VALUE = 1\n")
        put(self.root / "tests/feature.py", "def test_result():\n    assert True\n")
        self.config_path = self.root / (installed_config or "workflow.json")
        self.store = Path(folder) / "control"
        self.transport = Path(folder) / "human"
        self.transport.mkdir()
        # Adapter fixtures are intentionally synthetic. They cannot activate a real installation.
        adapter = put(
            Path(folder) / "adapter.py",
            '#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps({"synthetic":True}))\n',
        )
        adapter.chmod(0o755)
        digest = hashlib.sha256(adapter.read_bytes()).hexdigest()
        self.config = {
            "schema_version": 1,
            "quotas": {"R1": {"time_ms": 6000, "tokens": 1500},
                       "R2": {"time_ms": 10000, "tokens": 1000},
                       "R3": {"time_ms": 3600000}},
            "model_identity": self.identity(),
            "sandbox": {
                "protocol": 1,
                "argv": [str(adapter)],
                "executable_sha256": digest,
            },
            "decision_source": {
                "protocol": 1,
                "argv": [str(adapter)],
                "executable_sha256": digest,
                "transport_id": "fixture",
                "roots": [str(self.transport)],
            },
            "authorities": [
                {
                    "owner_id": "Owner One",
                    "author_id": "owner",
                    "transport_id": "fixture",
                    "actions": [
                        "architecture",
                        "resume",
                        "accept",
                        "activate",
                        "exception",
                    ],
                }
            ],
            "profiles": {
                "product": {
                    "enabled": True,
                    "prepare": [],
                    "build": [],
                    "no_build_reason": "Interpreted fixture",
                    "checks": [
                        {
                            "requirement_ids": ["REQ-1"],
                            "argv": [sys.executable, "-c", 'print("checked")'],
                        }
                    ],
                    "write_roots": ["src", "tests"],
                    "research_roots": [],
                    "gates": {
                        n: {"required": False, "reason": "Fixture only"}
                        for n in ("nfr", "conformance", "security")
                    },
                },
                "harness": {"enabled": False},
                "research": {"enabled": False},
            },
            "exceptions": [],
        }
        self.save_config()
        env = (
            f'WORKFLOW_CONFIG="{self.config_path.relative_to(self.root)}"\nWORKFLOW_STORE="'
            + str(self.store)
            + '"\n'
        )
        env += 'REQ_ID_PATTERN="REQ-[0-9]+"\nCOMPONENT="demo"\nENTITY_KINDS="module type config test-suite"\n'
        env += 'PRODUCT_KB_PATH="—"\nPILOT_UNTIL="—"\nPILOT_RECORD="—"\nREVIEWS_DIR="reviews"\nPLATFORM_FILES=".aef/"\nCHAIN_MAX_CRITIC_ROUNDS="5"\n'
        env += 'HANDOFF_DIR="handoffs"\nOPENSPEC_DIR="openspec"\nTEST_DIR="tests"\n'
        for role in [
            "CRITIC",
            "PRODUCER",
            "REVIEWER",
            "NFR",
            "CONFORMANCE",
            "SECURITY",
            "DOCWRITER",
            "EXPLAINER",
        ]:
            env += (
                f'MODEL_{role}="fixture-{role.lower()}"\nWRAPPER_{role}="{adapter}"\n'
            )
        put(self.root / ".aef/policies/chain.env", env)
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "contract")

    @staticmethod
    def identity():
        return {
            "different_families": True,
            "bindings": {
                "fixture-" + role: {"id": role, "family": role}
                for role in ("critic", "producer", "reviewer", "nfr", "security",
                             "conformance", "docwriter", "explainer")
            },
        }

    def save_config(self):
        put(self.config_path, json.dumps(self.config))

    def load(self):
        return importlib.import_module("change_contract").load_contract(
            self.change, root=self.root
        )

    def make_partial(self):
        extra = (
            self.spec.read_text()
            .split("### Requirement:", 1)[1]
            .replace("Return result", "Later result")
            .replace("REQ-1", "REQ-2")
        )
        self.spec.write_text(self.spec.read_text() + "\n### Requirement:" + extra)
        plan = {
            "allowed": ["REQ-1"],
            "blocked": {"Q1": ["REQ-2"]},
            "stop_when": "Work depends on Q1",
        }
        raw = self.tasks.read_text()
        block = "\n```aef-admission\n" + json.dumps(plan) + "\n```\n"
        self.tasks.write_text(raw.replace("## Evidence", block + "## Evidence"))
        return raw

    def engine(self):
        return importlib.import_module("workflow_runtime").Runtime(self.root)


def metered(result, request, kw, ms=1, tokens=(2, 3)):
    from workflow_journal import digest
    a = request or kw.get("attempt")
    if not a:
        return result
    incoming, outgoing = tokens if request else (0, 0)
    return dict(result, execution_id=a["execution_id"],
                request_hash=digest(request) if request else a["request_hash"],
                usage=dict(time_ms=ms, input_tokens=incoming, output_tokens=outgoing))


class SyntheticExecution:
    """Test-only trusted boundary. Never writes installation-verified or active."""

    def __init__(self, fixture, engine):
        self.f, self.e = fixture, engine
        self.calls = []
        self.verdicts = {}
        self.change_before_result = None

    def run(self, config, command, request, **kw):
        return metered(self.execute(config, command, request, **kw), request, kw)

    def execute(self, config, command, request, **kw):
        if not request:
            result = subprocess.run(
                command, cwd=kw["root"], capture_output=True, text=True
            )
            return {
                "exit_code": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        role = request["role"]
        self.calls.append(role)
        evidence = put(
            Path(kw["output_dir"]) / "own-check.log", "synthetic role observation\n"
        )
        status = {
            "critic": "criticized",
            "producer": "produced",
            "reviewer": "approved",
            "docwriter": "documented",
            "explainer": "explained",
        }.get(role, "approved")
        package = {
            "stage": role,
            "status": status,
            "spec": request["spec"],
            "sdd_ref": request["task"],
            "iteration": request["iteration"],
            "provenance": {"model": request["model"]},
            "artifact": str(evidence),
            "evidence": [str(evidence)],
            "target_files": request["target_files"],
            "evidence_tree": self.e.source_snapshot(),
        }
        if role == "critic":
            package.update(verdict=self.verdicts.get(role, "clean"), questions=[])
            plan = importlib.import_module("admission").read_plan(self.f.load().text)
            if plan:
                package.update(
                    verdict="partial",
                    admission={"scope_sha256": request["admission_sha256"]},
                    questions=[
                        {
                            "id": key,
                            "question": "Open question",
                            "answer_goes_to": "Stop-conditions",
                        }
                        for key in plan["blocked"]
                    ],
                )
        plan = importlib.import_module("admission").read_plan(self.f.load().text)
        if plan:
            package["requirement_ids"] = plan["allowed"]
        if role == "docwriter":
            package["product_delta"] = None
        if role == "explainer":
            artifact = put(
                Path(kw["output_dir"]) / "acceptance.md",
                "# Result\nObserved requirement and independent check.\n",
            )
            package["artifact"] = str(artifact)
        if self.change_before_result:
            self.change_before_result(role)
        return {"exit_code": 0, "stdout": json.dumps(package), "stderr": ""}

    def approve(self, action, *, record_only=False):
        state = self.e.status(self.f.change)
        card = state["decision_card"]
        if card["action"] != action:
            raise AssertionError("test must approve the displayed decision")
        record = {
            "provenance": "user",
            "decision": "approve",
            "role": "user",
            "author_id": "owner",
            "transport_id": "fixture",
            "record_id": "fixture-" + action,
            "revision": "1",
            "text": "Approved",
            "card": card,
        }
        with patch("workflow_adapters.adapter_call", return_value=record):
            decision = self.e.record_decision(self.f.change, "fixture-message")[
                "decision_id"
            ]
        return decision if record_only else self.e.resume(self.f.change, decision)


class NativeWorkflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="aef-native-")
        self.addCleanup(self.tmp.cleanup)
        self.f = Fixture(self.tmp.name)

    def test_pinned_source_in_role_request(self):
        kb = Path(self.tmp.name) / "product-kb"
        kb.mkdir()
        git(kb, "init", "-q")
        git(kb, "config", "user.name", "Fixture")
        git(kb, "config", "user.email", "fixture@example.invalid")
        source = "contracts/message.md"
        original = "# Format\nField: fixed_value\n\n## Units\nUnits: integer\n"
        put(kb / source, original)
        git(kb, "add", source)
        git(kb, "commit", "-qm", "Interface contract")
        commit = git(kb, "rev-parse", "HEAD")
        blob = git(kb, "rev-parse", f"{commit}:{source}")
        refs = [f"product-kb:{source}@{commit}#{anchor}" for anchor in ("format", "units")]
        f = self.f
        env = f.root / ".aef/policies/chain.env"
        put(env, env.read_text().replace('PRODUCT_KB_PATH="—"', 'PRODUCT_KB_PATH="../product-kb"'))
        sources = "".join(f"Источник: `{ref}`\n" for ref in refs)
        put(f.spec, f.spec.read_text().replace("#### Scenario:", sources + "#### Scenario:"))
        git(f.root, "add", ".")
        git(f.root, "commit", "-qm", "Add interface requirements")
        put(kb / source, original.replace("fixed_value", "uncommitted_value"))
        engine = f.engine()
        execution = SyntheticExecution(f, engine)
        observed = []

        def inspect(config, argv, request, **kwargs):
            if request and request["role"] == "critic":
                observed.append(request)
            return execution.run(config, argv, request, **kwargs)

        with patch.object(engine, "doctor", return_value={"active": True}), patch(
            "workflow_runtime.run_protected", side_effect=inspect
        ):
            engine.next(f.change, target_files=["src/feature.py"])
        request, = observed
        manifest = {item["ref"]: item["pinned"] for item in request["input_manifest"]["sources"]}
        self.assertEqual([manifest[ref] for ref in refs], [blob, blob])
        texts = request.get("source_texts", {})
        self.assertEqual(texts.get(blob), original)
        self.assertEqual(set(texts), set(manifest.values()))
        self.assertEqual(json.dumps(request).count("fixed_value"), 1)
        self.assertNotIn("uncommitted_value", json.dumps(request))

    def test_contract_sources(self):
        """NW-1: one full INT, exact pinned source and shared INT without a copy."""
        c = self.f.load()
        self.assertEqual(len(c.requirements), 1)
        self.assertEqual(c.requirements[0]["id"], "REQ-1")
        self.assertEqual(c.sources[0]["ref"], self.f.source)
        self.assertIn("Architecture", c.fields)
        self.assertEqual(
            c.intent["Цель"], "Пользователь получает подтверждённый результат."
        )
        put(
            self.f.root / "intents/shared.md",
            self.f.proposal.read_text().split("## Problem")[0],
        )
        git(self.f.root, "add", "intents/shared.md")
        git(self.f.root, "commit", "-qm", "shared intent")
        ref = (
            "repo:intents/shared.md@" + git(self.f.root, "rev-parse", "HEAD") + "#цель"
        )
        original = self.f.proposal.read_text()
        self.f.proposal.write_text(
            "# Feature\n"
            + meta()
            + "Owner: Owner One\nНамерение: `"
            + ref
            + "`\n## Problem"
            + original.split("## Problem", 1)[1]
        )
        self.f.spec.write_text(self.f.spec.read_text().replace(self.f.source, ref))
        c = self.f.load()
        self.assertEqual(
            c.intent["Цель"], "Пользователь получает подтверждённый результат."
        )
        self.assertEqual(c.sources[0]["ref"], ref)
        self.assertFalse(list(self.f.root.rglob("*generated*sdd*")))

    def test_invalid_contract(self):
        """NW-2: otherwise valid input, one independent defect at a time."""
        self.f.load()
        cases = [
            (self.f.tasks, "R2", "R9"),
            (self.f.design, "Один обработчик возвращает заданный результат.", "TODO"),
            (
                self.f.design,
                "| E1 | module | src/feature.py | Обработчик |",
                "not an inventory",
            ),
            (
                self.f.tasks,
                "## Autonomy Level",
                "## Autonomy Level\nR1\n## Autonomy Level",
            ),
            (self.f.spec, "#цель", "#missing-fragment"),
        ]
        for p, old, new in cases:
            raw = p.read_text()
            with self.subTest(new=new):
                p.write_text(raw.replace(old, new))
                with self.assertRaises(ValueError):
                    self.f.load()
            p.write_text(raw)
        raw = self.f.design.read_text()
        external = put(Path(self.tmp.name) / "external.md", raw)
        self.f.design.unlink()
        self.f.design.symlink_to(external)
        with self.assertRaises(ValueError):
            self.f.load()

    def test_no_silent_requirement_loss(self):
        """NW-2: an extra malformed requirement or second ID cannot disappear from the contract."""
        original = self.f.spec.read_text()
        malformed = original.split("### Requirement:", 1)[1].replace("REQ-1", "REQ-2")
        self.f.spec.write_text(original + "\n### Requirement " + malformed)
        with self.assertRaises(ValueError):
            self.f.load()
        self.f.spec.write_text(original.replace("ID: REQ-1", "ID: REQ-1\nID: REQ-2"))
        with self.assertRaises(ValueError):
            self.f.load()
        self.f.spec.write_text(original + "\n### Requirement:" + malformed)
        with self.assertRaises(ValueError):
            self.f.load()

    def test_freshness_scopes(self):
        """NW-6: progress is not a new contract, changed obligation is."""
        first = self.f.load()
        raw = self.f.tasks.read_text()
        self.f.tasks.write_text(raw.replace("[ ]", "[x]"))
        second = self.f.load()
        self.assertEqual(first.contract_hash, second.contract_hash)
        self.assertNotEqual(first.material_hash, second.material_hash)
        self.f.tasks.write_text(
            raw.replace("Добавить обработчик.", "Добавить другой обработчик.")
        )
        self.assertNotEqual(first.contract_hash, self.f.load().contract_hash)
        self.f.tasks.write_text(raw + "\n## Unexpected\nA new condition\n")
        self.assertNotEqual(first.contract_hash, self.f.load().contract_hash)

    def test_state_recovery(self):
        """NW-3: durable state and pre-contract rejection without a dispatch."""
        e = self.f.engine()
        state = e.status(self.f.change)
        self.assertEqual(state["state"], "blocked")  # unactivated installation
        self.assertEqual(state["role_launches"], 0)
        state = e.next(self.f.change)
        self.assertEqual(state["role_launches"], 0)
        self.assertEqual(e.status(self.f.change)["execution_id"], state["execution_id"])
        with self.assertRaisesRegex(ValueError, "PRE-CONTRACT"):
            e.receive(self.f.change, {"stage": "breakdown", "status": "drafted"})

    def test_failure_classes(self):
        """NW-4: infrastructure failure cannot become a substantive critic result."""
        m = importlib.import_module("workflow_runtime")
        self.assertEqual(m.failure_class(exit_code=127, package=None), "launch-failed")
        self.assertEqual(
            m.failure_class(exit_code=1, package=None, rate_limited=True),
            "rate-limited",
        )
        self.assertEqual(m.failure_class(exit_code=0, package=None), "missing-package")
        self.assertEqual(m.failure_class(exit_code=None, package=None), "interrupted")

    def test_receipt_binding(self):
        """NW-5: receipt forgery, changed logs and foreign actors cannot pass."""
        j = importlib.import_module("workflow_journal")
        store = j.Store(self.f.root, self.f.store, "01-feature")
        result = {
            "execution_id": "e1",
            "actor": "reviewer",
            "inputs_hash": "input",
            "exit_code": 0,
        }
        receipt = store.observe("execution-completed", result, {"stdout": b"own check"})
        self.assertEqual(
            store.verify_receipt(receipt, actor="reviewer", inputs_hash="input")[
                "exit_code"
            ],
            0,
        )
        for actor, inputs in [("producer", "input"), ("reviewer", "old")]:
            with self.assertRaises(ValueError):
                store.verify_receipt(receipt, actor=actor, inputs_hash=inputs)
        forged = copy.deepcopy(receipt)
        forged["event_hash"] = "0" * 64
        with self.assertRaises(ValueError):
            store.verify_receipt(forged, actor="reviewer", inputs_hash="input")
        (store.path / "blobs" / receipt["blobs"]["stdout"]).write_bytes(b"forged")
        with self.assertRaises(ValueError):
            store.verify_receipt(receipt, actor="reviewer", inputs_hash="input")

    def test_owner_provenance(self):
        """NW-7: exact human source, author identity and subject are required."""
        m = importlib.import_module("workflow_policy")
        card = {
            "owner_id": "Owner One",
            "action": "accept",
            "scope": ["REQ-1"],
            "subject_hash": "a" * 64,
        }
        record = {
            "provenance": "user",
            "decision": "approve",
            "role": "user",
            "author_id": "owner",
            "transport_id": "fixture",
            "record_id": "message1",
            "revision": "1",
            "text": "Approved",
            "card": card,
        }
        self.assertEqual(
            m.validate_decision(record, card, self.f.config["authorities"])[
                "record_id"
            ],
            "message1",
        )
        for key, value in [
            ("provenance", "delegation"),
            ("decision", "reject"),
            ("decision", None),
            ("role", "assistant"),
            ("author_id", "other"),
            ("text", ""),
        ]:
            bad = copy.deepcopy(record)
            bad[key] = value
            with self.assertRaises(ValueError):
                m.validate_decision(bad, card, self.f.config["authorities"])
        bad = copy.deepcopy(record)
        bad["card"]["subject_hash"] = "b" * 64
        with self.assertRaises(ValueError):
            m.validate_decision(bad, card, self.f.config["authorities"])

    def test_exception_policy(self):
        """NW-8: risk permission does not turn a failed check into a success."""
        m = importlib.import_module("workflow_policy")
        subject = {
            "action": "merge",
            "subject_hash": "a" * 64,
            "scope": ["REQ-1"],
            "owner_id": "Owner One",
        }
        failed = {
            "technical_verdict": "failed",
            "failed": ["REQ-1"],
            "mandatory_failed": [],
            "critical": False,
            "irreversible": False,
        }
        self.assertFalse(m.evaluate_gate(failed, subject, [], None)["allowed"])
        policy = [
            {
                "requirement_id": "REQ-1",
                "action": "merge",
                "owner_id": "Owner One",
                "conditions": ["REQ-2"],
                "debt_ref": "D1",
            }
        ]
        decision = {
            "verified": True,
            "card": subject,
            "debt": {"status": "open", "ref": "D1"},
            "conditions": {"REQ-2": True},
        }
        result = m.evaluate_gate(failed, subject, policy, decision)
        self.assertTrue(result["allowed"])
        self.assertEqual(result["technical_verdict"], "failed")
        red = dict(failed, mandatory_failed=["gate"])
        self.assertFalse(m.evaluate_gate(red, subject, policy, decision)["allowed"])
        release = dict(subject, action="release")
        self.assertFalse(m.evaluate_gate(failed, release, policy, decision)["allowed"])

    def test_isolation_admission(self):
        """NW-9: a synthetic adapter cannot assert real installation protection."""
        e = self.f.engine()
        result = e.doctor("product")
        self.assertFalse(result["active"])
        self.assertFalse(result["verified"])
        with self.assertRaises(ValueError):
            e.activate("product", {"verified": True})
        self.assertEqual(e.next(self.f.change)["role_launches"], 0)

    def test_partial_archive_gate(self):
        """NW-10: direct archive and removed partial block cannot bypass full admission."""
        e = self.f.engine()
        with self.assertRaises(ValueError):
            e.archive(self.f.change)
        # No prior full admission: deleting a partial block still does not create one.
        self.assertTrue(self.f.change.exists())
        r = subprocess.run(
            [
                sys.executable,
                str(KIT / ".aef/checks/openspec.py"),
                "archive",
                "01-feature",
            ],
            cwd=self.f.root,
            env=dict(os.environ, OPENSPEC_DIR=str(self.f.root / "openspec")),
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(self.f.change.exists())

    def test_durable_audit(self):
        """NW-11: worktree namespacing and immutable bytes survive checkout deletion."""
        j = importlib.import_module("workflow_journal")
        s = j.Store(self.f.root, self.f.store, "01-feature")
        r = s.observe(
            "execution-completed",
            {"actor": "reviewer", "inputs_hash": "x", "exit_code": 0},
            {"stdout": b"evidence"},
        )
        other = Path(self.tmp.name) / "other"
        git(self.f.root, "worktree", "add", "--detach", str(other), "HEAD")
        t = j.Store(other, self.f.store, "01-feature")
        self.assertNotEqual(s.path, t.path)
        exported = s.export()
        shutil.rmtree(self.f.root)
        self.assertTrue(j.verify_export(exported))
        self.assertEqual(
            s.verify_receipt(r, actor="reviewer", inputs_hash="x")["exit_code"], 0
        )

    def test_end_to_end_archive(self):
        """NW-12: archive transaction recovery publishes one prepared revision."""
        j = importlib.import_module("workflow_journal")
        s = j.Store(self.f.root, self.f.store, "01-feature")
        target = put(self.f.root / "openspec/specs/feature/spec.md", "old fact\n")
        changes = {str(target): b"new fact\n"}
        with self.assertRaisesRegex(RuntimeError, "injected"):
            s.transaction("archive", changes, fail_after=1)
        self.assertTrue(s.pending_transaction())
        s.recover_transaction()
        self.assertEqual(target.read_text(), "new fact\n")
        self.assertFalse(s.pending_transaction())
        s.transaction("archive", changes)
        self.assertEqual(target.read_text(), "new fact\n")

    def test_single_explanation_source(self):
        """UT-3. One role template and exact observed bytes at the human gate."""
        template = "openspec/schemas/aef/templates/acceptance.md"
        route = importlib.import_module("route")
        for source in (route.PROMPT_EXPLAINER, (KIT / ".aef/roles/explainer.md").read_text()):
            self.assertIn(template, source)
            self.assertNotIn("templates/change-brief.md", source)
        engine = self.f.engine()
        execution = SyntheticExecution(self.f, engine)
        published = self.f.change / "acceptance.md"
        with (patch.object(engine, "doctor", return_value={"active": True}),
              patch("workflow_runtime.run_protected", side_effect=execution.run)):
            engine.next(self.f.change, target_files=["src/feature.py"])
            execution.approve("architecture")
            for role in ("producer", "reviewer", "docwriter", "explainer"):
                self.assertFalse(published.exists())
                state = engine.next(self.f.change)
                self.assertEqual(execution.calls[-1], role)
            self.assertEqual(state["decision_action"], "accept")
            outputs = list((engine.store(self.f.change).path / "outputs").rglob("acceptance.md"))
            self.assertEqual(len(outputs), 1)
            self.assertEqual(published.read_bytes(), outputs[0].read_bytes())
            with self.assertRaises(ValueError):
                engine.archive(self.f.change)

    def test_full_lifecycle(self):
        """NW-3/5/10/12: native route to archive with human gates, exact observations and recovery."""
        e = self.f.engine()
        synthetic = SyntheticExecution(self.f, e)
        route = importlib.import_module("route")
        journal = importlib.import_module("workflow_journal")
        # Injection is deliberately confined to this test, never to the production CLI.
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=synthetic.run) as execute,
            patch.object(route, "native_prompt", wraps=route.native_prompt) as render,
        ):
            state = e.next(self.f.change, target_files=["src/feature.py"])
            self.assertEqual(state["state"], "waiting", state)
            self.assertEqual(synthetic.calls, ["critic"])
            e.next(self.f.change)
            self.assertEqual(synthetic.calls, ["critic"])
            synthetic.approve("architecture")
            for expected in ("producer", "reviewer", "docwriter", "explainer"):
                state = e.next(self.f.change)
                self.assertEqual(synthetic.calls[-1], expected, state)
            self.assertEqual(state["state"], "waiting", state)
            self.assertEqual(state["decision_action"], "accept")
            with self.assertRaises(ValueError):
                e.archive(self.f.change)
            e.verify(self.f.change)
            synthetic.approve("accept")
            state = e.archive(self.f.change)
            self.assertEqual(state["state"], "complete")
            self.assertFalse(self.f.change.exists())
            self.assertIn(
                "REQ-1", (self.f.root / "openspec/specs/feature/spec.md").read_text()
            )
            self.assertEqual(e.archive(self.f.change), state)
            self.assertEqual(e.next(self.f.change), state)
            self.assertEqual(len(synthetic.calls), 5)

            # The durable record must match what the executor actually received.
            sent = [call.args[2] for call in execute.call_args_list if call.args[2]]
            self.assertEqual([req["role"] for req in sent], synthetic.calls)
            self.assertTrue(journal.verify_export(state["audit"]))
            path = Path(state["audit"]["path"])
            records = [json.loads(line) for line in (path / "events.jsonl").read_text().splitlines()]
            started = [ev for ev in records if ev["kind"] == "execution-started"]
            self.assertEqual(len(started), len(sent))
            for ev, req in zip(started, sent):
                saved = json.loads((path / "blobs" / ev["blobs"]["request"]).read_bytes())
                self.assertEqual(journal.digest(saved), ev["data"]["request_hash"])
                self.assertEqual(saved, req)
                self.assertTrue(saved["prompt"].strip())
            self.assertEqual(render.call_count, len(sent))
            self.assertFalse(list(path.glob("*.prompt.md")))

    def test_reviewer_cannot_mutate_author_file(self):
        """NW-9: observed reviewer writes block transition even for author-dirty files."""
        e = self.f.engine()
        synthetic = SyntheticExecution(self.f, e)
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=synthetic.run),
        ):
            e.next(self.f.change, target_files=["src/feature.py"])
            synthetic.approve("architecture")
            e.next(self.f.change)
            synthetic.change_before_result = lambda role: put(
                self.f.root / "src/feature.py", "changed by reviewer\n"
            )
            with self.assertRaisesRegex(ValueError, "write outside"):
                e.next(self.f.change)

    def test_native_partial_lifecycle(self):
        """NW-10: partial flows through reviewer and stops before knowledge or full acceptance."""
        raw = self.f.make_partial()
        e = self.f.engine()
        synthetic = SyntheticExecution(self.f, e)
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=synthetic.run),
        ):
            state = e.next(self.f.change, target_files=["src/feature.py"])
            self.assertEqual(state["state"], "waiting", state)
            synthetic.approve("architecture")
            e.next(self.f.change)
            state = e.next(self.f.change)
            self.assertEqual(state["reason"], "PARTIAL-COMPLETE", state)
            self.assertEqual(state["next_action"], "revise-contract")
            self.assertNotIn("decision_card", e.status(self.f.change))
            with self.assertRaisesRegex(ValueError, "no fresh"):
                e.record_decision(self.f.change, "irrelevant")
            self.assertEqual(synthetic.calls, ["critic", "producer", "reviewer"])
            with self.assertRaises(ValueError):
                e.archive(self.f.change)
            self.f.tasks.write_text(raw)
            with self.assertRaises(ValueError):
                e.archive(self.f.change)
            self.assertEqual(e.next(self.f.change)["state"], "blocked")

    def test_native_archive_recovery(self):
        """NW-12: a crash after one file is recoverable without rerunning a role or accepting twice."""
        e = self.f.engine()
        synthetic = SyntheticExecution(self.f, e)
        j = importlib.import_module("workflow_journal")
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=synthetic.run),
        ):
            e.next(self.f.change, target_files=["src/feature.py"])
            synthetic.approve("architecture")
            for _ in range(4):
                e.next(self.f.change)
            synthetic.approve("accept")
            store = e.store(self.f.change)
            original = store._apply_transaction
            with patch.object(
                store,
                "_apply_transaction",
                side_effect=lambda tx, fail_after=None: original(tx, 1),
            ):
                with self.assertRaisesRegex(RuntimeError, "injected"):
                    e.archive(self.f.change)
            self.assertTrue(store.pending_transaction())
            state = e.archive(self.f.change)
            self.assertEqual(state["state"], "complete")
            self.assertTrue(j.verify_export(state["audit"]))
            self.assertEqual(len(synthetic.calls), 5)

    def test_changed_code_and_failed_recheck(self):
        """NW-6: stale code and a later failed check each revoke the acceptance prerequisite."""
        e = self.f.engine()
        synthetic = SyntheticExecution(self.f, e)
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=synthetic.run),
        ):
            e.next(self.f.change, target_files=["src/feature.py"])
            synthetic.approve("architecture")
            for _ in range(4):
                e.next(self.f.change)
            c = self.f.load()
            state = e._state(e.store(self.f.change))
            e.require_full_result(c, state)
            path = self.f.root / "src/feature.py"
            old = path.read_text()
            path.write_text(old + "# changed\n")
            self.assertEqual(e.status(self.f.change)["state"], "blocked")
            with self.assertRaises(ValueError):
                e.require_full_result(c, state)
            path.write_text(old)
            with patch(
                "workflow_runtime.run_protected",
                side_effect=lambda c, a, r, **kw: metered(
                    {"exit_code": 1, "stdout": "failed", "stderr": ""}, r, kw),
            ):
                e.verify(self.f.change)
            with self.assertRaisesRegex(ValueError, "checks"):
                e.require_full_result(c, state)

    def test_review_findings_contract_and_recovery(self):
        """R1-1/2/5/6: invalid inputs stop, corrected code can receive a new review."""
        raw = self.f.tasks.read_text()
        self.f.tasks.write_text(raw.split("## Work")[0])
        with self.assertRaisesRegex(ValueError, "Work"):
            self.f.load()
        self.f.tasks.write_text(raw)
        design = self.f.design.read_text()
        self.f.design.write_text(design + "\n## Цель\nDuplicate INT\n")
        with self.assertRaisesRegex(ValueError, "misplaced"):
            self.f.load()
        self.f.design.write_text(design)
        spec = self.f.spec.read_text()
        self.f.spec.write_text(
            spec.replace(
                "tests/feature.py::test_result", "tests/missing.py::absent_case"
            )
        )
        with self.assertRaisesRegex(ValueError, "unresolved Test"):
            self.f.load()
        self.f.spec.write_text(spec)

    def test_changed_code_can_be_reviewed_again(self):
        """R1-2: renewed independent review does not repeat critique or production."""
        e = self.f.engine()
        actor = SyntheticExecution(self.f, e)
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=actor.run),
        ):
            e.next(self.f.change, target_files=["src/feature.py"])
            actor.approve("architecture")
            for _ in range(4):
                e.next(self.f.change)
            code = self.f.root / "src/feature.py"
            code.write_text(code.read_text() + "# corrected after review\n")
            self.assertEqual(e.status(self.f.change)["next_action"], "verify")
            e.verify(self.f.change)
            self.assertEqual(e.status(self.f.change)["next_action"], "reviewer")
            for _ in range(3):
                e.next(self.f.change)
            self.assertEqual(e.status(self.f.change)["reason"], "acceptance required")
            actor.approve("accept")
            self.assertEqual(e.archive(self.f.change)["state"], "complete")
            self.assertEqual(actor.calls.count("critic"), 1)
            self.assertEqual(actor.calls.count("producer"), 1)
            self.assertEqual(actor.calls.count("reviewer"), 2)

    def test_interrupted_observation_recovery(self):
        """R1-1: reconcile observes the same execution, it never runs the role again."""
        e = self.f.engine()
        actor = SyntheticExecution(self.f, e)
        remembered = {}

        def lost(config, command, request, **kw):
            remembered.update(
                result=actor.run(config, command, request, **kw), request=request
            )
            raise subprocess.TimeoutExpired(command, 1)

        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=lost),
        ):
            result = e.next(self.f.change, target_files=["src/feature.py"])
            self.assertEqual(result["state"], "interrupted")
            self.assertEqual(e.next(self.f.change)["state"], "interrupted")
            with patch(
                "workflow_runtime.adapter_call",
                return_value={
                    "execution_id": result["execution_id"],
                    **remembered["result"],
                    "request_hash": "wrong",
                },
            ):
                with self.assertRaisesRegex(ValueError, "observation"):
                    e.verify(self.f.change)
            digest = importlib.import_module("change_contract").digest
            observed = {
                "execution_id": result["execution_id"],
                "request_hash": digest(remembered["request"]),
                **remembered["result"],
            }
            # Even a matching human decision cannot substitute for a missing outcome.
            state = e._state(e.store(self.f.change))
            card = e._card(self.f.load(), state, "resume")
            record = dict(provenance="user", role="user", author_id="owner",
                          transport_id="fixture", decision="approve", text="Continue",
                          revision="1", record_id="resume", card=card)
            decision = e.store(self.f.change).observe("owner-decision", {"card": card, "record": record})
            with self.assertRaisesRegex(ValueError, "unresolved execution outcome"):
                e.resume(self.f.change, decision["event_hash"])
            self.assertFalse(any(ev["data"]["id"] == decision["event_hash"]
                                 for ev in events(e.store(self.f.change), "decision-consumed")))
            self.assertEqual(e.next(self.f.change)["state"], "interrupted")
            with patch("workflow_runtime.adapter_call", return_value=observed):
                e.verify(self.f.change)
            self.assertEqual(e.status(self.f.change)["state"], "interrupted")
            self.assertEqual(e.next(self.f.change)["decision_action"], "architecture")
            self.assertEqual(
                e.status(self.f.change)["reason"], "architecture approval required"
            )
            self.assertEqual(actor.calls, ["critic"])

    def test_recovery_only_offers_usable_decisions(self):
        """R2-1: unknown outcomes stay observable, missing/invalid packages stay blocked."""
        e = self.f.engine()
        actor = SyntheticExecution(self.f, e)
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch(
                "workflow_runtime.run_protected",
                side_effect=subprocess.TimeoutExpired("role", 1),
            ),
        ):
            e.next(self.f.change, target_files=["src/feature.py"])
            self.assertNotIn("decision_card", e.status(self.f.change))
            store = e.store(self.f.change)
            started = store.latest("execution-started")
            request = json.loads(store.blob(started["blobs"]["request"]))
            digest = importlib.import_module("change_contract").digest
            for code, stdout, expected in (
                (None, "", "interrupted"),
                (0, "", "blocked"),
            ):
                # Same unresolved attempt, two separately observed hypothetical outcomes.
                state = e._state(store)
                state.update(state="interrupted", decision_action=None)
                e._save(store, state)
                result = {
                    "execution_id": request["execution_id"],
                    "request_hash": digest(request),
                    "exit_code": code,
                    "usage": dict(time_ms=1, input_tokens=2, output_tokens=3),
                    "stdout": stdout,
                    "stderr": "",
                }
                with patch("workflow_runtime.adapter_call", return_value=result):
                    e.verify(self.f.change)
                state = e.status(self.f.change)
                self.assertEqual(state["state"], expected)
                self.assertNotIn("decision_card", state)
                with self.assertRaisesRegex(ValueError, "no fresh"):
                    e.record_decision(self.f.change, "irrelevant")
                if code is None:
                    self.assertEqual(state["next_action"], "verify")
            state.update(state="running", supervisor_pid=99999999)
            e._save(store, state)
            # Discard the hypothetical completed receipt for a separate missing-supervisor state.
            state["execution_id"] = "not-completed"
            e._save(store, state)
            with patch("workflow_runtime.os.kill", side_effect=ProcessLookupError):
                self.assertNotIn("decision_card", e.status(self.f.change))
                self.assertEqual(e.status(self.f.change)["next_action"], "verify")

    def test_dead_supervisor_uses_displayed_decision(self):
        """A stale decision_action must not replace the resume card shown by status."""
        e = self.f.engine()
        actor = SyntheticExecution(self.f, e)
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=actor.run),
        ):
            e.next(self.f.change, target_files=["src/feature.py"])
            actor.approve("architecture")
            # Termination after recording the producer receipt but before applying its route result.
            with patch.object(
                e, "receive", side_effect=RuntimeError("crash before consume")
            ):
                with self.assertRaisesRegex(RuntimeError, "crash"):
                    e.next(self.f.change)
            store = e.store(self.f.change)
            state = e._state(store)
            # Older running snapshots still carried the consumed architecture request.
            state["decision_action"] = "architecture"
            state["supervisor_pid"] = 99999999
            e._save(store, state)
            visible = e.status(self.f.change)
            self.assertEqual(visible["decision_card"]["action"], "resume")
            record = {
                "provenance": "user",
                "decision": "approve",
                "role": "user",
                "author_id": "owner",
                "transport_id": "fixture",
                "record_id": "resume-original",
                "revision": "1",
                "text": "Resume observed result",
                "card": visible["decision_card"],
            }
            with patch("workflow_adapters.adapter_call", return_value=record):
                decision = e.record_decision(self.f.change, "original-user-message")[
                    "decision_id"
                ]
            result = e.resume(self.f.change, decision)
            self.assertEqual(result["next_action"], "reviewer")
            self.assertIsNone(result.get("decision_action"))
            self.assertEqual(actor.calls, ["critic", "producer"])

    def test_malformed_provenance_is_blocked(self):
        """An invalid role packet must block, not crash status or recovery."""
        e = self.f.engine()
        actor = SyntheticExecution(self.f, e)

        def malformed(config, command, request, **kw):
            result = actor.run(config, command, request, **kw)
            package = json.loads(result["stdout"])
            package["provenance"] = "invalid-object"
            return dict(result, stdout=json.dumps(package))

        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=malformed),
        ):
            state = e.next(self.f.change, target_files=["src/feature.py"])
            self.assertEqual(state["state"], "blocked")
            self.assertNotIn("decision_card", e.status(self.f.change))
            store = e.store(self.f.change)
            state.update(state="running", supervisor_pid=99999999)
            e._save(store, state)
            self.assertEqual(e.status(self.f.change)["state"], "blocked")

    def test_malformed_evidence_is_blocked(self):
        """Malformed evidence is a rejected packet, not a lost supervisor."""
        for index, value in enumerate(
            (None, "report.log", [17], ["/missing-evidence.log"])
        ):
            folder = Path(self.tmp.name) / ("bad-evidence-" + str(index))
            folder.mkdir()
            fixture = Fixture(folder)
            e = fixture.engine()
            actor = SyntheticExecution(fixture, e)

            def malformed(config, command, request, **kw):
                result = actor.run(config, command, request, **kw)
                package = json.loads(result["stdout"])
                package["evidence"] = value
                return dict(result, stdout=json.dumps(package))

            with (
                self.subTest(value=value),
                patch.object(e, "doctor", return_value={"active": True}),
                patch("workflow_runtime.run_protected", side_effect=malformed),
            ):
                result = e.next(fixture.change, target_files=["src/feature.py"])
                self.assertEqual(result["state"], "blocked")
                self.assertNotIn("decision_card", e.status(fixture.change))

    def test_evidence_paths_checked_on_every_recovery_path(self):
        """R5: completed output cannot bypass evidence confinement after a crash."""
        for mode in ("normal", "reconcile"):
            for kind in ("outside", "missing", "symlink"):
                folder = Path(self.tmp.name) / (mode + "-" + kind)
                folder.mkdir()
                fixture = Fixture(folder)
                e = fixture.engine()
                actor = SyntheticExecution(fixture, e)
                remembered = {}

                def malformed(config, command, request, **kw):
                    result = actor.run(config, command, request, **kw)
                    package = json.loads(result["stdout"])
                    output = Path(kw["output_dir"])
                    outside = put(folder / "outside.log", "not role evidence\n")
                    evidence = outside if kind == "outside" else output / "invalid.log"
                    if kind == "symlink":
                        evidence.symlink_to(outside)
                    package["evidence"] = [str(evidence)]
                    result["stdout"] = json.dumps(package)
                    remembered.update(request=request, result=result)
                    if mode == "reconcile":
                        raise subprocess.TimeoutExpired("role", 1)
                    return result

                with (
                    self.subTest(mode=mode, kind=kind),
                    patch.object(e, "doctor", return_value={"active": True}),
                    patch("workflow_runtime.run_protected", side_effect=malformed),
                ):
                    result = e.next(fixture.change, target_files=["src/feature.py"])
                    if mode == "reconcile":
                        digest = importlib.import_module("change_contract").digest
                        observed = dict(
                            remembered["result"],
                            execution_id=remembered["request"]["execution_id"],
                            request_hash=digest(remembered["request"]),
                        )
                        with patch(
                            "workflow_runtime.adapter_call", return_value=observed
                        ):
                            result = e.verify(fixture.change)
                    self.assertEqual(result["state"], "blocked")
                    store = e.store(fixture.change)
                    event = store.latest("execution-completed")
                    package = json.loads(store.blob(event["blobs"]["stdout"]))
                    receipt = {"event_hash": event["hash"], "blobs": event["blobs"]}
                    with self.assertRaisesRegex(ValueError, "evidence"):
                        e.receive(fixture.change, package, receipt)
                    for state_name in ("running", "interrupted"):
                        state = e._state(store)
                        state.update(
                            state=state_name,
                            supervisor_pid=99999999,
                            decision_action="resume",
                        )
                        e._save(store, state)
                        events_before = store.events()
                        visible = e.status(fixture.change)
                        self.assertEqual(visible["state"], "blocked")
                        self.assertNotIn("decision_card", visible)
                        self.assertEqual(store.events(), events_before)
                        with self.assertRaises(ValueError):
                            e.record_decision(fixture.change, "irrelevant")
                        with self.assertRaises(ValueError):
                            e.resume(fixture.change, "irrelevant")
                    self.assertEqual(actor.calls, ["critic"])
                    self.assertIsNone(store.latest("package-consumed"))

    def test_observed_package_raw_bytes(self):
        """R1-4: a new receipt cannot redeliver different JSON bytes for the same execution."""
        e = self.f.engine()
        actor = SyntheticExecution(self.f, e)
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=actor.run),
        ):
            e.next(self.f.change, target_files=["src/feature.py"])
            store = e.store(self.f.change)
            event = store.latest("execution-completed")
            raw = store.blob(event["blobs"]["stdout"])
            package = json.loads(raw)
            receipt = {"event_hash": event["hash"], "blobs": event["blobs"]}
            self.assertEqual(
                e.receive(self.f.change, package, receipt)["state"], "waiting"
            )
            changed = json.dumps(package, indent=2).encode()
            self.assertNotEqual(raw, changed)
            data = dict(event["data"], package_hash=hashlib.sha256(changed).hexdigest())
            other = store.observe(
                "execution-completed", data, {"stdout": changed, "stderr": b""}
            )
            with self.assertRaisesRegex(ValueError, "different bytes"):
                e.receive(self.f.change, package, other)

    def test_native_route_plans(self):
        """NW-3: native dispatch exposes the existing route decision without launching a process."""
        import ast

        route = importlib.import_module("route")
        e = self.f.engine()
        c = self.f.load()
        store = e.store(self.f.change)
        e._save(store, {"state": "ready", "profile": "product"})
        # This matrix tests selection, while lifecycle tests exercise actual admission and receipts.
        matrix = [
            ("producer", "produced", "reviewer"),
            ("reviewer", "approved", "nfr"),
            ("nfr", "approved", "conformance"),
            ("conformance", "approved", "security"),
            ("security", "approved", "docwriter"),
            ("docwriter", "documented", "explainer"),
            ("reviewer", "rejected", "producer"),
            ("nfr", "rejected", "producer"),
            ("producer", "paused", None),
            ("security", "escalated", None),
            ("unexpected", "approved", None),
        ]
        legacy_counter = store.path / ".dispatches"
        legacy_counter.write_text("12\n")
        for stage, status, expected in matrix:
            package = {
                "stage": stage,
                "status": status,
                "spec": self.f.change.name,
                "sdd_ref": str(self.f.change.relative_to(self.f.root)),
                "iteration": 3,
                "artifact": "fixture",
                "evidence": ["fixture"],
                "provenance": {"model": "fixture"},
                "product_delta": None,
            }
            ctx = e._context(c, store, package, {})
            ctx.cfg["SPECIALIST_GATES"] = "nfr conformance security"
            ctx.cfg["CHAIN_MAX_DISPATCH"] = "12"
            with (
                patch.object(route, "check_scope_lock"),
                patch.object(route, "check_kb_readonly"),
                patch.object(route, "check_evidence"),
                patch.object(route, "check_evidence_tree"),
                patch.object(route, "check_partial_result"),
                patch.object(route, "check_critic_input"),
            ):
                try:
                    route.route(ctx)
                except route.StopChain:
                    pass
            self.assertEqual(
                ctx.plan["stage"] if ctx.plan else None, expected, (stage, status)
            )
            if expected:
                iteration = 4 if status == "rejected" else 3
                self.assertEqual(ctx.plan, {"stage": expected, "iteration": iteration})
        self.assertFalse(list(store.path.glob("*.prompt.md")))
        log = (store.path / "chain.log").read_text()
        self.assertNotIn(".prompt.md", log)
        self.assertNotIn(".stdout.log", log)
        self.assertEqual(legacy_counter.read_text(), "12\n")
        tree = ast.parse((KIT / ".aef/checks/workflow_runtime.py").read_text())
        # The runtime must not introduce a stage-pair dispatch table alongside route.
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                self.assertFalse(
                    any(
                        isinstance(key, ast.Tuple)
                        and len(key.elts) == 2
                        and all(
                            isinstance(x, ast.Constant)
                            and x.value
                            in (
                                "producer",
                                "reviewer",
                                "approved",
                                "rejected",
                                "produced",
                            )
                            for x in key.elts
                        )
                        for key in node.keys
                        if key
                    )
                )

    def test_running_and_ceilings_do_not_launch(self):
        """NW-4/15: repeated next while running and exhausted dispatch budget launch no role."""
        e = self.f.engine()
        synthetic = SyntheticExecution(self.f, e)
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=synthetic.run),
        ):
            e.prepare(self.f.change, "product", ["src/feature.py"])
            s = e.store(self.f.change)
            state = e._state(s)
            state.update(
                state="running", supervisor_pid=os.getpid(), execution_id="running"
            )
            e._save(s, state)
            for _ in range(2):
                self.assertEqual(e.next(self.f.change)["state"], "running")
            self.assertEqual(synthetic.calls, [])
            state.update(state="ready", role_launches=12)
            e._save(s, state)
            self.assertEqual(e.next(self.f.change)["reason"], "dispatch ceiling")
            self.assertEqual(synthetic.calls, [])

    def test_scoped_exception_retains_failed_result(self):
        """NW-8: an observed failure needs an exact human exception and current open debt."""
        extra = (
            self.f.spec.read_text()
            .split("### Requirement:", 1)[1]
            .replace("Return result", "Condition")
            .replace("REQ-1", "REQ-2")
        )
        self.f.spec.write_text(self.f.spec.read_text() + "\n### Requirement:" + extra)
        self.f.config["profiles"]["product"]["checks"] = [
            {
                "requirement_ids": ["REQ-1"],
                "argv": [sys.executable, "-c", "raise SystemExit(1)"],
            },
            {
                "requirement_ids": ["REQ-2"],
                "argv": [sys.executable, "-c", 'print("condition passed")'],
            },
        ]
        self.f.config["exceptions"] = [
            {
                "requirement_id": "REQ-1",
                "action": "archive",
                "owner_id": "Owner One",
                "conditions": ["REQ-2"],
                "debt_ref": "fixture:debt",
            }
        ]
        self.f.save_config()
        e = self.f.engine()
        actor = SyntheticExecution(self.f, e)
        with (
            patch.object(e, "doctor", return_value={"active": True}),
            patch("workflow_runtime.run_protected", side_effect=actor.run),
        ):
            e.next(self.f.change, target_files=["src/feature.py"])
            actor.approve("architecture")
            for _ in range(4):
                e.next(self.f.change)
            state = e._state(e.store(self.f.change))
            c = self.f.load()
            with self.assertRaises(ValueError):
                e.require_full_result(c, state)
            with self.assertRaisesRegex(ValueError, "differs"):
                e.action_admission(
                    self.f.change,
                    "archive",
                    {"technical_verdict": "passed", "failed": []},
                )
            card = e.action_admission(self.f.change, "archive")["decision_card"]
            record = {
                "record_id": "risk",
                "revision": "1",
                "text": "Allow this risk",
                "role": "user",
                "provenance": "user",
                "decision": "approve",
                "author_id": "owner",
                "transport_id": "fixture",
                "card": card,
            }
            debt = {
                "record_id": "debt",
                "revision": "1",
                "text": "Correct the condition",
                "ref": "fixture:debt",
                "owner_id": "Owner One",
                "status": "open",
            }
            with (
                patch("workflow_adapters.adapter_call", return_value=record),
                patch("workflow_adapters.resolve_debt", return_value=debt),
            ):
                result = e.action_admission(
                    self.f.change, "archive", source="risk-source"
                )
                self.assertTrue(result["allowed"])
                self.assertEqual(result["technical_verdict"], "failed")
                e.require_full_result(c, state)
                actor.approve("accept")
                self.assertEqual(e.archive(self.f.change)["state"], "complete")

    def test_wrapper_is_bound_to_project_root(self):
        """NW-9/13: a relative installed wrapper resolves from root and cannot be an author target."""
        wrapper = self.f.root / "src/actor.py"
        wrapper.write_bytes((Path(self.tmp.name).resolve() / "adapter.py").read_bytes())
        wrapper.chmod(0o755)
        env = self.f.root / ".aef/policies/chain.env"
        env.write_text(
            env.read_text().replace(
                str(Path(self.tmp.name).resolve() / "adapter.py"), "src/actor.py"
            )
        )
        e = self.f.engine()
        self.assertEqual(e.wrapper_path("src/actor.py"), str(wrapper))
        with patch.object(e, "doctor", return_value={"active": True}):
            with self.assertRaises(ValueError):
                e.prepare(self.f.change, "product", ["src/actor.py"])
            self.assertEqual(
                e.prepare(self.f.change, "product", ["src/feature.py"])["state"],
                "ready",
            )

    def _model_run(self, observation, *, exit_code=0, lost=False, crash=False):
        folder = tempfile.TemporaryDirectory(dir=self.tmp.name)
        self.addCleanup(folder.cleanup)
        f = Fixture(folder.name)
        e = f.engine()
        actor = SyntheticExecution(f, e)
        response = {}

        def run(config, command, request, **kw):
            result = actor.run(config, command, request, **kw)
            package = json.loads(result["stdout"])
            package["provenance"]["model_identity"] = "observed"
            result.update(stdout=json.dumps(package), exit_code=exit_code)
            if observation != "absent":
                result["model_observation"] = observation
            response.update(result, execution_id=request["execution_id"],
                            request_hash=importlib.import_module("change_contract").digest(request))
            if lost:
                raise subprocess.TimeoutExpired(command, 1)
            return result

        with (patch.object(e, "doctor", return_value={"active": True}),
              patch("workflow_runtime.run_protected", side_effect=run)):
            if crash:
                save = e._save

                def fail(store, state):
                    if state["state"] == "blocked":
                        raise RuntimeError("lost supervisor")
                    return save(store, state)

                with patch.object(e, "_save", side_effect=fail), self.assertRaises(RuntimeError):
                    e.next(f.change, target_files=["src/feature.py"])
            else:
                e.next(f.change, target_files=["src/feature.py"])
        return actor, response

    def test_observed_model(self):
        """MI-2: only the adapter can attest to the model."""
        valid = importlib.import_module("workflow_runtime").role_package_ok
        for provenance in ({}, {"model": "other"}):
            self.assertFalse(valid({"stage": "critic", "provenance": provenance},
                                   "critic", "fixture-critic"))
        for observation, expected in [
            ("absent", "declared"), ({"status": "declared"}, "declared"),
            ({"status": "observed", "id": "critic"}, "observed"),
        ]:
            actor, _ = self._model_run(observation)
            events = actor.e.store(actor.f.change).events()
            data, = [ev["data"] for ev in events if ev["kind"] == "execution-completed"]
            self.assertEqual(data["model_identity"], expected)
            self.assertEqual((data["model"], data["id"], data["family"]),
                             ("fixture-critic", "critic", "critic"))
            self.assertTrue(any(ev["kind"] == "package-consumed" for ev in events))

    def _assert_conflict(self, actor):
        e, change = actor.e, actor.f.change
        events = e.store(change).events()
        data, = [ev["data"] for ev in events if ev["kind"] == "execution-completed"]
        self.assertEqual(data.get("model_identity"), "conflict")
        self.assertIn("model-identity", e._technical_result(actor.f.load(), e._state(e.store(change)))["mandatory_failed"])
        self.assertTrue(data["reason"])
        self.assertNotIn("untrusted", str(data))
        self.assertFalse(any(ev["kind"] == "package-consumed" for ev in events))
        with (patch.object(e, "doctor", return_value={"active": True}),
              patch("workflow_runtime.adapter_call") as observe,
              patch("workflow_runtime.run_protected") as run):
            self.assertEqual(e.status(change)["state"], "blocked")
            self.assertEqual(e.next(change)["state"], "blocked")
            for command in (lambda: e.resume(change, "stale"), lambda: e.verify(change),
                            lambda: e.next(change, target_files=["src/feature.py"]),
                            lambda: e.archive(change)):
                with self.assertRaises(ValueError):
                    command()
            self.assertTrue(change.is_dir())
            self.assertNotIn("decision_card", e.status(change))
            observe.assert_not_called()
            run.assert_not_called()

    def test_model_conflict(self):
        """MI-2: malformed evidence or a known conflict takes priority over retry."""
        for observation in [None, [], {}, "untrusted", {"status": "observed"},
                            {"status": "other"}, {"status": "declared", "id": "critic"},
                            {"status": "observed", "id": "untrusted"},
                            {"status": "observed", "id": "critic", "extra": True},
                            {"status": "conflict"}]:
            with self.subTest(observation=observation):
                actor, _ = self._model_run(observation)
                self._assert_conflict(actor)
        actor, _ = self._model_run({"status": "conflict"}, exit_code=9)
        self._assert_conflict(actor)

    def test_model_recovery(self):
        """MI-3: reconciliation cannot replace a completed conflict with a new result."""
        for obs, expected in [({"status": "observed", "id": "critic"}, "observed"),
                              ("absent", "declared"), ({"status": "conflict"}, "conflict")]:
            actor, response = self._model_run(obs, lost=True)
            e, change = actor.e, actor.f.change
            with (patch.object(e, "doctor", return_value={"active": True}),
                  patch("workflow_runtime.adapter_call", side_effect=[
                      dict(response, execution_id="other"), response]) as observer):
                with self.assertRaisesRegex(ValueError, "observation"):
                    e.verify(change)
                e.verify(change)
                self.assertEqual(observer.call_count, 2)
                if expected == "conflict":
                    self._assert_conflict(actor)
                else:
                    self.assertEqual(e.status(change)["state"], "interrupted")
                    actor.approve("resume")
                    self.assertEqual(e.status(change)["decision_action"], "architecture")
                    events = e.store(change).events()
                    data, = [ev["data"] for ev in events if ev["kind"] == "execution-completed"]
                    self.assertEqual(data["model_identity"], expected)
                self.assertEqual(actor.calls, ["critic"])
        # VR-4: a known execution is distinct from an observed model name.
        for obs, expected in (({"status": "observed", "id": "critic"}, "observed"),
                              ("absent", "declared"), ({"status": "conflict"}, "conflict")):
            actor, response = self._model_run(obs, lost=True)
            e, change = actor.e, actor.f.change
            with (patch.object(e, "doctor", return_value={"active": True}),
                  patch("workflow_runtime.adapter_call", return_value=response) as observer):
                e.verify(change)
                result = e.next(change)
                self.assertEqual(observer.call_count, 1)
                self.assertEqual(result.get("decision_action"), None if expected == "conflict" else "architecture")
                self.assertEqual(e.store(change).latest("execution-completed")["data"]["model_identity"], expected)
                self.assertEqual(actor.calls, ["critic"])
        actor, _ = self._model_run({"status": "conflict"}, exit_code=9, crash=True)
        self._assert_conflict(actor)
        f = actor.f
        f.config["model_identity"]["bindings"]["fixture-critic"]["id"] = "corrected"
        f.save_config()
        engine = f.engine()
        with (patch.object(engine, "doctor", return_value={"active": True}),
              patch("workflow_runtime.run_protected", side_effect=actor.run)):
            current = engine.next(f.change, target_files=["src/feature.py"])
            self.assertEqual(current["decision_action"], "architecture")
            self.assertEqual(current["role_launches"], 2)
            self.assertEqual(actor.calls, ["critic", "critic"])

    def test_model_pair_status(self):
        """MI-4: a changed snapshot loses its old review until a new approval."""
        e = self.f.engine()
        actor = SyntheticExecution(self.f, e)
        change = self.f.change

        def run(config, command, request, **kw):
            result = actor.run(config, command, request, **kw)
            if request and actor.calls.count("reviewer") < 2:
                result["model_observation"] = {"status": "observed", "id": request["role"]}
            return result

        with (patch.object(e, "doctor", return_value={"active": True}),
              patch("workflow_runtime.run_protected", side_effect=run)):
            e.next(change, target_files=["src/feature.py"])
            actor.approve("architecture")
            e.next(change)
            self.assertNotIn("model_pair", e.status(change))
            for _ in range(3):
                e.next(change)
            status = e.status(change)
            self.assertNotIn("model_pair", status["decision_card"])
            pair = status["model_pair"]
            self.assertEqual(pair["model_identity"], "observed")
            for role in ("producer", "reviewer"):
                self.assertEqual(pair[role], dict(model="fixture-" + role, id=role,
                                                  family=role, model_identity="observed"))
            (self.f.root / "src/feature.py").write_text("VALUE = 2\n")
            self.assertNotIn("model_pair", e.status(change))
            e.verify(change)
            self.assertNotIn("model_pair", e.status(change))
            for _ in range(3):
                e.next(change)
            pair = e.status(change)["model_pair"]
            self.assertEqual(pair["model_identity"], "declared")
            self.assertEqual(pair["reviewer"]["model_identity"], "declared")
            self.assertEqual(pair["producer"]["model_identity"], "observed")
            actor.approve("accept")
            self.assertNotIn("model_pair", e._state(e.store(change)))
            self.assertEqual(e.archive(change)["state"], "complete")

    def test_model_call_budget(self):
        """NW-15: administrative operations are local and do not spawn a role."""
        e = self.f.engine()
        for _ in range(3):
            self.assertEqual(e.status(self.f.change)["role_launches"], 0)
            self.assertEqual(e.next(self.f.change)["role_launches"], 0)
            self.assertFalse(e.doctor("product")["active"])
        with self.assertRaises(ValueError):
            e.resume(self.f.change, "made-up")
        self.assertEqual(e.status(self.f.change)["role_launches"], 0)
        actor = SyntheticExecution(self.f, e)
        before = set(git(self.f.root, "ls-files").splitlines())
        with (patch.object(e, "doctor", return_value={"active": True}),
              patch("workflow_runtime.run_protected", side_effect=actor.run)):
            e.next(self.f.change, target_files=["src/feature.py"])
            actor.approve("architecture")
            for _ in range(4):
                e.next(self.f.change)
            for _ in range(2):
                e.status(self.f.change)
                e.verify(self.f.change)
                e.audit(self.f.change)
            actor.approve("accept")
            self.assertEqual(e.archive(self.f.change)["state"], "complete")
        self.assertEqual(actor.calls, ["critic", "producer", "reviewer", "docwriter", "explainer"])
        files = set(git(self.f.root, "ls-files", "-co", "--exclude-standard").splitlines())
        current = {str(p.relative_to(self.f.root)) for p in self.f.root.rglob("*")
                   if p.is_file() and ".git" not in p.parts}
        self.assertEqual(current, files - {p for p in before if p.startswith("openspec/changes/")})
        self.assertEqual(len(current - before), 2 + sum(p.startswith("openspec/changes/") for p in before))




# SDD 0011. Each worker starts a fresh interpreter. Only the installation,
# user transport and external execution boundary are synthetic.
PAUSE_QUESTION = "Как округлять сумму?\nДо копеек или до рублей?\n"


def recovery_worker(folder, point):
    import workflow_runtime as runtime
    import workflow_journal as journal
    import time

    base = Path(folder).resolve()
    f = Fixture.__new__(Fixture)
    f.root = base / "component"
    f.change = f.root / "openspec/changes/01-feature"
    e = f.engine()
    s = e.store(f.change)
    actor = SyntheticExecution(f, e)
    grouped = point.startswith("run:")
    point = point.removeprefix("run:")
    scenario = base / "stop-case.json"
    if scenario.exists():
        # The controller must already know the outcome when a diagnostic is appended.
        original_route = runtime.route.route

        def with_diagnostic(ctx):
            with (base / "routed-once").open("x"):
                pass
            try:
                return original_route(ctx)
            finally:
                runtime.route.jlog(ctx, "CONSULT reason=diagnostic-only")

        runtime.route.route = with_diagnostic
    original_observe = s.observe
    write = journal.atomic

    def stop(name):
        if point == name:
            os._exit(74)

    def observe(kind, data, *args, **kwargs):
        if kind == "execution-started" and point == "legacy":
            state = data.pop("state")
            original_observe(kind, data, *args, **kwargs)
            original_observe("state", state)
            os._exit(74)
        result = original_observe(kind, data, *args, **kwargs)
        stop(kind)
        if kind == "execution-completed" and point == "failed":
            os._exit(74)
        if kind == "verification" and len(events(s, kind)) == 2:
            stop("checks-completed")
        return result

    def publish(path, data):
        write(path, data)
        if point == "mid-plan" and (
            Path(path) == f.change / "acceptance.md" or Path(path).parent == s.path
        ) and s.pending_publication():
            stop("mid-plan")

    def execute(config, command, request, **kw):
        label = request.get("role") or command[-1]
        with (base / "calls").open("a") as out:
            print(label, file=out)
        if not request:
            result = actor.run(config, command, request, **kw)
            if label == "print(2)" and point in ("check", "explicit"):
                put(base / "response", json.dumps(result))
                os._exit(74)
            return result
        if point == "live" and (not grouped or label == "producer"):
            put(base / "pending", "1")
            while not (base / "release").exists():
                time.sleep(.02)
        if point == "write":
            put(f.root / "src/feature.py", "VALUE = 2\n")
            (f.root / "src/old.py").unlink()
        if (base / "wrapper").is_file():
            from vendor_neutral import dispatch
            result = dispatch(config, command, request, **kw)
            if point == "unmetered":
                result.pop("usage")
        else:
            result = actor.run(config, command, request, **kw)
        if point in ("waiver", "waiver-ready"):
            packet = json.loads(result["stdout"])
            packet["evidence_summary"] = "REQ-1 check is not applicable."
            result["stdout"] = json.dumps(packet)
        if scenario.exists():
            packet = json.loads(result["stdout"])
            packet.update(json.loads(scenario.read_text()))
            result["stdout"] = json.dumps(packet)
        if point == "pause-handoff":
            packet = json.loads(result["stdout"])
            packet.update(status="paused", question=PAUSE_QUESTION)
            result["stdout"] = json.dumps(packet)
        if point in ("refused", "paused", "pause-again", "pause-blank", "pause-missing"):
            packet = json.loads(result["stdout"])
            packet["status"] = "rejected" if point == "refused" else "paused"
            if point == "paused":
                packet["question"] = PAUSE_QUESTION
            elif point == "pause-again":
                packet["question"] = "Какой тариф применять?"
            elif point == "pause-blank":
                packet["question"] = " \t\n"
            result["stdout"] = json.dumps(packet)
        if point in ("failed", "launch-failed"):
            result["exit_code"] = 127 if point == "launch-failed" else 1
        put(base / "response", json.dumps(dict(result, execution_id=request["execution_id"],
                                                request_hash=runtime.digest(request))))
        stop("observed")
        return result

    def resolve(config, request, **kw):
        if point == "unavailable":
            raise OSError("decision source unavailable")
        if point == "revoked":
            e.config["authorities"].clear()
        assert request["operation"] == "resolve-decision" and request["ref"] == "fixture-message"
        return json.loads((base / "approval").read_text())

    def read(config, request, **kw):
        assert request["operation"] == "observe"
        if point == "unknown" or not (base / "response").exists():
            return dict(execution_id=request["execution_id"], request_hash=request["request_hash"],
                        exit_code=None, stdout="", stderr="")
        reply = json.loads((base / "response").read_text())
        if point in ("execution_id", "request_hash"):
            reply[point] = "foreign"
        if point == "conflict":
            reply["model_observation"] = {"status": "conflict"}
        return reply

    with (patch.object(e, "doctor", return_value={"active": point != "inactive"}),
          patch.object(s, "observe", side_effect=observe),
          patch("workflow_journal.atomic", side_effect=publish),
          patch("workflow_runtime.atomic", side_effect=publish),
          patch("workflow_runtime.run_protected", side_effect=execute),
          patch("workflow_adapters.adapter_call", side_effect=resolve),
          patch("workflow_runtime.adapter_call", side_effect=read)):
        if point == "compete":
            lock = s.lock
            def competing_lock():
                put(base / ("competing-" + str(os.getpid())), "waiting for task lock")
                return lock()
            s.lock = competing_lock
        if point in ("between", "handoff", "pause-handoff"):
            # Suspend *after* releasing the outer lock for the first publication.
            from contextlib import contextmanager
            lock = s.lock
            publications = len(events(s, "publication-completed"))

            @contextmanager
            def pause_at_boundary():
                with lock():
                    yield s
                if not s._depth and len(events(s, "publication-completed")) > publications:
                    stop("between")
                    put(base / "pending", "1")
                    while not (base / "release").exists():
                        time.sleep(.02)

            s.lock = pause_at_boundary
        if not grouped and point in ("write", "refused", "paused", "waiver-ready"):
            def crash(*args, **kwargs):
                os._exit(74)
            e.receive = crash
        if point in ("verify", "explicit"):
            result = e.verify(f.change)
        elif grouped:
            result = e.run(f.change)
        else:
            result = e.status(f.change) if point == "status" else e.next(f.change)
        print(json.dumps(result))


def events(store, kind):
    return [ev for ev in store.events() if ev["kind"] == kind]


class Recovery(unittest.TestCase):
    def fixture(self, stage="critic", profile="product", *, checks=None, limit=None, linked=False, client_variant=None, setup=None):
        tmp = tempfile.TemporaryDirectory(prefix="verified-stage-")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        f = self.f = Fixture(self.base)
        if setup:
            setup(f)
        if client_variant is not None:
            from vendor_neutral import client, ENV
            wrapper = client(self.base / "wrapper", client_variant)
            env = f.root / ENV
            put(env, "\n".join(line if not line.startswith("WRAPPER_") else
                                line.split("=")[0] + '="' + str(wrapper) + '"'
                                for line in env.read_text().splitlines()) + "\n")
        if checks:
            f.config["profiles"]["product"]["checks"] = [
                {"requirement_ids": ["REQ-1"], "argv": [sys.executable, "-c", code]}
                for code in checks]
        if profile != "product":
            cfg = copy.deepcopy(f.config["profiles"]["product"])
            if profile == "research":
                cfg["research_roots"] = cfg["write_roots"]
                f.config["profiles"]["product"]["write_roots"] = ["product"]
            f.config["profiles"][profile] = cfg
        if limit:
            with (f.root / ".aef/policies/chain.env").open("a") as env:
                print(f'CHAIN_MAX_DISPATCH="{limit}"', file=env)
        put(f.root / "src/old.py", "LEGACY = 1")
        git(f.root, "add", "src/old.py")
        git(f.root, "commit", "-qm", "old source")
        f.save_config()
        if linked:
            repo = self.base / "repo"
            f.root.rename(repo)
            git(repo, "worktree", "add", "-q", "--detach", str(f.root))
        self.e = e = f.engine()
        self.store = e.store(f.change)
        self.actor = actor = SyntheticExecution(f, e)
        active = patch.object(e, "doctor", return_value={"active": True})
        active.start()
        self.addCleanup(active.stop)
        e.prepare(f.change, profile, ["src/feature.py", "src/old.py"])
        with patch("workflow_runtime.run_protected", side_effect=actor.run):
            for role in ["critic", "producer", "reviewer", "docwriter", "explainer"]:
                if role == stage:
                    break
                e.next(f.change)
                if role == "critic":
                    actor.approve("architecture")
                    put(self.base / "approval", json.dumps(self.store.latest("owner-decision")["data"]["record"]))

    def spawn(self, point):
        return subprocess.Popen(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(self.base), point],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def finish(self, proc, code=0):
        out = proc.communicate(timeout=60)[0]
        self.assertEqual(proc.returncode, code, out[-1400:])
        if not code:
            return json.loads(out.splitlines()[-1])

    def step(self, point="next", code=0):
        return self.finish(self.spawn(point), code)

    def calls(self):
        path = self.base / "calls"
        return path.read_text().splitlines() if path.exists() else []

    @staticmethod
    def r1(f):
        f.tasks.write_text(f.tasks.read_text().replace("## Autonomy Level\nR2\n",
                                                       "## Autonomy Level\nR1\n"))

    def test_r1_first_next(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Fixture(folder)
            self.r1(f)
            e = f.engine()
            with patch.object(e, "doctor", return_value={"active": True}), \
                    patch("workflow_runtime.run_protected", side_effect=SyntheticExecution(f, e).run) as launch:
                status = e.next(f.change, target_files=["src/feature.py"])
                launch.assert_not_called()
                self.assertEqual(status["decision_card"]["r1_step"]["role"], "critic")
                self.assertEqual(status, e.status(f.change))

    def test_r1_restart(self):
        self.fixture(setup=self.r1)
        change = self.f.change
        roles = ["critic", "producer", "reviewer", "docwriter", "explainer"]
        self.assertEqual(self.step("status")["state"], "waiting")
        for index, role in enumerate(roles):
            with self.subTest(role=role):
                waiting = self.step("status")
                self.assertEqual((waiting["state"], waiting["decision_action"]), ("waiting", "resume"))
                card = waiting["decision_card"]
                step = card["r1_step"]
                self.assertEqual(step["role"], role)
                self.assertEqual(step["write_files"], waiting["target_files"] if role == "producer" else [])
                self.assertEqual(step["verify_missing"], role == "reviewer")
                self.assertEqual(self.step("run:next"), waiting)
                self.assertEqual(self.step(), waiting)
                self.assertEqual(len(events(self.store, "execution-started")), index)
                decision = self.actor.approve("resume", record_only=True)
                self.assertEqual(self.step("status")["decision_card"], card)
                self.e.resume(change, decision)
                self.assertEqual(self.step("status")["next_action"], role)
                result = self.step("run:next" if index % 2 else "next")
                self.assertEqual(result, self.step("status"))
                self.assertEqual(result["state"], "waiting")
                self.assertEqual(result["role_launches"], index + 1)
                self.e.resume(change, decision)
                if role == "critic":
                    self.assertEqual(result["decision_action"], "architecture")
                    self.actor.approve("architecture")
        self.assertEqual(result["decision_action"], "accept")
        self.assertEqual([call for call in self.calls() if call in roles], roles)

    def test_r1_changed_input(self):
        self.fixture(setup=self.r1)
        first = self.step("status")
        self.assertEqual(first["state"], "waiting")
        decision = self.actor.approve("resume", record_only=True)
        self.e.resume(self.f.change, decision)
        put(self.f.root / "src/old.py", "LEGACY = 2")
        new = self.step("run:next")
        self.assertEqual(new["state"], "waiting")
        self.assertNotEqual(first["decision_card"], new["decision_card"])
        self.assertEqual(self.step(), new)
        self.assertFalse(self.calls())

    def test_r1_recover_critic(self):
        self.fixture(setup=self.r1)
        self.assertEqual(self.step("status")["state"], "waiting")
        self.actor.approve("resume")
        put(self.base / "approval", json.dumps(self.store.latest("owner-decision")["data"]["record"]))
        self.step("execution-completed", 74)
        self.assertEqual(self.step("run:next")["state"], "interrupted")
        self.assertEqual(self.step()["decision_action"], "architecture")
        self.actor.approve("architecture")
        self.assertEqual(self.step()["decision_card"]["r1_step"]["role"], "producer")
        self.assertEqual(self.calls(), ["critic"])

    def test_r1_limit(self):
        self.fixture(setup=self.r1, limit=1)
        self.assertEqual(self.step("status")["state"], "waiting")
        self.actor.approve("resume")
        self.step()
        self.actor.approve("architecture")
        stopped = self.step("run:next")
        self.assertEqual(stopped["reason"], "dispatch ceiling")
        self.assertFalse(stopped.get("decision_action"))
        self.assertEqual(self.calls(), ["critic"])

    def test_run_routes_and_limits(self):
        """RUN-1: pass through exactly the same role plans, including rework."""
        for profile in ("product", "harness", "research"):
            with self.subTest(profile=profile):
                paths = []
                for grouped in (False, True):
                    self.fixture("producer", profile)
                    with patch("workflow_runtime.run_protected", side_effect=self.actor.run):
                        if grouped:
                            result = self.e.run(self.f.change)
                        else:
                            for _ in range(4):
                                self.e.next(self.f.change)
                            result = self.e.status(self.f.change)
                    self.assertEqual(result["decision_action"], "accept")
                    self.assertEqual(result["role_launches"], 5)
                    paths.append(self.actor.calls)
                self.assertEqual(paths[0], paths[1])

        def revisions(f):
            path = f.root / ".aef/policies/chain.env"
            put(path, path.read_text() + 'CHAIN_MAX_ITER="2"\n')

        self.fixture("reviewer", setup=revisions)
        def reject(config, command, request, **kwargs):
            result = self.actor.run(config, command, request, **kwargs)
            if request.get("role") == "reviewer":
                result["stdout"] = json.dumps(dict(json.loads(result["stdout"]), status="rejected"))
            return result

        with patch("workflow_runtime.run_protected", side_effect=reject):
            result = self.e.run(self.f.change)
        self.assertEqual(result["reason"], "ESCALATE")
        self.assertEqual(self.actor.calls[-3:], ["reviewer", "producer", "reviewer"])
        retry = events(self.store, "execution-started")[-2]["data"]
        self.assertEqual(retry["state"]["iteration"], 2)
        self.assertIn("rejected_receipt", retry["repeat_reason"])
        self.assert_run_idle()

        self.fixture("producer", limit=2)
        self.assertEqual(self.step("run:next")["reason"], "dispatch ceiling")
        self.assertEqual(self.calls(), ["producer"])
        self.assert_run_idle()
        self.fixture()
        put(self.store.path / "chain.log", "".join(
            "2026-01-01T00:00:00Z | CRITIC-ROUND "
            + json.dumps({"round": n, "digest": str(n)}) + "\n" for n in range(1, 6)))
        self.assertEqual(self.step("run:next")["reason"], "critic ceiling")
        self.assertFalse(self.calls())
        self.assert_run_idle()

    def assert_run_idle(self):
        before = self.store.events()
        expected = self.e.status(self.f.change)
        for _ in range(2):
            self.assertEqual(self.e.run(self.f.change), expected)
        self.assertEqual(self.store.events(), before)

    def test_run_stops(self):
        """RUN-2: no implicit preparation, decisions, recovery or archive."""
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Fixture(tmp)
            engine = fresh.engine()
            with patch.object(engine, "doctor", return_value={"active": True}):
                self.assertEqual(engine.run(fresh.change)["reason"], "not prepared")
                self.assertFalse(engine.store(fresh.change).events())
        self.fixture()
        change = self.f.change
        with patch.object(self.e, "doctor", return_value={"active": False}):
            self.assert_run_idle()
        with patch("workflow_runtime.run_protected", side_effect=self.actor.run):
            result = self.e.run(change)
            self.assertEqual(result, self.e.status(change))
            self.assertEqual(result["decision_action"], "architecture")
            self.assert_run_idle()
            recorded = self.actor.approve("architecture", record_only=True)
            self.assert_run_idle()
            self.e.resume(change, recorded)
            result = self.e.run(change)
            self.assertEqual(result, self.e.status(change))
            self.assertEqual(result["decision_card"]["action"], "accept")
            self.assert_run_idle()
            self.actor.approve("accept")
            self.assertEqual(self.e.status(change)["next_action"], "archive")
            self.assert_run_idle()
            self.assertTrue(change.is_dir())
            self.e.archive(change)
            self.assert_run_idle()
        for role, packet, reason in (
                ("producer", {"status": "escalated"}, "ESCALATED"),
                ("critic", {}, "DISPUTE-MISSING"),
                ("reviewer", {}, "PARTIAL-COMPLETE")):
            with self.subTest(reason=reason):
                self.fixture(role, setup=Fixture.make_partial if role == "reviewer" else None)
                if role == "critic":
                    put(self.store.path / "chain.log", "2026-01-01T00:00:00Z | DISPUTE-OPENED "
                        "spec=01-feature attempt=Q1-a1 question=Q1 source=AC-1 digest=missing\n")
                put(self.base / "stop-case.json", json.dumps(packet))
                result = self.step("run:next")
                self.assertEqual(result["reason"], reason)
                self.assertEqual(result, self.step("status"))
                self.assert_run_idle()

        self.fixture("producer")
        pause = self.step("run:paused")
        self.assertEqual(pause["question"], PAUSE_QUESTION)
        self.assertEqual(pause, self.step("status"))
        self.assert_run_idle()
        self.assertEqual(self.calls(), ["producer"])

    def test_run_cli(self):
        """RUN-2: the same CLI handles compact JSON and indented responses."""
        import contextlib
        import io
        import aef
        from workflow_runtime import Runtime

        self.fixture("producer")
        root = self.f.root
        change = str(self.f.change.relative_to(root))
        cmd = [sys.executable, "-B", str(KIT / ".aef/checks/aef.py"), "--root", str(root)]
        for args in ([], [change, "--profile", "product"], [change, "--target-file", "src/x"]):
            proc = subprocess.run(cmd + ["run", *args], capture_output=True)
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(proc.stdout)

        def cli(change, code, expected="blocked"):
            for flags in ([], ["--json"]):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    self.assertEqual(aef.main(["--root", str(root), *flags, "run", change]), code)
                result = json.loads(buf.getvalue())
                self.assertEqual(result["state"], expected)
                self.assertTrue(result["reason"])

        cli(change, 0)  # Inactive installation.
        with patch.object(Runtime, "doctor", return_value={"active": True}):
            before = self.e.status(self.f.change)
            for plan, action in ((None, "producer"), ({"stage": "producer"}, "reviewer"),
                                 ({"stage": "missing"}, "missing")):
                self.store.observe("state", dict(before, pending_plan=plan, next_action=action))
                cli(change, 1)
            (self.f.change / "proposal.md").unlink()
            cli(change, 1)
        self.assertEqual(len(events(self.store, "execution-started")), 1)

        self.fixture("producer")
        root = self.f.root
        with patch.object(Runtime, "doctor", return_value={"active": True}), patch(
                "workflow_runtime.run_protected", side_effect=self.actor.run):
            cli(change, 0, "waiting")
        self.assertEqual(self.actor.calls, ["critic", "producer", "reviewer", "docwriter", "explainer"])
        self.assertEqual(self.e.status(self.f.change)["decision_action"], "accept")

    def test_run_concurrency(self):
        """RUN-3: deterministic contention during execution and at a boundary."""
        import time
        for point in ("live", "handoff", "pause-handoff"):
            with self.subTest(point=point):
                self.fixture("producer")
                worker = self.spawn("run:" + point)
                try:
                    for _ in range(1000):
                        if (self.base / "pending").exists() or worker.poll() is not None:
                            break
                        time.sleep(.02)
                    self.assertTrue((self.base / "pending").exists())
                    if point == "live":
                        for operation in ("status", "run:next", "next"):
                            self.assertEqual(self.step(operation)["state"], "running")
                    elif point == "handoff":
                        current = self.step()
                        self.assertEqual(current["next_action"], "docwriter")
                    else:
                        current = self.step("status")
                        self.actor.approve("resume")
                finally:
                    put(self.base / "release", "1")
                    result = self.finish(worker)
                if point == "live":
                    self.assertEqual(result["decision_action"], "accept")
                    self.assertEqual(self.calls(), ["producer", 'print("checked")', "reviewer", "docwriter", "explainer"])
                elif point == "handoff":
                    self.assertEqual(result, self.step("status"))
                    self.assertEqual(self.calls(), ["producer", 'print("checked")', "reviewer"])
                else:
                    self.assertEqual(result, current)
                    self.assertEqual(self.calls(), ["producer"])
                    self.assertEqual(self.step("status")["state"], "ready")

    def test_run_restart(self):
        """RUN-3: real interpreter exits, no replay and no implicit publication."""
        for point in ("execution-started", "execution-completed", "package-consumed", "between"):
            with self.subTest(point=point):
                self.fixture("producer")
                self.step("run:" + point, 74)
                before = self.store.events()
                status = self.step("status")
                if point != "between":
                    self.assertEqual(status["state"], "interrupted")
                    self.assertEqual(self.step("run:next"), status)
                    self.assertEqual(self.step("status"), status)
                    self.assertEqual(self.store.events(), before)
                    if point == "execution-started":
                        self.assertEqual(self.step("unknown")["state"], "interrupted")
                        self.assertFalse(self.calls())
                        continue
                    self.assertEqual(self.step()["next_action"], "reviewer")
                else:
                    self.assertEqual(status["next_action"], "reviewer")
                self.assertEqual(self.calls(), ["producer"])
                self.assertEqual(self.step("run:next")["decision_action"], "accept")
                self.assertEqual(self.calls(), ["producer", 'print("checked")', "reviewer", "docwriter", "explainer"])
                self.assertEqual(len(events(self.store, "execution-started")), 5)

    def test_single_role_result(self):
        from itertools import product
        cases = ("self", "two", "duplicate", "text", "fenced", "missing", "mixed", "valid")
        for case, recovery in product(cases, (False, True)):
            with self.subTest(case=case, recovery=recovery):
                self.fixture()
                observed = {}
                def send(*args, **kw):
                    res = self.actor.run(*args, **kw)
                    packet = json.loads(res["stdout"])
                    packet["evidence_summary"] = "**Plain**\n\n- details"
                    if case == "self":
                        duplicate = Path(kw["output_dir"]) / "different.log"
                        packet["evidence"] = [str(duplicate)]
                        duplicate.write_text(json.dumps(packet, indent=2))
                    if case == "mixed":
                        packet["evidence"].append(str(Path(kw["output_dir"]) / "missing"))
                    if case == "missing":
                        del packet["status"]
                    raw = json.dumps(packet)
                    res["stdout"] = {"two": raw + raw, "duplicate": '{"stage":"critic",' + raw[1:],
                                     "text": "ok " + raw, "fenced": "~~~" + raw + "~~~"}.get(case, raw)
                    if recovery:
                        req = args[2]
                        observed.update(res, execution_id=req["execution_id"],
                                        request_hash=importlib.import_module("change_contract").digest(req))
                        raise subprocess.TimeoutExpired("role", 1)
                    return res
                with patch("workflow_runtime.run_protected", side_effect=send):
                    result = self.e.next(self.f.change)
                    if recovery:
                        self.assertEqual(result["state"], "interrupted")
                        with patch("workflow_runtime.adapter_call", return_value=observed):
                            result = self.e.next(self.f.change)
                self.assertEqual(self.actor.calls, ["critic"])
                self.assertEqual(result.get("decision_action") == "architecture", case == "valid")
                if case != "valid":
                    self.assertEqual(result["state"], "blocked")

    def test_authoritative_checks(self):
        self.fixture("reviewer")
        self.assertTrue(all(not v["required"] for v in self.f.config["profiles"]["product"]["gates"].values()))
        self.assertEqual(self.step()["next_action"], "docwriter")
        self.assertEqual(self.calls(), ['print("checked")', "reviewer"])
        # A disabled specialist cannot waive a registered command. Simulate
        # unavailable output and output for another snapshot at the check boundary.
        for mode in ("missing", "stale"):
            self.fixture("reviewer")
            if mode == "stale":
                with patch("workflow_runtime.run_protected", side_effect=self.actor.run):
                    self.e.verify(self.f.change)
                self.assertTrue(self.e.check_results(self.f.load(), self.e._state(self.store))["passed"])
                put(self.f.root / "src/feature.py", "new revision")
            # Interrupt the automatic refresh only. The stored evidence is genuine.
            with patch.object(self.e, "verify", return_value=None) as refresh:
                result = self.e.next(self.f.change)
            refresh.assert_called_once_with(self.f.change, missing_only=True)
            self.assertEqual(result["state"], "blocked")
            self.assertIn("another revision" if mode == "stale" else "evidence missing", result["reason"])
            self.assertEqual(len(events(self.store, "execution-started")), 2)
        # A real positive receipt cannot authorize another revision. Deliver
        # exactly the same observed packet before and after restoring the file.
        self.fixture("reviewer")
        self.step("waiver-ready", 74)
        event = self.store.latest("execution-completed")
        receipt = {"event_hash": event["hash"], "blobs": event["blobs"]}
        packet = json.loads(self.store.blob(event["blobs"]["stdout"]))
        self.assertEqual(packet["status"], "approved")
        self.assertIn("not applicable", packet["evidence_summary"])
        source = self.f.root / "src/old.py"
        saved = source.read_bytes()
        before = self.store.events()
        source.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "another revision"):
            self.e.receive(self.f.change, packet, receipt)
        self.assertEqual(self.store.events(), before)
        source.write_bytes(saved)
        accepted = self.e.receive(self.f.change, packet, receipt)
        self.assertEqual(accepted["next_action"], "docwriter")
        self.assertEqual(self.calls(), ['print("checked")', "reviewer"])
        self.fixture("reviewer", checks=["raise SystemExit(1)"])
        worker = self.spawn("waiver")
        output = worker.communicate(timeout=60)[0]
        self.assertNotEqual(worker.returncode, 0)
        self.assertIn("failed checks", output)
        rejected = self.store.latest("execution-completed")
        reply = json.loads(self.store.blob(rejected["blobs"]["stdout"]))
        self.assertEqual(reply["status"], "approved")
        self.assertEqual(reply["evidence_summary"], packet["evidence_summary"])
        self.assertEqual(self.e.status(self.f.change)["state"], "blocked")
        self.assertFalse(self.e.check_results(self.f.load(), self.e._state(self.store))["passed"])
        self.assertNotIn("docwriter", self.calls())
        self.fixture("reviewer")
        self.step("execution-completed", 74)
        original = self.store.latest("verification")["data"]
        self.store.observe("verification", dict(original, exit_code=1))
        self.assertEqual(self.step()["state"], "blocked")
        self.assertEqual(len(events(self.store, "package-consumed")), 2)

    def test_process_recovery(self):
        import time
        self.fixture()
        self.step("execution-started", 74)
        result = self.step("unknown")
        self.assertEqual((result["state"], result["role_launches"]), ("interrupted", 1))
        self.assertFalse(self.calls())
        self.fixture()
        worker = self.spawn("live")
        try:
            for _ in range(300):
                if (self.base / "pending").exists():
                    break
                time.sleep(.02)
            self.assertTrue((self.base / "pending").exists())
            self.assertEqual(self.step()["state"], "running")
        finally:
            put(self.base / "release", "1")
            self.finish(worker)
        for point in ("observed", "execution-completed", "package-consumed"):
            self.fixture()
            self.step(point, 74)
            if point == "observed":
                self.assertEqual(self.step("unknown")["state"], "interrupted")
            result = self.step()
            self.assertEqual(result["decision_action"], "architecture")
            self.assertEqual(self.calls(), ["critic"])
            self.assertEqual(result["role_launches"], 1)
            for kind in ("package-consumed", "execution-completed"):
                self.assertEqual(len(events(self.store, kind)), 1)
            self.assertEqual((self.store.path / "chain.log").read_text().count("CRITIC-ROUND"), 1)
            self.assertEqual(result["pending_plan"], {"stage": "producer", "iteration": 1})
            self.assertFalse(list(self.store.path.glob("*.prompt.md")))
        self.fixture()
        self.step("observed", 74)
        next(self.store.path.rglob("own-check.log")).unlink()
        self.assertEqual(self.step()["state"], "blocked")

    def test_revision_iteration_after_restart(self):
        """A rejected review advances the producer exactly once, even across recovery."""
        def two_rounds(f):
            env = f.root / ".aef/policies/chain.env"
            put(env, env.read_text() + 'CHAIN_MAX_ITER="2"\n')

        self.fixture("reviewer", setup=two_rounds)
        self.step("refused", 74)
        self.step("package-consumed", 74)
        restored = self.step()
        self.assertEqual(restored["pending_plan"]["iteration"], 2)
        self.assertEqual(restored["next_action"], "producer")
        self.assertEqual(self.step()["next_action"], "reviewer")
        self.step("refused", 74)
        stopped = self.step()
        self.assertEqual(stopped["reason"], "ESCALATE")
        self.assertIsNone(stopped["pending_plan"])
        self.assertEqual(self.calls().count("reviewer"), 2)
        self.assertEqual(self.calls().count("producer"), 1)

    def test_recovery_check_interruption(self):
        for outcome in ("ok", "aborted", "inactive", "explicit", "boundary"):
            def limits(f):
                if outcome == "boundary":
                    f.config["quotas"]["R2"]["time_ms"] = 4
            self.fixture("reviewer", checks=["print(1)", "print(2)"], setup=limits)
            explicit = outcome == "explicit"
            self.step("explicit" if explicit else "check", 74)
            initial = self.step("status")
            self.assertEqual(initial["state"], "interrupted")
            self.assertEqual(self.step("run:next"), initial)
            self.assertEqual(self.step("unknown")["state"], "interrupted")
            self.assertEqual(self.calls(), ["print(1)", "print(2)"])
            if outcome == "inactive":
                self.assertEqual(self.step("inactive")["state"], "blocked")
                self.assertEqual(len(events(self.store, "verification")), 1)
                continue
            if outcome == "aborted":
                file = self.base / "response"
                put(file, json.dumps(dict(json.loads(file.read_text()), aborted=True, exit_code=1)))
            if explicit:
                self.assertEqual(self.step()["next_action"], "verify")
            self.step("verify" if explicit else "next")
            self.assertEqual(self.calls(), ["print(1)", "print(2)"])
            self.assertEqual(self.step("status")["quota"]["spent"]["time_ms"], 4)
            result = self.step()
            if outcome == "boundary":
                self.assertEqual(result["reason"], "quota exhausted")
                self.assertEqual(len(events(self.store, "verification")), 2)
                continue
            self.assertEqual(self.calls().count("print(1)"), 1)
            self.assertEqual(self.calls().count("print(2)"), 1 + (outcome == "aborted"))
            self.assertEqual(self.calls().count("reviewer"), 1)
            self.assertEqual(len(events(self.store, "verification")), 2)
            self.assertEqual(self.step("status")["quota"]["spent"]["time_ms"], len(self.calls()) + 2)

    def measured(self, ms, incoming, outgoing, *, grouped=False):
        budgets = []
        def launch(config, argv, request, **kwargs):
            budgets.append((request or kwargs["attempt"])["budget"])
            result = self.actor.run(config, argv, request, **kwargs)
            result["usage"].update(time_ms=ms, input_tokens=incoming, output_tokens=outgoing)
            return result
        with patch("workflow_runtime.run_protected", side_effect=launch):
            (self.e.run if grouped else self.e.next)(self.f.change)
        self.assertEqual(len(budgets), 1)
        return budgets[0]

    @staticmethod
    def level(f, value):
        f.tasks.write_text(f.tasks.read_text().replace("## Autonomy Level\nR2\n",
                                                       "## Autonomy Level\n" + value + "\n"))

    def change_level(self, old, new):
        f = self.f
        f.tasks.write_text(f.tasks.read_text().replace("## Autonomy Level\n" + old,
                                                       "## Autonomy Level\n" + new))
        self.e.prepare(f.change, "product", ["src/feature.py"])
        return self.e.status(f.change)["quota"]

    def test_quota_binding(self):
        for profile in ("product", "harness", "research"):
            for level in ("R1", "R2", "R3"):
                self.fixture(profile=profile, setup=lambda f: self.level(f, level))
                if level == "R1":
                    self.actor.approve("resume")
                budget = self.measured(1, 1, 2)
                self.assertEqual(budget, dict({"tokens": None}, **self.f.config["quotas"][level]))
        self.fixture()
        self.measured(2000, 100, 200)
        for a, b in (("R2", "R1"), ("R1", "R2")):
            q = self.change_level(a, b)
            self.assertEqual(q["level"], b)
            self.assertEqual(q["available"], dict(time_ms=4000, tokens=700))
        self.f.config["quotas"]["R2"]["tokens"] += 1
        self.f.save_config()
        engine = self.f.engine()
        with patch.object(engine, "doctor", return_value={"active": True}):
            self.assertEqual(engine.status(self.f.change)["state"], "blocked")
            with self.assertRaises(ValueError):
                engine.prepare(self.f.change, "product", ["src/feature.py"])

    def test_quota_boundaries(self):
        for ms, tokens in ((8000, 1), (12, 700), (8001, 1), (1, 701), (8000, 700)):
            self.fixture()
            self.assertEqual(self.measured(2000, 120, 180), dict(time_ms=10000, tokens=1000))
            self.actor.approve("architecture")
            self.assertEqual(self.measured(ms, tokens, 0), dict(time_ms=8000, tokens=700))
            stopped = self.step("status")
            self.assertEqual(stopped["reason"], "quota violation" if ms > 8000 or tokens > 700 else "quota exhausted")
            self.assertEqual(stopped["state"], "blocked")
            self.assertNotIn("decision_card", stopped)
            self.assertEqual(self.step("run:next"), stopped)
            self.assertFalse(self.calls())
        for ms, tokens in ((9999, 999), (10000, 999), (9999, 1000)):
            self.fixture()
            self.measured(ms, tokens, 0)
            self.actor.approve("architecture")
            if ms == 9999 and tokens == 999:
                self.assertEqual(self.measured(1, 0, 1), dict(time_ms=1, tokens=1))
            self.assertEqual(self.step()["reason"], "quota exhausted")
            self.assertFalse(self.calls())

    def test_time_only_budget(self):
        for grouped in (False, True):
            self.fixture(setup=lambda f: self.level(f, "R3"))
            self.measured(8000, 80000, 40000, grouped=grouped)
            q = self.step("status")["quota"]
            self.assertEqual(q["spent"]["tokens"], 120000)
            for key in ("limit", "available", "reserved"):
                self.assertIsNone(q[key]["tokens"])
            self.actor.approve("architecture")
            self.assertEqual(self.measured(3592000, 500, 500), dict(time_ms=3592000, tokens=None))
            self.assertEqual(self.step("status")["quota"]["exhausted"], ["time_ms"])
        self.fixture(setup=lambda f: self.level(f, "R3"))
        self.step("observed", 74)
        path = self.base / "response"
        result = json.loads(path.read_text())
        put(path, json.dumps(dict(result, usage={"time_ms": 1})))
        self.assertEqual(self.step()["state"], "interrupted")
        put(path, json.dumps(result))
        self.step()
        self.assertEqual(self.step("status")["quota"]["spent"]["tokens"], 5)

    def test_quota_level_switch(self):
        for spent in (12000, 21000):
            def setup(f):
                self.level(f, "R3")
                f.config["quotas"]["R2"]["tokens"] = 20000
            self.fixture(setup=setup)
            self.measured(1, spent, 0)
            for a, b in (("R3", "R2"), ("R2", "R3")):
                q = self.change_level(a, b)
                self.assertEqual(q["available"]["tokens"], max(0, 20000-spent))
                self.assertEqual(q["spent"]["tokens"], spent)
                if spent > 20000:
                    self.assertEqual(self.step()["reason"], "quota exhausted")

    def test_quota_checks(self):
        for inline in (False, True):
            for ms in (3, 10000):
                def setup(f):
                    f.config["quotas"]["R2"]["time_ms"] = ms
                self.fixture("reviewer", checks=["print(1)", "print(2)"], setup=setup)
                if not inline:
                    with patch("workflow_runtime.run_protected", side_effect=self.actor.run):
                        self.e.verify(self.f.change)
                self.step()
                started = events(self.store, "verification-started")
                self.assertEqual(started[0]["data"]["budget"], dict(time_ms=ms-2, tokens=0))
                self.assertEqual(len(started), 1 if ms == 3 else 2)
                if ms == 3:
                    self.assertNotIn("reviewer", self.calls())
                    self.assertEqual(self.step("status")["reason"], "quota exhausted")
                else:
                    self.assertEqual(events(self.store, "execution-started")[-1]["data"]["budget"],
                                     dict(tokens=990, time_ms=9996))

    def test_quota_restart(self):
        # A recovered receipt can be consumed at the limit, but cannot authorize a retry.
        for resource, failed in (("time_ms", True), ("tokens", True), ("tokens", False)):
            self.fixture()
            self.step("observed", 74)
            path = self.base / "response"
            reply = json.loads(path.read_text())
            if failed:
                reply.update(exit_code=1, stdout="")
            if resource == "time_ms":
                reply["usage"]["time_ms"] = 10000
            else:
                reply["usage"].update(input_tokens=999, output_tokens=1)
            put(path, json.dumps(reply))
            observed = self.step("verify")
            self.assertIsNone(observed.get("decision_action"))
            self.assertEqual(observed, self.step("status"))
            self.assertEqual(observed["quota"]["exhausted"], [resource])
            self.assertNotIn("decision_card", observed)
            if failed:
                self.assertEqual((observed["state"], observed["reason"]), ("blocked", "quota exhausted"))
                self.assertEqual(self.step(), observed)
                self.assertEqual(self.step("run:next"), observed)
            else:
                self.assertEqual(observed["next_action"], "next")
                self.step()
                self.assertEqual(self.step("status")["decision_action"], "architecture")
            self.assertEqual(len(events(self.store, "execution-started")), 1)

        for point in ("execution-started", "observed", "execution-completed",
                      "verification-started", "check", "checks-completed"):
            role = point.startswith("execution") or point == "observed"
            self.fixture("critic" if role else "reviewer", checks=["print(1)", "print(2)"])
            self.step(point, 74)
            before = self.step("status")
            q = before["quota"]
            if point.endswith("-started"):
                self.assertTrue(q["pending_id"])
                self.assertEqual(q["available"]["time_ms"], 0)
                self.assertEqual(q["exhausted"], [])
                self.assertEqual(self.step("run:next"), before)
                continue
            if point != "checks-completed":
                self.step()
            after = self.step("status")
            self.assertEqual(after["quota"]["spent"]["time_ms"], 1 if role else 4)
            self.assertEqual(self.step("status"), after)
        self.fixture("reviewer", checks=["print(1)", "print(2)"])
        self.step("explicit", 74)
        put(self.f.root / "src/feature.py", "VALUE = 3\n")
        with patch("workflow_runtime.adapter_call", return_value=json.loads((self.base / "response").read_text())):
            with self.assertRaisesRegex(ValueError, "verification changed"):
                self.e.verify(self.f.change)
        self.assertEqual(self.step("status")["quota"]["spent"]["time_ms"], 4)
        self.assertEqual(len(events(self.store, "verification")), 1)

        # A lost explicit check may be observed concurrently, but never run twice.
        self.fixture("reviewer", checks=["print(1)", "print(2)"])
        self.step("explicit", 74)
        workers = [self.spawn(p) for p in ("run:next", "next", "verify")]
        for worker in workers:
            self.finish(worker)
        self.assertEqual(self.calls().count("print(2)"), 1)
        self.assertEqual(len(events(self.store, "verification")), 2)

    def test_quota_observation(self):
        for field, value in (("time_ms", -1), ("input_tokens", 1.2), ("output_tokens", True),
                             ("output_tokens", None), ("request_hash", "foreign"), ("execution_id", "foreign")):
            self.fixture()
            def execute(*args, **kwargs):
                result = self.actor.run(*args, **kwargs)
                put(self.base / "response", json.dumps(result))
                (result["usage"] if "tokens" in field or field == "time_ms" else result)[field] = value
                return result
            with patch("workflow_runtime.run_protected", side_effect=execute):
                self.e.next(self.f.change)
            self.assertEqual(self.step("status")["quota"]["reserved"]["tokens"], 1000)
            self.step()
            self.assertEqual(self.step("status")["quota"]["spent"]["tokens"], 5)
        for kind in ("timeout", "bad-output", "aborted", "claim"):
            self.fixture()
            def outcome(*args, **kw):
                result = self.actor.run(*args, **kw)
                if kind == "timeout":
                    put(self.base / "response", json.dumps(result))
                    raise subprocess.TimeoutExpired("worker", 1)
                if kind == "bad-output":
                    result["stdout"] = []
                if kind == "aborted":
                    result["aborted"] = True
                if kind == "claim":
                    result["stdout"] = json.dumps(dict(json.loads(result["stdout"]), usage={"tokens": 0}))
                return result
            with patch("workflow_runtime.run_protected", side_effect=outcome):
                self.e.next(self.f.change)
            if kind == "timeout":
                self.assertEqual(self.step("status")["quota"]["reserved"]["tokens"], 1000)
                self.step()
            status = self.step("status")
            if kind in ("bad-output", "aborted"):
                self.assertEqual(status["state"], "blocked")
            self.assertEqual(status["quota"]["spent"]["tokens"], 5)
        for point in ("refused", "paused", "launch-failed"):
            self.fixture("producer")
            self.step(point, 74 if point in ("refused", "paused") else 0)
            self.assertEqual(self.step("status")["quota"]["spent"]["tokens"], 10)
        self.fixture()
        self.step()
        record = events(self.store, "execution-completed")[0]["data"]
        self.store.observe("execution-completed", record)
        self.assertEqual(self.step("status")["quota"]["spent"]["tokens"], 5)
        self.store.observe("execution-completed", dict(record, exit_code=1))
        self.assertEqual(self.step("status")["reason"], "quota violation")

    def test_recovery_publication(self):
        for point, foreign in (
            ("explanation-published", False), ("explanation-published", True),
            ("mid-plan", False), ("mid-plan", True),
        ):
            self.fixture("explainer")
            self.step(point, 74)
            path = self.f.change / "acceptance.md"
            pending = self.store.pending_publication()
            plan = pending["data"]["plan"]
            targets = {name: path if name == "acceptance.md" else self.store.path / name
                       for name in plan}
            original = self.store.blob(plan["acceptance.md"][1])
            applied = set()
            for name, (_, after) in plan.items():
                target = targets[name]
                applied.add(target.exists() and target.read_bytes() == self.store.blob(after))
            self.assertEqual(applied, {True, False} if point == "mid-plan" else {True})
            if foreign:
                path.write_text("independent edit")
                def contents():
                    return {name: file.read_bytes() if file.exists() else None
                            for name, file in targets.items()}
                before = contents()
                completed = events(self.store, "publication-completed")
                stopped = self.step()
                self.assertEqual(stopped["state"], "blocked")
                self.assertIn("acceptance.md", stopped["reason"])
                self.assertEqual(contents(), before)
                self.assertEqual(events(self.store, "publication-completed"), completed)
                self.assertEqual(self.store.pending_publication(), pending)
                self.assertEqual(path.read_text(), "independent edit")
                self.assertEqual(self.calls(), ["explainer"])
                continue
            self.assertEqual(self.step()["decision_action"], "accept")
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(len(events(self.store, "explanation-published")), 1)
            with self.assertRaises(ValueError):
                self.e.archive(self.f.change)
            self.actor.approve("accept")
            for _ in range(2):
                self.assertEqual(self.e.archive(self.f.change)["state"], "complete")

    def test_concurrent_recovery(self):
        import time
        self.fixture("producer")
        self.step("execution-completed", 74)
        with self.store.lock():
            workers = [self.spawn("compete") for _ in range(2)]
            for _ in range(500):
                if len(list(self.base.glob("competing-*"))) == 2:
                    break
                time.sleep(.02)
            both_waiting = len(list(self.base.glob("competing-*"))) == 2
        results = [self.finish(w) for w in workers]
        self.assertTrue(both_waiting)
        for state in results:
            self.assertEqual(state["next_action"], "reviewer")
        rec = self.store.latest("execution-completed")
        state = self.e.status(self.f.change)
        before = self.store.events()
        self.e.receive(self.f.change, json.loads(self.store.blob(rec["blobs"]["stdout"])),
                       {"event_hash": rec["hash"], "blobs": rec["blobs"]})
        self.assertEqual(self.e.status(self.f.change), state)
        self.assertEqual(self.store.events(), before)
        self.assertEqual(len(events(self.store, "package-consumed")), 2)
        self.assertEqual(self.calls(), ["producer"])

    def test_stop_recovery(self):
        """NW-3/VR-3: two crashes, one launch and one durable routing decision."""
        def limits(f):
            env = f.root / ".aef/policies/chain.env"
            put(env, env.read_text().replace('CHAIN_MAX_CRITIC_ROUNDS="5"', 'CHAIN_MAX_CRITIC_ROUNDS="1"')
                + 'CHAIN_MAX_ITER="1"\n')

        cases = (
            ("producer", {"status": "escalated"}, None, "ESCALATED", None),
            ("reviewer", {"status": "rejected"}, limits, "ESCALATE", None),
            ("critic", {"verdict": "critical"}, None, "CRITIC verdict=critical", None),
            ("critic", {"verdict": "needs-work"}, None, "CRITIC verdict=needs-work", None),
            ("critic", {"verdict": "clean", "questions": [{}]}, limits, "CRITIC-LIMIT", None),
            ("producer", {"status": "unknown"}, None, "UNKNOWN-STATUS", None),
            ("critic", {}, None, "DISPUTE-MISSING", None),
            ("reviewer", {}, Fixture.make_partial, "PARTIAL-COMPLETE", None),
            ("explainer", {}, None, "acceptance required", "accept"),
        )
        for role, packet, setup, reason, action in cases:
            with self.subTest(reason=reason):
                self.fixture(role, setup=setup)
                if reason == "DISPUTE-MISSING":
                    put(self.store.path / "chain.log", "2026-01-01T00:00:00Z | DISPUTE-OPENED "
                        "spec=01-feature attempt=Q1-a1 question=Q1 source=AC-1 digest=missing\n")
                put(self.base / "stop-case.json", json.dumps(packet))
                count = len(events(self.store, "package-consumed"))
                self.step("execution-completed", 74)
                launch = self.store.latest("execution-started")["data"]["state"]
                calls = self.calls()
                self.assertEqual(calls.count(role), 1)
                self.step("package-consumed", 74)
                saved = self.store.latest("package-consumed")["data"]["state"]
                restored = self.step()
                self.assertEqual(restored, saved)
                current = self.e.status(self.f.change)
                self.assertEqual(self.step(), current)
                self.assertEqual(self.calls(), calls)
                self.assertEqual(len(events(self.store, "package-consumed")), count + 1)
                self.assertEqual(current["role_launches"], launch["role_launches"])
                self.assertEqual(current["iteration"], launch["iteration"])
                self.assertIsNone(current["pending_plan"])
                self.assertTrue((self.store.path / "chain.log").read_text().rstrip().endswith("diagnostic-only"))
                self.assertEqual(current["reason"], reason)
                blocked = reason in ("UNKNOWN-STATUS", "DISPUTE-MISSING")
                self.assertEqual(current["state"], "blocked" if blocked else "waiting")
                self.assertEqual(current.get("decision_card", {}).get("action"), action)
                self.assertEqual(current["next_action"], "revise-contract" if reason == "PARTIAL-COMPLETE" else None)
                self.assertEqual(saved.get("decision_action"), action)
                if action is None:
                    self.assert_no_decision(current)

    def assert_no_decision(self, current):
        before = self.store.events()
        self.assertIsNone(current.get("decision_action"))
        self.assertNotIn("decision_card", current)
        with patch("workflow_adapters.adapter_call") as resolve:
            with self.assertRaisesRegex(ValueError, "no fresh pending human decision"):
                self.e.record_decision(self.f.change, "fixture-message")
            resolve.assert_not_called()
        with self.assertRaises(ValueError):
            self.e.resume(self.f.change, "unused")
        self.assertEqual(self.store.events(), before)

    def test_no_resume_at_ceilings(self):
        for reason in ("dispatch ceiling", "critic ceiling"):
            with self.subTest(reason=reason):
                if reason == "dispatch ceiling":
                    self.fixture("producer", limit=2)
                    self.step("execution-completed", 74)
                    self.assertEqual(self.step()["next_action"], "reviewer")
                else:
                    self.fixture()
                    put(self.store.path / "chain.log", "".join(
                        "2026-01-01T00:00:00Z | CRITIC-ROUND "
                        + json.dumps({"round": n, "digest": str(n)}) + "\n"
                        for n in range(1, 6)))
                calls = self.calls()
                stopped = self.step()
                self.assertEqual((stopped["state"], stopped["reason"]), ("waiting", reason))
                self.assertIsNone(stopped["pending_plan"])
                self.assertIsNone(stopped["next_action"])
                self.assertIsNone(stopped.get("decision_action"))
                self.assert_no_decision(self.step("status"))
                self.assertEqual(self.step(), stopped)
                self.assertEqual(self.calls(), calls)

    def test_legacy_resume_without_plan(self):
        self.fixture("producer")
        state = self.e._state(self.store)
        state.update(state="waiting", reason="ESCALATED", pending_plan=None,
                     next_action=None, decision_action="resume")
        self.e._save(self.store, state)
        card = self.e._card(self.f.load(), state, "resume")
        record = dict(provenance="user", role="user", author_id="owner",
                      transport_id="fixture", decision="approve", text="Continue",
                      revision="1", record_id="old-resume", card=card)
        old = self.store.observe("owner-decision", {"card": card, "record": record})
        before = self.store.events()
        current = self.step("status")
        self.assertEqual((current["state"], current["reason"]), ("waiting", "ESCALATED"))
        self.assert_no_decision(current)
        with self.assertRaisesRegex(ValueError, "not waiting for a fresh decision"):
            self.e.resume(self.f.change, old["event_hash"])
        self.assertEqual(self.step(), current)
        self.assertEqual(self.store.events(), before)
        self.assertEqual(self.calls(), [])

    def test_retry_after_failed_launch(self):
        self.fixture("producer")
        failure = self.step("launch-failed")
        self.assertEqual((failure["state"], failure["reason"]), ("waiting", "launch-failed"))
        self.assertEqual(self.step("status")["decision_card"]["action"], "resume")
        self.actor.approve("resume")
        ready = self.step("status")
        self.assertEqual((ready["state"], ready["next_action"]), ("ready", "producer"))
        self.assertIsNone(ready["decision_action"])
        self.assertEqual(self.calls(), ["producer"])

    def test_unknown_route_outcome_cannot_dispatch(self):
        import route
        original = route.route
        for plan, reason in ((False, "unrecognized-result"), (True, "conflicting route outcomes")):
            with self.subTest(plan=plan):
                self.fixture("producer")

                def unknown(ctx):
                    if plan:
                        original(ctx)
                        self.assertTrue(ctx.plan)
                    return "unrecognized-result"

                with patch.object(route, "route", side_effect=unknown), \
                        patch("workflow_runtime.run_protected", side_effect=self.actor.run):
                    result = self.e.next(self.f.change)
                self.assertEqual(result["state"], "blocked")
                self.assertEqual(result["reason"], reason)
                self.assertIsNone(result["pending_plan"])
                self.assertNotIn("decision_card", result)
                self.assertEqual(self.step(), result)
                self.assertEqual(self.calls(), [])

    def test_consumed_decisions_after_restart(self):
        """Only a pending decision is actionable, including across receipt recovery."""
        self.fixture("producer")
        def check(state, phase, action):
            self.assertEqual((state["state"], state["next_action"]), (phase, action))
            self.assertIsNone(state.get("decision_action"))
            self.assertNotIn("decision_card", state)

        decision = self.store.latest("decision-consumed")["data"]
        self.assertEqual(decision["state"]["architecture_decision"], decision["id"])
        check(decision["state"], "ready", "producer")
        check(self.step("status"), "ready", "producer")
        self.step("execution-completed", 74)
        interrupted = self.step("status")
        self.assertEqual(interrupted["decision_card"]["action"], "resume")
        check(self.step(), "ready", "reviewer")
        check(self.step("status"), "ready", "reviewer")
        with self.assertRaisesRegex(ValueError, "no fresh"):
            self.e.record_decision(self.f.change, "fixture-message")
        for role in ("docwriter", "explainer"):
            check(self.step(), "ready", role)
        self.assertEqual(self.step()["decision_action"], "accept")
        self.assertEqual(self.step("status")["decision_card"]["action"], "accept")
        accepted = self.actor.approve("accept")
        self.assertEqual(accepted["acceptance_decision"],
                         self.store.latest("decision-consumed")["data"]["id"])
        check(accepted, "ready", "archive")
        check(self.step("status"), "ready", "archive")
        check(self.e.archive(self.f.change), "complete", None)
        final = self.step("status")
        check(final, "complete", None)
        self.assertEqual(final["role_launches"], 5)
        self.assertEqual([ev["data"]["action"] for ev in events(self.store, "decision-consumed")],
                         ["architecture", "accept"])

    def test_old_decision_projection(self):
        """Reading legacy states must not rewrite their journal or repeat a decision."""
        self.fixture("producer")
        for phase, stale in (("ready", "architecture"), ("complete", "accept")):
            with self.subTest(phase=phase):
                state = self.e._state(self.store)
                state.update(state=phase, decision_action=stale)
                self.e._save(self.store, state)
                before = self.store.events()
                status = self.step("status")
                self.assertEqual(status["state"], phase)
                self.assertIsNone(status.get("decision_action"))
                self.assertNotIn("decision_card", status)
                self.assertEqual(self.store.events(), before)

    def test_pause_question_after_restart(self):
        self.fixture("producer")
        self.step("paused", 74)  # durable execution-completed, no receive yet
        recovered = self.step()
        self.assertEqual(recovered["reason"], "PAUSED")
        self.assertEqual(recovered["question"], PAUSE_QUESTION)
        current = self.e.status(self.f.change)
        self.assertEqual((current["state"], current["reason"], current["decision_action"]),
                         ("waiting", "PAUSED", "resume"))
        self.assertEqual(current["question"], PAUSE_QUESTION)
        card = current["decision_card"]
        self.assertEqual(set(card), {"owner_id", "action", "scope", "subject_hash"})
        self.assertEqual(self.step(), current)
        self.assertEqual(self.calls(), ["producer"])
        self.assertEqual(len(events(self.store, "package-consumed")), 2)
        inactive = self.step("inactive")
        self.assertNotIn("question", inactive)
        self.assertIsNone(inactive.get("decision_action"))
        resumed = self.actor.approve("resume")
        self.assertNotIn("question", resumed)
        self.assertIsNone(resumed.get("decision_action"))
        self.assertIsNone(self.step("status").get("decision_action"))
        self.assertNotIn("question", self.e.status(self.f.change))
        self.step("pause-again")
        again = self.e.status(self.f.change)
        self.assertEqual(again["question"], "Какой тариф применять?")
        self.assertNotEqual(again["decision_card"]["subject_hash"], card["subject_hash"])
        self.assertEqual(self.calls(), ["producer", "producer"])

    def test_pause_question_is_only_a_view(self):
        self.fixture("producer")
        self.step("paused", 74)
        self.step("package-consumed", 74)  # crash again before publication
        self.assertNotIn("question", self.e.status(self.f.change))
        self.step()
        current = self.e.status(self.f.change)
        self.assertEqual(current["question"], PAUSE_QUESTION)
        receipt = self.store.latest("execution-completed")
        self.assertEqual(current["last_receipt"], receipt["hash"])
        self.assertEqual(json.loads(self.store.blob(receipt["blobs"]["stdout"]))["question"],
                         current["question"])
        # A later observation must never replace the result that caused this pause.
        self.store.observe("execution-completed", dict(receipt["data"], execution_id="other"),
                           {"stdout": b'{"status":"paused","question":"Other?"}'})
        self.assertEqual(self.step(), current)
        resumed = self.actor.approve("resume")
        for key in ("iteration", "role_launches"):
            self.assertEqual(resumed[key], current[key])
        for event in self.store.events():
            data = event["data"]
            saved = data if event["kind"] == "state" else data.get("state")
            if isinstance(saved, dict):
                self.assertNotIn("question", saved, event["kind"])
        self.assertEqual(self.calls(), ["producer"])

    def test_pause_without_question(self):
        for point in ("pause-missing", "pause-blank"):
            with self.subTest(point=point):
                self.fixture("producer")
                self.step(point)
                current = self.e.status(self.f.change)
                self.assertEqual(current["reason"], "PAUSED")
                self.assertIsNone(current["question"])
                self.assertEqual(current["decision_card"]["action"], "resume")
                self.assertEqual(self.step(), current)
                self.assertEqual(self.calls(), ["producer"])

    def test_recovery_boundaries(self):
        self._recovery_integrity()
        self.fixture()
        self.step("legacy", 74)
        legacy = self.step()
        self.assertEqual(legacy["state"], "interrupted")
        self.assertIn("insufficient", legacy["reason"])
        self.assertFalse(events(self.store, "package-consumed"))
        self.assertFalse(self.calls())
        self.fixture("producer")
        self.step("execution-completed", 74)
        declaration = self.store.path / "orchestrator.json"
        changed = json.loads(declaration.read_text())
        changed["admission"]["target_files"] = ["src/old.py"]
        declaration.write_text(json.dumps(changed))
        stopped = self.step()
        self.assertEqual(stopped["state"], "blocked")
        self.assertIn("inputs changed", stopped["reason"])
        visible = self.e.status(self.f.change)
        self.assertEqual(visible["reason"], stopped["reason"])
        self.assertNotIn("decision_card", visible)
        self.assertEqual(self.step()["reason"], stopped["reason"])
        self.assertEqual(len(events(self.store, "recovery-stopped")), 1)
        self.assertEqual(len(events(self.store, "package-consumed")), 1)
        self.fixture("producer")
        self.step("observed", 74)
        for mode, state in (("inactive", "blocked"), ("unavailable", "blocked"), ("revoked", "blocked"),
                            ("request_hash", "interrupted"), ("execution_id", "interrupted")):
            stopped = self.step(mode)
            self.assertEqual(stopped["state"], state)
            reason = {"inactive": "installation", "unavailable": "decision source",
                      "revoked": "not authorized"}.get(mode, "another execution")
            self.assertIn(reason, stopped["reason"])
            with patch.object(self.e, "doctor", return_value={"active": mode != "inactive"}):
                shown = self.e.status(self.f.change)
            self.assertEqual((shown["state"], shown["reason"]), (state, stopped["reason"]))
            self.assertEqual(shown["next_action"], "verify" if state == "interrupted" else None)
            self.assertEqual(len(events(self.store, "package-consumed")), 1)
        conflict = self.step("conflict")
        self.assertEqual(conflict["state"], "blocked")
        self.assertIn("conflict", conflict["reason"])
        with self.assertRaisesRegex(ValueError, "not waiting"):
            self.e.resume(self.f.change, "stale")
        self.assertIn("conflict", self.e.status(self.f.change)["reason"])
        self.assertEqual(self.calls(), ["producer"])
        self.fixture("producer")
        self.step("execution-completed", 74)
        put(self.f.root / "src/feature.py", "foreign")
        self.assertBlocked("source changed")
        self.assertEqual(len(events(self.store, "package-consumed")), 1)
        self.fixture("reviewer")
        self.step("refused", 74)
        result = self.step()
        self.assertEqual(result["next_action"], "producer")
        self.assertIn("rejected_receipt", result["repeat_reason"])
        self.fixture("producer")
        self.step("paused", 74)
        self.assertEqual(self.step()["decision_action"], "resume")
        self.fixture("producer")
        self.step("failed", 74)
        failed = self.step()
        self.assertEqual((failed["state"], failed["reason"]), ("interrupted", "execution-failed"))
        self.assertEqual(len(events(self.store, "package-consumed")), 1)
        self.fixture("producer", limit=2)
        self.step("execution-completed", 74)
        self.assertEqual(self.step()["next_action"], "reviewer")
        self.assertEqual(self.step()["reason"], "dispatch ceiling")
        self.assertEqual(self.calls(), ["producer"])

    def assertBlocked(self, reason):
        stopped = self.step()
        self.assertEqual(stopped["state"], "blocked")
        self.assertIn(reason, stopped["reason"])

    def _recovery_integrity(self):
        self.fixture()
        self.step("execution-completed", 74)
        artifact = next(self.store.path.rglob("own-check.log"))
        saved = artifact.read_bytes()
        artifact.write_text("different")
        self.assertBlocked("evidence changed")
        artifact.write_bytes(saved)
        self.f.design.write_text(self.f.design.read_text().replace("Один обработчик", "Другой обработчик"))
        self.assertBlocked("contract")
        git(self.f.root, "restore", "openspec/changes/01-feature/design.md")
        obs = self.store.latest("execution-completed")
        self.store.observe("execution-completed", dict(obs["data"], exit_code=1))
        self.assertBlocked("quota violation")
        with self.assertRaisesRegex(ValueError, "not waiting"):
            self.e.resume(self.f.change, "stale")
        self.assertFalse(events(self.store, "package-consumed"))
        path = self.store.path / "events.jsonl"
        path.write_bytes(path.read_bytes() + b"{}\n")
        before = path.read_bytes()
        failed = self.spawn("next")
        self.assertIn("journal integrity", failed.communicate(timeout=30)[0])
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(before, path.read_bytes())

    def test_recovery_worktree(self):
        self.fixture("producer", linked=True)
        self.step("write", 74)
        rec = self.store.latest("execution-completed")
        root = self.f.root
        other = self.base / "other"
        git(root, "worktree", "add", "-q", "--detach", str(other))
        self.assertFalse(type(self.e)(other).store(self.f.change).events())
        repo = self.base / "repo"
        git(repo, "worktree", "remove", "--force", str(root))
        git(repo, "worktree", "add", "-q", "--detach", str(root))
        self.assertEqual(self.step()["state"], "blocked")
        raw = self.store.blob(rec["blobs"]["after/src/feature.py"])
        (root / "src/feature.py").write_bytes(raw)
        self.assertEqual(rec["data"]["deleted"], ["src/old.py"])
        (root / "src/old.py").unlink()
        self.assertEqual(self.step()["next_action"], "reviewer")
        self.assertEqual(self.calls(), ["producer"])

    def test_recovery_budget(self):
        for profile in ("product", "harness", "research"):
            for interrupted in (True, False):
                self.fixture(profile=profile)
                for role in ("critic", "producer", "reviewer", "docwriter", "explainer"):
                    if interrupted:
                        self.step("execution-completed", 74)
                    result = self.step()
                    if role == "critic":
                        self.assertEqual(result["decision_action"], "architecture")
                        self.actor.approve("architecture")
                        put(self.base / "approval", json.dumps(self.store.latest("owner-decision")["data"]["record"]))
                self.assertEqual(result["decision_action"], "accept")
                self.assertEqual(self.calls(), ["critic", "producer", 'print("checked")',
                                                "reviewer", "docwriter", "explainer"])
                self.assertEqual(result["role_launches"], 5)
                self.assertEqual(len(events(self.store, "package-consumed")), 5)
                snapshot = (git(self.f.root, "status", "--porcelain"), self.e.source_entries(),
                            (self.f.change / "acceptance.md").read_bytes())
                if interrupted:
                    expected = snapshot
                else:
                    # Generated chain.env contains the temporary store path.
                    for files in (snapshot[1], expected[1]):
                        files.pop(".aef/policies/chain.env")
                        files.pop("workflow.json")
                    self.assertEqual(snapshot, expected)



if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        recovery_worker(*sys.argv[2:])
        sys.exit(0)
    unittest.main()
