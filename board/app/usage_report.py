"""Build the Claude Code usage charts and tables with the functions in usage's render.py.

It calls the same functions as the MD (usage/tools/usage/claude-code/README.md), so aggregation rules live only in render.py.
board only handles the layout.
"""

import importlib.util
import json
import sys
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=4)
def _render(usage_dir: Path):
    path = usage_dir / "render.py"
    if not path.is_file():
        return None
    # render.py imports chart.py from its parent directory
    sys.path.insert(0, str(usage_dir.parent))
    spec = importlib.util.spec_from_file_location("usage_render", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _days(r, usage_dir: Path) -> list[dict]:
    out = []
    for p in sorted((usage_dir / "data").glob("*.json")):
        try:
            out.append(r.cli_time_only(json.loads(p.read_text(encoding="utf-8"))))
        except json.JSONDecodeError:
            continue
    return out


def team(usage_dir: Path, only: set[str] | None = None) -> dict | None:
    """Everyone's charts and the rows of the volume/output and usage-style tables, sorted by token volume (as in the MD).

    If only is given, limit the lines and rows to those people. The average line always covers everyone, regardless of only.
    """
    r = _render(usage_dir)
    days = _days(r, usage_dir) if r else []
    if not days:
        return None
    by_date, span = r.period(days)
    if not span:
        return None
    accounts = json.loads((usage_dir / "github.json").read_text()) if (usage_dir / "github.json").is_file() else {}
    everyone = sorted({m for d in span if d in by_date for m in by_date[d]["members"]})
    members = everyone if only is None else [m for m in everyone if m in only]
    rows = []
    for m in members:
        u = r.usage(span, by_date, m)
        issues = r.issue_counts(span, by_date, accounts.get(r.name(m)))
        sub, whole = u["subagent"]
        rows.append({
            "email": m,
            "name": r.name(m),
            "tokens": u["tokens"],
            "minutes": r.minutes(u["active_seconds"]),
            "tokens_label": r.compact(u["tokens"]),
            "commits": u["commits"],
            "pull_requests": u["pull_requests"],
            "lines_added": u["lines_added"],
            "lines_removed": u["lines_removed"],
            "issues": issues,
            # As in the MD, the usage-style table lists only people with breakdown records
            "detailed": bool(u["detailed_days"]),
            "skills": r.skill_total(u),
            "subagent": r.ratio(sub, whole),
            "efforts": r.kinds(u["efforts"]),
            "families": r.kinds(u["families"]),
            "per_session": r.compact(u["tokens"] / u["sessions"]) if u["sessions"] else "-",
        })
    rows.sort(key=lambda x: -x["tokens"])
    stats = {m: {**r.usage(span, by_date, m), "issues": r.issue_counts(span, by_date, accounts.get(r.name(m)))} for m in everyone}
    return {
        # Averages cover everyone. With too few people it is None and no average row is shown
        "average": r.average_cells(r.team_average(stats)),
        "since": span[0].isoformat(),
        "until": span[-1].isoformat(),
        "tokens_chart": r.team_chart(span, by_date, members, "tokens", r.compact, average_of=everyone),
        "commits_chart": r.team_chart(span, by_date, members, "commits", lambda v: f"{v:g}", average_of=everyone),
        "rows": rows,
    }


def skills(usage_dir: Path, email: str) -> dict | None:
    """One person's skill count, over the same period and counted the same way as the usage-style table on the Now tab. None if not in usage."""
    t = team(usage_dir, {email})
    if not t or not t["rows"]:
        return None
    return {"count": t["rows"][0]["skills"], "since": t["since"], "until": t["until"]}


def member(usage_dir: Path, email: str) -> dict | None:
    """One person's daily trend chart and per-day rows."""
    r = _render(usage_dir)
    days = _days(r, usage_dir) if r else []
    if not days:
        return None
    by_date, span = r.period(days)
    if not any(email in by_date.get(d, {}).get("members", {}) for d in span):
        return None
    daily = []
    for d in reversed(span):
        v = by_date.get(d, {}).get("members", {}).get(email, {})
        daily.append({
            "label": r.label_of(d),
            "tokens": r.compact(v.get("tokens", 0)),
            "minutes": r.minutes(v.get("active_seconds", 0)),
            "sessions": v.get("sessions", 0),
            "commits": v.get("commits", 0),
            "pull_requests": v.get("pull_requests", 0),
            "skills": sum((v.get("skills") or {}).values()),
        })
    return {"since": span[0].isoformat(), "until": span[-1].isoformat(), "chart": r.member_chart(span, by_date, email), "daily": daily}
