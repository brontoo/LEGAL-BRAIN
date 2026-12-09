"use client";

/**
 * مشهد «فريق المكتب» — غرفة إيزومترية فاتحة، تفاعلية، بمراحل الصياغة.
 * ============================================================================
 * الفريق **أسماء موجودة في النظام نفسه** لا مخترعة هنا:
 *
 *   smart_office.py  →  «أمين المكتبة» · «مُسوَدَّة أفندي» · «المفتش ثُغرة»
 *                       · «سيبويه المُكشّر»
 *   office_test.py   →  «المعلم أبو الختم»
 *
 * ⚠️ **ولا شيء في هذا المشهد تجميلي.**
 * كل شخصية مرتبطة بمفتاح مرحلة يبثّه الخادم، والمفاتيح تأتي من مراحل وقعت
 * فعلاً. فإن لم تُستدعَ أداة العقود مثلاً، لا يُوهم المشهد بأن أحداً بحث فيها.
 *
 * ----------------------------------------------------------------------------
 * الهوية: السطح فاتح دافئ لا لوحة داكنة. القيم مقصورة على هوية LIGHT:
 *   أرضية #F4F4F3 · جدران #FAFAFA · أسطح المكاتب #FFFFFF · حوافّ #E5E7EB
 *   حبر #111111 · نصّ ثانوي #5B616B · لون التمييز #8A5A00
 *   ولمعة كهرمانية #F5A524 **للشاشة العاملة فقط** — لا خلفيات داكنة.
 *
 * ----------------------------------------------------------------------------
 * الرسم إيزومتري بمحاور ٣٠° (إحداثيات SVG محسوبة في `iso`)، لا مكتبات جديدة.
 * ومع ذلك يبقى النصّ أفقياً مقروءاً: الاسم والصفة والحالة في «لوحة اسم» HTML
 * خارج الرسم، فالشخصية تُرى من فوق، والاسم يُقرأ من أمام.
 *
 * ⚠️ ولو رُسم المشهد بتدوير 3D حقيقي (rotateX/rotateZ) لانحرف النصّ العربي معه
 * وصار غير مقروء. فالإيزومتري هنا في **الرسم** وحده، والتفاعل في HTML.
 */

