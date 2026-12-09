from copy import deepcopy
from io import BytesIO
from pathlib import Path
import re

from pptx import Presentation
from pptx.oxml.ns import qn


deck = Path(__file__).resolve().parents[1] / "docs/current_system_docs/training-illustrated.pptx"
presentation = Presentation(deck)
template = presentation.slides[86]
if not any(shape.has_text_frame and shape.text == "Backup & Restore: protect company data" for shape in template.shapes):
    raise SystemExit("The expected feature-training template was not found")

content = [
    ("Handover & warranties: project closeout", "Track closeout and aftercare within the selected project.", "Handover", ["Checklist for documents, inspections and training.", "Assign responsible people and due dates.", "Record client acceptance separately.", "Keep evidence references and exceptions visible."], "Warranties", ["Record covered work, provider and contact.", "Enter dates and coverage from the agreement.", "Link issues to a warranty in the same project.", "Track follow-up and resolution."], "Acceptance and project archive are separate decisions."),
    ("Handover checklist and client acceptance", "Record deliverables and acknowledgement before handover.", "Checklist", ["Open Handover & Warranties in the project menu.", "Add the item, category, owner and due date.", "Update status as the item is reviewed.", "Evidence is a reference, not a file upload."], "Client acceptance", ["Record the client or representative and date.", "Set Pending, Accepted or Declined.", "Document outstanding exceptions in notes.", "Use the eye to view and the pencil to edit."], "Client acceptance does not complete checklist items automatically."),
    ("Warranty coverage and follow-up", "Track the agreement and assign follow-up for reported issues.", "Warranty register", ["Enter provider, contact and responsible person.", "Record the start and expiry from the agreement.", "Describe coverage and any exclusions.", "The summary flags expiry within 90 days."], "Warranty issues", ["Choose a warranty from the same project.", "Enter reported date, owner and follow-up date.", "Update action, evidence and issue status.", "Resolved and closed items are not open."], "Warranty terms and dates must come from the applicable agreement."),
    ("Permissions, archive and practice", "Access follows project permissions and the archive policy.", "Permissions", ["Enable View Handover & Warranties in Users.", "Set Global permission or a project override.", "Enable Add / Edit to allow changes.", "Download Report uses a separate permission."], "Archive and practice", ["Archived projects remain read-only.", "Unarchive before recording warranty work.", "Add a warranty and report an issue in the demo.", "Review the changes in the project Audit Log."], "A project override can restrict a global permission."),
    ("Handover certificates", "Track certificates as checklist items for the selected project.", "Record the item", ["Open Handover checklist and add an item.", "Select Certificate as the category.", "Assign an owner and a due date.", "Use notes for outstanding requirements."], "Review and evidence", ["Update the status as the work progresses.", "Enter the certificate location as evidence.", "Use the eye icon to review all details.", "Use the pencil icon to update the item."], "Evidence is a text reference; this module does not upload or generate certificates."),
    ("Client acceptance", "Keep client acknowledgement distinct from checklist completion.", "Record acknowledgement", ["Open the Client acceptance tab.", "Enter the item, client and responsible person.", "Enter a target date or signed date.", "Select Pending, Accepted or Declined."], "Manage exceptions", ["Record outstanding exceptions in notes.", "Reference the signed document as evidence.", "Review or update the record as needed.", "Download the current filtered tab if permitted."], "Recording acceptance does not automatically close other items or archive the project."),
    ("Warranty register", "Record the provider's warranty and the agreed coverage.", "Enter warranty details", ["Open Warranty register and add a warranty.", "Record the item, provider and contact.", "Set the start and expiry from the agreement.", "Describe coverage and exclusions."], "Monitor dates", ["Assign a responsible project team member.", "Reference the agreement as evidence.", "Review expiring and expired date statuses.", "Use the summary for the next 90 days."], "Coverage and expiry depend on the signed agreement, not the ERP status."),
    ("Warranty issues", "Link reported problems to a project warranty and track follow-up.", "Report an issue", ["Open Warranty issues and add an issue.", "Select a warranty from the same project.", "Record the reported date and owner.", "Set a follow-up due date and status."], "Follow through", ["Record actions and resolution in the entry.", "Reference inspections or other evidence.", "Mark the issue resolved or closed as appropriate.", "Review overdue and open issues regularly."], "Archived projects must be unarchived before warranty work can be recorded."),
]


