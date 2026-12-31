"use client";

/**
 * ⚠️ RETIRED FROM THE UI — kept only as the stage-map contract the server test
 * reads (`TestOfficeSceneContract` in tests/test_main.py). Nothing renders this
 * scene any more: the one office on the site is Muse's loop in `/office-3d`,
 * and the drafting studio shows `office-status.tsx` instead. Do not bring the
 * drawn room back as a second office.
 */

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
import { LawyerFigure } from "./lawyer-figure";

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

const STAGE_H = 560;
const DESIGN_W = 700;

type Seat = { x: number; y: number };
type Geo = { w: number; seats: Record<string, Seat>; desk: number; k: number };
const ORDER = ["library", "drafter", "inspector", "polisher", "sealer"];

/**
 * تخطيط الغرفة: صفّان وممرّ واسع بينهما، لا صفّاً واحداً ملتصقاً.
 *
 * ⚠️ الصفّ الخلفي ثلاثة مكاتب والأمامي مكتبان، فتُقرأ الغرفة **مساحةً** لها
 * عمق، ويبقى بين كل محطة وأخرى ممرّ يمشي فيه زميل. والمكاتب أوسع (١٥٠) على
 * غرفة أضيق (٧٠٠) حتى تكبر الشخصيات (١٢٠) ولا تصغر مع عرض الحاوية.
 */
const DESK_W = 160;
const PERSON_W = 74;
const PERSON_H = 136;

const ROWS: { key: string; x: number; y: number }[] = [
  { key: "library", x: 130, y: 336 },
  { key: "drafter", x: 350, y: 336 },
  { key: "inspector", x: 570, y: 336 },
  { key: "polisher", x: 240, y: 500 },
  { key: "sealer", x: 460, y: 500 },
];

function makeGeo(): Geo {
  const seats = Object.fromEntries(ROWS.map((row) => [row.key, { x: row.x, y: row.y }])) as Record<string, Seat>;
  return { w: DESIGN_W, seats, desk: DESK_W, k: DESIGN_W / 1000 };
}


/**
 * جولة الخمول: أين يتمشّى كل شخص حين لا عمل جارياً. أزاحات من المقعد.
 * مدة الدورة وتأخيرها مختلفان فلا يتحرّك الجميع معاً كأنهم راقصون.
 */
const WANDER: Record<
  string,
  { dx: number; dy: number; seconds: number; delay: number }
