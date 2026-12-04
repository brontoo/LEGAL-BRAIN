"use client";

import { FormEvent, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export type CorpusConnector = { id: string; label: string };
type Review = { revision: number; status: string; metadata: Record<string, string | number | null>; recorded_at: string };
type Result = { key: string; title: string; source_table: string; proposed_classification: string; chunks: number; status: string; revision: number | null };
type Detail = { manifest: string; title: string; locator: string | null; record_count: number; completeness: string;
  duplicate_count: number; conflicting_references: number; risk: boolean; source_table: string; published_document: string | null; readers: string[];
  access_history: { id: number; member:string; granted:boolean; recorded_at:string }[];
  versions: { id: string; sequence: number; created_at: string }[];
  history: Review[]; records: { id: string; article: string | null; length: number; excerpt: string | null; proposal: {kind:string;instrument_number:string|null;instrument_year:string|null;case_number:string|null} }[] };
type Page = { rows: Result[]; total: number; next_cursor: string | null };
type Job = { id: string; status: string; completed: number; total: number; attempts: number;
  results: { key: string; completeness: string; duplicates: number | null; sensitive_candidate: boolean | null }[] };
type Selection = { key: string; manifest: string; revision: number };
type Choice = [string, string, string];

const kinds: Choice[] = [
  ["federal_legislation", "تشريع اتحادي", "Federal legislation"], ["local_legislation", "تشريع محلي", "Local legislation"],
  ["regulation", "لائحة", "Regulation"], ["ministerial_decision", "قرار وزاري", "Ministerial decision"],
  ["judgment", "حكم", "Judgment"], ["judicial_principle", "مبدأ قضائي", "Judicial principle"],
  ["memorandum", "مذكرة", "Memorandum"], ["contract", "عقد", "Contract"], ["notice", "إنذار", "Notice"],
  ["power_of_attorney", "وكالة", "Power of attorney"], ["internal_precedent", "سابقة داخلية", "Internal precedent"],
  ["unknown", "غير محدد", "Unknown"],
];
const trust: Choice[] = [
  ["unverified", "غير متحقق", "Unverified"], ["official", "تشريع رسمي متحقق", "Verified official legislation"],
  ["judicial", "مرجع قضائي متحقق", "Verified judicial authority"],
  ["internal", "مادة داخلية مصرح بها", "Authorized internal material"], ["quarantined", "معزول", "Quarantined"],
];
const proposals: Choice[] = [
  ["public_authority_candidate", "مرشح تشريعي", "Legislation candidate"], ["judicial_candidate", "مرشح قضائي", "Judicial candidate"],
  ["internal_memorandum_candidate", "مذكرة مرشحة", "Memorandum candidate"], ["contract_candidate", "عقد مرشح", "Contract candidate"],
  ["notice_candidate", "إنذار مرشح", "Notice candidate"], ["power_of_attorney_candidate", "وكالة مرشحة", "Power of attorney candidate"],
  ["unverified", "غير متحقق", "Unverified"],
];
const statuses: Choice[] = [
  ["pending", "بانتظار المراجعة", "Pending review"], ["approved", "معتمد للمراجعة", "Approved for publication"],
  ["rejected", "مرفوض", "Rejected"], ["published", "منشور", "Published"], ["withdrawn", "مسحوب", "Withdrawn"],
];

async function request<T>(path: string, data?: unknown, signal?: AbortSignal): Promise<T> {
  const server = await fetch("/api/enterprise/knowledge/admin" + path, {
    signal, cache: "no-store", ...(data === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
    }),
  });
  if (!server.ok) throw new Error(String(server.status));
  return server.json();
}

