"use client";

/**
 * مشهد «فريق المكتب» — غرفة واحدة مشتركة يتحرّك فيها الفريق ويعمل بمراحل الصياغة.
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
import { useEffect, useRef, useState } from "react";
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
   غرفة واحدة مشتركة — فضاء تصميم ثابت (١٠٠٠ × ٤٢٠) يُكبَّر ويُصغَّر كله معاً.
   كل الإحداثيات بالبكسل داخل هذا الفضاء، والاتجاه فيه LTR عن قصد حتى تبقى
   المواضع (مكتب أمين المكتبة عند اليمين … أبو الختم عند اليسار) كما تُقرأ
   العربية. أما النصوص فتبقى RTL داخل لوحات الأسماء.
   ========================================================================= */

const STAGE_H = 420;

/**
 * هندستان للغرفة نفسها: واسعة وضيّقة. الضيقة تُقرّب المكاتب بدل أن تُصغّر النصّ
 * حتى لا يصير اسم الموظف غير مقروء على الحاوية الضيّقة.
 */
type Geo = { w: number; seats: Record<string, number>; desk: number; plate: number; k: number };
const ORDER = ["library", "drafter", "inspector", "polisher", "sealer"];
function makeGeo(compact: boolean): Geo {
  const w = compact ? 650 : 1000;
  const gap = compact ? 124 : 182;
  const first = w - (compact ? 74 : 142);
  const seats = Object.fromEntries(ORDER.map((key, i) => [key, first - i * gap]));
  return { w, seats, desk: compact ? 112 : 144, plate: compact ? 118 : 156, k: w / 1000 };
}
const SEAT_Y = 186; // أعلى رأس الشخص وهو جالس


/**
 * جولة الخمول: أين يتمشّى كل شخص حين لا عمل جارياً. أزاحات من المقعد.
 * مدة الدورة وتأخيرها مختلفان فلا يتحرّك الجميع معاً كأنهم راقصون.
 */
const WANDER: Record<
  string,
  { dx: number; dy: number; seconds: number; delay: number }
> = {
  library: { dx: 78, dy: -44, seconds: 21, delay: 0 },
  drafter: { dx: -120, dy: -8, seconds: 25, delay: 4 },
  inspector: { dx: -24, dy: -46, seconds: 19, delay: 8 },
  polisher: { dx: -96, dy: -22, seconds: 23, delay: 2 },
  sealer: { dx: 84, dy: -40, seconds: 27, delay: 6 },
};

/** ما يظهر فوق الشخص وهو يعمل — يطابق دوره الفعلي. */
const WORKING_NOTE: Record<string, string> = {
  library: "يبحث في الأرشيف",
  drafter: "يكتب المسودّة",
  inspector: "يفحص الثغرات",
  polisher: "يصقل الصياغة",
  sealer: "يختم المستند",
};

/** نسبة ما أنجزه كل موظف من مراحله — من مفاتيح وصلت فعلاً لا من تخمين. */
function progressOf(worker: Worker, completed: Set<string>, activeStage: string) {
  const stages = CHARACTER_STAGES[worker.key] ?? [];
  const done = stages.filter((stage) => completed.has(stage)).length;
  return { done, total: stages.length, active: STAGE_CHARACTER[activeStage] === worker.key };
}

