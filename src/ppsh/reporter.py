"""JSON, HTML, and console reporter for PPSH self-healing events."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ppsh.approved_heals import DEFAULT_APPROVED_HEALS_PATH, StrictReviewResult, evaluate_strict_review
from ppsh.patch_suggestions import build_suggested_patch
from ppsh.types import HealingEvent


def _esc(text: Any) -> str:
    return html.escape(str(text if text is not None else ""))


def _bar(label: str, value: float) -> str:
    pct = max(0.0, min(100.0, float(value) * 100.0))
    return (
        f'<div class="bar-row"><span class="bar-label">{_esc(label)}</span>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%"></div></div>'
        f'<span class="bar-val">{pct:.0f}%</span></div>'
    )


class SelfHealingReporter:
    """Collects healing events across a test run and emits JSON, HTML, and console reports."""

    def __init__(
        self,
        *,
        output_dir: str | Path = ".healing-data/reports",
        source_root: str | Path = ".",
        max_unreviewed_heals: int | None = None,
        approved_heals_path: str = DEFAULT_APPROVED_HEALS_PATH,
        suggest_patches: bool = True,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.source_root = Path(source_root)
        self.max_unreviewed_heals = max_unreviewed_heals
        self.approved_heals_path = approved_heals_path
        self.suggest_patches = suggest_patches
        self.events: list[HealingEvent] = []
        self._seen_tests: set[str] = set()
        self._tests_with_healing: set[str] = set()

    def record_test(self, node_id: str) -> None:
        self._seen_tests.add(node_id)

    def add_event(self, event: HealingEvent) -> None:
        self.events.append(event)
        self._tests_with_healing.add(f"{event.test_file}::{event.test_name}")

    def build_report(self) -> tuple[dict[str, Any], StrictReviewResult | None]:
        enriched_events: list[dict[str, Any]] = []
        for ev in self.events:
            if self.suggest_patches and ev.suggested_patch is None and ev.healed and ev.healed_selector:
                ev.suggested_patch = build_suggested_patch(
                    ev.original_selector, ev.healed_selector, self.source_root
                )
            enriched_events.append(ev.to_dict())

        successful = sum(1 for e in self.events if e.healed and not e.needs_review)
        review = sum(1 for e in self.events if e.needs_review)
        failed = sum(1 for e in self.events if not e.healed)
        avg_conf = (
            round(sum(e.confidence for e in self.events) / len(self.events), 3)
            if self.events
            else 0.0
        )

        strict_res: StrictReviewResult | None = None
        strict_summary: dict[str, Any] | None = None
        if self.max_unreviewed_heals is not None:
            strict_res = evaluate_strict_review(
                enriched_events,
                max_unreviewed_heals=self.max_unreviewed_heals,
                approved_heals_path=self.approved_heals_path,
                cwd=str(self.source_root),
                report_path=str(self.output_dir / "healing-report.html"),
            )
            strict_summary = {
                "enabled": True,
                "maxUnreviewedHeals": strict_res.max_unreviewed_heals,
                "approvedHealsPath": strict_res.approved_heals_path,
                "unreviewedHeals": strict_res.count,
                "exceeded": strict_res.exceeded,
                "fileError": strict_res.file_error,
                "unreviewed": [
                    {
                        "testFile": u.get("testFile", ""),
                        "testName": u.get("testName", ""),
                        "originalSelector": u.get("originalSelector", ""),
                        "healedSelector": u.get("healedSelector"),
                    }
                    for u in strict_res.unreviewed
                ],
            }

        report: dict[str, Any] = {
            "summary": {
                "totalTests": len(self._seen_tests),
                "testsWithHealing": len(self._tests_with_healing),
                "totalHealEvents": len(self.events),
                "successfulHeals": successful,
                "reviewNeeded": review,
                "failedHeals": failed,
                "averageConfidence": avg_conf,
            },
            "events": enriched_events,
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }
        if strict_summary is not None:
            report["strictReview"] = strict_summary

        return report, strict_res

    def write_reports(self) -> tuple[Path, Path, dict[str, Any], StrictReviewResult | None]:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        report, strict_res = self.build_report()
        json_path = self.output_dir / "healing-report.json"
        html_path = self.output_dir / "healing-report.html"
        json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        html_path.write_text(self.generate_html(report), encoding="utf-8")
        return json_path, html_path, report, strict_res

    def format_console_summary(self, report: dict[str, Any], strict_res: StrictReviewResult | None = None) -> str:
        s = report["summary"]
        lines = [
            "",
            "=" * 64,
            "PPSH SELF-HEALING REPORT (Runs locally - no GPU/model/subscription)",
            "=" * 64,
            f"  Tests run:          {s['totalTests']}",
            f"  Tests with healing: {s['testsWithHealing']}",
            f"  Total heal events:  {s['totalHealEvents']}",
            f"  Auto-healed:        {s['successfulHeals']}",
            f"  Needs review:       {s['reviewNeeded']}",
            f"  Failed heals:       {s['failedHeals']}",
            f"  Avg confidence:     {s['averageConfidence'] * 100:.1f}%",
            f"  HTML report:        {self.output_dir / 'healing-report.html'}",
            f"  JSON report:        {self.output_dir / 'healing-report.json'}",
            "=" * 64,
        ]
        if strict_res is not None:
            lines.append(strict_res.message)
        return "\n".join(lines)

    def generate_html(self, report: dict[str, Any]) -> str:
        s = report["summary"]
        strict = report.get("strictReview")
        strict_banner = ""
        if strict:
            cls = "strict-fail" if strict["exceeded"] else "strict-ok"
            label = (
                f"Strict CI Failed: {strict['unreviewedHeals']} unreviewed heal(s) > maxUnreviewedHeals={strict['maxUnreviewedHeals']}"
                if strict["exceeded"]
                else f"Strict CI Passed: {strict['unreviewedHeals']} unreviewed heal(s) <= maxUnreviewedHeals={strict['maxUnreviewedHeals']}"
            )
            strict_banner = f'<div class="strict-banner {cls}">{_esc(label)} &middot; Approved file: <code>{_esc(strict["approvedHealsPath"])}</code></div>'

        rows: list[str] = []
        for ev in report["events"]:
            status_cls = "failed" if not ev["healed"] else ("review" if ev["needsReview"] else "healed")
            status_txt = "Failed" if not ev["healed"] else ("Needs Review" if ev["needsReview"] else "Auto-Healed")
            bd = ev.get("scoreBreakdown")
            bd_html = ""
            if bd:
                bd_html = (
                    '<div class="breakdown">'
                    + _bar("Text", bd["textContent"])
                    + _bar("Tag", bd["tagName"])
                    + _bar("Attrs", bd["attributes"])
                    + _bar("Structure", bd["structure"])
                    + _bar("Position", bd["visualPosition"])
                    + _bar("ARIA", bd["ariaRole"])
                    + "</div>"
                )
            patch = ev.get("suggestedPatch")
            patch_html = ""
            if patch and patch.get("diff"):
                loc_info = f"{patch['file']}:{patch['line']}" if patch.get("file") else "Page Object suggestion"
                patch_html = f'<div class="patch"><div class="patch-title">Suggested patch ({_esc(loc_info)})</div><pre>{_esc(patch["diff"])}</pre></div>'

            rows.append(
                f"""<tr class="{status_cls}">
                  <td><span class="badge {status_cls}">{status_txt}</span><div class="conf">{ev['confidence'] * 100:.1f}%</div></td>
                  <td><div class="test-name">{_esc(ev['testName'])}</div><div class="test-file">{_esc(ev['testFile'])}</div></td>
                  <td>
                    <div class="sel-old"><code>{_esc(ev['originalSelector'])}</code></div>
                    <div class="sel-arrow">&rarr;</div>
                    <div class="sel-new"><code>{_esc(ev['healedSelector'] or 'not healed')}</code></div>
                    <div class="explanation">{_esc(ev['explanation'])}</div>
                    {patch_html}
                  </td>
                  <td>{bd_html}</td>
                </tr>"""
            )

        rows_html = "\n".join(rows) if rows else '<tr><td colspan="4" class="empty">No healing events recorded in this run.</td></tr>'

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>PPSH — Self-Healing Report</title>
  <style>
    :root {{
      --bg: #0b0f17;
      --surface: #121826;
      --surface-2: #192234;
      --border: #26324a;
      --text: #e6edf7;
      --muted: #93a4bd;
      --green: #10b981;
      --amber: #f59e0b;
      --red: #ef4444;
      --cyan: #22d3ee;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 32px;
      background: var(--bg);
      color: var(--text);
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      line-height: 1.5;
    }}
    .wrap {{ max-width: 1240px; margin: 0 auto; }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      border-bottom: 1px solid var(--border);
      padding-bottom: 18px;
      margin-bottom: 24px;
    }}
    h1 {{ margin: 0; font-size: 28px; letter-spacing: -0.02em; }}
    .subtitle {{ color: var(--muted); font-size: 14px; margin-top: 6px; }}
    .pill {{
      background: rgba(34, 211, 238, 0.12);
      border: 1px solid rgba(34, 211, 238, 0.4);
      color: var(--cyan);
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
    }}
    .cards {{
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 14px;
      margin-bottom: 20px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
    }}
    .card .label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }}
    .card .value {{ font-size: 28px; font-weight: 700; margin-top: 6px; }}
    .card.green .value {{ color: var(--green); }}
    .card.amber .value {{ color: var(--amber); }}
    .card.red .value {{ color: var(--red); }}
    .card.cyan .value {{ color: var(--cyan); }}
    .strict-banner {{
      padding: 12px 16px;
      border-radius: 10px;
      margin-bottom: 20px;
      font-size: 14px;
      font-weight: 500;
    }}
    .strict-ok {{ background: rgba(16,185,129,0.12); border: 1px solid rgba(16,185,129,0.4); color: #6ee7b7; }}
    .strict-fail {{ background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.4); color: #fca5a5; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      overflow: hidden;
    }}
    th {{
      text-align: left;
      padding: 12px 16px;
      background: var(--surface-2);
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      border-bottom: 1px solid var(--border);
    }}
    td {{
      padding: 16px;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
      font-size: 14px;
    }}
    .badge {{
      display: inline-block;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
    }}
    .badge.healed {{ background: rgba(16,185,129,0.16); color: #34d399; border: 1px solid rgba(16,185,129,0.4); }}
    .badge.review {{ background: rgba(245,158,11,0.16); color: #fbbf24; border: 1px solid rgba(245,158,11,0.4); }}
    .badge.failed {{ background: rgba(239,68,68,0.16); color: #f87171; border: 1px solid rgba(239,68,68,0.4); }}
    .conf {{ margin-top: 8px; font-weight: 700; font-size: 16px; color: var(--text); }}
    .test-name {{ font-weight: 600; }}
    .test-file {{ font-size: 12px; color: var(--muted); margin-top: 3px; }}
    code {{
      font-family: "JetBrains Mono", Consolas, monospace;
      font-size: 12.5px;
      background: #0d1320;
      padding: 2px 6px;
      border-radius: 6px;
      border: 1px solid var(--border);
    }}
    .sel-old code {{ color: #fca5a5; }}
    .sel-new code {{ color: #6ee7b7; }}
    .sel-arrow {{ color: var(--muted); font-size: 12px; margin: 3px 0; }}
    .explanation {{ margin-top: 8px; font-size: 13px; color: var(--muted); }}
    .breakdown {{ min-width: 220px; }}
    .bar-row {{ display: grid; grid-template-columns: 64px 1fr 38px; align-items: center; gap: 8px; margin-bottom: 5px; font-size: 12px; }}
    .bar-label {{ color: var(--muted); }}
    .bar-track {{ height: 7px; background: #0d1320; border-radius: 999px; overflow: hidden; border: 1px solid var(--border); }}
    .bar-fill {{ height: 100%; background: linear-gradient(90deg, #06b6d4, #10b981); border-radius: 999px; }}
    .bar-val {{ text-align: right; font-family: Consolas, monospace; color: var(--text); }}
    .patch {{ margin-top: 10px; background: #0a0f1a; border: 1px solid var(--border); border-radius: 8px; padding: 10px; }}
    .patch-title {{ font-size: 11px; color: var(--cyan); text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 6px; }}
    .patch pre {{ margin: 0; font-family: Consolas, monospace; font-size: 12px; color: #cbd5e1; white-space: pre-wrap; }}
    .empty {{ text-align: center; color: var(--muted); padding: 36px; }}
    footer {{ margin-top: 22px; font-size: 12px; color: var(--muted); display: flex; justify-content: space-between; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>PPSH Self-Healing Report</h1>
        <div class="subtitle">pytest-playwright-self-healing &middot; Heal locators, never assertions</div>
      </div>
      <div class="pill">Runs on any laptop &middot; No GPU, model, or subscription</div>
    </header>

    <section class="cards">
      <div class="card"><div class="label">Tests Run</div><div class="value">{s['totalTests']}</div></div>
      <div class="card green"><div class="label">Auto-Healed</div><div class="value">{s['successfulHeals']}</div></div>
      <div class="card amber"><div class="label">Needs Review</div><div class="value">{s['reviewNeeded']}</div></div>
      <div class="card red"><div class="label">Failed Heals</div><div class="value">{s['failedHeals']}</div></div>
      <div class="card cyan"><div class="label">Avg Confidence</div><div class="value">{s['averageConfidence'] * 100:.1f}%</div></div>
    </section>

    {strict_banner}

    <table>
      <thead>
        <tr>
          <th style="width: 130px;">Status</th>
          <th style="width: 240px;">Test</th>
          <th>Locator &amp; Suggested Patch</th>
          <th style="width: 250px;">6-Dimension Score</th>
        </tr>
      </thead>
      <tbody>
        {rows_html}
      </tbody>
    </table>

    <footer>
      <div>Generated: {_esc(report['generatedAt'])}</div>
      <div>Approve heals with: <code>ppsh-approve</code></div>
    </footer>
  </div>
</body>
</html>
"""
