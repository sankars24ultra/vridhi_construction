from pathlib import Path
import re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt


deck = Path(__file__).resolve().parents[1] / "docs/current_system_docs/training-illustrated.pptx"
presentation = Presentation(deck)
titles = [
    "Handover & warranties: project closeout",
    "Handover checklist and client acceptance",
    "Warranty coverage and follow-up",
    "Permissions, archive and practice",
]
existing = {shape.text for slide in presentation.slides for shape in slide.shapes if shape.has_text_frame and shape.text in titles}

slides = [
    (titles[0], "Keep project closeout and aftercare visible in the selected project.", [
        "Handover checklist: documents, inspections and training with owners and due dates.",
        "Client acceptance: record acknowledgement and any outstanding exceptions separately.",
        "Warranty register: coverage, provider, contact and dates from the agreement.",
        "Warranty issues: link a reported issue to a project warranty and track follow-up.",
    ]),
    (titles[1], "Record evidence and review project deliverables before client handover.", [
        "Open the project and select Handover & Warranties in the project menu.",
        "Add a checklist item with category, responsible person, due date and status.",
        "Enter an evidence reference and notes; the field does not upload a file.",
        "Record client acceptance with the representative, date and outstanding exceptions.",
        "Acceptance does not automatically complete checklist items or archive the project.",
    ]),
    (titles[2], "Track contract dates and follow up on reported issues.", [
        "Create a warranty with provider, start and expiry dates, coverage and exclusions.",
        "Enter dates and coverage from the applicable agreement; do not assume terms.",
        "Report an issue against a warranty from the same project and assign a follow-up.",
        "Update the issue status and resolution; resolved or closed issues are not open.",
        "The summary highlights warranties expiring within 90 days and overdue items.",
    ]),
    (titles[3], "Access and project lifecycle remain controlled by the ERP.", [
        "In Users, grant Handover & Warranties in project permissions or Global permission.",
        "Grant Add / Edit separately when using partial write; Download Report is separate.",
        "Project-specific permissions can override the global project profile.",
        "Archived projects are read-only; unarchive before recording warranty work.",
        "Practice on training data: add a warranty, report an issue and review the audit log.",
    ]),
]


def textbox(slide, left, top, width, height, text, size, color, bold=False):
    shape = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = shape.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Inches(0.02)
    frame.margin_top = frame.margin_bottom = Inches(0.02)
    run = frame.paragraphs[0].add_run()
    run.text = text
    run.font.name = "Avenir Next"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    return shape


for title, subtitle, points in slides:
    if title in existing:
        continue
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = RGBColor.from_string("F3F6F4")
    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, presentation.slide_width, Inches(0.56))
    band.fill.solid()
    band.fill.fore_color.rgb = RGBColor.from_string("203E38")
    band.line.fill.background()
    textbox(slide, 0.48, 0.15, 8, 0.25, "VRIDHI  /  CONSTRUCTIONS & DESIGNS", 10, "FFFFFF", True)
    textbox(slide, 0.52, 0.86, 11.9, 0.25, "PROJECT CLOSEOUT  /  FEATURE TRAINING", 10, "24705C", True)
    textbox(slide, 0.52, 1.18, 12, 0.55, title, 26, "20352E", True)
    textbox(slide, 0.52, 1.84, 11.9, 0.47, subtitle, 14, "61736B")
    for index, point in enumerate(points):
        textbox(slide, 0.67, 2.54 + index * 0.68, 0.35, 0.34, f"{index + 1:02}", 12, "A5752D", True)
        textbox(slide, 1.15, 2.48 + index * 0.68, 11.5, 0.55, point, 16, "253B32")
    footer = textbox(slide, 9.5, 7.16, 3.3, 0.25, "00 / 00    |    USER TRAINING", 9, "718079")
    footer.text_frame.paragraphs[0].alignment = PP_ALIGN.RIGHT

slide_ids = presentation.slides._sldIdLst
identified = {}
closing = None
for slide, slide_id in zip(presentation.slides, list(slide_ids)):
    for shape in slide.shapes:
        if shape.has_text_frame and shape.text in titles:
            identified[shape.text] = slide_id
        if shape.has_text_frame and shape.text == "Practice checklist and next steps":
            closing = slide_id
if len(identified) != len(titles) or closing is None:
    raise SystemExit("Could not locate training slides or closing section")
for title in titles:
    slide_ids.remove(identified[title])
for title in titles:
    slide_ids.insert(list(slide_ids).index(closing), identified[title])
total = len(presentation.slides)
for index, slide in enumerate(presentation.slides, 1):
    for shape in slide.shapes:
        if not shape.has_text_frame:
            continue
        for paragraph in shape.text_frame.paragraphs:
            for run in paragraph.runs:
                if re.fullmatch(r"\d+ / \d+\s+\|\s+USER TRAINING", run.text):
                    run.text = f"{index:02} / {total}    |    USER TRAINING"
presentation.save(deck)
print(f"Updated {deck.name}: {total} slides")