/** الأثاث الثابت للغرفة: جدار بنافذة ولوح ورفوف، وأرضية، وركن قهوة. */
function RoomArt({ geo }: { geo: Geo }) {
  const { w, k } = geo;
  const shelfW = 214 * k;
  const books = Math.max(5, Math.round(10 * k));
  return (
    <svg
      className="lb-room2__art"
      viewBox={`0 0 ${w} ${STAGE_H}`}
      aria-hidden="true"
      focusable="false"
    >
      <rect x="0" y="0" width={w} height="132" fill="#FAFAFA" />
      <rect x="0" y="130" width={w} height="3" fill="#E5E7EB" />
      <rect x="0" y="133" width={w} height="14" fill="#000" opacity="0.025" />

      {/* نافذة */}
      <rect x={40 * k + 12} y="22" width={150 * k + 40} height="82" rx="3" fill="#FFFFFF" stroke="#D6D8DA" strokeWidth="3" />
      <line x1={40 * k + 12 + (150 * k + 40) / 3} y1="22" x2={40 * k + 12 + (150 * k + 40) / 3} y2="104" stroke="#E5E7EB" strokeWidth="2" />
      <line x1={40 * k + 12 + ((150 * k + 40) * 2) / 3} y1="22" x2={40 * k + 12 + ((150 * k + 40) * 2) / 3} y2="104" stroke="#E5E7EB" strokeWidth="2" />
      <rect x={40 * k + 16} y="26" width={(150 * k + 40) / 3 - 6} height="74" fill="#FFF7E2" opacity="0.55" />

      {/* ساعة */}
      <circle cx={318 * k} cy="52" r="20" fill="#FFFFFF" stroke="#D6D8DA" strokeWidth="2.5" />
      <path d={`M${318 * k} 52 L${318 * k} 40 M${318 * k} 52 L${318 * k + 9} 57`} stroke="#111111" strokeWidth="2" strokeLinecap="round" />

      {/* لوح الأدلة */}
      <rect x={420 * k} y="20" width={170 * k} height="86" rx="3" fill="#FFFFFF" stroke="#D6D8DA" strokeWidth="3" />
      <path d={`M${420 * k + 16} 44 H${420 * k + 16 + 82 * k} M${420 * k + 16} 60 H${420 * k + 150 * k} M${420 * k + 16} 76 H${420 * k + 120 * k}`} stroke="#E5E7EB" strokeWidth="3" strokeLinecap="round" />
      <rect x={420 * k + 126 * k} y="36" width="24" height="18" fill="#FDEBC8" stroke="#F5A524" strokeWidth="1" />

      {/* رفوف الكتب — ركن أمين المكتبة */}
      <rect x={w - shelfW - 26} y="14" width={shelfW} height="104" rx="4" fill="#FFFFFF" stroke="#D6D8DA" strokeWidth="3" />
      <line x1={w - shelfW - 26} y1="66" x2={w - 26} y2="66" stroke="#D6D8DA" strokeWidth="3" />
      {Array.from({ length: books }, (_, n) => (
        <rect key={`a${n}`} x={w - shelfW - 14 + n * ((shelfW - 24) / books)} y={28 + (n % 3) * 3} width={Math.max(8, (shelfW - 24) / books - 6)} height={34 - (n % 3) * 3} fill={n % 4 === 0 ? "#F5A524" : "#E5E7EB"} stroke="#C9CCD0" strokeWidth="0.8" />
      ))}
      {Array.from({ length: books - 1 }, (_, n) => (
        <rect key={`b${n}`} x={w - shelfW - 10 + n * ((shelfW - 24) / (books - 1))} y={78 + (n % 2) * 4} width={Math.max(8, (shelfW - 24) / (books - 1) - 6)} height={34 - (n % 2) * 4} fill={n % 3 === 1 ? "#FDEBC8" : "#F4F4F3"} stroke="#C9CCD0" strokeWidth="0.8" />
      ))}

      {/* أرضية */}
      <defs>
        <pattern id="lb-floor-grid" width="96" height="55.4" patternUnits="userSpaceOnUse">
          <path d="M0 27.7 L48 0 L96 27.7 L48 55.4 Z" fill="none" stroke="#111111" strokeOpacity="0.055" strokeWidth="1" />
        </pattern>
      </defs>
      <rect x="0" y="147" width={w} height={STAGE_H - 147} fill="#F4F4F3" />
      <rect x="0" y="147" width={w} height={STAGE_H - 147} fill="url(#lb-floor-grid)" />
      <ellipse cx={w / 2} cy="318" rx={w * 0.43} ry="60" fill="#FFFFFF" opacity="0.55" />

      {/* ركن القهوة */}
      <rect x={w * 0.56} y="164" width="64" height="30" rx="3" fill="#FFFFFF" stroke="#E5E7EB" strokeWidth="1.5" />
      <rect x={w * 0.56 + 12} y="152" width="14" height="14" rx="2" fill="#E5E7EB" />
      <ellipse cx={w * 0.56 + 44} cy="166" rx="6" ry="2.4" fill="#B9BCC0" />

      {/* نبتة */}
      <rect x="14" y="170" width="26" height="30" rx="4" fill="#FFFFFF" stroke="#D6D8DA" strokeWidth="1.5" />
      <path d="M27 170 C14 150 18 134 27 126 C36 134 40 150 27 170 Z" fill="#C9CCD0" />
      <path d="M27 170 C42 156 52 150 56 140 C44 142 32 152 27 170 Z" fill="#E5E7EB" />
    </svg>
  );
}

