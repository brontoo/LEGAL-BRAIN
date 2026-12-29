"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Loader2, Search } from "lucide-react";
import { useWords } from "@/components/workspace-locale";

/**
 * كل الملفات — قائمةٌ واحدة بدل خمس صفحات.
 * ============================================================================
 * ما يبنيه هذا الملف، ولماذا:
 *
 *   • العقود والقضايا وسجلات الشركات والبريد وأوراق العمل كانت خمس صفحات،
 *     ولكلٍّ سجلُّه وشريطُ تبويباته. صارت هنا قائمةً واحدة، والنوع مرشِّحٌ
 *     (شرائح فوق الجدول) لا صفحةٌ أخرى. الصفحات نفسها لم تُحذف: كل سطر يفتح
 *     سجلّه في وحدته (`/contracts?contract=…` وهكذا)، لأن التفاصيل والعمل
 *     يبقيان هناك.
 *
 *   • ⚠️ **ولا تجميع على الخادم هنا**: كل وحدة تُقرأ من مسارها القائم
 *     (`/api/enterprise/...`) بلا مسارٍ جديد، فلا منطق صلاحيات جديد ولا نسخة
 *     ثانية من قواعد النطاق. ومنها ما يحتاج جلسة: إن سقط مصدرٌ سقط وحده
 *     (`Promise.allSettled`) وبقيت القائمة تعمل بالباقي.
 *
 *   • القراءة محدودة بالصفحة الأولى من كل سجل: هذه فهرسةٌ للوصول السريع، لا
 *     تصفّح. من أراد التصفية الكاملة والتصدير يفتح الوحدة نفسها.
 */

type Kind = "contract" | "matter" | "corporate" | "mail" | "workpaper";

type Item = {
  key: string;
  kind: Kind;
  title: string;
  reference: string;
  state: string;
  date: string | null;
  href: string;
};

const kindOrder: Kind[] = ["contract", "matter", "corporate", "mail", "workpaper"];

const kindLabels: Record<Kind, readonly [string, string]> = {
  contract: ["Contract", "عقد"],
  matter: ["Case", "قضية"],
  corporate: ["Corporate record", "سجل شركة"],
  mail: ["Correspondence", "مراسلة"],
  workpaper: ["Workpaper", "ورقة عمل"],
};

const filterLabels: Record<Kind, readonly [string, string]> = {
  contract: ["Contracts", "العقود"],
  matter: ["Cases", "القضايا"],
  corporate: ["Corporate", "الشركات"],
  mail: ["Mail", "البريد"],
  workpaper: ["Workpapers", "أوراق العمل"],
};

const recordKinds: Record<string, readonly [string, string]> = {
  overview: ["Entity overview", "ملف الكيان"],
  structure: ["Ownership structure", "هيكل الملكية"],
  shareholder: ["Shareholder history", "تاريخ الشركاء"],
  profile: ["Registered entity", "الكيان المسجل"],
  license: ["Trade licence", "رخصة تجارية"],
  appointment: ["Management appointment", "تعيين إداري"],
};

const stateLabels: Record<string, readonly [string, string]> = {
  draft: ["Draft", "مسودة"],
  drafting: ["Drafting", "قيد الصياغة"],
  active: ["Active", "ساري"],
  executed: ["Executed", "موقّع"],
  effective: ["Effective", "نافذ"],
  expired: ["Expired", "منتهي"],
  terminated: ["Terminated", "مفسوخ"],
  archived: ["Archived", "مؤرشف"],
  open: ["Open", "مفتوح"],
  closed: ["Closed", "مغلق"],
  pending: ["Pending", "معلّق"],
  confirmed: ["Confirmed", "مؤكد"],
  received: ["Received", "وارد"],
  sent: ["Sent", "صادر"],
  completed: ["Completed", "مكتمل"],
  suspended: ["Suspended", "معلّق"],
};

type ContractRow = { id: string; reference: string; title: string; state: string; expiry: string | null; counterparty: string };
type MatterRow = { matter_id: string; title: string; reference: string; state: string };
type CorporateRow = { id: string; kind: string; title: string; status: string; effective: string | null; expiry: string | null; transaction_id: string };
type MailRow = { mailbox_id: string; message_id: string; revision: number; subject: string; sender: string; received_at: string };
type Sheet = { id: string; title: string; archived: boolean };

async function get<T>(url: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(url, { cache: "no-store", signal });
  if (!response.ok) throw new Error(String(response.status));
  return response.json() as Promise<T>;
}

const clean = (value: string) => value.replaceAll("_", " ");