def set_text(shape, value):
    paragraphs = shape.text_frame.paragraphs
    for paragraph in paragraphs[1:]:
        paragraph._p.getparent().remove(paragraph._p)
    paragraphs[0].runs[0].text = value


slide_ids = presentation.slides._sldIdLst
identified = {}
closing = None
for slide, slide_id in zip(presentation.slides, list(slide_ids)):
    for shape in slide.shapes:
        if shape.has_text_frame and shape.name == "TextBox 6" and shape.text in {item[0] for item in content}:
            identified[shape.text] = slide_id
        if shape.has_text_frame and shape.text == "Practice checklist and next steps":
            closing = slide_id
if closing is None or any(item[0] not in identified for item in content[:4]):
    raise SystemExit("The existing handover slides or closing section were not found")
for title, *_ in content:
    if title not in identified:
        presentation.slides.add_slide(presentation.slide_layouts[6])
        identified[title] = list(slide_ids)[-1]
for title, *_ in content:
    slide_ids.remove(identified[title])
for title, *_ in content:
    slide_ids.insert(list(slide_ids).index(closing), identified[title])

for number, (title, subtitle, left_title, left_points, right_title, right_points, note) in enumerate(content, 98):
    slide = presentation.slides[number - 1]
    for shape in list(slide.shapes):
        slide.shapes._spTree.remove(shape._element)
    source_background = template._element.cSld.bg
    target_background = slide._element.cSld.bg
    if target_background is not None:
        slide._element.cSld.remove(target_background)
    if source_background is not None:
        slide._element.cSld.insert(0, deepcopy(source_background))
    for shape in template.shapes:
        copied = deepcopy(shape._element)
        for blip in copied.iter(qn("a:blip")):
            old_id = blip.get(qn("r:embed"))
            if old_id:
                image = template.part.related_part(old_id).blob
                _, new_id = slide.part.get_or_add_image_part(BytesIO(image))
                blip.set(qn("r:embed"), new_id)
        slide.shapes._spTree.insert_element_before(copied, "p:extLst")
    replacements = {
        "TextBox 4": f"{number} / {len(presentation.slides)}    |    USER TRAINING",
        "TextBox 5": "HANDOVER & WARRANTIES  /  FEATURE TRAINING",
        "TextBox 6": title,
        "TextBox 7": subtitle,
        "TextBox 9": note,
        "TextBox 10": "HANDOVER & WARRANTIES  |  Companion: 02-module-guide.md",
        "TextBox 11": str(number),
        "TextBox 16": left_title,
        "TextBox 27": right_title,
    }
    replacements.update(dict(zip(("TextBox 18", "TextBox 20", "TextBox 22", "TextBox 24"), left_points)))
    replacements.update(dict(zip(("TextBox 29", "TextBox 31", "TextBox 33", "TextBox 35"), right_points)))
    for shape in slide.shapes:
        if shape.name in replacements:
            set_text(shape, replacements[shape.name])

for number, slide in enumerate(presentation.slides, 1):
    for shape in slide.shapes:
        if not shape.has_text_frame:
            continue
        for paragraph in shape.text_frame.paragraphs:
            for run in paragraph.runs:
                if re.fullmatch(r"\d+ / \d+\s+\|\s+USER TRAINING", run.text):
                    run.text = f"{number:02} / {len(presentation.slides)}    |    USER TRAINING"
        if number in (len(presentation.slides) - 1, len(presentation.slides)) and shape.name in {"TextBox 33", "Closing - 64"} and shape.text.strip().isdigit():
            set_text(shape, str(number))

presentation.save(deck)
print(f"Updated slides 98-105 using the existing feature-training layout; {len(presentation.slides)} slides total")