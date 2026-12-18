"""Prepare masked review packets and score completed rubrics offline. No model calls."""
import argparse
import hashlib
from itertools import accumulate
import json
import math
from pathlib import Path
from random import SystemRandom
import sys
import secrets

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


def usage(run, unit):
    """Sum per-request deltas. Cached input is already part of input."""
    if unit not in ("observed_tokens", "simulated_full_replay"):
        require("turns" not in run, "choose a supported turn unit")
        return run["cost"], {}
    require("cost" not in run, "do not double count turns")
    turns = run["turns"]
    require(isinstance(turns, list) and turns, "missing requests")
    if unit == "simulated_full_replay":
        history = run["history"]
        require(type(history) is int and history >= 0 and
                all(type(n) is int and n >= 0 for n in turns), "invalid replay")
        return sum(accumulate(turns)) + history * len(turns), {
            "requests": len(turns), "new": sum(turns)}
    totals = dict(input=0, output=0, cached=0)
    for turn in turns:
        require(isinstance(turn, dict) and set(turn) == set(totals) | {"id"} and text(turn["id"])
                and all(type(n) is int and n >= 0 for n in (turn[k] for k in totals))
                and turn["cached"] <= turn["input"]
                and (turn["input"] + turn["output"] or run.get("status") in ("error", "timeout")), "invalid usage delta")
        for field in totals:
            totals[field] += turn[field]
    return totals["input"] + totals["output"], dict(requests=len(turns), **totals)


def design(data):
    """Extract the pre-collection specification without any responses."""
    return dict(unit=data["unit"], baseline=data["baseline"], settings=data["settings"],
                arms=sorted(data["cases"][0]["runs"]),
                cases=[{k: case[k] for k in ("id", "kind", "prompt", *TRACKS)}
                       for case in data["cases"]])


def prepare(data, directory, roster, commitment, ledger=None):
    """Accept paired runs of the same task. Never expose arm names or cost in packets."""
    require(text(data["unit"]) and text(data["baseline"]), "specify unit and baseline arm")
    require(isinstance(data["cases"], list) and data["cases"], "no cases")
    arms = set(data["cases"][0]["runs"])
    require(len(arms) >= 2 and data["baseline"] in arms and all(map(text, arms)),
            "need a named baseline and at least one alternative")
    require(digest(roster) == commitment and digest(design(data)) == commitment,
            "roster mismatch: check frozen design and digest")
    require(isinstance(data["settings"], dict) and all(text(data["settings"].get(k))
            for k in ("sources", "model", "budget", "attempts")), "incomplete settings")
    observed = data["unit"] == "observed_tokens"
    require(isinstance(ledger, dict) if observed else ledger is None,
            "provide a separate request ledger only for observed_tokens")
    requests = {}
    key = dict(manifest=digest(data), nonce=secrets.token_hex(32), baseline=data["baseline"], unit=data["unit"], cases={})
    packet = {}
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
        key["cases"][name] = {"kind": case["kind"], "labels": {}}
        order = sorted(arms)
        SystemRandom().shuffle(order)
        for n, arm in enumerate(order, 1):
            run = case["runs"][arm]
            cost, details = usage(run, data["unit"])
            if observed:
                for turn in run["turns"]:
                    request_id = turn["id"]
                    require(request_id not in requests, "duplicate request ID")
                    requests[request_id] = dict(case=name, arm=arm, input=turn["input"],
                                                output=turn["output"], cached=turn["cached"])
            status = run.get("status", "completed")
            require(status in ("completed", "timeout", "error"), "invalid status")
            require(cost is None or (type(cost) in (float, int) and math.isfinite(cost)
                                     and cost >= 0), "use nonnegative cost or null")
            require(isinstance(run["answer"], str) and
                    (status != "completed" or text(run["answer"])) and text(run["trace"]),
                    "answer and trace required")
            label = str(n)
            packet[name]["responses"][label] = {k: run[k] for k in ("answer", "trace")}
            key["cases"][name]["labels"][label] = {"arm": arm, "cost": cost,
                                                   "details": details, "status": status}
    if observed:
        require(digest(requests) == digest(ledger), "request ledger mismatch")
    key["design"] = commitment
    key["packet"] = packet
    fingerprint = digest(key)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    write(directory/"private-key.json", key)
    stage(directory, key, "outcome", fingerprint)
    return fingerprint


