"""Prepare masked review packets and score completed rubrics offline. No model calls."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from random import SystemRandom
import sys

from toolkit import load

TRACKS = ("outcome", "trajectory")
KINDS = ("golden", "real", "author")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def digest(packet):
    raw = json.dumps(packet, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()


def write(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


def prepare(data, directory):
    """Accept paired runs of the same task. Never expose arm names or cost in packets."""
    require(text(data["unit"]) and text(data["baseline"]), "specify unit and baseline arm")
    require(isinstance(data["cases"], list) and data["cases"], "no cases")
    arms = set(data["cases"][0]["runs"])
    require(len(arms) >= 2 and data["baseline"] in arms and all(map(text, arms)),
            "need a named baseline and at least one alternative")
    key = dict(baseline=data["baseline"], unit=data["unit"], cases={})
    packet, ballot = {}, {}
    for case in data["cases"]:
        name = case["id"]
        require(text(name) and name not in packet, "missing or duplicate case ID")
        require(case["kind"] in KINDS and text(case["prompt"]), "invalid kind or prompt")
        require(set(case["runs"]) == arms, "every case must contain the same arms")
        for track in TRACKS:
            checks = case[track]
            require(isinstance(checks, list) and checks and all(map(text, checks))
                    and len(set(checks)) == len(checks), f"invalid {track} rubric")
        packet[name] = {k: case[k] for k in ("prompt", *TRACKS)}
        packet[name]["responses"] = {}
        ballot[name] = {}
        key["cases"][name] = {"kind": case["kind"], "labels": {}}
        order = sorted(arms)
        SystemRandom().shuffle(order)
        for n, arm in enumerate(order, 1):
            run = case["runs"][arm]
            cost = run["cost"]
            require(cost is None or (type(cost) in (float, int) and math.isfinite(cost)
                                     and cost >= 0), "use nonnegative cost or null")
            require(text(run["answer"]) and text(run["trace"]), "answer and trace required")
            label = str(n)
            packet[name]["responses"][label] = {k: run[k] for k in ("answer", "trace")}
            ballot[name][label] = {track: [None] * len(case[track]) for track in TRACKS}
            key["cases"][name]["labels"][label] = {"arm": arm, "cost": cost}
    fingerprint = digest(packet)
    key["packet"] = fingerprint
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    write(directory/"private-key.json", key)
    write(directory/"packet.json", packet)
    write(directory/"ballot.json", {"packet": fingerprint, "cases": ballot})


def score(directory, ballot):
    key = load(directory/"private-key.json")
    packet = load(directory/"packet.json")
    require(digest(packet) == key["packet"] == ballot["packet"], "packet mismatch")
    require(set(packet) == set(ballot["cases"]) == set(key["cases"]), "case mismatch")
    baseline = key["baseline"]
    scores, regressions = {}, []
    mix = {k: 0 for k in KINDS}
    for name, case in packet.items():
        labels = key["cases"][name]["labels"]
        mix[key["cases"][name]["kind"]] += 1
        votes = ballot["cases"][name]
        require(set(votes) == set(labels) == set(case["responses"]), "response mismatch")
        passed = {}
        for label, vote in votes.items():
            arm = labels[label]["arm"]
            totals = scores.setdefault(arm, dict(outcome=0, trajectory=0, verified=0,
                                                 total_cost=0, failed_cases=[]))
            require(set(vote) == set(TRACKS), "incomplete grading")
            for track in TRACKS:
                checks = vote[track]
                require(isinstance(checks, list) and len(checks) == len(case[track])
                        and all(type(v) is bool for v in checks),
                        "grade every criterion true or false")
                totals[track] += all(checks)
            passed[arm] = vote
            if all(all(v) for v in vote.values()):
                totals["verified"] += 1
            else:
                totals["failed_cases"].append(name)
            cost = labels[label]["cost"]
            if cost is None or totals["total_cost"] is None:
                totals["total_cost"] = None
            else:
                totals["total_cost"] += cost
        for arm, vote in passed.items():
            for track in TRACKS:
                for i, (before, after) in enumerate(zip(passed[baseline][track], vote[track])):
                    if before and not after:
                        regressions.append(dict(case=name, arm=arm, track=track, criterion=i+1))
    for totals in scores.values():
        cost = totals["total_cost"]
        n = totals["verified"]
        totals["cost_per_verified"] = cost/n if n and cost is not None else None
    return dict(baseline=baseline, unit=key["unit"], tasks=len(packet), mix=mix,
                arms=scores, regressions=regressions)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("runs", type=Path)
    prep.add_argument("directory", type=Path)
    grade = commands.add_parser("score")
    grade.add_argument("directory", type=Path)
    grade.add_argument("ballot", type=Path)
    args = cli.parse_args()
    if args.command == "prepare":
        prepare(load(args.runs), args.directory)
        print("Keep private-key.json private. Review packet.json and ballot.json for redactions.")
    else:
        report = score(args.directory, load(args.ballot))
        print(json.dumps(report, indent=2))
        if any(arm["failed_cases"] for arm in report["arms"].values()):
            return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, TypeError, ValueError, OSError, OverflowError) as exc:
        sys.exit(f"Error: {exc}")
