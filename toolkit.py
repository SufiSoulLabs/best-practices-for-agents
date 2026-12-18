"""Local utilities for selective context. Run in the project that owns the data."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

LOCAL = Path(".token-local")
NOTES = LOCAL / "notes.json"


def load(path):
    def unique(pairs):
        data = dict(pairs)
        if len(data) != len(pairs):
            raise ValueError(f"duplicate key in {path}")
        return data
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def notes_at(path):
    data = load(path)
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object of notes")
    for key, note in data.items():
        if (not key.strip() or not isinstance(note, dict)
                or not all(isinstance(note.get(f), str) and note[f].strip()
                           for f in ("fact", "source"))
                or not isinstance(note.get("aliases", ""), str)):
            raise ValueError(f"invalid note: {key}")
    return data


def words(text):
    return set(re.findall(r"[^\W_]+", text.casefold()))


def line(key, item):
    return f"[{key}] {item['fact']} ({item['source']})"


def lookup(notes, query, budget=800, limit=3):
    terms = words(query)
    if not terms:
        raise ValueError("provide a keyword")
    scores = {}
    for topic, record in notes.items():
        fields = [words(s) for s in (topic, record.get("aliases", ""), record["fact"])]
        if terms <= set.union(*fields):
            scores[topic] = sum(weight * len(terms & field)
                                for weight, field in zip((4, 2, 1), fields))
    results = []
    for key in sorted(scores, key=lambda k: (-scores[k], k))[:limit]:
        size = len((line(key, notes[key]) + "\n").encode())
        if results and size > budget:
            break
        results.append(key)
        budget -= size
    return results


def search(paths, queries, limit, radius):
    terms = [words(q) for q in queries]
    if any(not t for t in terms):
        raise ValueError("empty search")
    counts = Counter()
    for path in paths:
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, text in enumerate(lines):
            tokens = words(text)
            for n, required in enumerate(terms):
                if counts[n] >= limit or not required <= tokens:
                    continue
                counts[n] += 1
                for j in range(max(i-radius, 0), min(len(lines), i+radius+1)):
                    print(f"Q{n+1} {path}:{j+1} {lines[j]}")
    for n in range(len(terms)):
        if not counts[n]:
            print(f"Q{n+1} no matching line. Broaden search.")


def batch(jobs, timeout, tail):
    if not isinstance(jobs, list) or not jobs or not all(
        isinstance(job, list) and job and all(isinstance(v, str) for v in job)
        and job[0].strip() for job in jobs
    ):
        raise ValueError("expected nonempty list of argument arrays")
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=LOCAL, prefix="run-"))
    print(f"Full logs: {folder}")
    failed = False
    for i, job in enumerate(jobs, 1):
        path = folder / f"{i}.log"
        argv = [sys.executable if a == "{python}" else a for a in job]
        with path.open("wb") as log:
            try:
                status = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=log,
                                        stderr=subprocess.STDOUT, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                status = 124
                log.write(b"\nTimeout")
            except OSError as exc:
                status = 127
                log.write(str(exc).encode())
        failed |= status != 0
        size = path.stat().st_size
        with path.open("rb") as f:
            f.seek(max(0, size-tail))
            text = f.read().decode("utf-8", errors="replace")
        prefix = f"[{size-tail} bytes omitted] " if size > tail else ""
        print(f"{i} exit={status} {prefix}{json.dumps(text.strip(), ensure_ascii=False)}")
    return int(failed)


def benchmark(notes, cases, count, unit):
    """Select on training cases, then compare once on separate test cases."""
    for group in ("train", "test"):
        if not cases[group]:
            raise ValueError("both splits need cases")
        for case in cases[group]:
            if case["topic"] is not None and case["topic"] not in notes:
                raise ValueError("unknown expected topic")
    if set(c["query"].casefold() for c in cases["train"]) & set(
            c["query"].casefold() for c in cases["test"]):
        raise ValueError("question appears in both splits")

    def evaluate(split, size, limit):
        cost = hits = returns = 0
        for start in range(0, len(split), size):
            chunk = split[start:start+size]
            queries = [c["query"] for c in chunk]
            request = "lookup" + (f" --limit {limit}" if limit != 3 else "")
            response = []
            for i, (case, q) in enumerate(zip(chunk, queries), 1):
                keys = lookup(notes, q, limit=limit)
                rows = [line(k, notes[k]) for k in keys]
                expected = case["topic"]
                if expected is None:
                    hits += not keys
                else:
                    hits += expected in keys and case.get("contains", "") in line(expected, notes[expected])
                response.extend(f"Q{i} {r}" for r in rows or ["No matching note."])
            cost += count(request+" "+json.dumps(queries, ensure_ascii=False)+"\n")
            cost += count("\n".join(response)+"\n")
            returns += 1
        return dict(group=size, limit=limit, cost=cost, returns=returns,
                    passed=hits, total=len(split))

    runs = [evaluate(cases["train"], size, limit)
            for size in (1, 2, 4, 8) for limit in (3, 2, 1)]
    eligible = [r for r in runs if r["passed"] == r["total"]]
    result = dict(unit=unit, training=runs, baseline=evaluate(cases["test"], 1, 3))
    if eligible:
        best = min(eligible, key=lambda r: (r["cost"], r["returns"], -r["limit"]))
        result["candidate"] = evaluate(cases["test"], best["group"], best["limit"])
        c = result["candidate"]
        result["improved"] = c["passed"] == c["total"] and c["cost"] < result["baseline"]["cost"]
    else:
        result.update(candidate=None, improved=False)
    return result


def positive(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return n


def capabilities():
    from semantic_memory import model_ready
    def installed(name):
        return importlib.util.find_spec(name) is not None
    return dict(python=sys.version.split()[0], local_commands=["init", "lookup", "search", "batch", "benchmark"],
                project_notes=NOTES.is_file(), tiktoken_installed=installed("tiktoken"),
                embedding_packages={p: installed(p) for p in ("numpy", "onnxruntime", "tokenizers")},
                embedding_files_verified=model_ready())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="cmd", required=True)
    commands.add_parser("doctor", help="Check local features without downloading anything")
    commands.add_parser("init", help="Create an empty local notes file, never overwrite")
    commands.add_parser("download-model", help="Download and verify optional public embedding files")
    find = commands.add_parser("lookup", help="Search explicit decision notes")
    find.add_argument("queries", nargs="*")
    find.add_argument("--all", action="store_true")
    find.add_argument("--semantic", action="store_true", help="Suggest a related note on a keyword miss")
    find.add_argument("--bytes", type=positive, default=800)
    find.add_argument("--limit", type=positive, default=3)
    scan = commands.add_parser("search", help="Find all query words on one line")
    scan.add_argument("paths", nargs="+", type=Path)
    scan.add_argument("-q", action="append", required=True)
    scan.add_argument("--limit", type=positive, default=2)
    scan.add_argument("--radius", type=int, default=0)
    run = commands.add_parser("batch", help="Preview trusted commands. Add --run to execute.")
    run.add_argument("jobs", type=Path)
    run.add_argument("--run", action="store_true")
    run.add_argument("--timeout", type=positive, default=90)
    run.add_argument("--tail", type=positive, default=500)
    test = commands.add_parser("benchmark", help="Evaluate 12 retrieval configurations")
    test.add_argument("cases", type=Path)
    test.add_argument("--tokens", action="store_true", help="Use tiktoken o200k_base (first call may download vocabulary)")
    for sub in (find, test):
        sub.add_argument("--notes", type=Path, default=NOTES)
    args = cli.parse_args()
    if args.cmd == "doctor":
        print(json.dumps(capabilities(), indent=2))
    elif args.cmd == "init":
        LOCAL.mkdir(mode=0o700, exist_ok=True)
        with NOTES.open("x", encoding="utf-8") as f:
            f.write("{}\n")
        print(f"Edit {NOTES}. Keep it out of version control.")
    elif args.cmd == "download-model":
        from semantic_memory import download
        download()
    elif args.cmd == "batch":
        jobs = load(args.jobs)
        if not args.run:
            print("Preview only. Review every command and script before using --run.")
            print(json.dumps(jobs, indent=2))
        else:
            return batch(jobs, args.timeout, args.tail)
    elif args.cmd == "search":
        if args.radius < 0:
            cli.error("radius must be nonnegative")
        search(args.paths, args.q, args.limit, args.radius)
    elif args.cmd == "lookup":
        if args.all == bool(args.queries):
            cli.error("supply one or more quoted queries or --all")
        notes = notes_at(args.notes)
        if args.all:
            for key in notes:
                print(line(key, notes[key]))
        for i, q in enumerate(args.queries, 1):
            keys = lookup(notes, q, args.bytes, args.limit)
            if args.semantic and not keys and notes:
                from semantic_memory import suggest
                key = suggest(notes, q)
                if key:
                    print(f"Q{i} Unverified suggestion: {line(key, notes[key])}")
                    continue
            for r in [line(k, notes[k]) for k in keys] or ["No matching note."]:
                print(f"Q{i} {r}")
    elif args.cmd == "benchmark":
        count, unit = lambda text: len(text.encode()), "UTF-8 bytes"
        if args.tokens:
            import tiktoken
            enc = tiktoken.get_encoding("o200k_base")
            count, unit = lambda text: len(enc.encode_ordinary(text)), enc.name
        result = benchmark(notes_at(args.notes), load(args.cases), count, unit)
        print(json.dumps(result, indent=2))
        if result["candidate"] is None or result["candidate"]["passed"] != result["candidate"]["total"]:
            return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, ImportError, KeyError, TypeError, RuntimeError) as exc:
        sys.exit(f"Error: {exc}")