def stage(directory, key, track, seal):
    packet, votes = {}, {}
    for name, case in key["packet"].items():
        responses = {label: row if track == "trajectory" else {"answer": row["answer"]}
                     for label, row in case["responses"].items()}
        packet[name] = dict(prompt=case["prompt"], criteria=case[track], responses=responses)
        votes[name] = {label: [None]*len(case[track]) for label in responses}
    write(directory/f"{track}.json", packet)
    write(directory/f"{track}-ballot.json", dict(seal=seal, track=track, cases=votes))


def validate(directory, key, ballot, track, seal):
    require(ballot["seal"] == seal and ballot["track"] == track, "packet mismatch")
    require(set(ballot["cases"]) == set(key["packet"]), "case mismatch")
    packet = load(directory/f"{track}.json")
    require(set(packet) == set(key["packet"]), "case mismatch")
    for name, case in key["packet"].items():
        responses = {label: row if track == "trajectory" else {"answer": row["answer"]}
                     for label, row in case["responses"].items()}
        require(packet[name] == dict(prompt=case["prompt"], criteria=case[track],
                                    responses=responses), "packet mismatch")
        votes = ballot["cases"][name]
        require(set(votes) == set(responses), "response mismatch")
        for checks in votes.values():
            require(isinstance(checks, list) and len(checks) == len(case[track])
                    and all(type(v) is bool for v in checks), "grade every criterion true or false")


def reveal(directory, ballot, seal):
    key = load(directory/"private-key.json")
    require(digest(key) == seal, "private record mismatch")
    validate(directory, key, ballot, "outcome", seal)
    write(directory/"locked.json", ballot)
    stage(directory, key, "trajectory", digest(ballot))
    return digest(ballot)


def score(directory, grades, lock, receipt):
    require(digest(grades) == receipt, "final ballot receipt mismatch")
    key = load(directory/"private-key.json")
    outcomes = load(directory/"locked.json")
    require(digest(outcomes) == lock, "outcome lock mismatch")
    validate(directory, key, outcomes, "outcome", digest(key))
    validate(directory, key, grades, "trajectory", lock)
    packet = key["packet"]
    ballot = {"cases": {name: {label: dict(outcome=checks,
                          trajectory=grades["cases"][name][label])
                          for label, checks in labels.items()}
                          for name, labels in outcomes["cases"].items()}}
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
                                                 total_cost=0, failed_cases=[], usage={}, interruptions={}))
            record = labels[label]
            for field, amount in record["details"].items():
                totals["usage"][field] = totals["usage"].get(field, 0) + amount
            if record["status"] != "completed":
                totals["interruptions"][name] = record["status"]
                vote["outcome"] = [False]*len(case["outcome"])
            for track in TRACKS:
                totals[track] += all(vote[track])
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
    return dict(design=key["design"], receipt=receipt, baseline=baseline, unit=key["unit"], tasks=len(packet), mix=mix,
                arms=scores, regressions=regressions)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("runs", type=Path)
    prep.add_argument("directory", type=Path)
    prep.add_argument("--roster", type=Path, required=True)
    prep.add_argument("--commitment", required=True)
    prep.add_argument("--ledger", type=Path)
    commands.add_parser("digest").add_argument("file", type=Path)
    for name in ("reveal", "score"):
        grade = commands.add_parser(name)
        grade.add_argument("directory", type=Path)
        grade.add_argument("ballot", type=Path)
        grade.add_argument("seal")
        if name == "score":
            grade.add_argument("receipt")
    args = cli.parse_args()
    if args.command == "digest":
        print(digest(load(args.file)))
    elif args.command == "prepare":
        print(prepare(load(args.runs), args.directory, load(args.roster),
                      args.commitment, load(args.ledger) if args.ledger else None))
    elif args.command == "reveal":
        print(reveal(args.directory, load(args.ballot), args.seal))
    else:
        report = score(args.directory, load(args.ballot), args.seal, args.receipt)
        print(json.dumps(report, indent=2))
        if any(arm["failed_cases"] for arm in report["arms"].values()):
            return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, TypeError, ValueError, OSError, OverflowError) as exc:
        sys.exit(f"Error: {exc}")
