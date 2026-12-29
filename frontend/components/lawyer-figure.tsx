"use client";

/**
 * شخصيات المكتب — محامون مرسومون بالكامل: رأس ووجه وبدلة وقميص وكرافة وحذاء.
 * ============================================================================
 * كانت الشخصيات صورة وجهٍ مقصوصة فوق كتلة سوداء. صار الرسم كاملاً بلا صور،
 * فلا شيء يعتمد على ملف صورة ولا على تحميل خارجي.
 *
 * ⚠️ الرسم لا يحمل حالة: الحالة تأتي من `office-scene` وحدها (مفاتيح المراحل
 * الحقيقية من الخادم). هذا الملف شكلٌ فقط، ويُعاد استخدامه في أي سطح آخر.
 */

type Kind = "m_old" | "m_short" | "m_beard" | "f_long" | "f_short";

export type LawyerLook = {
  skin: string;
  hair: string;
  kind: Kind;
  suit: string;
  suitDark: string;
  tie: string;
  beard?: boolean;
  glasses?: boolean;
};

/** ملامح كل شخصية — ثابتة بالمعرّف حتى لا تتغيّر ملامح أحد بين تحديث وآخر. */
const LOOKS: Record<string, LawyerLook> = {
  library: {
    skin: "#EFC49B", hair: "#BEB8AD", kind: "m_old",
    suit: "#22303F", suitDark: "#182430", tie: "#7A1F2B", glasses: true,
  },
  drafter: {
    skin: "#F3D0AE", hair: "#3A2A22", kind: "f_long",
    suit: "#2A2A2C", suitDark: "#1C1C1E", tie: "#2F6B6B",
  },
  inspector: {
    skin: "#D9A272", hair: "#241F1B", kind: "m_beard",
    suit: "#4A3A2A", suitDark: "#35281C", tie: "#C08A2E", beard: true,
  },
  polisher: {
    skin: "#E7B98C", hair: "#1C1C1C", kind: "m_short",
    suit: "#1B1B1D", suitDark: "#111113", tie: "#2B3A55",
  },
  sealer: {
    skin: "#E3B78F", hair: "#DAD6CD", kind: "m_old",
    suit: "#22303F", suitDark: "#182430", tie: "#8A5A00", beard: true,
  },
  contract_counsel: {
    skin: "#E6BA92", hair: "#2A2622", kind: "m_short",
    suit: "#1E2A2E", suitDark: "#151F22", tie: "#7A1F2B", glasses: true,
  },
  litigation_strategist: {
    skin: "#D7A276", hair: "#6E655C", kind: "m_beard",
    suit: "#2B2F38", suitDark: "#1F232A", tie: "#2F4A3E", beard: true,
  },
  mail_courier: {
    skin: "#F0C69E", hair: "#1A1A1A", kind: "m_short",
    suit: "#233A55", suitDark: "#182A3E", tie: "#B03A2E",
  },
  corporate_records_officer: {
    skin: "#EFC9A6", hair: "#3B2A1F", kind: "f_short",
    suit: "#33363B", suitDark: "#25282C", tie: "#6E5A3A",
  },
  deadline_controller: {
    skin: "#DCA87C", hair: "#241C17", kind: "m_beard",
    suit: "#2A2C33", suitDark: "#1D1F24", tie: "#C2661F", beard: true,
  },
};

function HairBack({ look }: { look: LawyerLook }) {
  if (look.kind === "f_short") {
    return (
      <path
        d="M14.8 22 q0 -15 13.2 -15 q13.2 0 13.2 15 q0 6 -1.6 10 q-1 -6 -1.6 -10 q-10 3 -20 0 q-0.6 4 -1.6 10 q-1.6 -4 -1.6 -10 z"
        fill={look.hair}
      />
    );
  }
  if (look.kind !== "f_long") return null;
  return (
    <path
      d="M14.6 24 q0 -16 13.4 -16 q13.4 0 13.4 16 q0 14 -3 20 q-2 -8 -2 -14 q-8 4 -16.8 0 q0 6 -2 14 q-3 -6 -3 -20 z"
      fill={look.hair}
    />
  );
}

