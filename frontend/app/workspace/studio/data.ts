export type Locale = "ar" | "en";
export type Language = Locale | "bilingual";
export type Run = {text: string; bold: boolean; italic: boolean; underline: boolean; link: string | null};
export type Block = {
  id: string; label: string; direction: "rtl" | "ltr" | "auto";
  kind: "paragraph" | "heading" | "bullet" | "number" | "table" | "page_break";
  text: string; runs: Run[]; locked: boolean; align: "start" | "center" | "end" | "justify";
  indent: number; spacing: "single" | "one_and_half" | "double"; font: "serif" | "sans";
  size: number; rows: string[][];
};
export type Intake = Record<string, string | null>;
export type Anchor = {block: string; chunk_id: number; version_id: string; page?: number; quote: string; reference: string;
  claim: string; stance: string; as_of?: string | null; transcription_revision?: number};
export type Note = {block: string; text: string; kind: "comment" | "internal_review"};
export type WorkItem = {category: string; text: string; status: string; party?: string; date?: string | null;
  evidence_block?: string; amount_or_relief?: string; legal_basis?: string; issue?: string; burden_or_risk?: string; alternative?: string};
export type Draft = {
  blocks: Block[]; intake: Intake; references: Anchor[]; notes: Note[];
  attachments: {document: string; version: string}[]; workpaper: WorkItem[];
};
export type Finding = {block: string; claim: string; quote: string; usable: boolean; stance: string;
  dimensions: Record<string, string>; source: {document: string; version: string; page: number; chunk: number}};
export type Version = {id: string; sequence: number; digest: string; payload: Draft; name: string;
  findings: Finding[]; hard_ready: boolean; created_by: string; created_at: string; summary: string};
export type DraftRecord = {id: string; title: string; document_type: string; language: Language; matter_id?: string};
export type ReviewDecision = {id: string; status: string; requester: string; reviewer?: string};
export type Details = {document: DraftRecord; current: Version; approvals: ReviewDecision[];
  history: {id: string; sequence: number; name: string; summary: string; created_at: string; created_by: string}[];
  chronology: {date: string; text: string; status: string}[]; integrity: {code: string; severity: string}[]};
export type Activity = {character: string; operation: string; status: string; method: string; version?: string; output: unknown};
export type Research = {id: number; document_id: string; document_name: string; version_id: string; chunk_content: string;
  passage: Record<string, string | number>; temporal_status: string};
export type Comparison = {reordered: boolean; changes: {block: string; before: Block | null; after: Block | null;
  words: [string,string,string][]}[]};
export type Category = {id: string; en:string; ar:string; group:string};
export type Clause = {id: string; en:string; ar:string; category:string; position:string; status:string};
export type Catalog = {types: Category[]; clauses: Clause[]};
export type Candidate = {session_id: string; text: string; block: string; selection?: string};
export type Style = {revision: number; enabled: boolean; settings: {structure:string; prose:string; register_style:string;
  paragraph_target:number; bilingual_order:string}};
export type OCR = {original:string; version:string; page:number; status:string; history:
  {revision:number; corrected_text:string; reason:string; created_at:string; reviewer:string}[]};

export const studio = "/api/enterprise/studio";
export async function api<T>(url: string, payload?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, {
    cache: "no-store", signal, ...(payload === undefined ? {} : {
      method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(payload),
    }),
  });
  if (!response.ok) {
    const detail = (await response.json().catch(() => null)) as {detail?: string} | null;
    throw new Error(detail?.detail || String(response.status));
  }
  return response.json() as Promise<T>;
}

export function emptyBlock(label: string, direction: Block["direction"]): Block {
  return {id: crypto.randomUUID(), label, direction, text: "", kind: "paragraph", runs: [], locked: false,
    align: "start", indent: 0, spacing: "one_and_half", font: "serif", size: 13, rows: []};
}
