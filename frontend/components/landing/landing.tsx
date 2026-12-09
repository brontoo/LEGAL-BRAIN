import Link from "next/link";
import {
  ArrowLeft,
  CalendarDays,
  FilePenLine,
  Files,
  Info,
  Landmark,
  Languages,
  LibraryBig,
  LockKeyhole,
  Mail,
  MessagesSquare,
  Plus,
  ReceiptText,
  Scale,
  ScrollText,
  Search,
  ShieldCheck,
  Table2,
  UserCheck,
  UserRound,
  UsersRound,
  type LucideIcon,
} from "lucide-react";
import { DEMO_MODE } from "@/lib/preview";
import { LandingFooter } from "./landing-footer";
import { LandingHeader } from "./landing-header";

/**
 * الصفحة التعريفية العامة — `/`.
 * ============================================================================
 * ⚠️ كل عبارة هنا تصف سلوكاً موجوداً في هذا المستودع، لا طموحاً تسويقياً:
 *
 *   • الاسترجاع من الأرشيف والمراجع — `enterprise/scoped_data.py`.
 *   • فحص الاستشهاد الحتمي — `citations.py`، وواجهة `components/chat-answer.tsx`.
 *   • الاعتماد البشري على إصدار محدد — جدول `approvals` في
 *     `migrations/phase3b_enterprise.sql` وشرط `version_id` في `enterprise/database.py`.
 *   • الجلسة والصلاحيات وسجل التدقيق — `enterprise/identity.py`،
 *     `migrations/phase3b_enterprise.sql` (RLS و`audit_events`).
 *
 * وما ليس جاهزاً مذكور في «قريباً» صراحةً، ولا يُعرض كأنه متاح.
 */

type PlatformModule = {
  href: string;
  title: string;
  body: string;
  cta: string;
  icon: LucideIcon;
};

const platformModules: readonly PlatformModule[] = [
  {
    href: "/chat",
    title: "المساعد القانوني",
    body: "اسأل عن مسألة قانونية، واقرأ الجواب مع المقاطع التي استُخرج منها.",
    cta: "افتح المساعد",
    icon: MessagesSquare,
  },
  {
    href: "/workspace",
    title: "الصياغة والمراجعة",
    body: "اكتب مسودة، ونقّحها إصداراً بعد إصدار، وراجع الفروق قبل الاعتماد.",
    cta: "افتح استوديو الصياغة",
    icon: FilePenLine,
  },
  {
    href: "/library",
    title: "مركز المعرفة والأرشيف",
    body: "ابحث في مراجعك وأرشيفك، وافحص النص الأصلي وسلسلة مصدره.",
    cta: "افتح مركز المعرفة",
    icon: LibraryBig,
  },
  {
    href: "/contracts",
    title: "العقود ودورة حياتها",
    body: "تابع العقد من التسجيل إلى الالتزام والاعتماد وفترة التجديد.",
    cta: "افتح العقود",
    icon: Files,
  },
  {
    href: "/litigation",
    title: "التقاضي والجلسات",
    body: "اجمع ملف القضية والإجراءات والأدلة والجلسات القادمة في سجل واحد.",
    cta: "افتح التقاضي",
    icon: Scale,
  },
  {
    href: "/operations",
    title: "العمليات والمواعيد",
    body: "رتّب المواعيد والمهام والطلبات الداخلية في تقويم واحد.",
    cta: "افتح العمليات",
    icon: CalendarDays,
  },
  {
    href: "/workpapers",
    title: "أوراق العمل والحوكمة",
    body: "احتفظ بالسجلات القانونية وأوراق العمل المرتبطة بها وبمصادرها.",
    cta: "افتح أوراق العمل",
    icon: Table2,
  },
  {
    href: "/mail",
    title: "البريد القانوني",
    body: "راجع المراسلات والأدلة والمتابعات، وافصل المراجعة عن الإرسال.",
    cta: "افتح البريد",
    icon: Mail,
  },
];

const chips = [
  { label: "مساعد يقرأ أرشيفك", icon: Search },
  { label: "استشهادات بفحص حتمي", icon: ShieldCheck },
  { label: "صياغة بإصدارات", icon: FilePenLine },
  { label: "موافقة بشرية", icon: UserCheck },
  { label: "صلاحيات على مستوى الكيان", icon: LockKeyhole },
  { label: "عربية أولاً", icon: Languages },
] as const satisfies readonly { label: string; icon: LucideIcon }[];