function HairFront({ look }: { look: LawyerLook }) {
  if (look.kind === "f_short") {
    return (
      <path
        d="M15.2 19.6 q0.6 -13 12.8 -13 q12.2 0 12.8 13 q-3 -7 -7.6 -9 q-1 3 -5.2 3 q-4.2 0 -5.2 -3 q-4.6 2 -7.6 9 z"
        fill={look.hair}
      />
    );
  }
  if (look.kind === "f_long") {
    return (
      <path
        d="M15.4 20 q0.4 -13.4 12.6 -13.4 q12.2 0 12.6 13.4 q-2.6 -7.4 -5.6 -9 q-2.6 2.4 -7 2.4 q-4.4 0 -7 -2.4 q-3 1.6 -5.6 9 z"
        fill={look.hair}
      />
    );
  }
  if (look.kind === "m_old") {
    return (
      <g fill={look.hair}>
        <path d="M15.6 20 q0.4 -13 12.4 -13 q12 0 12.4 13 q-2 -6.6 -4.4 -8.4 q-3.4 1.8 -8 1.8 q-4.6 0 -8 -1.8 q-2.4 1.8 -4.4 8.4 z" />
        <path d="M15.6 20 q1 -4 2.4 -6 q-0.6 3 -0.4 6 z" />
        <path d="M40.4 20 q-1 -4 -2.4 -6 q0.6 3 0.4 6 z" />
      </g>
    );
  }
  if (look.kind === "m_beard") {
    return (
      <path
        d="M15.4 19 q0.6 -13 12.6 -13 q12 0 12.6 13 q-2.4 -7 -5 -8.6 q-3 2 -7.6 2 q-4.6 0 -7.6 -2 q-2.6 1.6 -5 8.6 z"
        fill={look.hair}
      />
    );
  }
  return (
    <path
      d="M15.6 19.4 q0.6 -13 12.4 -13 q11.8 0 12.4 13 q-2.4 -6.4 -5 -8 q-3.2 2.6 -7.4 2.6 q-4.2 0 -7.4 -2.6 q-2.6 1.6 -5 8 z"
      fill={look.hair}
    />
  );
}