import Link from "next/link";
import { useEffect, useId, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import {
  Archive,
  Check,
  Clock,
  Coffee,
  FileText,
  PenTool,
  ShieldAlert,
  Stamp,
} from "lucide-react";
import characterRegistry from "@/lib/intelligent-office.json";

/** موظّف واحد في المكتب. */
type Worker = {
  /** مفتاح الشخصية — وتُشتقّ مفاتيح مراحله من `STAGE_CHARACTER` */
  key: string;
  name: string;
  role: string;
  icon: typeof Archive;
};

/**
 * الفريق — خمسة بأسمائهم في النظام.
 *
 * وأربعة منهم **نكات قانونية حقيقية** وضعها صاحب المكتب:
 * «مُسوَدَّة أفندي» و«المفتش ثُغرة» و«سيبويه المُكشّر» و«المعلم أبو الختم».
 */
const TEAM: Worker[] = [
  {
    key: "library",
    name: characterRegistry.library.name.ar,
    role: characterRegistry.library.role.ar,
    icon: Archive,
  },
  {
    key: "drafter",
    name: characterRegistry.drafter.name.ar,
    role: characterRegistry.drafter.role.ar,
    icon: PenTool,
  },
  {
    key: "inspector",
    name: characterRegistry.inspector.name.ar,
    role: characterRegistry.inspector.role.ar,
    icon: ShieldAlert,
  },
  {
    key: "polisher",
    name: characterRegistry.polisher.name.ar,
    role: characterRegistry.polisher.role.ar,
    icon: FileText,
  },
  {
    key: "sealer",
    name: characterRegistry.sealer.name.ar,
    role: characterRegistry.sealer.role.ar,
    icon: Stamp,
  },
];

/**
 * من مفتاح المرحلة إلى الشخصية التي تعمل فيها.
 *
 * ⚠️ هذا الجدول هو **العقد بين الخادم والواجهة**، ويُفحص في `tests/test_main.py`
 * (`TestOfficeSceneContract`). ولو أُضيفت مرحلة في `main.py` ولم تُضف هنا، لما
 * ظهر خطأ — تبقى الشخصية نائمة أبداً.
 *
 * و«أمين المكتبة» يغطّي سبع مراحل: الاستقبال، والأدوات الخمس، وتسليم المقاطع.
 */
const STAGE_CHARACTER: Record<string, string> = Object.fromEntries(
  Object.values(characterRegistry).flatMap((worker) =>
    worker.legacy_stages.map((stage) => [stage, worker.id]),
  ),
);

/** مفاتيح المراحل التي تخصّ كل شخصية — معكوسة من الجدول أعلاه. */
const CHARACTER_STAGES: Record<string, string[]> = Object.entries(
  STAGE_CHARACTER,
).reduce<Record<string, string[]>>((acc, [stage, character]) => {
  (acc[character] ??= []).push(stage);
  return acc;
}, {});

/** حالة الموظّف — تُشتقّ من مفاتيح المراحل التي وصلت فعلاً. */
type Phase = "waiting" | "working" | "done";

const STATE_LABEL: Record<Phase, string> = {
  working: "يعمل الآن",
  done: "انتهى",
  waiting: "بانتظار دوره",
};

function phaseOf(worker: Worker, activeStage: string, completed: Set<string>): Phase {
  // النشِط أولاً: أمين المكتبة يعمل في سبع مراحل متتالية، ولو فُحص «المنتهي»
  // قبله لظهر «انتهى» وهو ما زال يبحث.
  if (STAGE_CHARACTER[activeStage] === worker.key) return "working";
  const stages = CHARACTER_STAGES[worker.key] ?? [];
  if (stages.some((stage) => completed.has(stage))) return "done";
  return "waiting";
}

/** عدّاد الوقت — يريح الانتظار ويُظهر أن العمل جارٍ فعلاً. */
function ElapsedClock({ startedAt }: { startedAt: number }) {
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    const tick = () =>
      setSeconds(Math.max(0, Math.floor((Date.now() - startedAt) / 1000)));
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [startedAt]);

  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;

  return (
    <span className="lb-office-scene__clock">
      <Clock aria-hidden="true" />
      {minutes > 0 ? `${minutes}:${String(rest).padStart(2, "0")} دقيقة` : `${rest} ثانية`}
    </span>
  );
}

/* ============================================================================
   هندسة المكتب الإيزومترية — حساب واحد يُستعمل في الرسم كله.
   المحوران على ٣٠°: x يميل إلى أعلى اليمين، y إلى أسفل اليمين، والارتفاع z
   يُطرح من الإحداثي الرأسي. فيبقى الرسم متّسقاً مهما كبر أو صغر.
   ========================================================================= */

const ISO_COS = 0.8660254; // cos 30°
const ISO_SIN = 0.5; // sin 30°
const ISO_ORIGIN_X = 26;
const ISO_ORIGIN_Y = 160;

function iso(x: number, y: number, z = 0): readonly [number, number] {
  return [
    ISO_ORIGIN_X + ISO_COS * (x + y),
    ISO_ORIGIN_Y + ISO_SIN * (y - x) - z,
  ];
}

function poly(...points: ReadonlyArray<readonly [number, number]>): string {
  return points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
}

/** ساق مكتب: عمود رفيع بين الأرض والسطح — بوجهين حتى يبدو مجسّماً. */
function DeskLeg({ x, y }: { x: number; y: number }) {
  const half = 3;
  const height = 46;
  const front = [
    iso(x - half, y - half, 0),
    iso(x - half, y + half, 0),
    iso(x - half, y + half, height),
    iso(x - half, y - half, height),
  ] as const;
  const side = [
    iso(x - half, y + half, 0),
    iso(x + half, y + half, 0),
    iso(x + half, y + half, height),
    iso(x - half, y + half, height),
  ] as const;
  return (
    <>
      <polygon points={poly(...front)} fill="#E5E7EB" />
      <polygon points={poly(...side)} fill="#F0F0EF" />
    </>
  );
}

