"""Offline JSON-RPC trace checker. Reads a single session of JSON Lines."""
import argparse
import json
import sys
from pathlib import Path


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def invalid(_):
    raise ValueError("invalid number")


def analyze(lines, slow_ms=1000):
    pending, findings, durations = {}, [], []
    counts = dict(records=0, requests=0, notifications=0, replies=0, errors=0)
    previous = None

    def flag(line, rule):
        findings.append(dict(line=line, rule=rule))

    for line, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        counts["records"] += 1
        try:
            event = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
        except (ValueError, RecursionError):
            flag(line, "invalid-json")
            continue
        if not isinstance(event, dict) or event.get("from") not in ("client", "server"):
            flag(line, "invalid-envelope")
            continue
        sender = event["from"]
        when = event.get("ms")
        if type(when) is not int or when < 0:
            flag(line, "invalid-time")
            continue
        if previous is not None and when < previous:
            flag(line, "time-reversed")
        previous = when
        msg = event.get("message")
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            flag(line, "invalid-message")
            continue
        if "id" in msg and type(msg["id"]) not in (int, str):
            flag(line, "unsupported-id")
            continue
        if "method" in msg:
            if (not isinstance(msg["method"], str) or "result" in msg or "error" in msg
                    or not isinstance(msg.get("params", {}), (dict, list))):
                flag(line, "invalid-request")
                continue
            if "id" not in msg:
                counts["notifications"] += 1
                continue
            counts["requests"] += 1
            key = sender, msg["id"]
            if key in pending:
                flag(line, "duplicate-pending-id")
            else:
                pending[key] = (line, when)
            continue
        if "id" not in msg or ("result" in msg) == ("error" in msg):
            flag(line, "invalid-response")
            continue
        if "error" in msg:
            err = msg["error"]
            if (not isinstance(err, dict) or type(err.get("code")) is not int
                    or not isinstance(err.get("message"), str)):
                flag(line, "invalid-error")
                continue
            counts["errors"] += 1
        counts["replies"] += 1
        key = ("server" if sender == "client" else "client", msg["id"])
        if key not in pending:
            flag(line, "unmatched-reply")
            continue
        _, started = pending.pop(key)
        elapsed = when - started
        if elapsed >= 0:
            durations.append(elapsed)
            if elapsed > slow_ms:
                flag(line, "slow-reply")
    for line, _ in pending.values():
        flag(line, "missing-reply")
    if not counts["records"]:
        flag(0, "empty-trace")
    durations.sort()
    return dict(counts=counts, matched_timings=len(durations),
                p95_ms=durations[(95 * len(durations) - 1) // 100] if durations else None,
                findings=sorted(findings, key=lambda x: x["line"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--slow-ms", type=int, default=1000)
    args = parser.parse_args()
    if args.slow_ms < 0:
        parser.error("threshold must be non-negative")
    try:
        with args.trace.open(encoding="utf-8-sig") as stream:
            result = analyze(stream, args.slow_ms)
    except (OSError, UnicodeError):
        print("Cannot read UTF-8 trace.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(bool(result["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
