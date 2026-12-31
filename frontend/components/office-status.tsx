"use client";

/**
 * حالة المكتب داخل استوديو الصياغة — ولا مشهد مرسوم ثانٍ.
 * =====================================================================
 * المشهد الواحد على الموقع هو فيديو Muse في `/office-3d`. وما يبقى هنا هو ما
 * ينفع المحامي أثناء الصياغة وحده: من يعمل الآن على مستنده، وأين وصل الطلب،
 * وبابٌ إلى المكتب.
 *
 * ولا تُخترع حالة: المراحل تأتي من الخادم كما كانت، والخريطة تُقرأ من
 * `legacy_stages` في سجل الاختصاصيين نفسه — وهو العقد نفسه الذي يفحصه
 * `TestOfficeSceneContract` في الخادم، فلا تسقط مرحلة بصمت.
 */

import Link from "next/link";
import Image from "next/image";
import { ArrowUpRight } from "lucide-react";
import registry from "@/lib/intelligent-office.json";

const TEAM = ["library", "drafter", "inspector", "polisher", "sealer"] as const;

type Phase = "waiting" | "working" | "done";

const PHASE_WORD: Record<Phase, string> = {
  working: "يعمل الآن",
  done: "انتهى",
  waiting: "بانتظار دوره",
};

const PHASE_DOT: Record<Phase, string> = {
  working: "bg-amber-500",
  done: "bg-emerald-500",
  waiting: "bg-slate-300",
};

export function OfficeStatus({
  activeStage = "",
  completedKeys = [],
  message,
}: {
  activeStage?: string;
  completedKeys?: string[];
  message?: string;
}) {
  const done = new Set(completedKeys);
  const people = TEAM.map(key => {
    const stages: string[] = registry[key].legacy_stages ?? [];
    const phase: Phase = stages.some(stage => stage === activeStage)
      ? "working"
      : stages.length > 0 && stages.every(stage => done.has(stage))
        ? "done"
        : "waiting";
    return { key, name: registry[key].name.ar, phase };
  });
  const working = people.find(person => person.phase === "working");
  const finished = people.filter(person => person.phase === "done").length;

  return (
    <section className="rounded-xl border border-amber-200/70 bg-amber-50/50 p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-sm font-bold text-slate-900">المكتب</h3>
          <p className="mt-1 text-xs leading-5 text-slate-600">
            {message
              ?? (working
                ? `${working.name} يعمل الآن على مستندك.`
                : "الفريق في مقاعده. اكتب الوقائع، وسيبدأون فوراً.")}
          </p>
        </div>
        <Link
          href="/office-3d"
          className="flex shrink-0 items-center gap-2 rounded-lg border border-amber-300 bg-white px-2 py-1.5 text-[11px] font-semibold text-amber-900 transition hover:border-amber-500"
        >
          <Image
            src="/office-art/office-loop-poster.webp"
            alt=""
            width={112}
            height={63}
            className="h-8 w-14 rounded object-cover"
          />
          <span className="flex items-center gap-1">
            افتح المكتب
            <ArrowUpRight className="h-3 w-3" aria-hidden />
          </span>
        </Link>
      </div>
      <ul className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
        {people.map(person => (
          <li
            key={person.key}
            className="flex items-center gap-2 rounded-lg border border-amber-200/70 bg-white/70 px-2 py-1.5"
          >
            <span className={`h-2 w-2 shrink-0 rounded-full ${PHASE_DOT[person.phase]}`} aria-hidden />
            <span className="min-w-0">
              <span className="block truncate text-[11px] font-semibold text-slate-800">{person.name}</span>
              <span className="block truncate text-[10px] text-slate-500">{PHASE_WORD[person.phase]}</span>
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-[10px] text-slate-500">
        {finished} من {people.length} انتهوا. العشرة كلهم في صفحة المكتب.
      </p>
    </section>
  );
}
