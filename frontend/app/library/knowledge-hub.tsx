"use client";

import { useWorkspaceLocale } from "@/components/workspace-locale";

import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { DEMO_MODE } from "@/lib/preview";
import { FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import "./knowledge-hub.css";
import { OwnedArchive, type ArchiveFamily } from "./owned-archive";
import { KnowledgeAdmin, type CorpusConnector } from "./knowledge-admin";
import registry from "@/lib/intelligent-office.json";

type Hit = {
  id: number; document_id: string; version_id: string; document_name: string; chunk_content: string;
  passage: { kind: string; page: number; start: number; end: number; article?: string; case_number?: string };
  review: { jurisdiction?: string; court?: string; reviewed?: boolean; limitation?: string };
  authority_status: string; lexical_rank: number | null; semantic_rank: number | null;
  temporal_status: string; updated_at: string; exact: boolean;
};
type Detail = {
  source: { title: string; current_version_id: string; source_path: string[] };
  pages: { page: number; method: string }[];
  versions: { id: string; sequence: number; created_at: string }[];
};
type Connector = { connector: string; label: string; state: string; last_sync: string; ready: number; pending: number; quarantined: number };

const endpoint = "/api/enterprise/knowledge";
const categories = [
  ["legislation", "تشريع", "Legislation"], ["judicial", "مادة قضائية", "Judicial material"],
  ["regulatory", "مادة تنظيمية", "Regulatory material"], ["memorandum", "مذكرة داخلية", "Internal memorandum"],
  ["opinion", "رأي قانوني", "Legal opinion"], ["contract", "عقد", "Contract"],
  ["notice", "إنذار", "Notice"], ["corporate", "وثيقة شركة", "Corporate document"],
  ["template", "نموذج", "Template"], ["commentary", "تعليق", "Commentary"],
];
const authority: Record<string,[string,string]> = {
  official:["تشريع رسمي متحقق","Verified official legislation"], judicial:["مرجع قضائي متحقق","Verified judicial authority"],
  internal:["مادة داخلية مصرح بها","Authorized internal reference"], quarantined:["معزول","Quarantined"],
};
const places: [string, string, string][] = [
  ["uae_federal", "اتحادي", "UAE federal"], ["abu_dhabi", "أبوظبي", "Abu Dhabi"], ["dubai", "دبي", "Dubai"],
  ["sharjah", "الشارقة", "Sharjah"], ["ajman", "عجمان", "Ajman"], ["ras_al_khaimah", "رأس الخيمة", "Ras Al Khaimah"],
  ["fujairah", "الفجيرة", "Fujairah"], ["umm_al_quwain", "أم القيوين", "Umm Al Quwain"],
  ["adgm", "سوق أبوظبي العالمي", "ADGM"], ["difc", "مركز دبي المالي العالمي", "DIFC"], ["unknown", "غير محدد", "Unknown"],
];

export function KnowledgeHub({ back }: { back: () => void }) {
  const params = useSearchParams();
  const view = params.get("view");
  const focus = params.get("focus");
  const [english, setEnglish] = useState(useWorkspaceLocale() === "en");
  const [panel, setPanel] = useState<{view:string|null;admin:boolean}>();
  const administration = panel && panel.view === view ? panel.admin : view === "admin";
  const [ownedFamilies, setOwnedFamilies] = useState<ArchiveFamily[]>([]);
  const [showOriginals, setShowOriginals] = useState(false);
  const [adminConnectors, setAdminConnectors] = useState<CorpusConnector[]>([]);
  const [mode, setMode] = useState("lexical");
  const [fallback, setFallback] = useState(false);
  const [rows, setRows] = useState<Hit[] | null>(null);
  const [atLimit, setAtLimit] = useState(false);
  const [connectors, setConnectors] = useState<Connector[] | null>(null);
  const [head, setHead] = useState<Hit | null>(null);
  const [document, setDocument] = useState<Detail | null>(null);
  const [page, setPage] = useState<number>();
  const [text, setText] = useState("");
  const [error, setError] = useState(false);
  const [searchFailed, setSearchFailed] = useState(false);
  const [verification, setVerification] = useState<string | null>(null);
  const [reviewResult, setReviewResult] = useState(false);
  const [saved, setSaved] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const researchRequest = useRef<AbortController | null>(null);
  const viewerRequest = useRef<AbortController | null>(null);
  const t = (ar: string, en: string) => english ? en : ar;

  useEffect(() => {
    if (focus === "search" && !administration) window.document.querySelector<HTMLInputElement>(".kh-query input")?.focus();
  }, [focus,administration]);

  async function loadResearch(params: URLSearchParams, signal: AbortSignal) {
    const response = await fetch(`${endpoint}/search?${params}`, {
      cache: "no-store", signal: AbortSignal.any([signal, AbortSignal.timeout(75_000)]),
    });
    if (!response.ok) throw new Error();
    return await response.json() as { rows: Hit[]; window_at_limit: boolean; retrieval_mode: string; fallback: string | null };
  }

  useEffect(() => {
    const controller = new AbortController();
    researchRequest.current = controller;
    void loadResearch(new URLSearchParams(), controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setRows(data.rows);
        setAtLimit(data.window_at_limit);
      })
      .catch(() => { if (!controller.signal.aborted) setSearchFailed(true); });
    void fetch(`${endpoint}/connectors`, { cache: "no-store", signal: controller.signal })
      .then(async (response) => { if (response.ok) setConnectors(await response.json()); })
      .catch(() => undefined);
    void fetch(`${endpoint}/admin`, { cache: "no-store", signal: controller.signal })
            .then(async (response) => {
        if (!response.ok || controller.signal.aborted) return;
        const list: CorpusConnector[] = await response.json();
        setAdminConnectors(list);

      })
      .catch(() => undefined);
    void fetch(`${endpoint}/owned-archive`, { cache: "no-store", signal: controller.signal })
      .then(async response => { if (response.ok) setOwnedFamilies(await response.json()); })
      .catch(() => undefined);
    return () => { researchRequest.current?.abort(); viewerRequest.current?.abort(); };
  }, []);

  async function search(params: URLSearchParams) {
    researchRequest.current?.abort();
    const controller = new AbortController();
    researchRequest.current = controller;
    setError(false);
    setSearchFailed(false);
    setRows(null);
    setAtLimit(false);
    setFallback(false);
    setMode("lexical");
    try {
      const data = await loadResearch(params, controller.signal);
      if (controller.signal.aborted) return;
      setRows(data.rows);
      setAtLimit(data.window_at_limit);
      setMode(data.retrieval_mode);
      setFallback(Boolean(data.fallback));
    } catch {
      if (!controller.signal.aborted) setSearchFailed(true);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const params = new URLSearchParams();
    for (const [key, value] of new FormData(event.currentTarget)) {
      if (typeof value === "string" && value) params.set(key, value);
    }
    void search(params);
  }

  async function open(hit: Hit, requestedPage = hit.passage.page) {
    viewerRequest.current?.abort();
    const controller = new AbortController();
    viewerRequest.current = controller;
    setHead(hit);
    setDocument(null);
    setText("");
    setPage(requestedPage);
    setError(false);
    setVerification(null);
    setReviewResult(false);
    try {
      const [doc, content] = await Promise.all([
        fetch(`${endpoint}/documents/${hit.document_id}`, { cache: "no-store", signal: controller.signal }),
        fetch(`${endpoint}/documents/${hit.document_id}/page/${requestedPage}`, { cache: "no-store", signal: controller.signal }),
      ]);
      if (!doc.ok || !content.ok) throw new Error();
      const source: Detail = await doc.json();
      const record = await content.json();
      if (source.source.current_version_id !== hit.version_id || record.version_id !== hit.version_id) throw new Error();
      setDocument(source);
      setText(record.original_text);
    } catch {
      if (!controller.signal.aborted) setError(true);
    }
  }

  async function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!head) return;
    const values = new FormData(event.currentTarget);
    try {
      const response = await fetch(`${endpoint}/verify`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ chunk_id: head.id, version_id: head.version_id,
          claim: values.get("claim"), quote: values.get("quote"), reference: values.get("reference") || null }),
      });
      if (!response.ok) throw new Error();
      const result = (await response.json()).evidence;
      setVerification(result.quotation === "VERIFIED_EXACT_QUOTE" && result.reference === "REFERENCE_MATCH"
        ? t("تطابق الاقتباس والمرجع. دلالة الاقتباس تتطلب مراجعة قانونية.", "Quotation and reference match. Legal support requires review.")
        : t("لم يتطابق الاقتباس أو المرجع.", "The quotation or reference did not match."));
    } catch {
      setError(true);
    }
  }

  async function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!head) return;
    const form = new FormData(event.currentTarget);
    try {
      const response = await fetch(`${endpoint}/documents/${head.document_id}/review`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ version_id: head.version_id, jurisdiction: form.get("jurisdiction"),
          court: form.get("court") || null, effective_from: form.get("from") || null, effective_to: form.get("to") || null }),
      });
      if (!response.ok) throw new Error();
      setReviewResult(true);
    } catch {
      setError(true);
    }
  }

  return (
    <section className="knowledge-hub" lang={english ? "en" : "ar"} dir={english ? "ltr" : "rtl"}>
      <header className="kh-header">
        <h1>{t("مركز المعرفة القانونية", "Legal Knowledge Hub")}</h1>
        <div className="kh-actions">
          {!DEMO_MODE && <Link className="kh-sign-in" prefetch={false} href="/login?next=%2Flibrary">
            {t("دخول بحسابك", "Sign in with your account")}
          </Link>}
          <Button variant="outline" onClick={() => setEnglish(!english)}>{t("English", "العربية")}</Button>
          {adminConnectors.length>0 && <Button variant="outline" onClick={() => setPanel({view,admin:!administration})}>
            {administration ? t("البحث القانوني", "Legal research") : t("إدارة المصادر", "Source administration")}</Button>}
          {ownedFamilies.length>0 && <Button variant="outline" onClick={()=>setShowOriginals(!showOriginals)}>
            {showOriginals?t("البحث القانوني","Legal research"):t("الأرشيف الخاص الأصلي","Original private archive")}</Button>}
          <Button variant="outline" onClick={back}>{t("الأرشيف السابق", "Existing archive")}</Button>
        </div>
      </header>
      {showOriginals && ownedFamilies.length>0 ? <OwnedArchive families={ownedFamilies} english={english}/> : administration && adminConnectors.length>0 ? <KnowledgeAdmin connectors={adminConnectors} english={english} places={places}/> : <>
      {(searchFailed || error) && <p role="alert">{t("تعذّر جلب البيانات أو تغيّر حق الوصول. أعد البحث.", "The request failed or access changed. Try searching again.")}</p>}
      {connectors && connectors.length > 0 && <section className="kh-connectors">
        <h2>{t("الموصلات المتاحة", "Available connectors")}</h2>
        {connectors.map((entry) => <p key={entry.connector}>
          <strong>{entry.label}</strong>{" · "}{entry.state === "fixture" ? t("بيئة اصطناعية", "Synthetic fixture") : t("غير متصل", "Disconnected")}
          {" · "}{entry.ready} {t("جاهز", "ready")}{" · "}{entry.pending} {t("قيد المعالجة", "pending")}
          {" · "}{entry.quarantined} {t("معزول", "quarantined")}
        </p>)}
      </section>}
      <form className="kh-filters" onSubmit={submit}>
        <label className="kh-query">{t("بحث بالنص أو المرجع", "Search text or reference")}
          <Input name="q" type="search" value={query} onChange={(event) => setQuery(event.target.value)} maxLength={400} /></label>
        <label>{t("التصنيف", "Category")}<select name="category">
          <option value="">{t("الكل", "All")}</option>
          {categories.map(([key, ar, en]) => <option key={key} value={key}>{t(ar, en)}</option>)}
        </select></label>
        <label>{t("الاختصاص المسجل", "Recorded jurisdiction")}<select name="jurisdiction">
          <option value="">{t("الكل", "All")}</option>
          {places.map(([key, ar, en]) => <option key={key} value={key}>{t(ar, en)}</option>)}
        </select></label>
        <label>{t("طريقة البحث", "Retrieval mode")}<select name="mode">
          <option value="lexical">{t("كلمات ومراجع", "Keyword and reference")}</option>
          <option value="semantic">{t("دلالي عند التأهيل", "Semantic when qualified")}</option>
          <option value="hybrid">{t("مدمج عند التأهيل", "Hybrid when qualified")}</option>
        </select></label>
        <label>{t("نطاق دور المكتب", "Office research scope")}<select name="office"><option value="">{t("جميع المصادر المتاحة", "All authorized sources")}</option>
          {Object.values(registry).filter(employee=>employee.id!=="deadline_controller").map((employee) => <option key={employee.id} value={employee.id}>{employee.name[english?"en":"ar"]}</option>)}
        </select></label>
        <label>{t("التجميع", "Grouping")}<select name="group"><option value="false">{t("المقاطع", "Passages")}</option>
          <option value="true">{t("نتيجة لكل وثيقة", "One hit per document")}</option></select></label>
        <label>{t("المحكمة", "Court")}<Input name="court" maxLength={100} /></label>
        <label>{t("تاريخ الواقعة", "Relevant date")}<Input name="as_of" type="date" /></label>
        <label>{t("المراجعة", "Review")}<select name="verification">
          <option value="all">{t("الكل", "All")}</option><option value="reviewed">{t("مرشح مراجع", "Reviewed candidate")}</option>
          <option value="unverified">{t("غير متحقق", "Unverified")}</option>
        </select></label>
        <label>{t("الترتيب", "Sort by")}<select name="order"><option value="relevance">{t("الصلة", "Relevance")}</option>
          <option value="recent">{t("الأحدث", "Recent")}</option><option value="title">{t("العنوان", "Title")}</option>
        </select></label>
        <div className="kh-actions">
          <Button type="submit">{t("بحث", "Search")}</Button>
          <Button type="button" variant="outline" disabled={!query.trim()} onClick={() =>
            setSaved([...new Set([query.trim(), ...saved])].slice(0, 5))}>{t("حفظ لهذه الجلسة", "Save for this session")}</Button>
        </div>
      </form>
      {fallback && <p role="status">{t("نتائج البحث بالكلمات والمراجع. البحث الدلالي غير متاح لهذه النتائج.", "Keyword and reference results. Semantic ranking was unavailable for these results.")}</p>}
      {mode==="semantic" && <p role="status">{t("نتائج بالترتيب الدلالي", "Semantically ranked results")}</p>}
      {mode==="hybrid" && <p role="status">{t("ترتيب دلالي وكلمات ومراجع", "Combined semantic, keyword and reference ranking")}</p>}
      {saved.length > 0 && <div className="kh-actions">{saved.map((value) =>
        <Button variant="outline" key={value} onClick={() => { setQuery(value); void search(new URLSearchParams({ q: value })); }}>{value}</Button>
      )}</div>}
      <p role="status" className="kh-count">{searchFailed ? null : rows === null ? t("جار التحميل…", "Loading…")
        : rows.length ? t(`${rows.length} مقطع مصرح به`, `${rows.length} authorized passages`)
          : t("لا توجد أدلة كافية ضمن النطاق المحدد.", "No evidence within the selected scope.")}{atLimit ? t(" · حد العرض", " · Result limit") : ""}</p>
      <div className="kh-table">
        <table>
          <thead><tr>{[
            t("المصدر والمقطع", "Source and passage"), t("التصنيف", "Category"),
            t("الاختصاص / المحكمة", "Jurisdiction / court"), t("المرجع", "Reference"),
            t("المراجعة", "Review"), t("التحديث", "Updated"),
          ].map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
          <tbody>{rows?.map((hit) => {
            const category = categories.find(([key]) => key === hit.passage.kind);
            const jurisdiction = places.find(([key]) => key === (hit.review.jurisdiction ?? "unknown"));
            return <tr key={hit.id}>
              <td><button className="kh-title" onClick={() => void open(hit)}>{hit.document_name}</button>
                <p className="kh-excerpt" dir="auto">{hit.chunk_content.trim()}</p></td>
              <td>{category ? t(category[1], category[2]) : hit.passage.kind}</td>
              <td>{jurisdiction ? t(jurisdiction[1], jurisdiction[2]) : hit.review.jurisdiction}{hit.review.court && <p>{hit.review.court}</p>}</td>
              <td>{hit.passage.article ?? hit.passage.case_number ?? "–"}</td>
              <td>{authority[hit.authority_status] ? t(...authority[hit.authority_status]) :
                hit.review.reviewed ? t("مرشح مراجع", "Reviewed candidate") : t("غير متحقق", "Unverified")}
                {hit.temporal_status !== "APPLICABILITY_UNCERTAIN" && <p>{t("ضمن الفترة المسجلة", "Within recorded interval")}</p>}</td>
              <td><time dateTime={hit.updated_at}>{hit.updated_at.slice(0, 10)}</time></td>
            </tr>;
          })}</tbody>
        </table>
      </div>
      {head && <section className="kh-viewer" aria-label={t("معاينة المصدر", "Source preview")}>
        <div className="kh-header">
          <h2>{head.document_name}</h2>
          <Button variant="outline" onClick={() => { viewerRequest.current?.abort(); setHead(null); setDocument(null); setText(""); }}>{t("إغلاق", "Close")}</Button>
        </div>
        {document && <>
          <p>{document.source.source_path.join(" / ")}</p>
          <label>{t("الصفحة أو القسم", "Page or section")}<select value={page} onChange={(event) => void open(head, Number(event.target.value))}>
            {document.pages.map((item) => <option key={item.page} value={item.page}>{item.page} · {item.method}</option>)}
          </select></label>
          <pre className="kh-page" dir="auto">{text}</pre>
          <p>{t("الإصدارات المحفوظة", "Stored versions")} · {document.versions.length}</p>
          <a download href={`/api/enterprise/documents/${head.document_id}/versions/${head.version_id}/content`}>{t("تنزيل الأصل المصرح به", "Download authorized original")}</a>
          <details><summary>{t("التحقق من الاقتباس", "Verify quotation")}</summary>
            <form key={head.id} className="kh-filters" onSubmit={verify}>
              <label>{t("الادعاء", "Claim")}<Input name="claim" required maxLength={1000} /></label>
              <label>{t("الاقتباس", "Quotation")}<textarea name="quote" aria-label={t("الاقتباس", "Quotation")} rows={3} required maxLength={3500} defaultValue={head.chunk_content.trim()} /></label>
              <label>{t("رقم المرجع", "Reference number")}<Input name="reference" defaultValue={head.passage.article ?? head.passage.case_number} /></label>
              <Button type="submit">{t("تحقق", "Verify")}</Button>
            </form>
            {verification && <p role="status">{verification}</p>}
          </details>
          <details><summary>{t("مراجعة بيانات الإصدار", "Review version metadata")}</summary>
            <form className="kh-filters" onSubmit={review}>
              <label>{t("الاختصاص", "Jurisdiction")}<select name="jurisdiction" defaultValue={head.review.jurisdiction ?? "unknown"}>
                {places.map(([key, ar, en]) => <option key={key} value={key}>{t(ar, en)}</option>)}
              </select></label>
              <label>{t("المحكمة", "Court")}<Input name="court" maxLength={160} /></label>
              <label>{t("بدء النفاذ المسجل", "Recorded effective from")}<Input name="from" type="date" /></label>
              <label>{t("نهاية النفاذ المسجلة", "Recorded effective until")}<Input name="to" type="date" /></label>
              <Button type="submit">{t("حفظ المراجعة", "Save review")}</Button>
            </form>
            {reviewResult && <p role="status">{t("سُجلت مراجعة البيانات.", "Metadata review recorded.")}</p>}
          </details>
        </>}
      </section>}
      </>}
    </section>
  );
}
