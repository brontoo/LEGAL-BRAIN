"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight, X } from "lucide-react";
import registry from "@/lib/intelligent-office.json";
import { useWords, useWorkspaceLocale } from "./workspace-locale";

type State = "working" | "waiting" | "blocked" | "stale" | "idle";

type Agent = {
  agent: string;
  active: number;
  state?: State;
  task?: string | null;
  next_step?: string;
};

const stateWord: Record<State, readonly [string, string]> = {
  working: ["Working now", "يعمل الآن"],
  waiting: ["Waiting for you", "ينتظر موافقتك"],
  blocked: ["Behind", "متأخر"],
  stale: ["State not updated", "بيانات قديمة"],
  idle: ["Nothing open", "لا عمل مفتوح"],
};

const assignment: Record<string, string> = {
  library: "/library",
  drafter: "/workspace",
  inspector: "/workspace?office=inspector",
  contract_counsel: "/contracts?view=office",
  litigation_strategist: "/litigation?view=office",
  mail_courier: "/mail?view=office",
};

// مواضع الاختصاصيين على اللوحة المرسومة: نسبة من عرض اللوحة وارتفاعها.
const SPOTS: Array<{ key: string; x: number; y: number }> = [
  { key: "library", x: 10.5, y: 64 },
  { key: "drafter", x: 27, y: 52 },
  { key: "inspector", x: 38.5, y: 47 },
  { key: "contract_counsel", x: 58.5, y: 52 },
  { key: "litigation_strategist", x: 64.5, y: 46 },
  { key: "mail_courier", x: 73, y: 62 },
];

// لوحات الأسماء على واجهة كل مكتب في اللوحة: نص حقيقي، لا صورة.
const PLATES: Array<{ key: string; x: number; y: number }> = [
  { key: "library", x: 18, y: 74 },
  { key: "drafter", x: 29, y: 57 },
  { key: "inspector", x: 37, y: 48 },
  { key: "contract_counsel", x: 60, y: 56 },
  { key: "litigation_strategist", x: 63, y: 45 },
  { key: "mail_courier", x: 76, y: 72 },
];

export function OfficeIllustrated() {
  const t = useWords();
  const locale = useWorkspaceLocale();
  const [people, setPeople] = useState<Record<string, Agent>>({});
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/enterprise/office/status", { cache: "no-store", signal: controller.signal })
      .then(response => (response.ok ? response.json() : null))
      .then((payload: { agents?: Agent[] } | null) => {
        if (!payload?.agents) return;
        setPeople(Object.fromEntries(payload.agents.map(item => [item.agent, item])));
      })
      .catch(() => { /* بلا جلسة: المشهد يبقى بلا حالات */ });
    return () => controller.abort();
  }, []);

  const nameOf = (key: string) =>
    registry[key as keyof typeof registry]?.name?.[locale] ?? key;
  const roleOf = (key: string) =>
    registry[key as keyof typeof registry]?.role?.[locale] ?? "";
  const selected = open ? people[open] : undefined;
  const state = (selected?.state ?? "idle") as State;

  return (
    <div className="lb-room">
      <div className="lb-room-head">
        <div>
          <h1>{t(["The office", "المكتب"])}</h1>
          <p>
            {t([
              "The reception, the specialists' desks and your own office. Tap anyone to see what they are working on.",
              "الاستقبال ومكاتب الاختصاصيين ومكتبك. اضغط على أي اختصاصي لترى ما يعمل عليه.",
            ])}
          </p>
        </div>
        <Link href="/office" className="lb-textlink">
          {t(["Specialist list", "قائمة الاختصاصيين"])}
          <ArrowUpRight className="lb-arrow" size={14} />
        </Link>
      </div>

      <figure className="lb-art-stage">
        <Image
          src="/office-art/plate-03-floor.webp"
          alt={t(["Painted view of the office floor", "منظر مرسوم لأرضية المكتب"])}
          fill
          priority
          sizes="(max-width: 900px) 100vw, 900px"
        />
        {PLATES.map(plate => (
          <span key={plate.key} className="lb-plate" style={{ left: `${plate.x}%`, top: `${plate.y}%` }}>
            {nameOf(plate.key)}
          </span>
        ))}
        {SPOTS.map(spot => {
          const person = people[spot.key];
          const lampState = person?.state ?? "idle";
          return (
            <span key={spot.key}>
              <span
                className="lb-lamp"
                data-state={lampState}
                style={{ left: `${spot.x}%`, top: `${spot.y}%` }}
              />
              <button
                type="button"
                className="lb-hotspot"
                style={{ left: `${spot.x}%`, top: `${spot.y}%` }}
                aria-label={nameOf(spot.key)}
                onClick={() => setOpen(previous => (previous === spot.key ? null : spot.key))}
              >
                <span>{nameOf(spot.key)}</span>
              </button>
            </span>
          );
        })}
        <figcaption className="lb-art-caption">
          {t([
            "Golden hour over the office. Each lamp follows that specialist's real state.",
            "وقت الغروب على المكتب. كل لمبة تتبع حالة الاختصاصي الحقيقية.",
          ])}
        </figcaption>
      </figure>

      <figure className="lb-art-stage lb-art-stage-wide">
        <Image
          src="/office-art/plate-02-director.webp"
          alt={t(["You at your desk", "أنت على مكتبك"])}
          fill
          sizes="(max-width: 900px) 100vw, 900px"
        />
        <span className="lb-plate lb-plate-director" style={{ left: "34%", top: "79%" }}>
          {t(["Ahmed Eid · Director", "أحمد عيد · المدير"])}
        </span>
        <figcaption className="lb-art-caption">
          {t(["Your office, and the work that reaches it.", "مكتبك، والعمل اللي بيوصل له."])}
        </figcaption>
      </figure>

      {open ? (
        <>
          <button
            type="button"
            className="lb-drawer-scrim"
            aria-label={t(["Close", "إغلاق"])}
            onClick={() => setOpen(null)}
          />
          <aside className="lb-drawer" role="dialog" aria-modal="true" aria-label={nameOf(open)}>
            <button
              type="button"
              className="lb-drawer-close"
              aria-label={t(["Close", "إغلاق"])}
              onClick={() => setOpen(null)}
            >
              <X size={15} />
            </button>
            <h2>{nameOf(open)}</h2>
            <p>{roleOf(open)}</p>
            <span className="lb-state">{t(stateWord[state])}</span>
            <dl className="lb-drawer-facts">
              <div>
                <dt>{t(["Open work", "الأعمال المفتوحة"])}</dt>
                <dd>{selected?.active ?? 0}</dd>
              </div>
              <div>
                <dt>{t(["Current task", "المهمة الحالية"])}</dt>
                <dd>{selected?.task ?? "—"}</dd>
              </div>
              <div>
                <dt>{t(["Next step", "الخطوة التالية"])}</dt>
                <dd>{selected?.next_step ?? "—"}</dd>
              </div>
            </dl>
            <Link className="lb-button" href={assignment[open] ?? "/office"}>
              {t(["Open their work", "افتح شغله"])}
              <ArrowUpRight size={14} />
            </Link>
          </aside>
        </>
      ) : null}
    </div>
  );
}