function FigureArt({ look }: { look: LawyerLook }) {
  return (
    <>
      <ellipse cx="28" cy="97" rx="14" ry="3" fill="#111111" opacity="0.1" />

      {/* الساقان والحذاء */}
      <path d="M18 60 h9 v30 h-9 z" fill={look.suitDark} />
      <path d="M29 60 h9 v30 h-9 z" fill={look.suitDark} />
      <path d="M18 60 h9 v30 h-3 v-30 z" fill="#FFFFFF" opacity="0.05" />
      <path d="M16.6 89 h10.4 v3.6 q0 3.4 -3.4 3.4 h-6 q-2 0 -2 -2.2 z" fill="#22211F" />
      <path d="M29 89 h10.4 v4.8 q0 2.2 -2 2.2 h-6 q-3.4 0 -3.4 -3.4 z" fill="#22211F" />

      {/* الذراعان ثم البدلة فوقهما */}
      <path d="M15.6 39.4 q-4.6 9.6 -3.2 19.6 q0.6 3.6 4.4 3 q3 -0.6 2.4 -4.2 q-1.6 -8 1.2 -14.6 z" fill={look.suitDark} />
      <path d="M40.4 39.4 q4.6 9.6 3.2 19.6 q-0.6 3.6 -4.4 3 q-3 -0.6 -2.4 -4.2 q1.6 -8 -1.2 -14.6 z" fill={look.suitDark} />
      <circle cx="15.2" cy="63" r="3.4" fill={look.skin} />
      <circle cx="40.8" cy="63" r="3.4" fill={look.skin} />

      <path d="M16.4 37 q11.6 -6 23.2 0 l2.6 26.4 q-14.2 5.6 -28.4 0 z" fill={look.suit} />
      <path d="M28 31 q12 0 11.6 6 l2.6 26.4 q-7 2.6 -14.2 3.6 z" fill="#FFFFFF" opacity="0.05" />

      {/* القميص والياقة والكرافة */}
      <path d="M23.4 33 l4.6 14 l4.6 -14 q-4.6 -2.6 -9.2 0 z" fill="#FCFCFA" />
      <path d="M23.4 33 l4.6 5 l-4.2 1.6 z" fill="#EFEFEC" />
      <path d="M32.6 33 l-4.6 5 l4.2 1.6 z" fill="#EFEFEC" />
      <path d="M26.8 35.4 h2.4 l1 2.4 l-2.2 16.4 l-2.2 -16.4 z" fill={look.tie} />
      <path d="M26.4 33.6 h3.2 l1.2 2.4 l-2.8 2.2 l-2.8 -2.2 z" fill={look.tie} />
      <path d="M23.4 33 l4.6 14 l-6.6 -3.4 l-1.6 -9.2 z" fill={look.suitDark} opacity="0.5" />
      <path d="M32.6 33 l-4.6 14 l6.6 -3.4 l1.6 -9.2 z" fill={look.suitDark} opacity="0.5" />

      {/* الرقبة والرأس */}
      <path d="M24.4 27 h7.2 v8 q-3.6 2.4 -7.2 0 z" fill={look.skin} />
      <path d="M24.4 27 h7.2 v3.4 q-3.6 2 -7.2 0 z" fill="#000000" opacity="0.14" />
      <HairBack look={look} />
      <ellipse cx="28" cy="19.4" rx="11.6" ry="12.2" fill={look.skin} />
      <circle cx="16.4" cy="20.6" r="2.2" fill={look.skin} />
      <circle cx="39.6" cy="20.6" r="2.2" fill={look.skin} />
      <HairFront look={look} />

      <circle cx="23.6" cy="20" r="1.6" fill="#20201F" />
      <circle cx="32.4" cy="20" r="1.6" fill="#20201F" />
      <rect x="21.6" y="15.4" width="4" height="1.4" rx="0.7" fill="#20201F" opacity="0.7" />
      <rect x="30.4" y="15.4" width="4" height="1.4" rx="0.7" fill="#20201F" opacity="0.7" />
      <path d="M28 20.8 q1.4 2.6 -0.6 3.2" stroke="#000000" strokeOpacity="0.2" strokeWidth="1" fill="none" />
      <path d="M25 27 q3 2 6 0" stroke="#8E3F3F" strokeWidth="1.4" fill="none" strokeLinecap="round" />

      {look.beard && (
        <path
          d="M19.4 21 q0.6 11.6 8.6 11.6 q8 0 8.6 -11.6 q-2.8 6.4 -8.6 6.4 q-5.8 0 -8.6 -6.4 z"
          fill={look.hair}
        />
      )}
      {look.beard && (
        <path d="M25 27 q3 2 6 0" stroke="#FCFCFA" strokeWidth="1.5" fill="none" strokeLinecap="round" opacity="0.85" />
      )}

      {look.glasses && (
        <g fill="none" stroke="#20201F" strokeWidth="1.1" opacity="0.85">
          <circle cx="23.6" cy="20" r="3.6" />
          <circle cx="32.4" cy="20" r="3.6" />
          <path d="M27.2 20 h1.6" />
          <path d="M20 19.4 q-1.8 0.4 -2.8 1.4" />
          <path d="M36 19.4 q1.8 0.4 2.8 1.4" />
        </g>
      )}
    </>
  );
}

/** الرسم الكامل — يُستخدم في مشهد المكتب. */
export function LawyerFigure({
  id,
  className,
}: {
  id: string;
  className?: string;
}) {
  const look = LOOKS[id] ?? LOOKS.library;
  return (
    <svg
      className={className}
      viewBox="0 0 56 100"
      aria-hidden="true"
      focusable="false"
    >
      <FigureArt look={look} />
    </svg>
  );
}

/**
 * صورة رأس وكتفين دائرية — للأماكن التي تعرض صورة صغيرة: دليل المكتب،
 * وشريط الفريق، والاستوديو، والعمليات. نفس الرسم، لا ملف صورة.
 */
export function LawyerAvatar({
  id,
  size = 40,
  className,
}: {
  id: string;
  size?: number;
  className?: string;
}) {
  const look = LOOKS[id] ?? LOOKS.library;
  const clip = `lb-av-${id}-${size}`;
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="4 2 48 48"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <clipPath id={clip}>
          <circle cx="28" cy="26" r="24" />
        </clipPath>
      </defs>
      <circle cx="28" cy="26" r="24" fill="#F1F2F3" />
      <g clipPath={`url(#${clip})`}>
        <FigureArt look={look} />
      </g>
      <circle cx="28" cy="26" r="24" fill="none" stroke="#E5E7EB" strokeWidth="1" />
    </svg>
  );
}