/** المكتب: سطح، ووجهان، وشخص جالس، وشاشة — كلّه بلا صورة ثقيلة. */
function DeskArt({
  worker,
  phase,
  moving,
}: {
  worker: Worker;
  phase: Phase;
  moving: boolean;
}) {
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const working = phase === "working";
  const done = phase === "done";

  // سطح المكتب: مستطيل في المستوى الأفقي، مرتفع 46 وحدة.
  const a = iso(0, 0, 46);
  const b = iso(150, 0, 46);
  const c = iso(150, 84, 46);
  const d = iso(0, 84, 46);
  const aLow = iso(0, 0, 38);
  const dLow = iso(0, 84, 38);
  const cLow = iso(150, 84, 38);

  return (
    <motion.svg
      className="lb-desk__svg"
      viewBox="0 0 264 208"
      aria-hidden="true"
      focusable="false"
      /*
       * الحركة الوحيدة في المشهد: بوب هادئ للمكتب العامل وحده.
       * ٢.٦ ثانية، ease-in-out، بلا تسارع — و`reduceMotion` يوقفها تماماً
       * بدل أن يستبدلها بحركة أخرى.
       */
      animate={moving ? { y: [0, -2, 0] } : { y: 0 }}
      transition={
        moving
          ? { duration: 2.6, ease: "easeInOut", repeat: Infinity }
          : { duration: 0 }
      }
    >
      <defs>
        <radialGradient id={`glow-${uid}`}>
          <stop offset="0%" stopColor="#F5A524" stopOpacity="0.46" />
          <stop offset="62%" stopColor="#F5A524" stopOpacity="0.14" />
          <stop offset="100%" stopColor="#F5A524" stopOpacity="0" />
        </radialGradient>
        <clipPath id={`head-${uid}`}>
          <circle cx="121" cy="24" r="13.5" />
        </clipPath>
      </defs>

      {/* ظلّ على الأرض — تثبيت المكتب في الغرفة */}
      <ellipse cx="128" cy="151" rx="86" ry="26" fill="#111111" opacity="0.035" />
      <ellipse cx="128" cy="149" rx="60" ry="16" fill="#111111" opacity="0.04" />

      {/* الكرسي: ظهر مستدير يظهر خلف الكتفين */}
      <rect x="94" y="34" width="54" height="42" rx="15" fill="#E5E7EB" />

      {/* الشخص: رقبة وكتفان هندسيان، والوجه من صورته الحقيقية في دائرة */}
      <rect x="116" y="34" width="10" height="16" rx="4" fill="#111111" />
      <path d="M98 80 L101 58 Q103 50 121 50 Q139 50 141 58 L144 80 Z" fill="#111111" opacity="0.94" />
      <circle cx="121" cy="24" r="14.5" fill="#F4F4F3" />
      <image
        href={`/agents/${worker.key}.jpg`}
        x="107.5"
        y="10.5"
        width="27"
        height="27"
        preserveAspectRatio="xMidYMin slice"
        clipPath={`url(#head-${uid})`}
      />
      <circle cx="121" cy="24" r="14.5" fill="none" stroke="#E5E7EB" />

      {/* أرجل المكتب — وإلا بدا السطح لوحاً معلّقاً في الهواء */}
      <DeskLeg x={10} y={10} />
      <DeskLeg x={140} y={10} />
      <DeskLeg x={10} y={74} />
      <DeskLeg x={140} y={74} />

      {/* وجوه المكتب: الحافة اليمنى واليسرى بلون الهوية، ثم السطح */}
      <polygon points={poly(a, d, dLow, aLow)} fill="#E5E7EB" />
      <polygon points={poly(d, c, cLow, dLow)} fill="#E5E7EB" />
      <polygon points={poly(a, b, c, d)} fill="#FFFFFF" stroke="#E5E7EB" strokeWidth="1" />

      {/* هالة الشاشة — كهرمانية خفيفة، للعامل فقط */}
      {working && (
        <ellipse cx="167" cy="57" rx="36" ry="26" fill={`url(#glow-${uid})`} opacity="0.8" />
      )}

      {/* الشاشة على المكتب: حافة، ثم شاشة داخلها، ثم حاملها */}
      <ellipse cx="166" cy="91" rx="11" ry="4" fill="#E5E7EB" />
      <path d="M162 88 L170 84 L170 91 L162 95 Z" fill="#E5E7EB" />
      <polygon points="148,86 185,65 185,32 148,53" fill="#FAFAFA" stroke="#E5E7EB" strokeWidth="1.6" />
      <polygon
        points="151,82 182,64 182,36 151,54"
        fill={working ? "#FDEBC8" : "#F4F4F3"}
        stroke={working ? "#F5A524" : "#E5E7EB"}
        strokeWidth="1"
      />
      {working && (
        <>
          <path d="M157 69 L175 58" stroke="#8A5A00" strokeWidth="1.8" strokeLinecap="round" opacity="0.55" />
          <path d="M157 76 L170 68" stroke="#8A5A00" strokeWidth="1.8" strokeLinecap="round" opacity="0.35" />
        </>
      )}
      {done && (
        <path
          d="M159 66 L165 72 L176 58"
          fill="none"
          stroke="#8A5A00"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      )}
      {phase === "waiting" && <circle cx="166" cy="62" r="2.4" fill="#B9BCC0" />}

      {/* أوراق على المكتب */}
      <polygon points="58,106 80,95 92,102 70,113" fill="#F4F4F3" stroke="#E5E7EB" strokeWidth="0.8" />
      <polygon points="62,110 84,99 92,103 70,114" fill="#FFFFFF" stroke="#E5E7EB" strokeWidth="0.8" />
      <path d="M67 108 L82 101" stroke="#9CA0A6" strokeWidth="0.9" opacity="0.6" />
      <path d="M68 111 L78 106" stroke="#9CA0A6" strokeWidth="0.9" opacity="0.6" />

      {/* فنجان */}
      <ellipse cx="99" cy="128" rx="5.4" ry="2.2" fill="#B9BCC0" stroke="#E5E7EB" strokeWidth="0.8" />
      <path d="M94 127 Q94.5 133 99 133 Q103.5 133 104 127 Z" fill="#FFFFFF" stroke="#C9CCD0" strokeWidth="0.8" />
    </motion.svg>
  );
}