const benefits = [
  {
    title: "وفّر الوقت",
    body: "ابحث في أرشيفك أنت، لا في نتائج بحث عامة. يسترجع المساعد المقاطع من مستنداتك ومراجعك، فتصلك في محادثة واحدة بدل التنقل بين ملفات متفرقة.",
  },
  {
    title: "قلّل الأخطاء",
    body: "كل استشهاد يمرّ على فحص حتمي يطابق النص المقتبس بموضعه في المصدر. وما لا يمكن إثباته لا يُعرض كمسنود، بل يُعلَّم لتراجعه بنفسك.",
  },
  {
    title: "ابقَ مسيطراً",
    body: "لا يُعتمد مستند إلا بموافقة إنسان على إصدار محدّد، ويُسجَّل من اعتمد ومتى. النموذج يقترح، والقرار يبقى لك.",
  },
] as const;

const safeguards = [
  {
    icon: LockKeyhole,
    title: "جلسة قصيرة العمر",
    body: "تنتهي الجلسة بعد ٣٠ دقيقة، ويُحفظ رمزها في المتصفح كملف تعريف ارتباط محمي، وفي قاعدة البيانات كبصمة لا كنصّ.",
  },
  {
    icon: ShieldCheck,
    title: "صلاحيات ونطاق",
    body: "كل طلب يحمل هوية المستخدم ونطاق الكيان، ويُفحص الوصول إلى كل سجل في قاعدة البيانات لا في الواجهة وحدها.",
  },
  {
    icon: ScrollText,
    title: "سجل تدقيق",
    body: "كل عملية تُكتب في سجل تدقيق للقراءة فقط، يربطها بالمستخدم والنطاق والوقت، ولا يُقرأ إلا بصلاحية تدقيق.",
  },
  {
    icon: UserCheck,
    title: "موافقة بشرية على النسخة",
    body: "الاعتماد يُسجَّل على إصدار محدّد من المستند، ويقرّره مراجع مخوّل غير مقدّم الطلب.",
  },
] as const satisfies readonly { icon: LucideIcon; title: string; body: string }[];

const roadmap = [
  {
    icon: ReceiptText,
    title: "الفوترة والمالية",
    body: "اتفاقيات الأتعاب والفواتير والتحصيل، مرتبطة بالقضية والموكل.",
  },
  {
    icon: UserRound,
    title: "بوابة الموكل",
    body: "مساحة محدودة يرى فيها الموكل ما يخصه وحده.",
  },
  {
    icon: Landmark,
    title: "تكامل المحاكم",
    body: "مزامنة المواعيد والجلسات مع أنظمة المحاكم حيث تتاح الواجهات الرسمية.",
  },
  {
    icon: UsersRound,
    title: "الموارد البشرية",
    body: "الإجازات والطلبات وتوفر الفريق داخل نطاق المكتب.",
  },
] as const satisfies readonly { icon: LucideIcon; title: string; body: string }[];

