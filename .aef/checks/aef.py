#!/usr/bin/env python3
"""Small native workflow interface. Administrative commands never invoke a model."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=os.getcwd())
    parser.add_argument("--json", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in (
        "status",
        "next",
        "run",
        "record-decision",
        "resume",
        "verify",
        "archive",
        "audit",
    ):
        p = sub.add_parser(name)
        p.add_argument("change", nargs="?" if name == "verify" else None)
        if name == "next":
            p.add_argument("--profile", default="product")
            p.add_argument("--target-file", action="append")
        if name == "record-decision":
            p.add_argument("--source")
            p.add_argument(
                "--exception-action", choices=("merge", "release", "archive")
            )
        if name == "resume":
            p.add_argument("--decision", required=True)
        if name == "verify":
            p.add_argument("--installation", action="store_true")
            p.add_argument("--profile", default="product")
            p.add_argument("--source")
            p.add_argument("--freeze")
    sub.add_parser("fingerprint")
    p = sub.add_parser("doctor")
    p.add_argument("--profile", default="product")
    p = sub.add_parser("activate")
    p.add_argument("--profile", default="product")
    p.add_argument("--source", required=True)
    args = parser.parse_args(argv)
    try:
        from workflow_runtime import Runtime

        if args.command == "verify" and args.freeze:
            from workflow_adapters import freeze_controller

            print(
                json.dumps(
                    freeze_controller(
                        Path(__file__).resolve().parent, Path(args.freeze)
                    ),
                    ensure_ascii=False,
                )
            )
            return 0
        r = Runtime(args.root)
        change = (
            Path(args.root) / args.change if getattr(args, "change", None) else None
        )
        if args.command == "fingerprint":
            print(r.source_snapshot())
            return 0
        if args.command == "next":
            result = r.next(change, profile=args.profile, target_files=args.target_file)
        elif args.command == "doctor":
            result = r.doctor(args.profile)
        elif args.command == "activate":
            result = r.activate(args.profile, args.source)
        elif args.command == "record-decision":
            result = (
                r.action_admission(change, args.exception_action, source=args.source)
                if args.exception_action
                else r.record_decision(change, args.source)
            )
        elif args.command == "resume":
            result = r.resume(change, args.decision)
        elif args.command == "verify" and args.installation:
            result = r.verify_installation(args.profile, args.source)
        elif change is None:
            raise ValueError("change required")
        else:
            result = getattr(r, args.command)(change)
        print(
            json.dumps(result, ensure_ascii=False, indent=2 if not args.json else None)
        )
        return 0
    except (ValueError, OSError) as e:
        print(json.dumps({"state": "blocked", "reason": str(e)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
