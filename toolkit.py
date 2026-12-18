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


def ranked(notes, query):
    terms = words(query)
    if not terms:
        raise ValueError("provide a keyword")
    scores = {}
    for topic, record in notes.items():
        fields = [words(s) for s in (topic, record.get("aliases", ""), record["fact"])]
        if terms <= set.union(*fields):
            scores[topic] = sum(weight * len(terms & field)
                                for weight, field in zip((4, 2, 1), fields))
    return sorted(scores, key=lambda k: (-scores[k], k))


def select_notes(notes, query, budget=800, limit=3):
    matches = ranked(notes, query)
    results = []
    for key in matches[:limit]:
        size = len((line(key, notes[key]) + "\n").encode())
        if results and size > budget:
            break
        results.append(key)
        budget -= size
    return results, len(matches) - len(results)


def lookup(notes, query, budget=800, limit=3):
    return select_notes(notes, query, budget, limit)[0]


def lookup_lines(notes, keys, omitted, number):
    rows = [line(key, notes[key]) for key in keys] or ["No matching note."]
    if omitted:
        rows.append(f"PARTIAL: {omitted} more matching notes. Raise --limit or --bytes.")
    return [f"Q{number} {row}" for row in rows]


def search(paths, queries, limit, radius, max_bytes):
    terms = [words(q) for q in queries]
    if any(not t for t in terms):
        raise ValueError("empty search")
    counts, clipped = Counter(), Counter()
    failed = 0
    for path in paths:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError) as exc:
            failed += 1
            print(f"UNREADABLE {path}: {exc}")
            continue
        for i, text in enumerate(lines):
            tokens = words(text)
            for n, required in enumerate(terms):
                if not required <= tokens:
                    continue
                counts[n] += 1
                if counts[n] > limit:
                    continue
                for j in range(max(i-radius, 0), min(len(lines), i+radius+1)):
                    raw = lines[j].encode()
                    value = lines[j]
                    if len(raw) > max_bytes:
                        clipped[n] += 1
                        value = raw[:max_bytes].decode("utf-8", errors="ignore")
                        value += f" [clipped from {len(raw)} bytes]"
                    print(f"Q{n+1} {path}:{j+1} {value}")
    partial = bool(failed)
    for n in range(len(terms)):
        omitted = max(0, counts[n] - limit)
        incomplete = failed or omitted or clipped[n]
        partial |= bool(incomplete)
        status = "PARTIAL" if incomplete else "COMPLETE"
        if not counts[n]:
            print(f"Q{n+1} no matching line in readable files. Broaden search.")
        print(f"Q{n+1} {status} files={len(paths)-failed}/{len(paths)} "
              f"matches={counts[n]} shown={counts[n]-omitted} "
              f"omitted={omitted} clipped={clipped[n]}")
    return 1 if failed else (2 if partial else 0)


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


def validate_cases(notes, cases):
    seen = set()
    for group in ("train", "test"):
        if not isinstance(cases.get(group), list) or not cases[group]:
            raise ValueError("both splits need cases")
        for case in cases[group]:
            if not isinstance(case, dict) or set(case) != {"query", "expected"}:
                raise ValueError("use query and expected (topic to exact fact). "
                                 "Legacy topic/contains labels must be reviewed. See SETUP.md.")
            if not isinstance(case["query"], str):
                raise ValueError("queries must be text")
            fingerprint = frozenset(words(case["query"]))
            if not fingerprint or fingerprint in seen:
                raise ValueError("empty or duplicate normalised query")
            seen.add(fingerprint)
            expected = case["expected"]
            if not isinstance(expected, dict) or any(
                    k not in notes or not isinstance(v, str) or not v.strip()
                    for k, v in expected.items()):
                raise ValueError("expected must map known topics to complete facts, or be {}")


