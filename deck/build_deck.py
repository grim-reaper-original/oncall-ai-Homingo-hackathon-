"""Builds deck/oncall-ai.pptx from results/*.json. Re-run after `python bench.py --backend anthropic`."""
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = Path(__file__).parent.parent
INK, ACCENT, MUTED, BG = RGBColor(0x14, 0x1B, 0x2D), RGBColor(0xE8, 0x5D, 0x2A), RGBColor(0x5B, 0x65, 0x78), RGBColor(0xFA, 0xF7, 0xF2)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)


def slide(title, bullets=None, kicker=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid(); s.background.fill.fore_color.rgb = BG
    if kicker:
        tb = s.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(11), Inches(0.4)).text_frame
        tb.text = kicker.upper(); tb.paragraphs[0].runs[0].font.size = Pt(14); tb.paragraphs[0].runs[0].font.color.rgb = ACCENT; tb.paragraphs[0].runs[0].font.bold = True
    tf = s.shapes.add_textbox(Inches(0.8), Inches(0.95), Inches(11.7), Inches(1.4)).text_frame
    tf.word_wrap = True; tf.text = title
    r = tf.paragraphs[0].runs[0]; r.font.size = Pt(38); r.font.bold = True; r.font.color.rgb = INK
    if bullets:
        bf = s.shapes.add_textbox(Inches(0.8), Inches(2.5), Inches(11.7), Inches(4.5)).text_frame
        bf.word_wrap = True
        for i, b in enumerate(bullets):
            p = bf.paragraphs[0] if i == 0 else bf.add_paragraph()
            p.text = b; p.space_after = Pt(14)
            p.runs[0].font.size = Pt(22); p.runs[0].font.color.rgb = INK
    return s


def table(s, rows, top=2.7):
    t = s.shapes.add_table(len(rows), len(rows[0]), Inches(0.8), Inches(top), Inches(11.7), Inches(0.55 * len(rows))).table
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j); c.text = str(v)
            f = c.text_frame.paragraphs[0].runs[0].font; f.size = Pt(18); f.bold = i == 0
            f.color.rgb = RGBColor(255, 255, 255) if i == 0 else INK
            c.fill.solid(); c.fill.fore_color.rgb = INK if i == 0 else (RGBColor(0xFF, 0xFF, 0xFF) if i % 2 else RGBColor(0xF1, 0xEC, 0xE4))


res = {}
for f in sorted((ROOT / "results").glob("*.json")):
    d = json.loads(f.read_text()); res[f.stem] = d

s = slide("The AI on-call engineer", ["Watches a running service, finds the root cause, ships a verified fix.", "Nobody wakes up at 3 AM to read logs.", "Homingo Hackathon Edition 01 · Automation · B3"], "Aryan")
slide("3 AM: the work is reading, not thinking", [
    "A page fires. A human opens logs, metrics and the last deploy, and traces the cause.",
    "Everything needed is already text: logs, diffs, code, past incidents.",
    "Alert tools stop at the page. They never close the loop.",
    "We close it: triage, root cause, patch, proof.",
], "The problem")
slide("How it works", [
    "1. Triage: cluster the log into error signatures, rank by severity and count.",
    "2. Context: recent deploy diff, service source, the failing regression test.",
    "3. Diagnose: an LLM names the root cause and proposes exact search/replace edits (src/ only).",
    "4. Prove: apply in a throwaway sandbox; the regression test must go red to green. If not, the failure output is fed back and it retries.",
    "5. Report: incident write-up with diff and evidence. Nothing is applied to your repo without --apply.",
], "Pipeline")

s = slide("Measured on 8 injected production incidents", None, "Evidence")
rows = [["Backend", "Root cause localised", "Verified fix", "Hidden tests pass"]]
for k, d in res.items():
    r, n = d["rows"], len(d["rows"])
    rows.append([d["backend"], f"{sum(x['localised'] for x in r)}/{n}", f"{sum(x['verified'] for x in r)}/{n}", f"{sum(x['hidden_pass'] for x in r)}/{n}"])
table(s, rows)
note = s.shapes.add_textbox(Inches(0.8), Inches(2.7 + 0.55 * len(rows) + 0.4), Inches(11.7), Inches(1.6)).text_frame
note.word_wrap = True
note.text = ("Bugs: wrong units, empty input, missing field, timezone mix-up, off-by-one pages, connection leak, bad env type, "
             "timeout constant. Hidden tests are edge cases the agent never sees, so a fix that merely silences the visible test fails them. "
             "The baseline (log triage only, no LLM) finds the right file but can't fix anything.")
note.paragraphs[0].runs[0].font.size = Pt(16); note.paragraphs[0].runs[0].font.color.rgb = MUTED

slide("The hard case: the stack trace points at the wrong file", [
    "Incident 06: the service returns 503 PoolExhausted. The traceback ends in db.py.",
    "The real bug is in repo.py: a connection is never released when a query throws.",
    "Triage alone blames db.py. Reading the diff and the earlier SQL errors finds repo.py.",
    "This is the part a human spends 30 minutes on at 3 AM.",
], "Why LLMs")
slide("Company potential", [
    "Buyer: any team with a pager, from startups with no SRE to platform teams drowning in alerts.",
    "Wedge: sits behind existing log and alert tools. Needs only logs, a repo and a test command.",
    "Trust model: proposals by default, patches verified in a sandbox, applied only on opt-in.",
    "Next: metrics and trace inputs, past-incident memory, PR creation, and a per-resolved-incident price.",
], "Why it could grow")
prs.save(ROOT / "deck" / "oncall-ai.pptx")
print("deck written")
