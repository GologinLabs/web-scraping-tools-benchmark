"""Writes every run to results/<tool>/<run_id>/ with UTC timestamps.

results/<tool>/<run_id>/
  meta.json        tool, params (secrets redacted), target URLs, machine info
  runs.csv         one row per request: timings, status, outcome, fields
  runs.jsonl       same rows as JSON (easier to load in pandas)
  session.csv      one row per session tick (target 5)
  summary.json     pass counts and average response time per target
  summary.md       the same summary as a Markdown table
  run.log          console log with timestamps
  raw/             page snapshots and screenshots
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import RESULTS_DIR, env_bool, redact, scrub
from .targets import get_targets

RUN_FIELDS = ["run_id", "tool", "target_id", "target", "url", "run_no", "started_at_utc",
              "finished_at_utc", "elapsed_s", "http_status", "outcome", "reason",
              "fields_found", "fields_total", "fields_json", "vendor_cost", "raw_file",
              "params_json"]
SESSION_FIELDS = ["run_id", "tool", "tick", "minute", "at_utc", "elapsed_s", "logged_in",
                  "exit_ip_masked", "exit_ip_hash", "ip_changed", "http_status", "note"]


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def mask_ip(ip: str | None) -> tuple[str | None, str | None]:
    if not ip:
        return None, None
    ip = ip.strip()
    digest = hashlib.sha1(ip.encode()).hexdigest()[:10]
    if not env_bool("MASK_IPS", True):
        return ip, digest
    if "." in ip:
        parts = ip.split(".")
        return ".".join(parts[:2] + ["x", "x"]), digest
    return ":".join(ip.split(":")[:2]) + ":x", digest


class Recorder:
    def __init__(self, tool: str, args: Any, params: dict, label: str = "", save_raw: bool = True):
        self.tool = tool
        self.started = now_utc()
        stamp = self.started.strftime("%Y%m%dT%H%M%SZ")
        self.run_id = f"{stamp}_{label}" if label else stamp
        self.dir = RESULTS_DIR / tool / self.run_id
        self.raw_dir = self.dir / "raw"
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.save_raw_enabled = save_raw
        self.rows: list[dict] = []
        self.session_rows: list[dict] = []
        self.session_summary: dict | None = None
        self._first_ip_hash: str | None = None
        self._log = open(self.dir / "run.log", "a", encoding="utf-8")

        meta = {
            "tool": tool,
            "run_id": self.run_id,
            "started_at_utc": iso(self.started),
            "args": redact(vars(args)) if args is not None else {},
            "params": redact(params),
            "targets": {t.id: {"name": t.name, "url": t.url, "pass_rule": t.pass_rule}
                        for t in get_targets().values()},
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "tester_location_note": os.getenv("TESTER_LOCATION", "set TESTER_LOCATION in .env"),
        }
        (self.dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

        self._runs_csv = open(self.dir / "runs.csv", "w", newline="", encoding="utf-8")
        self._runs_writer = csv.DictWriter(self._runs_csv, fieldnames=RUN_FIELDS)
        self._runs_writer.writeheader()
        self._jsonl = open(self.dir / "runs.jsonl", "w", encoding="utf-8")
        self._session_csv = None
        self.log(f"results -> {self.dir}")

    # ------------------------------------------------------------ logging
    def log(self, msg: str) -> None:
        line = f"[{iso(now_utc())}] [{self.tool}] {scrub(str(msg))}"
        print(line, flush=True)
        self._log.write(line + "\n")
        self._log.flush()

    def save_raw(self, name: str, content: Any, ext: str = "html") -> str:
        if not self.save_raw_enabled or content is None:
            return ""
        path = self.raw_dir / f"{name}.{ext}"
        if isinstance(content, (dict, list)):
            path.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
        elif isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(str(content), encoding="utf-8", errors="replace")
        return str(path.relative_to(self.dir))

    def shot_path(self, name: str) -> Path:
        return self.raw_dir / f"{name}.png"

    # ------------------------------------------------------------ targets 1-4
    def record_target(self, *, target, run_no: int, started: datetime, finished: datetime,
                      elapsed: float, status: int | None, outcome: str, reason: str,
                      extraction=None, raw_file: str = "", params: dict | None = None,
                      vendor_cost: str | None = None) -> None:
        row = {
            "run_id": self.run_id, "tool": self.tool, "target_id": target.id,
            "target": target.name, "url": target.url, "run_no": run_no,
            "started_at_utc": iso(started), "finished_at_utc": iso(finished),
            "elapsed_s": round(elapsed, 3), "http_status": status, "outcome": outcome,
            "reason": scrub(reason),
            "fields_found": extraction.found if extraction else 0,
            "fields_total": extraction.total if extraction else 0,
            "fields_json": json.dumps(extraction.fields, ensure_ascii=False, default=str) if extraction else "{}",
            "vendor_cost": vendor_cost or "",
            "raw_file": raw_file,
            "params_json": json.dumps(redact(params or {}), default=str),
        }
        self.rows.append(row)
        self._runs_writer.writerow(row)
        self._runs_csv.flush()
        self._jsonl.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        self._jsonl.flush()
        found = f"{row['fields_found']}/{row['fields_total']}"
        self.log(f"T{target.id} run {run_no}: {outcome.upper():11s} {elapsed:6.2f}s "
                 f"HTTP {status} fields {found} {('- ' + reason) if reason else ''}")

    # ------------------------------------------------------------ target 5
    def record_session_tick(self, *, tick: int, minute: float, at: datetime, elapsed: float,
                            logged_in: bool | None, ip: str | None, status: int | None,
                            note: str = "") -> None:
        if self._session_csv is None:
            self._session_csv = open(self.dir / "session.csv", "w", newline="", encoding="utf-8")
            self._session_writer = csv.DictWriter(self._session_csv, fieldnames=SESSION_FIELDS)
            self._session_writer.writeheader()
        masked, digest = mask_ip(ip)
        if digest and self._first_ip_hash is None:
            self._first_ip_hash = digest
        changed = bool(digest and self._first_ip_hash and digest != self._first_ip_hash)
        row = {"run_id": self.run_id, "tool": self.tool, "tick": tick, "minute": round(minute, 2),
               "at_utc": iso(at), "elapsed_s": round(elapsed, 3),
               "logged_in": "" if logged_in is None else logged_in,
               "exit_ip_masked": masked or "", "exit_ip_hash": digest or "", "ip_changed": changed,
               "http_status": status, "note": scrub(note)}
        self.session_rows.append(row)
        self._session_writer.writerow(row)
        self._session_csv.flush()
        state = "n/a" if logged_in is None else ("LOGGED IN" if logged_in else "LOGGED OUT")
        self.log(f"T5 tick {tick} (min {minute:.1f}): {state:10s} ip {masked} "
                 f"{'CHANGED' if changed else ''} {note}")

    def finish_session(self, extra: dict | None = None) -> dict:
        rows = self.session_rows
        logged = [r["logged_in"] for r in rows]
        minutes_logged = 0.0
        if rows and all(isinstance(x, bool) for x in logged):
            for r in rows:
                if r["logged_in"] is True:
                    minutes_logged = r["minute"]
                else:
                    break
        first_change = next((r["minute"] for r in rows if r["ip_changed"]), None)
        total = rows[-1]["minute"] if rows else 0
        summary = {
            "ticks": len(rows),
            "minutes_observed": total,
            "logged_in_minutes": None if not rows or not all(isinstance(x, bool) for x in logged) else minutes_logged,
            "ip_first_changed_at_minute": first_change,
            "ip_checks_ok": sum(1 for r in rows if r["exit_ip_hash"]),
            "ip_stayed_same": (first_change is None) if any(r["exit_ip_hash"] for r in rows) else None,
            **(extra or {}),
        }
        self.session_summary = summary
        self.log(f"T5 summary: {json.dumps(summary)}")
        return summary

    # ------------------------------------------------------------ summary
    def finalize(self) -> dict:
        targets = get_targets()
        per_target = {}
        for tid in sorted({r["target_id"] for r in self.rows}):
            rows = [r for r in self.rows if r["target_id"] == tid]
            times = [r["elapsed_s"] for r in rows if r["outcome"] != "error"]
            pass_times = [r["elapsed_s"] for r in rows if r["outcome"] == "pass"]
            counts: dict[str, int] = {}
            for r in rows:
                counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
            per_target[tid] = {
                "target": targets[tid].name,
                "passes": counts.get("pass", 0),
                "runs": len(rows),
                "outcomes": counts,
                "avg_response_s": round(statistics.mean(times), 2) if times else None,
                "avg_response_pass_only_s": round(statistics.mean(pass_times), 2) if pass_times else None,
            }
        summary = {"tool": self.tool, "run_id": self.run_id, "started_at_utc": iso(self.started),
                   "finished_at_utc": iso(now_utc()), "targets": per_target,
                   "session": self.session_summary}
        (self.dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

        lines = [f"# {self.tool}: run {self.run_id}", "",
                 f"Tested: {self.started.strftime('%B %Y')} (UTC {iso(self.started)})", "",
                 "| Target | Passes | Average response time | Outcomes |",
                 "| --- | --- | --- | --- |"]
        for tid, s in per_target.items():
            outcomes = ", ".join(f"{k} {v}" for k, v in s["outcomes"].items())
            avg = f"{s['avg_response_s']} s" if s["avg_response_s"] is not None else "n/a"
            lines.append(f"| {tid}. {s['target']} | {s['passes']}/{s['runs']} | {avg} | {outcomes} |")
        if self.session_summary:
            ss = self.session_summary
            li = ss.get("logged_in_minutes")
            ip = ss.get("ip_first_changed_at_minute")
            lines.append(f"| 5. Session | logged in {li if li is not None else 'n/a'} of "
                         f"{ss.get('minutes_observed')} min | n/a | "
                         f"IP {'changed at minute ' + str(ip) if ip is not None else 'never changed'} |")
        (self.dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.log("SUMMARY\n" + "\n".join(lines))
        for fh in (self._runs_csv, self._jsonl, self._session_csv, self._log):
            if fh:
                fh.close()
        return summary
