"""Builds deck/oncall-ai.pptx from results/*.json. Every number and every result statement on the slides is read
from those files; re-run after each `python bench.py ...` run.

  python deck/build_deck.py
"""
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import bench  # noqa: E402  (reuses the same result loading and counting as RESULTS.md)

INK, ACCENT, MUTED, BG = RGBColor(0x14, 0x1B, 0x2D), RGBColor(0xE8, 0x5D, 0x2A), RGBColor(0x5B, 0x65, 0x78), RGBColor(0xFA, 0xF7, 0xF2)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
warnings = []


def slide(title, bullets=None, kicker=None, size=22):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid(); s.background.fill.fore_color.rgb = BG
    if kicker:
        tb = s.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(11), Inches(0.4)).text_frame
        tb.text = kicker.upper(); tb.paragraphs[0].runs[0].font.size = Pt(14); tb.paragraphs[0].runs[0].font.color.rgb = ACCENT; tb.paragraphs[0].runs[0].font.bold = True
    tf = s.shapes.add_textbox(Inches(0.8), Inches(0.95), Inches(11.7), Inches(1.0)).text_frame
    tf.word_wrap = True; tf.text = title
    r = tf.paragraphs[0].runs[0]; r.font.size = Pt(36); r.font.bold = True; r.font.color.rgb = INK
    if bullets:
        bf = s.shapes.add_textbox(Inches(0.8), Inches(2.2), Inches(11.7), Inches(4.9)).text_frame
        bf.word_wrap = True
        for i, b in enumerate(bullets):
            p = bf.paragraphs[0] if i == 0 else bf.add_paragraph()
            p.text = b; p.space_after = Pt(12)
            p.runs[0].font.size = Pt(size); p.runs[0].font.color.rgb = INK
    return s


def table(s, rows, top=2.0, row_h=0.45):
    t = s.shapes.add_table(len(rows), len(rows[0]), Inches(0.8), Inches(top), Inches(11.7), Inches(row_h * len(rows))).table
    t.columns[0].width = Inches(5.1)
    for j in range(1, len(rows[0])):
        t.columns[j].width = Inches(6.6 / (len(rows[0]) - 1))
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j); c.text = str(v)
            f = c.text_frame.paragraphs[0].runs[0].font; f.size = Pt(15); f.bold = i == 0
            f.color.rgb = RGBColor(255, 255, 255) if i == 0 else INK
            c.fill.solid(); c.fill.fore_color.rgb = INK if i == 0 else (RGBColor(0xFF, 0xFF, 0xFF) if i % 2 else RGBColor(0xF1, 0xEC, 0xE4))


results = dict(bench.load_results())
# The LLM rows come from whichever real backend has results: claudecode (Claude Code print mode) or anthropic (API key).
LLM = "claudecode" if any(k.startswith("claudecode") for k in results) else "anthropic"


def model_of(backend_label):
    """'anthropic:claude-x (no deploy diff)' or 'claudecode (claude-x) (no deploy diff)' -> 'claude-x'."""
    m = __import__("re").search(r"(claude-[\w.-]+)", backend_label)
    return m.group(1) if m else backend_label


def count(name, key):
    """'x/n' for one results file, or None if that file does not exist."""
    return bench.frac(results[name]["rows"], key) if name in results else None


# ---- slides 1-3: what it is ----------------------------------------------------------------------------
slide("The AI on-call engineer", [
    "Tails the log, proposes a sandbox-verified fix.",
    "The fix is applied to your repo only with \u2011\u2011apply.",
    "Homingo Hackathon Edition 01 · Automation · B3",
], "Aryan")
slide("3 AM: the work is reading, not thinking", [
    "A page fires. A human opens logs, metrics and the last deploy, and traces the cause.",
    "Everything needed is already text: logs, diffs, code, past incidents.",
    "Alert tools stop at the page. They do not propose a fix or check one.",
    "oncall takes the next step: triage, root cause, a proposed patch, and proof that it works.",
], "The problem")
slide("How it works", [
    "1. Watch and triage: tails the log, clusters errors into signatures, ranks by severity and count.",
    "2. Reproduce: the regression test must fail on the unfixed code, or the run stops as not reproduced.",
    "3. Diagnose: an LLM names the root cause and proposes exact search/replace edits, inside src/ only.",
    "4. Prove: edits run in a throwaway copy; the test must now pass. On failure the output is fed back (3 attempts).",
    "5. Report: incident write-up with diff and evidence. Applied to your repo only with --apply.",
], "Pipeline", size=20)

# ---- slide 4: evidence, generated from results --------------------------------------------------------
s = slide("Measured on 8 synthetic incidents", None, "Evidence")
labels = {"baseline": "Log triage only (no LLM)", "heuristic-last-deploy": "Blame the last-deploy file (no LLM)",
          "heuristic-rollback": "Roll back the last deploy (no LLM)"}
rows = [["Approach", "Root cause localised", "Verified fix", "Regression guards pass"]]
for name, d in results.items():
    label = labels.get(name, d["backend"])
    if name.startswith(("anthropic", "claudecode")):
        label = "LLM agent" + (", no deploy diff" if name.endswith("nodiff") else ", with deploy diff") + f" ({model_of(d['backend'])})"
    runs = d.get("runs", 1)
    rows.append([label + (f", {runs} runs" if runs > 1 else ""), bench.frac(d["rows"], "localised"),
                 bench.frac(d["rows"], "verified"), bench.frac(d["rows"], "guards_pass")])
