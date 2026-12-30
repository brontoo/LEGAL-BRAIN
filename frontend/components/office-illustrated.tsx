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

// مواضع الاختصاصيين على اللوحة الواحدة: نسبة من عرض المشهد وارتفاعه.
const SPOTS: Array<{ key: string; x: number; y: number }> = [
  { key: "library", x: 13, y: 41 },
  { key: "drafter", x: 29, y: 36 },
  { key: "contract_counsel", x: 77, y: 35 },
  { key: "litigation_strategist", x: 89, y: 40 },
];

// مسار الماشي: من قريب الكاميرا إلى قرب مكتب المدير، مع تصغير تدريجي.
// كل ماشي له شكله الخاص، واثنان منهم هما الاختصاصيان بلا مكتب (البريد والمفتش).
const WALKERS: Array<{
  id: string;
  person?: string;
  variant: "a" | "b" | "c";
  from: [number, number];
  to: [number, number];
  scale: [number, number];
  seconds: number;
  delay: number;
}> = [
  { id: "courier", person: "mail_courier", variant: "b", from: [47.5, 101], to: [50, 58], scale: [1, 0.55], seconds: 19, delay: 0 },
  { id: "inspector", person: "inspector", variant: "c", from: [57.5, 99], to: [53.5, 60], scale: [0.96, 0.53], seconds: 17, delay: 6 },
  { id: "clerk", variant: "a", from: [51, 103], to: [46.5, 61], scale: [1.02, 0.56], seconds: 15, delay: 11 },
];

// الرجال القاعدون: قصّة من اللوحة نفسها تتحرك حركة تنفّس/كتابة خفيفة داخل مكانها.
const SEATED: Array<{ key: string; x: number; y: number; w: number; delay: number }> = [
  { key: "seat-1", x: 4.5, y: 29, w: 18, delay: 0 },
  { key: "seat-2", x: 22.5, y: 25, w: 12, delay: 1.1 },
  { key: "seat-3", x: 71.5, y: 24, w: 11.5, delay: 0.6 },
  { key: "seat-4", x: 83.0, y: 27, w: 13.5, delay: 1.7 },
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
              "Your desk at the far end by the window, the team at their desks. Tap anyone to see what they are working on.",
              "مكتبك في آخر المكتب جنب الشباك، والفريق على مكاتبهم. اضغط على أي اختصاصي لترى ما يعمل عليه.",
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
          src="/office-art/office-scene-wide.webp"
          alt={t([
            "The office: your desk by the window, the team at their desks",
            "المكتب: مكتبك جنب الشباك والفريق على مكاتبهم",
          ])}
          fill
          priority
          sizes="(max-width: 900px) 100vw, 900px"
        />

        {SEATED.map(seat => (
          <span
            key={seat.key}
            className="lb-seated"
            aria-hidden="true"
            style={{ left: `${seat.x}%`, top: `${seat.y}%`, width: `${seat.w}%`, animationDelay: `${seat.delay}s` }}
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`/office-art/${seat.key}.png`} alt="" />
          </span>
        ))}

        {SPOTS.map(spot => {
          const person = people[spot.key];
          return (
            <span key={spot.key}>
              <span
                className="lb-lamp"
                data-state={person?.state ?? "idle"}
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

        {WALKERS.map(walker => {
          const personKey = walker.person;
          const person = personKey ? people[personKey] : undefined;
          return (
            <span
              key={walker.id}
              className="lb-walker"
              aria-hidden={walker.person ? undefined : "true"}
              style={{
                ["--from-x" as string]: `${walker.from[0]}%`,
                ["--from-y" as string]: `${walker.from[1]}%`,
                ["--to-x" as string]: `${walker.to[0]}%`,
                ["--to-y" as string]: `${walker.to[1]}%`,
                ["--from-s" as string]: walker.scale[0],
                ["--to-s" as string]: walker.scale[1],
                animationDuration: `${walker.seconds}s`,
                animationDelay: `${walker.delay}s`,
              }}
            >
              <span className="lb-walker-body">
                {[1, 2, 3].map(frame => (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    key={frame}
                    src={`/office-art/walk-${walker.variant}-${frame}.webp`}
                    alt=""
                    className={`lb-step lb-step-${frame}`}
                  />
                ))}
                {personKey ? (
                  <button
                    type="button"
                    className="lb-walker-hit"
                    data-state={person?.state ?? "idle"}
                    aria-label={nameOf(personKey)}
                    onClick={() => setOpen(previous => (previous === personKey ? null : personKey))}
                  >
                    <span>{nameOf(personKey)}</span>
                  </button>
                ) : null}
              </span>
            </span>
          );
        })}

        <figcaption className="lb-art-caption">
          {t([
            "Golden hour. The team moves through the office; each lamp follows that specialist's real state.",
            "وقت الغروب. الفريق بيتحرك في المكتب، وكل لمبة تتبع حالة الاختصاصي الحقيقية.",
          ])}
        </figcaption>
      </figure>

      <p className="lb-art-note">
        {t([
          "The other specialists are in the team list.",
          "باقي الاختصاصيين في قائمة الفريق.",
        ])}{" "}
        <Link href="/office" className="lb-textlink">
          {t(["See all", "اعرض الكل"])}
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