/**
 * الفواصل — جدران خفيفة بين المحطّات، مرسومة إسقاطاً ٢:١ مثل أرضية الغرفة.
 *
 * ⚠️ ولماذا الفواصل؟
 * لأن الغرفة كانت **صفّاً مفتوحاً**: خمسة مكاتب على خطٍّ واحد بلا ما يفصل بينها،
 * فتُقرأ كشريط أيقونات لا كمكتب. والفواصل هي ما يجعل المكان «مكاتب» لا «صفّاً»:
 * لكل محطة حدّها، وبينها ممرّ يعبر منه زميل إلى زميل.
 *
 * ⚠️ ولها **وجهان وسماكة** لا مستطيل واحد: الوجه الأمامي والجانبي والسطح العلوي.
 * والمستطيل المسطّح كان سيبدو ملصقاً على الأرض لا واقفاً عليها — وهو الفرق كلّه
 * بين رسمٍ مسطّح ومشهدٍ ٢.٥D.
 */
function Partitions({ geo, activeKey }: { geo: Geo; activeKey: string }) {
  const { seats, desk } = geo;
  const H = 86;      // ارتفاع الفاصل — يعلو سطح المكتب فيُرى من أمام الغرفة
  const W = 13;      // سماكة الوجه الأمامي
  const DX = 11;     // العمق في الإسقاط
  const DY = 6;      // ميل السطح (نصف العمق، ٢:١)
  return (
    <svg
      className="lb-room2__partitions"
      viewBox={`0 0 ${geo.w} ${STAGE_H}`}
      aria-hidden="true"
      focusable="false"
    >
      {ORDER.map((key) => {
        const x = seats[key] - desk / 2 - W - 5;
        const y = 298;                       // خطّ الأرض عند مقدّمة المكتب
        const active = key === activeKey;
        return (
          <g key={`part-${key}`}>
            {/* ظلّ الفاصل على الأرض */}
            <ellipse cx={x + W / 2 + DX / 2} cy={y + 3} rx={16} ry={4} fill="#111111" opacity="0.05" />
            {/* الوجه الأمامي */}
            <polygon
              points={`${x},${y - H} ${x + W},${y - H + DY} ${x + W},${y} ${x},${y - DY}`}
              fill={active ? "#FFFBF1" : "#FFFFFF"}
              stroke="#E1E3E5"
              strokeWidth="1"
            />
            {/* السطح العلوي */}
            <polygon
              points={`${x},${y - H} ${x + W},${y - H + DY} ${x + W + DX},${y - H + DY - 4} ${x + DX},${y - H - 4}`}
              fill={active ? "#FBEBC8" : "#F6F6F5"}
              stroke="#E1E3E5"
              strokeWidth="1"
            />
            {/* الوجه الجانبي */}
            <polygon
              points={`${x + W},${y - H + DY} ${x + W + DX},${y - H + DY - 4} ${x + W + DX},${y - 4} ${x + W},${y}`}
              fill={active ? "#F4E3BC" : "#E9EAEB"}
              stroke="#DDDFE1"
              strokeWidth="1"
            />
            {/* شريط تثبيت عند القاعدة */}
            <line x1={x} y1={y - DY} x2={x + W} y2={y} stroke="#D6D8DA" strokeWidth="1.2" />
          </g>
        );
      })}
    </svg>
  );
}