/** مكتب واحد قابل للنقر: الرسم، ولوحة الاسم، وحالة المرحلة. */
function Desk({ worker, phase }: { worker: Worker; phase: Phase }) {
  const reduceMotion = useReducedMotion();
  const working = phase === "working";
  const done = phase === "done";

  return (
    /*
     * كل مكتب **رابط** إلى ملف الشخصية: النقر يفتح `/office/{key}` في التبويب
     * نفسه، و`Enter` يعمل تلقائياً لأن العنصر رابط لا زرّ مصنوع.
     */
    <Link
      href={`/office/${worker.key}`}
      className={`lb-desk lb-desk--${phase}`}
      aria-label={`${worker.name} — ${worker.role} — ${STATE_LABEL[phase]}`}
    >
      <span className="lb-desk__scene" aria-hidden="true">
        <DeskArt worker={worker} phase={phase} moving={working && !reduceMotion} />
      </span>

      <span className="lb-desk__plate">
        <span className="lb-desk__thumb" aria-hidden="true">
          <img src={`/agents/${worker.key}.jpg`} alt="" loading="lazy" />
        </span>
        <span className="lb-desk__id">
          <span className="lb-desk__name">{worker.name}</span>
          <span className="lb-desk__role">{worker.role}</span>
        </span>
      </span>

      <span className="lb-desk__chip">
        {done ? (
          <Check aria-hidden="true" />
        ) : (
          <i className="lb-desk__dot" aria-hidden="true" />
        )}
        {STATE_LABEL[phase]}
      </span>
    </Link>
  );
}

/* ============================================================================
   الأنماط — داخل المكوّن لا في ملف عام.
   السبب: المشهد يُعرض في لوحة قد تُركَّب وحدها، وكسول أن يعتمد على ملف CSS
   بعيد قد يتغيّر بلا أن يلاحظ أحد. والقيم هنا هي هوية LIGHT نفسها.
   ========================================================================= */