export function KnowledgeAdmin({ connectors, english, places }: { connectors: CorpusConnector[]; english: boolean; places: Choice[] }) {
  const [connector, setConnector] = useState(connectors[0].id);
  const [filter, setFilter] = useState("");
  const [cursors, setCursors] = useState([""]);
  const [revision, refresh] = useState(0);
  const [data, setData] = useState<Page | null>(null);
  const [selected, setSelected] = useState<Selection[]>([]);
  const [detail, setDetail] = useState<{ key: string; start: number; payload: Detail } | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const t = (ar: string, en: string) => english ? en : ar;
  const choice = ([value, ar, en]: Choice) => <option key={value} value={value}>{t(ar, en)}</option>;
  const label = (choices: Choice[], value: string) => choices.find(([key]) => key === value)?.[english ? 2 : 1] ?? value;

  useEffect(() => {
    const controller = new AbortController();
    const query = new URLSearchParams(filter);
    query.set("cursor", cursors.at(-1) ?? "");
    void request<Page>(`/${connector}?${query}`, undefined, controller.signal)
      .then(setData).catch(() => { if (!controller.signal.aborted) setError("inventory"); });
    return () => controller.abort();
  }, [connector, filter, cursors, revision]);

  useEffect(() => {
    if (!job || job.status !== "queued") return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void request<Job>(`/${connector}/jobs/${job.id}`, undefined, controller.signal)
        .then(setJob).catch(() => { if (!controller.signal.aborted) setError("job"); });
    }, 1000);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [connector, job]);

  async function operate(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    setMessage("");
    try { await action(); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "request"); }
    finally { setBusy(false); }
  }

  async function loadGroup(key: string, start = 0) {
    const payload = await request<Detail>(`/${connector}/groups/${key}?start=${start}`);
    setDetail({ key, start, payload });
    return payload;
  }

  function filterInventory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const controls = new FormData(event.currentTarget);
    setData(null);
    setDetail(null);
    setError("");
    setCursors([""]);
    setFilter(new URLSearchParams([...controls.entries()].map(([key, value]) => [key, String(value)])).toString());
  }

  function decide(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const action = String(fields.get("action"));
    const metadata = Object.fromEntries(["kind","jurisdiction","trust","provenance","confidence","completeness","confidentiality","currency","note"]
      .map((field) => [field, String(fields.get(field) ?? "")]));
    const year = fields.get("instrument_year");
    const identifiers = Object.fromEntries(["instrument_number","case_number","court","effective_from","effective_to"]
      .map((field) => [field, fields.get(field) || null]));
    void operate(async () => {
      await request(`/${connector}/decisions`, {
        action, items: selected.map((row) => ({
          ...row, ...(["approved","rejected","corrected"].includes(action) ? {
            metadata: { ...metadata, ...identifiers, instrument_year: year ? Number(year) : null },
          } : {}),
        })), reader: fields.get("reader") || null,
      });
      setSelected([]);
      setDetail(null);
      refresh((value) => value + 1);
      setMessage(t("سُجل القرار.", "Decision recorded."));
    });
  }

  return <div className="kh-admin">
    <div className="kh-header"><h2>{t("إدارة مصادر المعرفة", "Knowledge Administration")}</h2>
      <label>{t("مجموعة الوصول", "Access collection")} <select value={connector} disabled={busy} onChange={(event) => {
        setConnector(event.target.value); setCursors([""]); setSelected([]); setDetail(null); setData(null); setJob(null);
      }}>{connectors.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
    </div>
    {error && <p role="alert">{error === "409" ? t("تغيرت حالة المجموعة. أعد فحص سجلاتها.", "The group changed. Inspect it again before deciding.")
      : t("تعذر الطلب أو لم يعد الوصول متاحاً.", "The request failed or access is unavailable.")}</p>}
    {message && <p role="status">{message}</p>}
    <form className="kh-filters" onSubmit={filterInventory}>
      <label className="kh-query">{t("عنوان المصدر", "Source title")}<Input name="q" maxLength={200} /></label>
      <label>{t("نوع المصدر", "Source type")}<select name="kind"><option value="">{t("الكل", "All")}</option>
        {[...kinds, ...proposals].map(choice)}</select></label>
      <label>{t("الاختصاص", "Jurisdiction")}<select name="jurisdiction"><option value="">{t("الكل", "All")}</option>{places.map(choice)}</select></label>
      <label>{t("حالة المراجعة", "Review status")}<select name="status"><option value="">{t("الكل", "All")}</option>{statuses.map(choice)}</select></label>
      <label>{t("مرتبة الثقة", "Trust category")}<select name="trust"><option value="">{t("الكل", "All")}</option>{trust.map(choice)}</select></label>
      <Button type="submit" disabled={busy}>{t("تصفية", "Filter")}</Button>
    </form>
    <p role="status">{data === null ? t("جارٍ التحميل…", "Loading…") : t(`المجموعات المطابقة ${data.total}`, `${data.total} matching groups`)}</p>
    <div className="kh-table"><table><thead><tr>
      {[t("المجموعة", "Source group"),t("التصنيف", "Classification"),t("السجلات", "Records"),t("الحالة", "Status")]
        .map((item) => <th key={item} scope="col">{item}</th>)}
    </tr></thead><tbody>{data?.rows.map((row) => <tr key={row.key}>
      <td><button className="kh-title" type="button" disabled={busy} onClick={() => void operate(async () => { await loadGroup(row.key); })}>{row.title}</button></td>
      <td>{label(proposals,row.proposed_classification)}</td><td>{row.chunks}</td><td>{label(statuses,row.status)}</td>
    </tr>)}</tbody></table></div>
    <div className="kh-actions kh-admin-controls">
      <Button disabled={busy || cursors.length === 1} onClick={() => setCursors(cursors.slice(0,-1))}>{t("السابقة", "Previous")}</Button>
      <Button disabled={busy || !data?.next_cursor} onClick={() => data?.next_cursor && setCursors([...cursors,data.next_cursor])}>{t("التالية", "Next")}</Button>
      <span>{t("صفحة", "Page")} {cursors.length}</span>
    </div>
    {detail && <section className="kh-viewer" aria-label={t("تفاصيل المصدر", "Source-group detail")}>
      <div className="kh-header"><h3>{detail.payload.title}</h3><Button onClick={() => setDetail(null)}>{t("إغلاق التفاصيل", "Close detail")}</Button></div>
      <p dir="auto">{detail.payload.locator ?? t("المعرّف الأصلي غير مكتمل", "Original locator incomplete")}</p>
      <p>{detail.payload.record_count} {t("سجل أصلي", "original records")} · {detail.payload.duplicate_count} {t("نص مطابق مكرر", "identical duplicates")} · {detail.payload.conflicting_references} {t("مرجع متعارض", "conflicting references")}</p>
      <ol start={detail.start+1}>{detail.payload.records.map((record) => <li key={record.id}>
        <strong dir="ltr">{detail.payload.source_table} · {record.id}{record.article ? ` · ${record.article}` : ""}</strong>
        <p>{t("تصنيف مقترح", "Proposed classification")} · {label(kinds,record.proposal.kind)}
          {record.proposal.instrument_number && ` · ${record.proposal.instrument_number}`}
          {record.proposal.instrument_year && ` / ${record.proposal.instrument_year}`}
          {record.proposal.case_number && ` · ${record.proposal.case_number}`}</p>
        <p className="kh-page" dir="auto">{record.excerpt}</p>
      </li>)}</ol>
      <div className="kh-actions">
        <Button disabled={busy || !detail.start} onClick={() => void operate(async () => { await loadGroup(detail.key,detail.start-20); })}>{t("السجلات السابقة", "Previous records")}</Button>
        <Button disabled={busy || detail.start+20>=detail.payload.record_count} onClick={() => void operate(async () => { await loadGroup(detail.key,detail.start+20); })}>{t("السجلات التالية", "Next records")}</Button>
        <Button disabled={busy || selected.length>=10 || selected.some((row) => row.key===detail.key)} onClick={() =>
          setSelected([...selected,{key:detail.key,manifest:detail.payload.manifest,revision:detail.payload.history[0]?.revision ?? 0}])}>
          {t("إضافة إلى دفعة المراجعة", "Add to review batch")}</Button>
      </div>
      <details><summary>{t("سجل النشر والإصدارات", "Publication and version history")}</summary>
        {detail.payload.history.map((row) => <p key={row.revision}>{row.revision} · {label(statuses,row.status)} · {new Date(row.recorded_at).toLocaleString()}</p>)}
        {detail.payload.access_history.map((row) => <p key={row.id} dir="auto">
          {row.granted ? t("مُنح الوصول", "Access granted") : t("سُحب الوصول", "Access revoked")} · {row.member} · {new Date(row.recorded_at).toLocaleString()}</p>)}
        {detail.payload.versions.map((row) => <p key={row.id}>{row.sequence} · {row.id} · {new Date(row.created_at).toLocaleString()}</p>)}
      </details>
      {detail.payload.published_document && <form className="kh-filters" onSubmit={(event) => {
        event.preventDefault();
        const values = new FormData(event.currentTarget);
        void operate(async () => {
          await request(`/${connector}/documents/${detail.payload.published_document}/access`,
            {user:values.get("user"),grant:values.get("action")==="grant"});
          await loadGroup(detail.key,detail.start);
          setMessage(t("تم تحديث الوصول.", "Access updated."));
        });
      }}>
        <label>{t("معرّف المستخدم", "Scoped user ID")}<Input name="user" required list="kh-corpus-readers" /></label>
        <datalist id="kh-corpus-readers">{detail.payload.readers.map((user) => <option key={user} value={user}/>)}</datalist>
        <label>{t("الوصول", "Access")}<select name="action"><option value="grant">{t("منح", "Grant")}</option><option value="revoke">{t("سحب", "Revoke")}</option></select></label>
        <Button type="submit" disabled={busy}>{t("تحديث الوصول", "Update access")}</Button>
      </form>}
    </section>}
    {selected.length > 0 && <section className="kh-viewer">
      <h3>{t("دفعة المراجعة", "Review batch")} · {selected.length}</h3>
      <div className="kh-actions"><Button disabled={busy} onClick={() => setSelected([])}>{t("مسح الدفعة", "Clear batch")}</Button>
        <Button disabled={busy} onClick={() => void operate(async () => {
          const task = await request<{id:string}>(`/${connector}/jobs`,
            {keys:selected.map((row)=>row.key),request_key:crypto.randomUUID()});
          setJob(await request<Job>(`/${connector}/jobs/${task.id}`));
        })}>{t("تحليل الاكتمال والتكرار", "Check completeness and duplicates")}</Button>
      </div>
      <form className="kh-filters" onSubmit={decide}>
        <label>{t("القرار", "Decision")}<select name="action">{statuses.slice(1).map(choice)}<option value="corrected">{t("تصحيح بيانات منشورة", "Correct published metadata")}</option></select></label>
        <label>{t("نوع المصدر", "Source type")}<select name="kind" defaultValue="unknown">{kinds.map(choice)}</select></label>
        <label>{t("الاختصاص", "Jurisdiction")}<select name="jurisdiction" defaultValue="unknown">{places.map(choice)}</select></label>
        <label>{t("الثقة", "Trust")}<select name="trust">{trust.map(choice)}</select></label>
        <label>{t("السرية", "Confidentiality")}<select name="confidentiality"><option value="confidential">{t("سري", "Confidential")}</option>
          <option value="internal">{t("داخلي", "Internal")}</option><option value="public">{t("عام", "Public")}</option></select></label>
        <label>{t("درجة الثقة", "Classification confidence")}<select name="confidence">
          {([["unknown","غير محددة","Unknown"],["low","منخفضة","Low"],["medium","متوسطة","Medium"],["high","عالية","High"]] as Choice[]).map(choice)}</select></label>
        <label>{t("الاكتمال", "Completeness")}<select name="completeness">
          {([["unknown","غير محدد","Unknown"],["incomplete","ناقص","Incomplete"],["complete","مكتمل","Complete"]] as Choice[]).map(choice)}</select></label>
        <label>{t("السريان", "Legal currency")}<select name="currency">
          {([["unknown","غير محدد","Unknown"],["current","سارٍ","Current"],["superseded","مستبدل","Superseded"],["historical","تاريخي","Historical"]] as Choice[]).map(choice)}</select></label>
        <label>{t("رقم التشريع", "Instrument number")}<Input name="instrument_number" maxLength={60}/></label>
        <label>{t("سنة التشريع", "Instrument year")}<Input type="number" name="instrument_year" min={1800} max={2200}/></label>
        <label>{t("رقم القضية", "Case number")}<Input name="case_number" maxLength={60}/></label>
        <label>{t("المحكمة", "Court")}<Input name="court" maxLength={160}/></label>
        <label>{t("السريان من", "Effective from")}<Input name="effective_from" type="date"/></label>
        <label>{t("السريان إلى", "Effective to")}<Input name="effective_to" type="date"/></label>
        <label>{t("مرجع التحقق", "Provenance reference")}<Input name="provenance" maxLength={500}/></label>
        <label>{t("ملاحظة المراجعة", "Review note")}<Input name="note" maxLength={500}/></label>
        <label>{t("معرّف القارئ الأول للنشر", "Initial reader ID for publication")}<Input name="reader"/></label>
        <Button type="submit" disabled={busy}>{t("تسجيل القرار", "Record decision")}</Button>
      </form>
    </section>}
    {job && <section className="kh-viewer" role="status">
      <h3>{t("حالة المعالجة", "Processing status")} · {job.completed}/{job.total}</h3>
      <progress max={job.total} value={job.completed} aria-label={t("التقدم", "Progress")}/>
      <p>{label([["queued","قيد المعالجة","Queued"],["complete","مكتملة","Complete"],["cancelled","ملغاة","Cancelled"],["failed","فشلت","Failed"]],job.status)}</p>
      {job.results.map((item) => <p key={item.key} dir="auto">{item.key.slice(0,12)} · {item.completeness} · {item.duplicates ?? "—"}</p>)}
      {job.status==="queued" && <Button disabled={busy} onClick={() => void operate(async () =>
        setJob(await request<Job>(`/${connector}/jobs/${job.id}/cancel`,{})))}>{t("إلغاء المعالجة", "Cancel processing")}</Button>}
    </section>}
  </div>;
}