/** شخص واحد: وجهه الحقيقي ومنكباه. يتمشّى في الخمول، ويجلس ويكتب وهو يعمل. */
function Person({
  worker,
  phase,
  idle,
  reduceMotion,
  geo,
}: {
  geo: Geo;
  worker: Worker;
  phase: Phase;
  idle: boolean;
  reduceMotion: boolean;
}) {
  const seatX = geo.seats[worker.key];
  const wander = WANDER[worker.key];
  const working = phase === "working";
  const roaming = idle && !reduceMotion;

  const path = roaming
    ? {
        x: [0, wander.dx * Math.max(0.7, geo.k), wander.dx * Math.max(0.7, geo.k), 0, 0],
        y: [0, wander.dy, wander.dy, 0, 0],
      }
    : { x: 0, y: 0 };

  return (
    <motion.div
      className={`lb-person lb-person--${phase}`}
      style={{ left: seatX - 24, top: SEAT_Y }}
      animate={path}
      transition={
        roaming
          ? {
              duration: wander.seconds,
              delay: wander.delay,
              times: [0, 0.12, 0.34, 0.46, 1],
              ease: "easeInOut",
              repeat: Infinity,
            }
          : { duration: 0.5, ease: "easeOut" }
      }
    >
      {working && (
        <motion.span
          className="lb-person__note"
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
        >
          {WORKING_NOTE[worker.key]}
          <i className="lb-person__dots" aria-hidden="true">
            <b />
            <b />
            <b />
          </i>
        </motion.span>
      )}
      <motion.span
        className="lb-person__sprite"
        animate={
          working && !reduceMotion
            ? { y: [0, -3, 0, -2, 0] }
            : roaming
              ? { y: [0, -1.5, 0] }
              : { y: 0 }
        }
        transition={
          working && !reduceMotion
            ? { duration: 0.9, ease: "easeInOut", repeat: Infinity }
            : roaming
              ? { duration: 1.4, ease: "easeInOut", repeat: Infinity }
              : { duration: 0 }
        }
      >
        <span className="lb-person__head">
          <img src={`/agents/${worker.key}.jpg`} alt="" loading="lazy" />
        </span>
        <span className="lb-person__body" />
      </motion.span>
    </motion.div>
  );
}

/** مكتب وشاشة وأوراق — يُرسم فوق الشخص فيبدو جالساً خلفه. */
function DeskPiece({ worker, phase, geo }: { worker: Worker; phase: Phase; geo: Geo }) {
  const seatX = geo.seats[worker.key];
  const working = phase === "working";
  const done = phase === "done";
  return (
    <span className={`lb-desk2 lb-desk2--${phase}`} style={{ left: seatX - geo.desk / 2, width: geo.desk }} aria-hidden="true">
      <span className="lb-desk2__shadow" />
      <span className="lb-desk2__top" />
      <span className="lb-desk2__front" />
      <span className="lb-desk2__side" />
      <span className="lb-desk2__screen">
        {working && <i className="lb-desk2__lines" />}
        {done && <Check />}
      </span>
      <span className="lb-desk2__paper" />
      <span className="lb-desk2__cup" />
    </span>
  );
}

