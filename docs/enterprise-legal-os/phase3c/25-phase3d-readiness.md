# Phase 3D readiness

Following owner approval, drafting development can consume current scoped evidence IDs and exact page slices using only synthetic data. Preserve full provenance in document revisions, revalidate ACLs at preview/export, and distinguish collected quotations from independently approved propositions. Establish native document fidelity, independent bilingual evidence review, source relationship interpretation and a release threshold for OCR before relying on the system for corporate drafting. Phase 3D was not started.

## Intelligent Law Office preservation baseline

The owner addendum makes the five original personalities part of Phase 3D acceptance. The Phase 3C baseline at `6297287114390969f69db2877594956e2bee03af` has all five IDs, original Arabic names, JPEG portraits, and scene animations. The existing Drafting Workspace uses `OfficeScene` during generation and `TeamStrip` on the result. The scene derives waiting, working and done states from the received stage keys and honors reduced motion. The historical `smart_office.py` and `office_test.py` scripts record the character origins. They are separate from the authenticated generation workflow. [Office scene](../../../frontend/components/office-scene.tsx) · [Portraits](../../../frontend/public/agents/README.md) · [Original art direction](../../../agent-art-prompts.md)

| Character | Identifier | Existing workflow evidence |
|---|---|---|
| أمين المكتبة | `library` | Intake, tool calls for legislation, drafts, contracts, notices and powers of attorney, and evidence handoff |
| مُسوَدَّة أفندي | `drafter` | `drafting` and the returned model-generated document candidate |
| المفتش ثُغرة | `inspector` | `verifying` and deterministic citation findings. The separate `review` event is emitted but has no dedicated desk mapping. |
| سيبويه المُكشّر | `polisher` | `polish` and deterministic language findings, with no independent editing model implied |
| المعلم أبو الختم | `sealer` | `seal` and draft handoff after the internal briefing. The seal is internal quality control and makes no approval decision. |

Preserve the scene and regression contract when adding a collapsible bilingual Legal Office panel to the Studio. Both views should read one authorized workflow state. Profile findings must come from authorized evidence, draft sections, citation results, language changes or the internal quality report. Show completed work from explicit results and distinguish deterministic checks, model output, independent review and version-bound human approval. The `review` and conditional `redraft` events need an explicit presentation decision. Any delegated operation must use the existing typed authorization path. For language revisions, compare protected facts, parties, amounts, obligations and quotations against the original before applying a change.

The Phase 3D implementation report at `docs/enterprise-legal-os/phase3d/27-intelligent-law-office.md` and screenshots of the Studio belong to Phase 3D acceptance, alongside original portrait preservation, event and finding accuracy, RTL/LTR, reduced motion, focus mode, and human approval enforcement. [Existing stream and stage tests](../../../tests/test_main.py)