const SCENE_CSS = `
.lb-office-scene{
  --lb-os-floor:#F4F4F3;--lb-os-wall:#FAFAFA;--lb-os-white:#FFFFFF;
  --lb-os-line:#E5E7EB;--lb-os-ink:#111111;--lb-os-muted:#5B616B;
  --lb-os-accent:#8A5A00;--lb-os-amber:#F5A524;
  position:relative;container-type:inline-size;overflow:hidden;
  border:1px solid var(--lb-os-line);border-radius:18px;
  background:var(--lb-os-wall);color:var(--lb-os-ink);
  padding:16px 18px 18px;font-family:inherit;
}
.lb-office-scene__head{position:relative;z-index:3;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;padding-block-end:12px;border-block-end:1px solid var(--lb-os-line)}
.lb-office-scene__title{margin:0;font-size:1.02rem;font-weight:700;line-height:1.4;color:var(--lb-os-ink)}
.lb-office-scene__sub{margin:3px 0 0;font-size:.75rem;line-height:1.5;color:var(--lb-os-muted)}
.lb-office-scene__clock{display:inline-flex;align-items:center;gap:6px;flex:none;border:1px solid var(--lb-os-line);background:var(--lb-os-white);border-radius:999px;padding:6px 11px;font-size:.68rem;color:var(--lb-os-muted);font-variant-numeric:tabular-nums}
.lb-office-scene__clock svg{width:13px;height:13px;color:var(--lb-os-accent)}

.lb-office-room{position:relative;z-index:1;margin-block-start:6px;padding:78px 4px 6px}
.lb-room{position:absolute;inset:0;overflow:hidden;border-radius:14px;pointer-events:none}
.lb-room__wall{position:absolute;inset-block-start:0;inset-inline:0;height:64px;background:var(--lb-os-wall);border-block-end:1px solid var(--lb-os-line);box-shadow:0 6px 14px rgba(17,17,17,.03)}
.lb-room__window{position:absolute;inset-block-start:9px;inset-inline-start:24px;width:156px;height:46px;border:2px solid var(--lb-os-line);border-radius:3px;background:var(--lb-os-white);display:grid;grid-template-columns:repeat(3,1fr);overflow:hidden}
.lb-room__window i{display:block;border-inline-start:1px solid var(--lb-os-line)}
.lb-room__window i:first-child{border-inline-start:0}
.lb-room__frame{position:absolute;inset-block-start:16px;inset-inline-end:28px;width:46px;height:32px;border:2px solid var(--lb-os-line);border-radius:2px;background:var(--lb-os-white)}
.lb-room__frame i{position:absolute;inset-inline:8px;height:2px;border-radius:2px;background:var(--lb-os-line)}
.lb-room__frame i:first-child{inset-block-start:11px}
.lb-room__frame i:last-child{inset-block-start:18px;inset-inline-end:18px}
.lb-room__floor{position:absolute;inset-block-start:64px;inset-inline:0;bottom:0;background-color:var(--lb-os-floor);background-image:radial-gradient(90% 60% at 78% -8%,#FFFFFF 0%,rgba(255,255,255,0) 62%),repeating-linear-gradient(30deg,transparent 0 47px,rgba(17,17,17,.055) 47px 48px),repeating-linear-gradient(-30deg,transparent 0 47px,rgba(17,17,17,.055) 47px 48px);box-shadow:inset 0 8px 12px -8px rgba(17,17,17,.16)}

.lb-office-grid{position:relative;z-index:2;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px 4px;align-items:end}
@container (max-width:879px){.lb-office-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@container (max-width:559px){.lb-office-grid{grid-template-columns:minmax(0,1fr)}}
/* على عرض لوحي نبقى ٣+٢ مهما اتّسعت البطاقة — والفصل بالتغطية لا بالحاوية وحدها */
@media (max-width:1023px){.lb-office-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}

.lb-desk{display:flex;flex-direction:column;align-items:center;gap:6px;padding:2px 2px 0;text-decoration:none;color:inherit;border-radius:14px;position:relative;min-width:0;transition:transform .18s ease}
.lb-desk:hover{transform:translateY(-2px)}
.lb-desk:focus-visible{transform:translateY(-2px);outline:2px solid var(--lb-os-ink);outline-offset:3px}
.lb-desk__scene{display:block;width:100%;max-width:206px;pointer-events:none}
.lb-desk__svg{display:block;width:100%;height:auto;overflow:visible}

.lb-desk__plate{display:inline-flex;align-items:center;gap:8px;max-width:100%;background:var(--lb-os-white);border:1px solid var(--lb-os-line);border-radius:9px;padding:6px 9px;box-shadow:0 1px 2px rgba(17,17,17,.05);transition:border-color .18s ease,box-shadow .18s ease}
.lb-desk:hover .lb-desk__plate,.lb-desk:focus-visible .lb-desk__plate{border-color:#D6D8DA;box-shadow:0 6px 14px rgba(17,17,17,.08)}
.lb-desk__id{display:flex;flex-direction:column;align-items:center;line-height:1.3;min-width:0}
.lb-desk__name{font-size:.75rem;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
.lb-desk__role{font-size:.61rem;color:var(--lb-os-muted);opacity:0;transition:opacity .16s ease;white-space:nowrap}

.lb-desk__chip{display:inline-flex;align-items:center;gap:4px;font-size:.61rem;font-weight:600;line-height:1;border:1px solid var(--lb-os-line);border-radius:999px;padding:4px 8px;background:var(--lb-os-white);color:var(--lb-os-muted);white-space:nowrap}
.lb-desk__chip svg{width:10px;height:10px}
.lb-desk__dot{width:5px;height:5px;border-radius:50%;background:var(--lb-os-muted)}
.lb-desk--working .lb-desk__chip{background:#FFF7E2;border-color:#EFD59A;color:var(--lb-os-accent)}
.lb-desk--working .lb-desk__dot{background:var(--lb-os-amber)}
.lb-desk--done .lb-desk__chip{color:var(--lb-os-accent);border-color:#E3D6BE;background:var(--lb-os-white)}

.lb-desk__thumb{display:none;width:40px;height:40px;border-radius:50%;overflow:hidden;border:1px solid var(--lb-os-line);background:var(--lb-os-floor);flex:none}
.lb-desk__thumb img{display:block;width:100%;height:100%;object-fit:cover;object-position:50% 18%}

.lb-office-bubble{position:relative;z-index:2;display:flex;align-items:flex-start;gap:10px;margin-block-start:10px;border:1px solid var(--lb-os-line);border-radius:12px;background:var(--lb-os-white);padding:11px 13px}
.lb-office-bubble__mark{width:7px;height:7px;flex:none;margin-block-start:6px;background:var(--lb-os-accent)}
.lb-office-bubble p{margin:0;font-size:.8rem;line-height:1.75;color:var(--lb-os-ink)}

@media (max-width:767px){
  .lb-office-room{padding:0}
  .lb-room{display:none}
  .lb-office-grid{grid-template-columns:minmax(0,1fr);gap:8px}
  .lb-desk{flex-direction:row;align-items:center;gap:10px;background:var(--lb-os-white);border:1px solid var(--lb-os-line);border-radius:14px;padding:10px 12px}
  .lb-desk__scene{display:none}
  .lb-desk__thumb{display:block}
  .lb-desk__plate{flex:1;min-width:0;border:0;background:transparent;box-shadow:none;padding:0}
  .lb-desk__id{align-items:flex-start}
  .lb-desk__role{opacity:1}
  .lb-desk__chip{margin-inline-start:auto}
}

@media (prefers-reduced-motion:reduce){
  .lb-office-scene *,.lb-team-strip *{animation:none!important;transition-duration:.01ms!important}
}
`;