/** لوحة الاسم: رابط إلى ملف الشخصية — ثابتة تحت المكتب فتسهل النقر عليها. */
function Plate({
  worker,
  phase,
  progress,
  geo,
}: {
  geo: Geo;
  worker: Worker;
  phase: Phase;
  progress: { done: number; total: number };
}) {
  const seatX = geo.seats[worker.key];
  const done = phase === "done";
  const percent = progress.total ? Math.round((progress.done / progress.total) * 100) : 0;
  return (
    <Link
      href={`/office/${worker.key}`}
      className={`lb-plate lb-plate--${phase}`}
      style={{ left: seatX - geo.plate / 2, width: geo.plate }}
      aria-label={`${worker.name} — ${worker.role} — ${STATE_LABEL[phase]}`}
    >
      <span className="lb-plate__name">{worker.name}</span>
      <span className="lb-plate__role">{worker.role}</span>
      <span className="lb-plate__chip">
        {done ? <Check aria-hidden="true" /> : <i className="lb-plate__dot" aria-hidden="true" />}
        {STATE_LABEL[phase]}
      </span>
      <span className="lb-plate__bar" aria-hidden="true">
        <i style={{ width: `${percent}%` }} />
      </span>
    </Link>
  );
}

/** ورقة تنتقل من يد إلى يد حين تنتقل المرحلة — لا تظهر إلا عند انتقال حقيقي. */
function Handoff({ from, to, geo }: { from: string; to: string; geo: Geo }) {
  const SEAT_X = geo.seats;
  return (
    <motion.span
      key={`${from}-${to}`}
      className="lb-handoff"
      initial={{ x: SEAT_X[from] - 10, y: SEAT_Y + 52, opacity: 0, rotate: -8 }}
      animate={{
        x: [SEAT_X[from] - 10, (SEAT_X[from] + SEAT_X[to]) / 2 - 10, SEAT_X[to] - 10],
        y: [SEAT_Y + 52, SEAT_Y + 16, SEAT_Y + 52],
        opacity: [0, 1, 0],
        rotate: [-8, 6, -4],
      }}
      transition={{ duration: 1.3, ease: "easeInOut" }}
      aria-hidden="true"
    >
      <FileText />
    </motion.span>
  );
}

/* ============================================================================
   الأنماط — داخل المكوّن لا في ملف عام (كما كان). هوية LIGHT نفسها.
   ========================================================================= */

