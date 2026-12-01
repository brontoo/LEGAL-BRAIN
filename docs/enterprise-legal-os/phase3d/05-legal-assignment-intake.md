# Legal assignment intake

The Studio starts with title, type and language. Optional fields include objective, parties, legal entity, jurisdiction, court, stage, date, amount, facts and disputes, property, agreement reference, position and instructions. Missing fields remain empty. Matter selection uses the authenticated BFF, which checks membership and entity grants through the existing API. Attachment records point to an authorized current version from the enterprise store. [Intake schema](../../../studio/domain.py) · [BFF](../../../frontend/app/api/%5B...path%5D/route.ts)

Synthetic text uploads can use the existing foundation; the Studio selects their immutable version. Direct editing is available without a questionnaire. Structured extraction from arbitrary attachments and conversion of old freeform drafts into project records require a separate mapped import workflow.