for name in (LLM, LLM + "-nodiff"):
    if name not in results:
        warnings.append(f"results/{name}.json is missing: its row is not on the evidence slide")
table(s, rows)
note_lines = ["Bugs, one per incident: percentage used as a fraction, average over an empty window, missing optional field, "
              "timeout constant in the wrong units, off-by-one pagination, connection leak on error, naive vs aware datetimes, "
              "env var read as a string."]
if "heuristic-last-deploy" in results and "heuristic-rollback" in results:
    note_lines.append(f"The deploy diff names the root-cause file in {count('heuristic-last-deploy', 'localised')} incidents and rolling it "
                      f"back fixes {count('heuristic-rollback', 'verified')}, so the LLM rows should be read against those rows.")
caught = {name: sorted({x["incident"][:2] for x in results.get(name, {}).get("rows", []) if x["verified"] and not x["guards_pass"]})
          for name in (LLM, LLM + "-nodiff") if name in results}
groups = {}
for name, inc in caught.items():
    if inc:
        groups.setdefault(tuple(inc), []).append("without" if name.endswith("nodiff") else "with")
for inc, settings in groups.items():
    where = "In both LLM runs" if len(settings) == 2 else f"{settings[0].capitalize()} the deploy diff"
    note_lines.append(f"{where}, the regression guards rejected the verified fix for incident {', '.join(inc)}: "
                      "it passed the visible test but failed a guard the agent never saw.")
note_lines.append("Verified = the test failed before the fix and passes after it. Regression guards = tests the agent never sees, run on "
                  "verified fixes; they check that the fix breaks no other behaviour.")
nb = s.shapes.add_textbox(Inches(0.8), Inches(2.0 + 0.45 * len(rows) + 0.25), Inches(11.7), Inches(1.8)).text_frame
nb.word_wrap = True
for i, line in enumerate(note_lines):
    p = nb.paragraphs[0] if i == 0 else nb.add_paragraph()
    p.text = line; p.space_after = Pt(6)
    p.runs[0].font.size = Pt(14); p.runs[0].font.color.rgb = MUTED

# ---- slide 5: incident 06, generated from results ----------------------------------------------------
TRUTH_06 = "src/svc/repo.py"


def rows_06(name):
    return [x for x in results[name]["rows"] if x["incident"].startswith("06_")] if name in results else []


def describe(rs, setting):
    """One sentence about incident 06 under one setting, built only from the result rows."""
    if not rs:
        return None
    n = len(rs)
    named = sum(x["predicted_file"] == TRUTH_06 for x in rs)
    verified = sum(bool(x["verified"]) for x in rs)
    guards = sum(bool(x["guards_pass"]) for x in rs)
    if n == 1:
        x = rs[0]
        head = (f"{setting}: the LLM named repo.py." if named else
                f"{setting}: the LLM did not name repo.py (it named {x['predicted_file'] or 'no file'}).")
        tail = (" Its fix was verified and passed the regression guards." if verified and guards else
                " Its fix was verified but failed the regression guards." if verified else " No fix was verified.")
        return head + tail
    return (f"{setting}: the LLM named repo.py in {named} of {n} runs; verified fixes in {verified} of {n}, "
            f"regression guards passed in {guards} of {n}.")


bullets = ["The service returns 503 PoolExhausted. The traceback ends in db.py; the real bug is in repo.py: "
           "a connection is never released when a query throws."]
if "baseline" in results:
    b = rows_06("baseline")[0]
    bullets.append(f"Log triage alone names {b['predicted_file'] or 'no file'}.")
with_diff, no_diff = describe(rows_06(LLM), "With the deploy diff"), describe(rows_06(LLM + "-nodiff"), "Without the deploy diff")
if with_diff:
    diff_names = any(x["localised"] for x in rows_06("heuristic-last-deploy"))
    bullets.append(with_diff + (" The deploy diff itself touches repo.py, so with the diff this case is easy." if diff_names else ""))
if no_diff:
    bullets.append(no_diff)
nodiff_named = rows_06(LLM + "-nodiff") and all(x["predicted_file"] == TRUTH_06 for x in rows_06(LLM + "-nodiff"))
if no_diff and nodiff_named:
    title = "The hard case: the stack trace points at the wrong file"
    bullets.append("Caveat: the same log also holds earlier SQL-error tracebacks through repo.py, so the evidence is there to read.")
else:
    title = "Incident 06: what the sandbox check catches"
    bullets.append("Whatever the model claims, a fix is reported only if the test failed before it and passes after it, "
                   "in a throwaway copy; tests, logs and ground truth cannot be edited.")
if not no_diff:
    warnings.append(f"results/{LLM}-nodiff.json is missing: slide 5 has no LLM result for incident 06")
slide(title, bullets, "Incident 06", size=20)

# ---- slide 6: company potential -------------------------------------------------------------------------
slide("Company potential", [
    "Buyer: small SaaS teams with no dedicated SRE, where the developers who wrote the code are also on call.",
    "Built today: a CLI that tails the log, triages it and proposes a sandbox-verified fix; applied only with \u2011\u2011apply.",
    "Next step (not built): a GitHub Action or webhook that runs when an alert fires and opens a pull request "
    "with the verified diff and the incident report.",
    "Later: metrics and trace inputs, and memory of past incidents.",
], "Why it could grow", size=20)

prs.save(ROOT / "deck" / "oncall-ai.pptx")
print("deck written")
for w in warnings:
    print("WARNING:", w)