const SCENE_CSS = `
.lb-office-scene{
  --lb-os-floor:#F4F4F3;--lb-os-wall:#FAFAFA;--lb-os-white:#FFFFFF;
  --lb-os-line:#E5E7EB;--lb-os-ink:#111111;--lb-os-muted:#5B616B;
  --lb-os-accent:#8A5A00;--lb-os-amber:#F5A524;
  position:relative;overflow:hidden;
  border:1px solid var(--lb-os-line);border-radius:18px;
  background:var(--lb-os-wall);color:var(--lb-os-ink);
  padding:16px 18px 18px;font-family:inherit;
}
.lb-office-scene__head{position:relative;z-index:3;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;padding-block-end:12px;border-block-end:1px solid var(--lb-os-line)}
.lb-office-scene__title{margin:0;font-size:1.02rem;font-weight:700;line-height:1.4;color:var(--lb-os-ink)}
.lb-office-scene__sub{margin:3px 0 0;font-size:.75rem;line-height:1.5;color:var(--lb-os-muted)}
.lb-office-scene__clock{display:inline-flex;align-items:center;gap:6px;flex:none;border:1px solid var(--lb-os-line);background:var(--lb-os-white);border-radius:999px;padding:6px 11px;font-size:.68rem;color:var(--lb-os-muted);font-variant-numeric:tabular-nums}
.lb-office-scene__clock svg{width:13px;height:13px;color:var(--lb-os-accent)}

.lb-room2{direction:ltr;position:relative;margin-block-start:12px;border:1px solid var(--lb-os-line);border-radius:14px;overflow-x:auto;overflow-y:hidden;background:var(--lb-os-floor)}
.lb-room2__frame{position:relative;margin-inline:auto;direction:ltr}
.lb-room2__stage{position:absolute;inset-block-start:0;inset-inline-start:0;transform-origin:top left;direction:ltr}
.lb-room2__art{position:absolute;inset:0;width:100%;height:100%;display:block}

.lb-room2__partitions{position:absolute;inset:0;width:100%;height:100%;display:block;z-index:3;pointer-events:none}
.lb-person{position:absolute;width:48px;z-index:2;pointer-events:none}
.lb-person__sprite{position:relative;display:block;width:48px;height:76px}
.lb-person__head{position:absolute;inset-block-start:0;inset-inline-start:4px;width:40px;height:40px;border-radius:50%;overflow:hidden;border:2px solid var(--lb-os-white);box-shadow:0 0 0 1px var(--lb-os-line);background:var(--lb-os-floor);z-index:2}
.lb-person__head img{display:block;width:100%;height:100%;object-fit:cover;object-position:50% 18%}
.lb-person__body{position:absolute;inset-block-start:36px;inset-inline-start:0;width:48px;height:40px;border-radius:20px 20px 4px 4px;background:var(--lb-os-ink);opacity:.94}
.lb-person--done .lb-person__body{background:#3A3A3A}
.lb-person__note{position:absolute;inset-block-end:100%;inset-inline-start:50%;transform:translateX(-50%);margin-block-end:4px;display:inline-flex;align-items:center;gap:5px;white-space:nowrap;background:#FFF7E2;border:1px solid #EFD59A;color:var(--lb-os-accent);border-radius:999px;padding:3px 9px;font-size:11px;font-weight:700;z-index:4}
.lb-person__dots{display:inline-flex;gap:2px}
.lb-person__dots b{width:3px;height:3px;border-radius:50%;background:var(--lb-os-amber);animation:lbdot 1s infinite ease-in-out}
.lb-person__dots b:nth-child(2){animation-delay:.15s}
.lb-person__dots b:nth-child(3){animation-delay:.3s}
@keyframes lbdot{0%,100%{opacity:.25}50%{opacity:1}}

.lb-desk2{position:absolute;inset-block-start:238px;width:144px;height:66px;z-index:4;pointer-events:none}
.lb-desk2__top{position:absolute;inset-inline:0;inset-block-start:0;height:30px;border-radius:6px;background:var(--lb-os-white);border:1px solid var(--lb-os-line);box-shadow:0 1px 0 #D6D8DA}
.lb-desk2__front{position:absolute;inset-inline:6px;inset-block-start:30px;height:36px;background:#EEEFEF;border:1px solid var(--lb-os-line);border-block-start:0;border-radius:0 0 6px 6px}
.lb-desk2__screen{position:absolute;inset-block-start:-26px;inset-inline-end:14px;width:40px;height:30px;border-radius:3px;background:#F4F4F3;border:2px solid #D6D8DA;display:flex;align-items:center;justify-content:center;color:var(--lb-os-accent)}
.lb-desk2__screen svg{width:15px;height:15px}
.lb-desk2--working .lb-desk2__screen{background:#FDEBC8;border-color:var(--lb-os-amber);box-shadow:0 0 18px rgba(245,165,36,.45)}
.lb-desk2__lines{display:block;width:22px;height:2px;background:var(--lb-os-accent);opacity:.55;box-shadow:0 5px 0 var(--lb-os-accent),0 10px 0 rgba(138,90,0,.35);animation:lbtype 1.2s infinite steps(4)}
@keyframes lbtype{0%{width:6px}100%{width:24px}}
.lb-desk2__paper{position:absolute;inset-block-start:7px;inset-inline-start:18px;width:30px;height:16px;background:#FAFAFA;border:1px solid var(--lb-os-line);transform:skewX(-20deg)}
.lb-desk2__side{position:absolute;inset-inline-end:-10px;inset-block-start:4px;width:12px;height:62px;background:#E3E5E6;border:1px solid var(--lb-os-line);border-inline-start:0;clip-path:polygon(0 0,100% 12%,100% 100%,0 88%)}
.lb-desk2__shadow{position:absolute;inset-inline:-8px;inset-block-start:58px;height:14px;border-radius:50%;background:rgba(17,17,17,.07);filter:blur(3px)}
.lb-desk2__cup{position:absolute;inset-block-start:10px;inset-inline-start:62px;width:10px;height:9px;border-radius:0 0 5px 5px;background:var(--lb-os-white);border:1px solid #C9CCD0}

.lb-plate{position:absolute;inset-block-start:312px;width:156px;z-index:6;display:flex;flex-direction:column;align-items:center;gap:3px;text-decoration:none;color:inherit;background:var(--lb-os-white);border:1px solid var(--lb-os-line);border-radius:10px;padding:7px 8px 8px;box-shadow:0 1px 2px rgba(17,17,17,.05);transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease;direction:rtl}
.lb-plate:hover,.lb-plate:focus-visible{transform:translateY(-2px);border-color:#D6D8DA;box-shadow:0 6px 14px rgba(17,17,17,.1)}
.lb-plate:focus-visible{outline:2px solid var(--lb-os-ink);outline-offset:3px}
.lb-plate__name{font-size:13px;font-weight:700;line-height:1.3;white-space:nowrap}
.lb-room2__frame--compact .lb-plate__role{display:none}
.lb-room2__frame--compact .lb-plate__name{font-size:12px}
.lb-plate__role{font-size:10.5px;line-height:1.3;color:var(--lb-os-muted);white-space:nowrap}
.lb-plate__chip{display:inline-flex;align-items:center;gap:4px;font-size:10.5px;font-weight:600;line-height:1;border:1px solid var(--lb-os-line);border-radius:999px;padding:4px 8px;background:var(--lb-os-white);color:var(--lb-os-muted);white-space:nowrap}
.lb-plate__chip svg{width:11px;height:11px}
.lb-plate__dot{width:5px;height:5px;border-radius:50%;background:var(--lb-os-muted)}
.lb-plate--working{border-color:#EFD59A}
.lb-plate--working .lb-plate__chip{background:#FFF7E2;border-color:#EFD59A;color:var(--lb-os-accent)}
.lb-plate--working .lb-plate__dot{background:var(--lb-os-amber)}
.lb-plate--done .lb-plate__chip{color:var(--lb-os-accent);border-color:#E3D6BE}
.lb-plate__bar{display:block;width:100%;height:3px;border-radius:3px;background:var(--lb-os-line);overflow:hidden;margin-block-start:2px}
.lb-plate__bar i{display:block;height:100%;background:var(--lb-os-amber);transition:width .5s ease;margin-inline-start:auto}

.lb-handoff{position:absolute;inset-block-start:0;inset-inline-start:0;width:22px;height:22px;z-index:7;color:var(--lb-os-accent);background:var(--lb-os-white);border:1px solid #EFD59A;border-radius:5px;display:flex;align-items:center;justify-content:center;pointer-events:none}
.lb-handoff svg{width:13px;height:13px}

.lb-office-bubble{position:relative;z-index:2;display:flex;align-items:flex-start;gap:10px;margin-block-start:10px;border:1px solid var(--lb-os-line);border-radius:12px;background:var(--lb-os-white);padding:11px 13px}
.lb-office-bubble__mark{width:7px;height:7px;flex:none;margin-block-start:6px;background:var(--lb-os-accent)}
.lb-office-bubble p{margin:0;font-size:.8rem;line-height:1.75;color:var(--lb-os-ink)}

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
 * المشهد الكامل — غرفة واحدة يتحرّك فيها الفريق، أثناء الصياغة وفي الانتظار.
 *
 * - الخمول: الفريق في غرفة واحدة، ويتمشّى كلٌّ في ركنه (أرشيف، قهوة، لوح، نافذة).
 * - الصياغة: من تصل مرحلته يجلس ويعمل بشاشة مضيئة وعبارة تخصّ دوره، وتنتقل
 *   ورقة من الذي انتهى إلى الذي يبدأ، ويظهر شريط إنجاز لكل شخص من مراحله الفعلية.
 *
 * @param activeStage   مفتاح المرحلة الجارية الآن (من الخادم)
 * @param completedKeys كل مفاتيح المراحل التي انتهت
 * @param message       نصّ المرحلة كما وصل من الخادم
 * @param startedAt     وقت بدء الطلب (Date.now)
 */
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
  const reduceMotion = useReducedMotion() ?? false;

  // مقياس الغرفة: تتّسع مع الحاوية، ولا تصغر عن حدّ يبقى فيه النصّ مقروءاً.
  const frameRef = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(1);
  const [compact, setCompact] = useState(false);
  const geo = makeGeo(compact);
  useEffect(() => {
    const node = frameRef.current?.parentElement;
    if (!node) return;
    const measure = () => {
      const width = node.clientWidth;
      const narrow = width < 900;
      setCompact(narrow);
      const design = narrow ? 650 : 1000;
      setScale(Math.min(1.25, Math.max(0.62, width / design)));
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  // انتقال المرحلة من شخص إلى آخر → ورقة تعبر الغرفة.
  const activeCharacter = STAGE_CHARACTER[activeStage] ?? "";
  const previous = useRef("");
  const [handoff, setHandoff] = useState<{ from: string; to: string; id: number } | null>(null);
  useEffect(() => {
    if (!activeCharacter) return;
    if (previous.current && previous.current !== activeCharacter && !reduceMotion) {
      setHandoff({ from: previous.current, to: activeCharacter, id: Date.now() });
      const timer = setTimeout(() => setHandoff(null), 1400);
      previous.current = activeCharacter;
      return () => clearTimeout(timer);
    }
    previous.current = activeCharacter;
  }, [activeCharacter, reduceMotion]);

  return (
    <div className="lb-office-scene">
      <style>{SCENE_CSS}</style>

      {/* ترويسة المكتب */}
      <div className="lb-office-scene__head">
        <div>
          <h3 className="lb-office-scene__title">مكتب العقل القانوني</h3>
          <p className="lb-office-scene__sub">
            {idle
              ? "الفريق في مكتبه — بانتظار موجزك"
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

      {/* غرفة واحدة مشتركة */}
      <div className="lb-room2">
        <div
          ref={frameRef}
          className={`lb-room2__frame${compact ? " lb-room2__frame--compact" : ""}`}
          style={{ width: geo.w * scale, height: STAGE_H * scale }}
        >
          <div
            className="lb-room2__stage"
            style={{ width: geo.w, height: STAGE_H, transform: `scale(${scale})` }}
          >
            <RoomArt geo={geo} />
            <Partitions geo={geo} activeKey={STAGE_CHARACTER[activeStage] ?? ""} />
            {TEAM.map((worker) => (
              <Person
                key={`p-${worker.key}`}
                worker={worker}
                phase={phaseOf(worker, activeStage, completed)}
                idle={idle}
                reduceMotion={reduceMotion}
                geo={geo}
              />
            ))}
            {TEAM.map((worker) => (
              <DeskPiece
                key={`d-${worker.key}`}
                worker={worker}
                phase={phaseOf(worker, activeStage, completed)}
                geo={geo}
              />
            ))}
            {TEAM.map((worker) => (
              <Plate
                key={`l-${worker.key}`}
                worker={worker}
                phase={phaseOf(worker, activeStage, completed)}
                progress={progressOf(worker, completed, activeStage)}
                geo={geo}
              />
            ))}
            {handoff && <Handoff key={handoff.id} from={handoff.from} to={handoff.to} geo={geo} />}
          </div>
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
