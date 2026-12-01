# Document editor architecture

Tiptap core manages editing and keyboard marks within a selected section. The canonical record contains UUID sections, typed text runs, controlled HTTPS URLs, paragraph direction, alignment, font, size, spacing, indentation, list kind, table cells and explicit page breaks. Raw HTML is discarded as a storage format. Section changes update a shared canonical draft; the save command binds the exact current version and SHA-256. The A4 canvas is an editing surface; export engines paginate. [Editor](../../../frontend/app/workspace/studio/editor.tsx) · [Schema](../../../studio/domain.py)

Undo and redo apply to the current rich-text editor instance. Find and replace operates within section runs. Formatting-preserving selected replacement, full-document change tracking inside the editor, physical page pagination, and concurrent co-editing are follow-on work.