> = {
  library: { dx: 54, dy: -34, seconds: 21, delay: 0 },
  drafter: { dx: -46, dy: -12, seconds: 25, delay: 4 },
  inspector: { dx: 20, dy: -38, seconds: 19, delay: 8 },
  polisher: { dx: -56, dy: -20, seconds: 23, delay: 2 },
  sealer: { dx: 58, dy: -26, seconds: 27, delay: 6 },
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

/**
 * الغرفة: أرضية خشب دافئة وقواطع تفصلها إلى أقسام — أرشيف، قاعة الصياغة،
 * اجتماعات — ولكل قسم لافتته على الجدار. والأثاث كلّه دافئ لا أبيض بارد.
 */
function RoomArt({ geo }: { geo: Geo }) {
  const { w } = geo;
  const books = 9;
  return (
    <svg
      className="lb-room2__art"
      viewBox={`0 0 ${w} ${STAGE_H}`}
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <pattern id="lb-floor-grid" width="96" height="55.4" patternUnits="userSpaceOnUse">
          <path d="M0 27.7 L48 0 L96 27.7 L48 55.4 Z" fill="none" stroke="#8A6A3A" strokeOpacity="0.12" strokeWidth="1" />
        </pattern>
        <pattern id="lb-wood" width="128" height="36" patternUnits="userSpaceOnUse">
          <rect width="128" height="36" fill="#E9D9BF" />
          <line x1="0" y1="0.9" x2="128" y2="0.9" stroke="#CFB68D" strokeWidth="2" />
          <line x1="64" y1="0" x2="64" y2="36" stroke="#CFB68D" strokeWidth="1.6" />
          <line x1="0" y1="18.5" x2="64" y2="18.5" stroke="#CFB68D" strokeWidth="1.2" />
        </pattern>
      </defs>

      {/* الجدار الدافئ */}
      <rect x="0" y="0" width={w} height="128" fill="#F7EFE1" />
      <rect x="0" y="96" width={w} height="32" fill="#EFE1CB" />
      <rect x="0" y="94" width={w} height="2" fill="#DCC9AB" />
      <rect x="0" y="126" width={w} height="3" fill="#CBB28E" />
      <rect x="0" y="129" width={w} height="14" fill="#8A6A3A" opacity="0.08" />

      {/* نافذة — قسم الأرشيف */}
      <rect x="18" y="18" width="188" height="88" rx="3" fill="#FFFDF6" stroke="#DCC9AB" strokeWidth="3" />
      <line x1="81" y1="18" x2="81" y2="106" stroke="#E7D6B9" strokeWidth="2" />
      <line x1="144" y1="18" x2="144" y2="106" stroke="#E7D6B9" strokeWidth="2" />
      <rect x="22" y="22" width="56" height="80" fill="#FFF3D6" opacity="0.7" />

      {/* ساعة ولوح الأدلة — قسم الصياغة */}
      <circle cx="262" cy="60" r="19" fill="#FFFDF6" stroke="#DCC9AB" strokeWidth="2.5" />
      <path d="M262 60 L262 48 M262 60 L271 65" stroke="#3A2C1B" strokeWidth="2" strokeLinecap="round" />
      <rect x="300" y="18" width="150" height="88" rx="3" fill="#FFFDF6" stroke="#DCC9AB" strokeWidth="3" />
      <path d="M316 42 H390 M316 58 H432 M316 74 H406" stroke="#E7D6B9" strokeWidth="3" strokeLinecap="round" />
      <rect x="398" y="32" width="24" height="17" fill="#FDEBC8" stroke="#E0A93C" strokeWidth="1" />

      {/* رفوف الكتب — قسم الاجتماعات */}
      <rect x="484" y="12" width="196" height="104" rx="4" fill="#FFFDF6" stroke="#DCC9AB" strokeWidth="3" />
      <line x1="484" y1="64" x2="680" y2="64" stroke="#DCC9AB" strokeWidth="3" />
      {Array.from({ length: books }, (_, n) => (
        <rect key={`a${n}`} x={496 + n * 20} y={26 + (n % 3) * 3} width={12} height={32 - (n % 3) * 3} fill={n % 4 === 0 ? "#E0A93C" : "#E7D6B9"} stroke="#CDB695" strokeWidth="0.8" />
      ))}
      {Array.from({ length: books - 1 }, (_, n) => (
        <rect key={`b${n}`} x={500 + n * 20} y={74 + (n % 2) * 4} width={12} height={32 - (n % 2) * 4} fill={n % 3 === 1 ? "#FDEBC8" : "#F4EADA"} stroke="#CDB695" strokeWidth="0.8" />
      ))}

      {/* الأرضية الخشبية */}
      <rect x="0" y="140" width={w} height={STAGE_H - 140} fill="url(#lb-wood)" />
      <rect x="0" y="140" width={w} height={STAGE_H - 140} fill="url(#lb-floor-grid)" />
      <ellipse cx="350" cy="392" rx="316" ry="120" fill="#FFFDF6" opacity="0.28" />

      {/* قاطعان يفصلان الأقسام — جسم له وجهان */}
      {[228, 468].map((dx) => (
        <g key={`div-${dx}`}>
          <polygon points={`${dx},140 ${dx + 10},134 ${dx + 10},244 ${dx},250`} fill="#F3E7D3" stroke="#DCC9AB" strokeWidth="1" />
          <polygon points={`${dx},140 ${dx + 10},134 ${dx + 10},244 ${dx},250`} fill="#8A6A3A" opacity="0.06" />
          <polygon points={`${dx},140 ${dx + 10},134 ${dx + 10},244 ${dx},250`} fill="none" stroke="#D9C4A3" strokeWidth="1.5" />
          <rect x={dx} y="140" width="10" height="110" fill="#EBDAC0" opacity="0.85" />
          <rect x={dx} y="140" width="10" height="110" fill="none" stroke="#D9C4A3" strokeWidth="1.4" />
        </g>
      ))}

      {/* لافتات الأقسام */}
      {[
        { x: 114, label: "الأرشيف" },
        { x: 348, label: "قاعة الصياغة" },
        { x: 584, label: "الاجتماعات" },
      ].map((zone) => (
        <g key={zone.label}>
          <rect x={zone.x - 44} y="146" width="88" height="21" rx="10" fill="#FFFDF6" stroke="#DCC9AB" strokeWidth="1.2" />
          <text x={zone.x} y="161" textAnchor="middle" fontSize="11.5" fontWeight="700" fill="#7A5A2A" direction="rtl">{zone.label}</text>
        </g>
      ))}

      {/* ركن القهوة — قسم الاجتماعات */}
      <g>
        <ellipse cx="612" cy="238" rx="40" ry="12" fill="#8A6A3A" opacity="0.1" />
        <ellipse cx="612" cy="230" rx="40" ry="13" fill="#FFFDF6" stroke="#E2D3BC" strokeWidth="1.5" />
        <rect x="606" y="196" width="12" height="24" rx="3" fill="#F3E7D3" stroke="#E2D3BC" strokeWidth="1" />
        <ellipse cx="612" cy="194" rx="14" ry="5" fill="#FFFDF6" stroke="#E2D3BC" strokeWidth="1.2" />
        <ellipse cx="612" cy="193" rx="8" ry="3" fill="#8A6A3A" opacity="0.35" />
        <ellipse cx="576" cy="248" rx="14" ry="6" fill="#F7EDDD" stroke="#E2D3BC" strokeWidth="1.2" />
        <ellipse cx="648" cy="248" rx="14" ry="6" fill="#F7EDDD" stroke="#E2D3BC" strokeWidth="1.2" />
      </g>

      {/* طاولة الاجتماعات — أمام اليمين */}
      <g>
        <ellipse cx="616" cy="500" rx="66" ry="20" fill="#8A6A3A" opacity="0.12" />
        <ellipse cx="616" cy="488" rx="66" ry="21" fill="#FFFDF6" stroke="#E2D3BC" strokeWidth="1.5" />
        <ellipse cx="616" cy="488" rx="48" ry="14" fill="#F7EDDD" stroke="#EBDCC4" strokeWidth="1" />
        <rect x="590" y="472" width="24" height="15" rx="2" fill="#FFFDF6" stroke="#E2D3BC" strokeWidth="1" />
        <rect x="622" y="478" width="22" height="14" rx="2" fill="#FFFDF6" stroke="#E2D3BC" strokeWidth="1" />
        <ellipse cx="564" cy="472" rx="15" ry="6" fill="#F1E5D2" stroke="#E2D3BC" strokeWidth="1.2" />
        <ellipse cx="668" cy="472" rx="15" ry="6" fill="#F1E5D2" stroke="#E2D3BC" strokeWidth="1.2" />
        <ellipse cx="566" cy="516" rx="15" ry="6" fill="#F1E5D2" stroke="#E2D3BC" strokeWidth="1.2" />
        <ellipse cx="666" cy="516" rx="15" ry="6" fill="#F1E5D2" stroke="#E2D3BC" strokeWidth="1.2" />
      </g>

      {/* استقبال صغير — أمام اليسار */}
      <g>
        <ellipse cx="52" cy="500" rx="36" ry="12" fill="#8A6A3A" opacity="0.1" />
        <ellipse cx="52" cy="492" rx="36" ry="13" fill="#FFFDF6" stroke="#E2D3BC" strokeWidth="1.5" />
        <ellipse cx="52" cy="491" rx="12" ry="5" fill="#8A6A3A" opacity="0.25" />
        <ellipse cx="52" cy="491" rx="7" ry="3" fill="#FFFDF6" stroke="#DCC9AB" strokeWidth="1" />
      </g>

      {/* نبتتان */}
      <g>
        <rect x="12" y="300" width="28" height="30" rx="4" fill="#FFFDF6" stroke="#DCC9AB" strokeWidth="1.5" />
        <path d="M26 300 C12 282 16 264 26 254 C36 264 40 282 26 300 Z" fill="#C7D3C0" />
        <path d="M26 300 C42 287 51 280 55 268 C42 270 31 282 26 300 Z" fill="#DCE5D6" />
      </g>
      <g>
        <rect x="660" y="330" width="28" height="30" rx="4" fill="#FFFDF6" stroke="#DCC9AB" strokeWidth="1.5" />
        <path d="M674 330 C660 312 664 294 674 284 C684 294 688 312 674 330 Z" fill="#C7D3C0" />
        <path d="M674 330 C690 317 699 310 703 298 C690 300 679 312 674 330 Z" fill="#DCE5D6" />
      </g>
    </svg>
  );
}

/**
 * الأثاث — مكاتب وفواصل مرسومة إسقاطاً مائلًا (cabinet ٢:١)، لا مستطيلات مسطّحة.
 *
 * ⚠️ ولماذا أُعيد رسمها هنا؟
 * كانت المكاتب `<span>` مستطيلاً بحدّ ووجه أمامي: تُقرأ **ملصقات على الأرض**،
 * لا أجساماً واقفة عليها. والفرق بين «رسم مسطّح» و«مشهد ٢.٥D» كلّه في ثلاثة
 * أوجه: سطحٌ علوي، ووجهٌ أمامي، ووجهٌ جانبي — وظلٌّ يربط الجسم بالأرض.
 *
 * ⚠️ والفواصل هي ما جعل الغرفة **مكاتب** لا صفّاً: لكل محطة حدّها، وبينها ممرّ
 * يعبر منه زميل إلى زميل. وهي أعلى من سطح المكتب فتُرى من أمام الغرفة.
 */
function Furniture({ geo, phases }: { geo: Geo; phases: Record<string, Phase> }) {
  const { seats, desk } = geo;
  const DEPTH = Math.round(desk * 0.13);
  const HALF = DEPTH / 2;
  const DESK_H = 36;
  const PART_H = 66;
  const PART_W = 14;

  return (
    <svg
      className="lb-room2__furniture"
      viewBox={`0 0 ${geo.w} ${STAGE_H}`}
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id="lb-desk-top" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FFFDF8" />
          <stop offset="100%" stopColor="#FBF3E6" />
        </linearGradient>
        <filter id="lb-screen-glow" x="-60%" y="-60%" width="220%" height="220%">
          <feDropShadow dx="0" dy="0" stdDeviation="6" floodColor="#F5A524" floodOpacity="0.55" />
        </filter>
      </defs>

      {ORDER.map((key) => {
        const seat = seats[key];
        const cx = seat.x;
        const phase = phases[key];
        const active = phase === "working";
        const x = cx - desk / 2;
        const y = seat.y;
        const top = y - DESK_H;
        return (
          <g key={`desk-${key}`}>
            <ellipse cx={cx + HALF / 2} cy={y + 5} rx={desk * 0.58} ry={8} fill="#111111" opacity="0.1" />

            {/* الفاصل — جسم له ثلاثة أوجه */}
            <g>
              <polygon
                points={`${x - PART_W - 4},${y - PART_H} ${x - 4},${y - PART_H} ${x - 4 + DEPTH},${y - PART_H - HALF} ${x - PART_W - 4 + DEPTH},${y - PART_H - HALF}`}
                fill={active ? "#FBEBC8" : "#F7EDDD"}
                stroke="#E2D3BC"
                strokeWidth="1"
              />
              <polygon
                points={`${x - PART_W - 4},${y - PART_H} ${x - 4},${y - PART_H} ${x - 4},${y} ${x - PART_W - 4},${y}`}
                fill={active ? "#FFFBF1" : "#FBF4E8"}
                stroke="#E2D3BC"
                strokeWidth="1"
              />
              <polygon
                points={`${x - 4},${y - PART_H} ${x - 4 + DEPTH},${y - PART_H - HALF} ${x - 4 + DEPTH},${y - HALF} ${x - 4},${y}`}
                fill={active ? "#F2E0B6" : "#EBDCC4"}
                stroke="#DCCAB0"
                strokeWidth="1"
              />
            </g>

            {/* سطح المكتب — وجه علوي مائل */}
            <polygon
              points={`${x},${top} ${x + desk},${top} ${x + desk + DEPTH},${top - HALF} ${x + DEPTH},${top - HALF}`}
              fill="url(#lb-desk-top)"
              stroke="#CBB08A"
              strokeWidth="1.2"
            />
            <polygon
              points={`${x},${top} ${x + desk},${top} ${x + desk},${y} ${x},${y}`}
              fill="#F0E1CA"
              stroke="#CBB08A"
              strokeWidth="1.2"
            />
            <polygon
              points={`${x + desk},${top} ${x + desk + DEPTH},${top - HALF} ${x + desk + DEPTH},${y - HALF} ${x + desk},${y}`}
              fill="#E2CFB0"
              stroke="#C4A87E"
              strokeWidth="1"
            />

            {/* الشاشة على السطح */}
            <g transform={`translate(${x + desk * 0.62},${top - HALF - 2})`}>
              <polygon points="0,0 30,0 36,-4 6,-4" fill={active ? "#FBEBC8" : "#F1F2F2"} stroke="#D6D8DA" strokeWidth="1" />
              <rect x="0" y="0" width="30" height="19" rx="2" fill={active ? "#FDEBC8" : "#F4F4F3"} stroke={active ? "#F5A524" : "#D6D8DA"} strokeWidth="1.6" filter={active ? "url(#lb-screen-glow)" : undefined} />
              {active && (
                <g>
                  <rect x="5" y="5" width="18" height="2" rx="1" fill="#8A5A00" opacity="0.55">
                    <animate attributeName="width" values="6;20;12;20" dur="1.6s" repeatCount="indefinite" />
                  </rect>
                  <rect x="5" y="10" width="14" height="2" rx="1" fill="#8A5A00" opacity="0.4" />
                  <rect x="5" y="14" width="20" height="2" rx="1" fill="#8A5A00" opacity="0.3" />
                </g>
              )}
              {phase === "done" && (
                <path d="M8 9 l4 5 l9 -10" fill="none" stroke="#8A5A00" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
              )}
            </g>

            <polygon points={`${x + desk * 0.12},${top - 3} ${x + desk * 0.12 + 26},${top - 3} ${x + desk * 0.12 + 32},${top - 9} ${x + desk * 0.12 + 6},${top - 9}`} fill="#FCFCFB" stroke="#E5E7EB" strokeWidth="1" />
            <ellipse cx={x + desk * 0.42} cy={top - 4} rx="5" ry="2.6" fill="#FFFFFF" stroke="#C9CCD0" strokeWidth="1" />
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
  const seat = geo.seats[worker.key];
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
      style={{ left: seat.x - PERSON_W / 2, top: seat.y - PERSON_H }}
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
        <LawyerFigure id={worker.key} className="lb-person__figure" />
      </motion.span>
    </motion.div>
  );
}

/** لوحة الاسم: رابط إلى ملف الشخصية — ثابتة تحت المكتب فتسهل النقر عليها. */
function Plate({
  worker,
  phase,
  progress,
}: {
  worker: Worker;
  phase: Phase;
  progress: { done: number; total: number };
}) {
  const done = phase === "done";
  const percent = progress.total ? Math.round((progress.done / progress.total) * 100) : 0;
  return (
    <Link
      href={`/office/${worker.key}`}
      className={`lb-plate lb-plate--${phase}`}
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
  const a = geo.seats[from];
  const b = geo.seats[to];
  const lift = Math.min(a.y, b.y) - 150;
  return (
    <motion.span
      key={`${from}-${to}`}
      className="lb-handoff"
      initial={{ x: a.x - 11, y: a.y - PERSON_H + 24, opacity: 0, rotate: -8 }}
      animate={{
        x: [a.x - 11, (a.x + b.x) / 2 - 11, b.x - 11],
        y: [a.y - PERSON_H + 24, lift, b.y - PERSON_H + 24],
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
  border:1px solid #EFE3D2;border-radius:18px;
  background:#FCF9F3;color:var(--lb-os-ink);
  padding:16px 18px 18px;font-family:inherit;
}
.lb-office-scene__head{position:relative;z-index:3;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;padding-block-end:12px;border-block-end:1px solid var(--lb-os-line)}
.lb-office-scene__title{margin:0;font-size:1.02rem;font-weight:700;line-height:1.4;color:var(--lb-os-ink)}
.lb-office-scene__sub{margin:3px 0 0;font-size:.75rem;line-height:1.5;color:var(--lb-os-muted)}
.lb-office-scene__clock{display:inline-flex;align-items:center;gap:6px;flex:none;border:1px solid var(--lb-os-line);background:var(--lb-os-white);border-radius:999px;padding:6px 11px;font-size:.68rem;color:var(--lb-os-muted);font-variant-numeric:tabular-nums}
.lb-office-scene__clock svg{width:13px;height:13px;color:var(--lb-os-accent)}

.lb-room2{direction:ltr;position:relative;margin-block-start:12px;border:1px solid #E2D3BC;border-radius:14px;overflow-x:auto;overflow-y:hidden;background:#E9D9BF}
.lb-room2__frame{position:relative;margin-inline:auto;direction:ltr;overflow:hidden;border-radius:12px}
.lb-room2__stage{position:absolute;inset-block-start:0;inset-inline-start:0;transform-origin:top left;direction:ltr}
.lb-room2__art{position:absolute;inset:0;width:100%;height:100%;display:block}

.lb-room2__furniture{position:absolute;inset:0;width:100%;height:100%;display:block;z-index:3;pointer-events:none}
.lb-person{position:absolute;width:74px;z-index:2;pointer-events:none}
.lb-person__sprite{position:relative;display:block;width:74px;height:136px}
.lb-person__figure{display:block;width:74px;height:136px;filter:drop-shadow(0 3px 4px rgba(17,17,17,.14))}
.lb-person--waiting .lb-person__figure{opacity:.9}
.lb-person--done .lb-person__figure{opacity:.94}
.lb-person__note{position:absolute;inset-block-end:100%;inset-inline-start:50%;transform:translateX(-50%);margin-block-end:4px;display:inline-flex;align-items:center;gap:5px;white-space:nowrap;background:#FFF7E2;border:1px solid #EFD59A;color:var(--lb-os-accent);border-radius:999px;padding:3px 9px;font-size:11px;font-weight:700;z-index:4}
.lb-person__dots{display:inline-flex;gap:2px}
.lb-person__dots b{width:3px;height:3px;border-radius:50%;background:var(--lb-os-amber);animation:lbdot 1s infinite ease-in-out}
.lb-person__dots b:nth-child(2){animation-delay:.15s}
.lb-person__dots b:nth-child(3){animation-delay:.3s}
@keyframes lbdot{0%,100%{opacity:.25}50%{opacity:1}}














.lb-office-plates{position:relative;z-index:6;display:grid;grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:8px;margin-block-start:10px}
.lb-plate{position:relative;width:100%;min-width:0;display:flex;flex-direction:column;align-items:center;gap:3px;text-decoration:none;color:inherit;background:var(--lb-os-white);border:1px solid var(--lb-os-line);border-radius:10px;padding:7px 8px 8px;box-shadow:0 1px 2px rgba(17,17,17,.05);transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease;direction:rtl}
.lb-plate:hover,.lb-plate:focus-visible{transform:translateY(-2px);border-color:#D6D8DA;box-shadow:0 6px 14px rgba(17,17,17,.1)}
.lb-plate:focus-visible{outline:2px solid var(--lb-os-ink);outline-offset:3px}
.lb-plate__name{font-size:12.5px;font-weight:700;line-height:1.35;text-align:center;overflow-wrap:anywhere}
.lb-room2__frame--compact .lb-plate__role{display:none}
.lb-room2__frame--compact .lb-plate__name{font-size:12px}
.lb-plate__role{font-size:10.5px;line-height:1.35;color:var(--lb-os-muted);text-align:center;overflow-wrap:anywhere}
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
  const geo = makeGeo();
  useEffect(() => {
    const node = frameRef.current?.parentElement;
    if (!node) return;
    const measure = () => {
      const width = node.clientWidth;
      // الغرفة تتّسع بعرض الحاوية كاملاً بلا شريط تمرير أفقي — هذا ما يجعلها مفتوحة.
      setScale(Math.min(1.2, Math.max(0.3, width / DESIGN_W)));
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  // حالة كل محطة — تُحسب مرة واحدة وتُمرَّر للمشهد والأثاث معاً.
  const PHASES: Record<string, Phase> = Object.fromEntries(
    TEAM.map((worker) => [worker.key, phaseOf(worker, activeStage, completed)]),
  );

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
          className="lb-room2__frame"
          style={{ width: geo.w * scale, height: STAGE_H * scale }}
        >
          <div
            className="lb-room2__stage"
            style={{ width: geo.w, height: STAGE_H, transform: `scale(${scale})` }}
          >
            <RoomArt geo={geo} />
            <Furniture geo={geo} phases={PHASES} />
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
            {handoff && <Handoff key={handoff.id} from={handoff.from} to={handoff.to} geo={geo} />}
          </div>
        </div>
      </div>

      {/* لوحات الأسماء خارج الرسم — لا تصغر مع الغرفة، فتبقى مقروءة */}
      <div className="lb-office-plates">
        {TEAM.map((worker) => (
          <Plate
            key={`l-${worker.key}`}
            worker={worker}
            phase={phaseOf(worker, activeStage, completed)}
            progress={progressOf(worker, completed, activeStage)}
          />
        ))}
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