export function FilesIndex() {
  const t = useWords();
  const [items, setItems] = useState<Item[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState<Kind[]>([]);
  const [kind, setKind] = useState<Kind | "all">("all");
  const [query, setQuery] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const results = async () => {
      const [contracts, matters, corporate, mail, sheets] = await Promise.allSettled([
        get<{ rows: ContractRow[] }>("/api/enterprise/clm/contracts?page=1&q=", signal),
        get<{ items: MatterRow[] }>("/api/enterprise/litigation/matters?offset=0&view=matter", signal),
        get<{ records: CorporateRow[] }>("/api/enterprise/corporate/snapshot", signal),
        get<{ items: MailRow[] }>("/api/enterprise/mail/register?q=&thread=&offset=0", signal),
        get<Sheet[]>("/api/enterprise/workpapers/sheets", signal),
      ]);
      if (signal.aborted) return;
      const rows: Item[] = [];
      const missing: Kind[] = [];
      if (contracts.status === "fulfilled") {
        for (const row of contracts.value.rows ?? []) rows.push({
          key: "contract:" + row.id, kind: "contract", title: row.title || row.reference,
          reference: row.reference || "", state: row.state || "", date: row.expiry,
          href: "/contracts?contract=" + row.id,
        });
      } else missing.push("contract");
      if (matters.status === "fulfilled") {
        for (const row of matters.value.items ?? []) rows.push({
          key: "matter:" + row.matter_id, kind: "matter", title: row.title, reference: row.reference || "",
          state: row.state || "", date: null, href: "/litigation?matter=" + row.matter_id,
        });
      } else missing.push("matter");
      if (corporate.status === "fulfilled") {
        for (const row of corporate.value.records ?? []) rows.push({
          key: "corporate:" + row.id, kind: "corporate", title: row.title,
          reference: t(recordKinds[row.kind] ?? [clean(row.kind), clean(row.kind)]),
          state: row.status || "", date: row.expiry ?? row.effective,
          href: row.transaction_id ? "/corporate?transaction=" + row.transaction_id : "/corporate",
        });
      } else missing.push("corporate");
      if (mail.status === "fulfilled") {
        for (const row of mail.value.items ?? []) rows.push({
          key: "mail:" + row.message_id, kind: "mail", title: row.subject || t(["Untitled message", "رسالة بلا عنوان"]),
          reference: row.sender || "", state: "", date: row.received_at,
          href: "/mail?mailbox=" + row.mailbox_id + "&message=" + row.message_id + "&revision=" + row.revision,
        });
      } else missing.push("mail");
      if (sheets.status === "fulfilled") {
        for (const row of sheets.value ?? []) rows.push({
          key: "workpaper:" + row.id, kind: "workpaper", title: row.title, reference: "",
          state: row.archived ? "archived" : "", date: null, href: "/workpapers",
        });
      } else missing.push("workpaper");
      rows.sort((a, b) => (b.date ?? "~").localeCompare(a.date ?? "~") || a.title.localeCompare(b.title));
      setItems(rows);
      setFailed(missing);
      setLoading(false);
    };
    void results();
    return () => controller.abort();
  }, [t]);

  const counts = useMemo(() => {
    const map = new Map<Kind, number>();
    for (const item of items) map.set(item.kind, (map.get(item.kind) ?? 0) + 1);
    return map;
  }, [items]);

  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return items.filter(item => (kind === "all" || item.kind === kind) &&
      (!needle || (item.title + " " + item.reference).toLowerCase().includes(needle)));
  }, [items, kind, query]);

  const unavailable = !loading && items.length === 0 && failed.length === 5;

  return <section className="files-page">
    <header className="files-head">
      <div>
        <h1>{t(["All files", "كل الملفات"])}</h1>
        <p>{t(["Contracts, cases, corporate records, mail and workpapers in one list.",
          "العقود والقضايا وسجلات الشركات والبريد وأوراق العمل في قائمة واحدة."])}</p>
      </div>
      <label className="files-search">
        <Search size={16} aria-hidden />
        <input value={query} onChange={event => setQuery(event.target.value)} dir="auto"
          placeholder={t(["Search by title or reference", "ابحث بالعنوان أو المرجع"])}
          aria-label={t(["Search files", "ابحث في الملفات"])} />
      </label>
    </header>

    <nav className="files-filters" aria-label={t(["Filter by type", "تصفية بالنوع"])}>
      <button type="button" aria-pressed={kind === "all"} onClick={() => setKind("all")}>
        {t(["All", "الكل"])}<span>{items.length}</span>
      </button>
      {kindOrder.map(id => <button key={id} type="button" aria-pressed={kind === id} onClick={() => setKind(id)}>
        {t(filterLabels[id])}<span>{counts.get(id) ?? 0}</span>
      </button>)}
    </nav>

    {loading && <p className="files-note"><Loader2 size={15} className="files-spin" aria-hidden />{t(["Loading the registers…", "جارٍ تحميل السجلات…"])}</p>}

    {unavailable && <div className="files-empty">
      <p>{t(["The workspace is not available right now. Reload the page in a moment.",
        "مساحة العمل غير متاحة الآن. أعد تحميل الصفحة بعد قليل."])}</p>
      <Link href="/">{t(["Back to the workspace", "العودة إلى مساحة العمل"])}</Link>
    </div>}

    {!loading && !unavailable && shown.length === 0 && <div className="files-empty">
      <p>{t(["No files match this filter yet.", "لا توجد ملفات مطابقة لهذا الترشيح بعد."])}</p>
    </div>}

    {!loading && shown.length > 0 && <div className="files-table-wrap">
      <table className="files-table">
        <thead><tr>
          <th scope="col">{t(["Type", "النوع"])}</th>
          <th scope="col">{t(["File", "الملف"])}</th>
          <th scope="col">{t(["Reference", "المرجع"])}</th>
          <th scope="col">{t(["State", "الحالة"])}</th>
          <th scope="col">{t(["Date", "التاريخ"])}</th>
        </tr></thead>
        <tbody>
          {shown.map(item => <tr key={item.key}>
            <td><span className="files-kind">{t(kindLabels[item.kind])}</span></td>
            <td><Link href={item.href} dir="auto">{item.title}</Link></td>
            <td dir="auto">{item.reference || "—"}</td>
            <td>{item.state ? t(stateLabels[item.state] ?? [clean(item.state), clean(item.state)]) : "—"}</td>
            <td>{item.date ? item.date.slice(0, 10) : "—"}</td>
          </tr>)}
        </tbody>
      </table>
    </div>}

    {!loading && failed.length > 0 && !unavailable && <p className="files-note">
      {t([`${failed.length} register(s) could not be read in this session.`,
        `${failed.length} من السجلات لم تُقرأ في هذه الجلسة.`])}
    </p>}
  </section>;
}
