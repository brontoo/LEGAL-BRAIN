"use client";

import { useWorkspaceLocale } from "@/components/workspace-locale";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { Profile } from "@/lib/enterprise-server";

type RecordItem = { id: string; title: string };
type Member = { user_id: string; display_name: string; role_id: string; active: boolean };

export function Foundation({ profile, selectedOrganization, selectedEntity, record, approvals }: {
  profile: Profile; selectedOrganization?: string; selectedEntity?: string; record?: string; approvals: boolean;
}) {
  const [english, setEnglish] = useState(useWorkspaceLocale() === "en");
  const [org, setOrg] = useState(selectedOrganization ?? "");
  const [entity, setEntity] = useState(selectedEntity ?? "");
  const [notice, setNotice] = useState<"denied" | "expired" | "failed" | "saved">();
  const [title, setTitle] = useState("");
  const [records, setRecords] = useState<RecordItem[]>([]);
  const [recordData,setRecordData] = useState<{ title: string; versions: {id:string;filename:string;sequence:number}[] }>();
  const [approvalRows,setApprovalRows] = useState<{id:string;document_id:string;status:string;current_version:boolean}[]>();
  const [protectedNotice,setProtectedNotice] = useState(false);
  const [members, setMembers] = useState<Member[]>([]);
  const t = (ar: string, en: string) => english ? en : ar;
  const selected = profile.organizations.find((item) => item.id === org);
  const applied = selectedOrganization === org && (selectedEntity ?? "") === entity;
  const permits = (capability: string) => applied && selected?.permissions.includes(capability);

  useEffect(() => {
    if ((!record && !approvals) || !selectedEntity) return;
    const controller = new AbortController();
    async function read<T>(path: string): Promise<T> {
      const response = await fetch("/api/enterprise/"+path,{cache:"no-store",signal:controller.signal});
      if (!response.ok) throw new Error();
      return await response.json();
    }
    async function load() {
      if (record) {
        const [documents, versions] = await Promise.all([
          read<RecordItem[]>("documents"),
          read<{id:string;filename:string;sequence:number}[]>(`documents/${record}/versions`),
        ]);
        const selected = documents.find(row=>row.id===record);
        if (!selected) throw new Error();
        setRecordData({title:selected.title,versions});
      } else {
        const rows = await read<{id:string;document_id:string;status:string;current_version:boolean}[]>("approvals");
        setApprovalRows(rows.filter(row=>row.status==="pending" && row.current_version));
      }
    }
    void load().catch(()=>{if (!controller.signal.aborted) setProtectedNotice(true);});
    return () => controller.abort();
  }, [record,approvals,selectedEntity]);

  async function request(path: string, method = "GET", data?: object) {
    setNotice(undefined);
    try {
      const response = await fetch(`/api/enterprise/${path}`, {
        method, cache: "no-store",
        ...(data && { headers: { "content-type": "application/json" }, body: JSON.stringify(data) }),
      });
      if (response.ok) return await response.json();
      setNotice(response.status === 401 ? "expired" : response.status === 403 ? "denied" : "failed");
    } catch {
      setNotice("failed");
    }
    return null;
  }

  return (
    <section className="foundation" lang={english ? "en" : "ar"} dir={english ? "ltr" : "rtl"}>
      <div className="foundation-panel">
        <div className="foundation-actions">
          <Button variant="outline" onClick={() => setEnglish(!english)}>{t("English", "العربية")}</Button>
          <Button variant="outline" onClick={async () => { if (await request("logout", "POST")) window.location.replace("/"); }}>
            {t("تسجيل الخروج", "Sign out")}
          </Button>
        </div>
        <h1>{t("مساحة العمل القانونية", "Legal workspace")}</h1>
        <p>{profile.name}</p>
        <label htmlFor="organization">{t("المنظمة", "Organization")}</label>
        <select id="organization" value={org} onChange={(event) => {
          setOrg(event.target.value); setEntity(""); setRecords([]); setMembers([]);
        }}>
          <option value="">{t("اختر منظمة", "Select organization")}</option>
          {profile.organizations.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}
        </select>
        <label htmlFor="entity">{t("الكيان القانوني", "Legal entity")}</label>
        <select id="entity" value={entity} onChange={(event) => { setEntity(event.target.value); setRecords([]); }}>
          <option value="">{t("نطاق المنظمة", "Organization scope")}</option>
          {selected?.entities.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}
        </select>
        <Button disabled={!selected} onClick={async () => {
          if (await request("selection", "POST", { organization: org, entity })) window.location.reload();
        }}>{t("تطبيق النطاق", "Apply scope")}</Button>
        <div className="foundation-actions">
          {permits("draft.generate") && <a href="/workspace">{t("الصياغة", "Drafting")}</a>}
          {permits("conversation.write") && <a href="/chat">{t("المحادثة", "Chat")}</a>}
          {permits("archive.search") && <a href="/library">{t("المكتبة", "Library")}</a>}
          {permits("matter.read") && <Button variant="outline" onClick={async () => setRecords(await request("matters") ?? [])}>
            {t("عرض المسائل", "View matters")}
          </Button>}
          {permits("document.read") && <Button variant="outline" onClick={async () => setRecords(await request("documents") ?? [])}>
            {t("عرض المستندات", "View documents")}
          </Button>}
          {permits("membership.manage") && !entity && <Button variant="outline" onClick={async () => setMembers(await request("members") ?? [])}>
            {t("عرض الأعضاء", "View members")}
          </Button>}
        </div>
        {permits("matter.create") && entity && (
          <form onSubmit={async (event) => {
            event.preventDefault();
            if (await request("matters", "POST", { title })) {
              setTitle(""); setNotice("saved");
            }
          }}>
            <label htmlFor="matter-title">{t("عنوان المسألة", "Matter title")}</label>
            <Input id="matter-title" value={title} required maxLength={160} onChange={(event) => setTitle(event.target.value)} />
            <Button type="submit">{t("إنشاء مسألة", "Create matter")}</Button>
          </form>
        )}
        {record && <section className="lb-panel" aria-label={t("إصدارات المستند","Document versions")}>
          <h2>{recordData?.title ?? t("إصدارات المستند","Document versions")}</h2>
          {recordData && <ul className="lb-register">{recordData.versions.map(version=><li key={version.id}>
            <a dir="auto" href={`/api/enterprise/documents/${record}/versions/${version.id}/content`}>{version.filename}</a>
            <span>v{version.sequence}</span>
          </li>)}</ul>}
          {recordData && !recordData.versions.length && <p>{t("لا إصدارات مصرح بها.","No authorized versions.")}</p>}
        </section>}
        {approvals && !record && <section className="lb-panel"><h2>{t("الاعتمادات المعلقة","Pending approvals")}</h2>
          {approvalRows?.length ? <ul className="lb-register">{approvalRows.map(row=><li key={row.id}>
            <Link href={`/foundation?document=${row.document_id}`}>{t("افتح سجل المستند","Open document record")}</Link>
          </li>)}</ul> : approvalRows && <p>{t("لا اعتمادات معلقة.","No pending approvals.")}</p>}
        </section>}
        {protectedNotice&&<p role="alert">{t("السجل غير متاح في النطاق الحالي.","The record is unavailable in this scope.")}</p>}
        {records.length > 0 && <ul>{records.map((record) => <li key={record.id}>{record.title}</li>)}</ul>}
        {members.length > 0 && <ul>{members.map((member) => (
          <li key={member.user_id}>
            {member.display_name} · {member.role_id}{" "}
            {member.role_id !== "administrator" && <Button variant="outline" onClick={async () => {
              if (await request("members", "POST", { user_id: member.user_id, role: member.role_id, active: !member.active })) {
                setMembers(await request("members") ?? []);
              }
            }}>{member.active ? t("إيقاف", "Suspend") : t("تفعيل", "Activate")}</Button>}
          </li>
        ))}</ul>}
        {notice && <p role="status">
          {notice === "expired" ? <a href="/login">{t("انتهت الجلسة. سجّل الدخول مجددًا.", "Session expired. Sign in again.")}</a>
            : notice === "denied" ? t("ليس لديك إذن لهذا الإجراء.", "You do not have permission for this operation.")
              : notice === "saved" ? t("تم الحفظ.", "Saved.") : t("تعذّر إكمال الطلب.", "The request could not be completed.")}
        </p>}
      </div>
    </section>
  );
}