const faqs = [
  {
    id: "faq-data",
    question: "هل تُستخدم بياناتي لتدريب نموذج؟",
    answer:
      "لا. لا تُضمَّن مستنداتك ولا محادثاتك في تدريب نموذج، والتصحيحات التي تُجريها على مسودة تبقى منفصلة عن الفهرسة والتدريب. الطلب الذي يذهب إلى مزوّد النموذج يخضع لاتفاق المعالجة وسياسة الاحتفاظ لدى المزوّد.",
    demo: "وفي نسخة العرض العامة هذه لا يُرسل أي طلب إلى نموذج.",
  },
  {
    id: "faq-approval",
    question: "من يعتمد المستند؟",
    answer:
      "إنسان مخوّل، لا النموذج. يُطلب الاعتماد على إصدار محدّد، ويقرّره مراجع غير مقدّم الطلب، ويُسجَّل القرار على ذلك الإصدار وحده. وأي تعديل بعد الاعتماد ينشئ إصداراً جديداً لا يرث الاعتماد.",
  },
  {
    id: "faq-advice",
    question: "هل الجواب رأي قانوني؟",
    answer:
      "لا. الجواب مساعدة بحثية تعرض ما استُخرج من مصادرك وما أمكن إثباته منها. يبقى عليك مراجعة النص الأصلي، والرأي القانوني مسؤولية محامٍ مؤهل.",
  },
  {
    id: "faq-scope",
    question: "ما نطاق وصول فريقي؟",
    answer:
      "كل طلب يحمل هوية المستخدم ونطاق الكيان، ويُفحص الوصول إلى السجل في قاعدة البيانات نفسها. وتغيير النطاق يبدأ سياقاً جديداً، فلا ينتقل معك ما لا تملك صلاحيته.",
  },
  {
    id: "faq-roadmap",
    question: "ما غير المتاح اليوم؟",
    answer:
      "الفوترة والمالية، وبوابة الموكل، وتكامل المحاكم، والموارد البشرية: قدرات قيد البناء ومعلَّمة «قريباً». ولا يُرسل البريد الخارجي فعلياً في هذه النسخة، بل يُراجع ويُسجَّل فقط.",
  },
] as const satisfies readonly { id: string; question: string; answer: string; demo?: string }[];

