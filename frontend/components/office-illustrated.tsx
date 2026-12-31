"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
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
  polisher: "/workspace?office=polisher",
  sealer: "/workspace?office=sealer",
  contract_counsel: "/contracts?view=office",
  litigation_strategist: "/litigation?view=office",
  mail_courier: "/mail?view=office",
  corporate_records_officer: "/corporate?view=office",
  deadline_controller: "/operations?office=deadline_controller",
};

// مواضع لوحات الأسماء على المشهد: نسبة من عرض المشهد وارتفاعه، وعرض اللوحة، وميلها مع منظور الغرفة.
// الصف الشمال (من قريب إلى بعيد) ثم الصف اليمين (من قريب إلى بعيد)، كل صف خمسة اختصاصيين.
const PLATES: Array<{ key: string; x: number; y: number; w: number; rot: number; lamp: number }> = [
  { key: "library", x: 16.4, y: 90.0, w: 9.2, rot: -7, lamp: 3.4 },
  { key: "drafter", x: 27.7, y: 76.7, w: 6.6, rot: -7, lamp: 3.2 },
  { key: "inspector", x: 33.6, y: 64.2, w: 4.6, rot: -6, lamp: 2.8 },
  { key: "polisher", x: 38.1, y: 57.6, w: 4.2, rot: -5, lamp: 2.5 },
  { key: "sealer", x: 41.6, y: 52.4, w: 4.0, rot: -4, lamp: 2.3 },
  { key: "contract_counsel", x: 83.6, y: 87.9, w: 9.2, rot: 7, lamp: 3.4 },
  { key: "litigation_strategist", x: 72.3, y: 72.8, w: 6.2, rot: 6, lamp: 3.2 },
  { key: "mail_courier", x: 66.0, y: 62.8, w: 4.6, rot: 5, lamp: 2.8 },
  { key: "corporate_records_officer", x: 61.6, y: 57.6, w: 4.2, rot: 4, lamp: 2.5 },
  { key: "deadline_controller", x: 58.4, y: 53.4, w: 4.0, rot: 4, lamp: 2.3 },
];

// مكتب المدير في آخر المكتب: اسمه وصفتُه على لوحة المكتب.
const DIRECTOR = { x: 49.9, y: 51.9, w: 6.6, rot: 0 };

export function OfficeIllustrated() {
  const t = useWords();
  const locale = useWorkspaceLocale();
  const [people, setPeople] = useState<Record<string, Agent>>({});
  const [open, setOpen] = useState<string | null>(null);
  const video = useRef<HTMLVideoElement | null>(null);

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

  // من يفضّل تقليل الحركة: المشهد يبقى صورة ثابتة (الإطار الأول) بلا فيديو.
  useEffect(() => {
    const node = video.current;
    if (!node) return;
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => {
      if (query.matches) {
        node.pause();
        node.currentTime = 0;
      } else {
        void node.play().catch(() => { /* التشغيل التلقائي ممنوع؟ نترك الصورة */ });
      }
    };
    apply();
    query.addEventListener("change", apply);
    return () => query.removeEventListener("change", apply);
  }, []);

  const nameOf = (key: string) => registry[key as keyof typeof registry]?.name?.[locale] ?? key;
  const roleOf = (key: string) => registry[key as keyof typeof registry]?.role?.[locale] ?? "";
  const selected = open ? people[open] : undefined;
  const state = (selected?.state ?? "idle") as State;

  return (
    <div className="lb-room">
      <div className="lb-room-head">
        <div>
          <h1>{t(["The office", "المكتب"])}</h1>
          <p>
            {t([
              "Your desk at the far end by the window, ten specialists at their desks. Tap any name plate to see what that specialist is working on.",
              "مكتبك في آخر المكتب جنب الشباك، وعشرة اختصاصيين على مكاتبهم. اضغط على أي لوحة اسم لترى ما يعمل عليه صاحبها.",
            ])}
          </p>
        </div>
        <Link href="/office" className="lb-textlink">
          {t(["Specialist list", "قائمة الاختصاصيين"])}
          <ArrowUpRight className="lb-arrow" size={14} />
        </Link>
      </div>

      <figure className="lb-art-stage">
        <video
          ref={video}
          className="lb-scene-video"
          poster="/office-art/office-loop-poster.webp"
          autoPlay
          muted
          loop
          playsInline
          preload="metadata"
          aria-label={t([
            "The office: your desk by the window, ten specialists at their desks",
            "المكتب: مكتبك جنب الشباك وعشرة اختصاصيين على مكاتبهم",
          ])}
        >
          <source src="/office-art/office-loop-540.mp4" type="video/mp4" media="(max-width: 720px)" />
          <source src="/office-art/office-loop-720.mp4" type="video/mp4" />
        </video>

        <span
          className="lb-director"
          style={{
            left: `${DIRECTOR.x}%`,
            top: `${DIRECTOR.y}%`,
            width: `${DIRECTOR.w}%`,
            ["--rot" as string]: `${DIRECTOR.rot}deg`,
          }}
        >
          {t(["Ahmed Eid · Director", "أحمد عيد · المدير"])}
        </span>

        {PLATES.map(plate => {
          const person = people[plate.key];
          return (
            <span key={plate.key}>
              <span
                className="lb-lamp"
                data-state={person?.state ?? "idle"}
                style={{ left: `${plate.x}%`, top: `${plate.y - plate.lamp}%`, width: `${plate.w * 1.5}%` }}
              />
              <button
                type="button"
                className="lb-plate"
                style={{
                  left: `${plate.x}%`,
                  top: `${plate.y}%`,
                  width: `${plate.w}%`,
                  ["--rot" as string]: `${plate.rot}deg`,
                }}
                aria-label={nameOf(plate.key)}
                onClick={() => setOpen(previous => (previous === plate.key ? null : plate.key))}
              >
                <span className="lb-plate-text">{nameOf(plate.key)}</span>
              </button>
            </span>
          );
        })}

        <figcaption className="lb-art-caption">
          {t([
            "The team at work. Each lamp follows that specialist's real state.",
            "الفريق في شغله. وكل لمبة تتبع حالة الاختصاصي الحقيقية.",
          ])}
        </figcaption>
      </figure>

      <p className="lb-art-note">
        {t([
          "Ten specialists, ten desks, and your desk by the window.",
          "عشرة اختصاصيين، عشرة مكاتب، ومكتبك جنب الشباك.",
        ])}{" "}
        <Link href="/office" className="lb-textlink">
          {t(["See the team", "اعرض الفريق"])}
          <ArrowUpRight className="lb-arrow" size={13} />
        </Link>
      </p>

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