/* ============================================================================
   الشريط السفلي — شريط الفريق بعد انتهاء العمل، من شارك فعلاً.
   ========================================================================= */

const STRIP_CSS = `
.lb-team-strip{
  --lb-os-floor:#F4F4F3;--lb-os-wall:#FAFAFA;--lb-os-line:#E5E7EB;
  --lb-os-ink:#111111;--lb-os-muted:#5B616B;--lb-os-accent:#8A5A00;
  display:flex;flex-wrap:wrap;align-items:center;gap:7px 16px;
  border-block-start:1px solid var(--lb-os-line);background:var(--lb-os-wall);
  padding:14px 18px;color:var(--lb-os-muted);font-size:.72rem;font-family:inherit;
}
.lb-team-strip__label{font-weight:700;color:var(--lb-os-ink)}
.lb-team-strip__item{display:inline-flex;align-items:center;gap:5px;color:var(--lb-os-muted);white-space:nowrap}
.lb-team-strip__item svg{width:13px;height:13px;color:var(--lb-os-accent)}
.lb-team-strip__role{color:var(--lb-os-muted);opacity:.8}
@media (prefers-reduced-motion:reduce){.lb-team-strip *{animation:none!important;transition-duration:.01ms!important}}
`;

/**
 * المشهد الكامل — يُعرض أثناء الصياغة وفي وضع الانتظار.
 *
 * @param activeStage   مفتاح المرحلة الجارية الآن (من الخادم)
 * @param completedKeys كل مفاتيح المراحل التي انتهت
 * @param message       نصّ المرحلة كما وصل من الخادم
 * @param startedAt     وقت بدء الطلب (Date.now)
 */