export function LandingPage() {
  return (
    <div className="lp" dir="rtl" lang="ar">
      <a className="lp-skip" href="#lp-main">
        انتقل إلى المحتوى
      </a>
      <LandingHeader />

      <main id="lp-main" tabIndex={-1}>
        {/* ── البطل ─────────────────────────────────────────────────────── */}
        <section className="lp-hero" aria-labelledby="lp-title">
          <div className="lp-container">
            <h1 id="lp-title">مكتبك القانوني، وأرشيفك في مساحة واحدة.</h1>
            <p className="lp-lead">
              مساحة عمل عربية تجمع المساعد والصياغة ومركز المعرفة والعقود والتقاضي والعمليات، وتُبقي كل جواب
              مرتبطاً بالمقطع الذي جاء منه في أرشيفك — والاعتماد يبقى بيد إنسان.
            </p>
            <div className="lp-actions">
              <Link href="/chat" className="lp-btn lp-btn-primary">
                <span>افتح مساحة العمل</span>
                <ArrowLeft size={17} aria-hidden="true" />
              </Link>
              <Link href="/library" className="lp-btn lp-btn-secondary">
                تصفّح مركز المعرفة
              </Link>
            </div>
            <ul className="lp-chips" aria-label="أبرز خصائص المنصة">
              {chips.map(({ label, icon: Icon }) => (
                <li key={label}>
                  <Icon size={15} aria-hidden="true" />
                  <span>{label}</span>
                </li>
              ))}
            </ul>
            {DEMO_MODE && (
              <p className="lp-demo-note">
                <Info size={15} aria-hidden="true" />
                نسخة العرض العامة: الأمثلة خيالية، ولا تُرسل طلبات إلى نموذج.
              </p>
            )}
          </div>
        </section>

        {/* ── المنصة ────────────────────────────────────────────────────── */}
        <section className="lp-section" id="platform" aria-labelledby="platform-title">
          <div className="lp-container">
            <header className="lp-section-head">
              <p className="lp-eyebrow">المنصة</p>
              <h2 id="platform-title">ثماني وحدات، ومساحة واحدة.</h2>
              <p>
                كل وحدة تفتح على سجلها، وتشترك مع البقية في الأرشيف والصلاحيات — فلا تنسخ العمل بينها، بل تربطه.
              </p>
            </header>

            <div className="lp-grid lp-grid-platform">
              {platformModules.map(({ href, title, body, cta, icon: Icon }) => (
                <Link key={href} href={href} className="lp-card">
                  <span className="lp-card-icon" aria-hidden="true">
                    <Icon size={20} strokeWidth={1.7} />
                  </span>
                  <h3>{title}</h3>
                  <p>{body}</p>
                  <span className="lp-card-cta">
                    {cta}
                    <ArrowLeft size={15} aria-hidden="true" />
                  </span>
                </Link>
              ))}
            </div>
          </div>
        </section>

        {/* ── لماذا LEGAL BRAIN ─────────────────────────────────────────── */}
        <section className="lp-section" id="solutions" aria-labelledby="solutions-title">
          <div className="lp-container">
            <header className="lp-section-head">
              <p className="lp-eyebrow">الحلول</p>
              <h2 id="solutions-title">
                لماذا <bdi lang="en">LEGAL BRAIN</bdi>
              </h2>
              <p>ثلاث نتائج تهمّ المكتب، وكل واحدة مبنية على سلوك موجود في المنصة اليوم.</p>
            </header>

            <ol className="lp-benefits">
              {benefits.map((benefit, index) => (
                <li key={benefit.title} className="lp-benefit">
                  <span className="lp-benefit-number" aria-hidden="true">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <h3>{benefit.title}</h3>
                  <p>{benefit.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* ── الأمان ────────────────────────────────────────────────────── */}
        <section className="lp-security" id="security" aria-labelledby="security-title">
          <div className="lp-container lp-security-grid">
            <header className="lp-section-head lp-security-intro">
              <p className="lp-eyebrow">الأمان</p>
              <h2 id="security-title">الأمان في كل طلب، لا في صفحة منفصلة.</h2>
              <p>أربعة ضوابط تحكم الوصول إلى السجلات في المنصة اليوم.</p>
            </header>

            <ul className="lp-facts">
              {safeguards.map(({ icon: Icon, title, body }) => (
                <li key={title} className="lp-fact">
                  <Icon size={19} strokeWidth={1.7} aria-hidden="true" />
                  <h3>{title}</h3>
                  <p>{body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* ── قريباً ────────────────────────────────────────────────────── */}
        <section className="lp-section" id="roadmap" aria-labelledby="roadmap-title">
          <div className="lp-container">
            <header className="lp-section-head">
              <p className="lp-eyebrow">قريباً</p>
              <h2 id="roadmap-title">ما نبنيه بعد ذلك.</h2>
              <p>هذه القدرات ليست متاحة في المساحة اليوم، ولا نعرضها كأنها جاهزة.</p>
            </header>

            <ul className="lp-roadmap">
              {roadmap.map(({ icon: Icon, title, body }) => (
                <li key={title} className="lp-roadmap-card">
                  <div className="lp-roadmap-top">
                    <span className="lp-roadmap-icon" aria-hidden="true">
                      <Icon size={18} strokeWidth={1.7} />
                    </span>
                    <span className="lp-soon">قريباً</span>
                  </div>
                  <h3>{title}</h3>
                  <p>{body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* ── الأسئلة ───────────────────────────────────────────────────── */}
        <section className="lp-section" id="faq" aria-labelledby="faq-title">
          <div className="lp-container lp-faq-layout">
            <header className="lp-section-head lp-faq-head">
              <p className="lp-eyebrow">الأسئلة</p>
              <h2 id="faq-title">الأسئلة الشائعة</h2>
              <p>أجوبة مباشرة عن البيانات والاعتماد وحدود الاستخدام.</p>
            </header>

            <div className="lp-faq-list">
              {faqs.map((faq) => (
                <details key={faq.id} id={faq.id} className="lp-faq">
                  <summary>
                    <h3>{faq.question}</h3>
                    <span className="lp-faq-mark" aria-hidden="true">
                      <Plus size={16} />
                    </span>
                  </summary>
                  <div className="lp-faq-answer">
                    <p>{faq.answer}</p>
                    {DEMO_MODE && "demo" in faq && <p>{faq.demo}</p>}
                  </div>
                </details>
              ))}
            </div>
          </div>
        </section>

        {/* ── دعوة الختام ───────────────────────────────────────────────── */}
        <section className="lp-closing" aria-labelledby="closing-title">
          <div className="lp-container">
            <div className="lp-closing-panel">
              <div className="lp-closing-copy">
                <h2 id="closing-title">ابدأ بسؤال، أو من مستندك.</h2>
                <p>افتح المساعد واسأل، أو ابدأ من أرشيفك — كل الطرق تؤدي إلى المصدر.</p>
              </div>
              <Link href="/chat" className="lp-btn lp-btn-primary">
                <span>افتح مساحة العمل</span>
                <ArrowLeft size={17} aria-hidden="true" />
              </Link>
            </div>
          </div>
        </section>
      </main>

      <LandingFooter />
    </div>
  );
}