def benchmark(notes, cases, count, unit, history=None, strict=False, hard_bytes=None, path=None):
    """Optimise only complete retrieval. Never infer truth from a matching substring."""
    validate_cases(notes, cases)
    train, test = (set().union(*(c["expected"] for c in cases[g]))
                   for g in ("train", "test"))
    if strict and (not train or not test or train & test):
        raise ValueError("need positive examples and disjoint topics")
    if strict:
        if any(not isinstance(notes[k].get("family"), str) or not notes[k]["family"].strip()
               for k in train | test):
            raise ValueError("disjoint mode requires a reviewed family for each positive note")
        for field in ("fact", "source", "family"):
            def values(keys):
                return {" ".join(notes[k][field].casefold().split()) for k in keys}
            if values(train) & values(test):
                raise ValueError(f"shared {field} across splits")
    if hard_bytes is not None and path is None:
        raise ValueError("capped benchmark requires a notes file")
    if history is not None and history < 0:
        raise ValueError("negative starting history")

    def evaluate(split, size, limit):
        cost = returns = new = retries = 0
        errors = []

        def attempt(start, chunk):
            nonlocal cost, returns, new, retries
            queries = [c["query"] for c in chunk]
            args = ["lookup"]
            if limit != 3:
                args.extend(["--limit", str(limit)])
            if hard_bytes is not None:
                args.extend(["--hard-bytes", str(hard_bytes)])
            response, issues = [], []
            for i, case in enumerate(chunk, 1):
                keys, omitted = select_notes(notes, case["query"], limit=limit)
                actual = {k: notes[k]["fact"] for k in keys}
                expected = case["expected"]
                if omitted or actual != expected:
                    issues.append(dict(case=start+i, omitted=omitted,
                                       missing=len(expected.keys() - actual.keys()),
                                       extra=len(actual.keys() - expected.keys()),
                                       changed=sum(actual[k] != expected[k]
                                                   for k in actual.keys() & expected.keys())))
                response.extend(lookup_lines(notes, keys, omitted, i))
            expected_text = "\n".join(response)+"\n"
            output = expected_text
            overflow = False
            if path is not None:
                args.extend(["--notes", str(path), "--"])
                proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), *args, *queries],
                                      capture_output=True, encoding="utf-8")
                output = proc.stdout + proc.stderr
                overflow = (proc.returncode == 2 and not proc.stdout and
                            proc.stderr.startswith("PARTIAL: output withheld."))
                if not overflow and (proc.returncode or output != expected_text) and not issues:
                    issues.extend(dict(case=start+i+1, exit=proc.returncode, mismatch=True)
                                  for i in range(len(chunk)))
            added = count(json.dumps(args+queries, ensure_ascii=False)+"\n") + count(output)
            new += added
            cost += added if history is None else history + new
            returns += 1
            if overflow:
                mid = len(chunk)//2
                if not mid:
                    errors.append(dict(case=start+1, overflow=True))
                    return
                retries += 2
                attempt(start, chunk[:mid])
                attempt(start+mid, chunk[mid:])
            else:
                errors.extend(issues)

        for start in range(0, len(split), size):
            attempt(start, split[start:start+size])
        return dict(group=size, limit=limit, new=new, cost=cost, returns=returns,
                    retries=retries, passed=len(split)-len(errors), total=len(split), errors=errors)

    runs = [evaluate(cases["train"], size, limit)
            for size in (1, 2, 4, 8) for limit in (3, 2, 1)]
    eligible = [r for r in runs if not r["errors"]]
    best = min(eligible, key=lambda r: (r["cost"], r["returns"], -r["limit"]), default=None)
    baseline = evaluate(cases["test"], 1, 3)
    candidate = evaluate(cases["test"], best["group"], best["limit"]) if best else None
    valid = candidate is not None and not candidate["errors"] and not baseline["errors"]
    return dict(unit=unit, executed=path is not None, hard_bytes=hard_bytes,
                simulated_history=history, shared_topics=len(train & test),
                training=runs, baseline=baseline, candidate=candidate,
                valid=valid, improved=valid and candidate["cost"] < baseline["cost"])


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
    find.add_argument("--hard-bytes", type=positive, help="Total stdout cap for lookup")
    find.add_argument("--bytes", type=positive, default=800)
    find.add_argument("--limit", type=positive, default=3)
    scan = commands.add_parser("search", help="Find all query words on one line")
    scan.add_argument("paths", nargs="+", type=Path)
    scan.add_argument("-q", action="append", required=True)
    scan.add_argument("--limit", type=positive, default=2)
    scan.add_argument("--max-line-bytes", type=positive, default=2048)
    scan.add_argument("--radius", type=int, default=0)
    run = commands.add_parser("batch", help="Preview trusted commands. Add --run to execute.")
    run.add_argument("jobs", type=Path)
    run.add_argument("--run", action="store_true")
    run.add_argument("--timeout", type=positive, default=90)
    run.add_argument("--tail", type=positive, default=500)
    test = commands.add_parser("benchmark", help="Evaluate 12 retrieval configurations")
    test.add_argument("cases", type=Path)
    test.add_argument("--hard-bytes", type=positive)
    test.add_argument("--simulate-history", type=int, help="Starting units for full replay")
    test.add_argument("--disjoint", action="store_true", help="Require separate positive topics")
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
        return search(args.paths, args.q, args.limit, args.radius, args.max_line_bytes)
    elif args.cmd == "lookup":
        if args.all == bool(args.queries):
            cli.error("supply one or more quoted queries or --all")
        notes = notes_at(args.notes)
        def rows():
            if args.all:
                for key in notes:
                    yield line(key, notes[key]), False
            for i, q in enumerate(args.queries, 1):
                keys, omitted = select_notes(notes, q, args.bytes, args.limit)
                if args.semantic and not keys and notes:
                    from semantic_memory import suggest
                    key = suggest(notes, q)
                    if key:
                        yield f"Q{i} Unverified suggestion: {line(key, notes[key])}", False
                        continue
                for row in lookup_lines(notes, keys, omitted, i):
                    yield row, bool(omitted)

        partial = False
        buffer = bytearray()
        for row, incomplete in rows():
            partial |= incomplete
            if args.hard_bytes is None:
                print(row)
                continue
            buffer.extend((row + "\n").encode())
            if len(buffer) > args.hard_bytes:
                print("PARTIAL: output withheld. Narrow queries or raise --hard-bytes.",
                      file=sys.stderr)
                return 2
        if buffer:
            sys.stdout.buffer.write(buffer)
        return 2 if partial else 0
    elif args.cmd == "benchmark":
        count, unit = lambda text: len(text.encode()), "UTF-8 bytes"
        if args.tokens:
            import tiktoken
            enc = tiktoken.get_encoding("o200k_base")
            count, unit = lambda text: len(enc.encode_ordinary(text)), enc.name
        result = benchmark(notes_at(args.notes), load(args.cases), count, unit,
                           args.simulate_history, args.disjoint, args.hard_bytes, args.notes)
        print(json.dumps(result, indent=2))
        if not result["valid"]:
            return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, ImportError, KeyError, TypeError, RuntimeError) as exc:
        sys.exit(f"Error: {exc}")