/* === الحالتان في مكوّنة واحدة ==============================================
   `activeStage` و`startedAt` اختياريان عن قصد: تُستدعى هذه المكوّنة مرّتين —
   في **الوضع الافتراضي** (الفريق في مقاعده، لا مرحلة ولا ساعة) وأثناء
   **الصياغة**. فالمكوّنة الواحدة تخدم الحالتين، ولا تُبنى نسخة ثانية تنحرف
   عن الأولى بعد شهر.

   و«الخمول» يُشتقّ من `startedAt <= 0` لا من خاصية منفصلة: فحالة واحدة لا
   تتناقض مع نفسها، بدل خاصيّتين قد تختلفان.
   ========================================================================= */
export function OfficeScene({
  activeStage = "",
  completedKeys = [],
  message = "الفريق في مقاعده. اكتب الوقائع، وسيبدأون فوراً.",
  startedAt = 0,
}: {
  activeStage?: string;
  completedKeys?: string[];
  message?: string;
  startedAt?: number;
}) {
  const completed = new Set(completedKeys);
  const idle = startedAt <= 0;

  return (
    <div className="lb-office-scene">
      <style>{SCENE_CSS}</style>

      {/* ترويسة المكتب */}
      <div className="lb-office-scene__head">
        <div>
          <h3 className="lb-office-scene__title">مكتب العقل القانوني</h3>
          <p className="lb-office-scene__sub">
            {idle
              ? "الفريق في مقاعده — بانتظار موجزك"
              : "الفريق يعمل على مستندك الآن — كل شخص ومهمته"}
          </p>
        </div>
        <div>
          {/* وفي الخمول لا ساعة: عدّاد وقت بلا عمل يوهم بأن شيئاً يجري */}
          {idle ? (
            <span className="lb-office-scene__clock">
              <Coffee aria-hidden="true" />
              بانتظار الموجز
            </span>
          ) : (
            <ElapsedClock startedAt={startedAt} />
          )}
        </div>
      </div>

      {/* الغرفة: جدار بنافذة وإطار، وأرضية إيزومترية بمكاتبها */}
      <div className="lb-office-room">
        <div className="lb-room" aria-hidden="true">
          <div className="lb-room__wall">
            <span className="lb-room__window">
              <i />
              <i />
              <i />
            </span>
            <span className="lb-room__frame">
              <i />
              <i />
            </span>
          </div>
          <div className="lb-room__floor" />
        </div>

        <div className="lb-office-grid">
          {TEAM.map((worker) => (
            <Desk
              key={worker.key}
              worker={worker}
              phase={phaseOf(worker, activeStage, completed)}
            />
          ))}
        </div>
      </div>

      {/* فقاعة الكلام: ما يفعله المكتب الآن */}
      <div className="lb-office-bubble">
        {/* مربّع لا نقطة، وثابت لا نابض — فحالة «جارٍ» يقولها النصّ نفسه */}
        <span className="lb-office-bubble__mark" aria-hidden="true" />
        <p>{message}</p>
      </div>
    </div>
  );
}

/**
 * شريط الفريق بعد انتهاء العمل — من شارك فعلاً.
 *
 * الفائدة الحقيقية أنه **صادق**: يرى المحامي أن أداة الوكالات لم تُستعمل في
 * هذه المسودّة، فيعرف أن ما فيها من صلاحيات لم يُستند فيه إلى أرشيفه.
 */
export function TeamStrip({ stageKeys }: { stageKeys: string[] }) {
  const worked = new Set(
    stageKeys.map((stage) => STAGE_CHARACTER[stage]).filter(Boolean),
  );
  const participants = TEAM.filter((worker) => worked.has(worker.key));

  if (participants.length === 0) return null;

  return (
    <div className="lb-team-strip">
      <style>{STRIP_CSS}</style>
      <span className="lb-team-strip__label">من عمل على هذا المستند:</span>
      {participants.map((worker) => {
        const Icon = worker.icon;
        return (
          <span key={worker.key} className="lb-team-strip__item">
            <Icon aria-hidden="true" />
            {worker.name}
            <span className="lb-team-strip__role">({worker.role})</span>
          </span>
        );
      })}
    </div>
  );
}
