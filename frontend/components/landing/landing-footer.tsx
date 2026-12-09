import Link from "next/link";
import { Scale } from "lucide-react";

/**
 * تذييل الصفحة التعريفية.
 * ============================================================================
 * ⚠️ كل رابط هنا يفتح مساراً موجوداً فعلاً، أو مرساة في هذه الصفحة. ولا رابط
 *    «خصوصية» أو «شروط» لم تُكتب صفحاتهما بعد: الرابط الميّت أسوأ من غيابه.
 */
const columns = [
  {
    title: "المنصة",
    links: [
      { href: "/chat", label: "المساعد القانوني" },
      { href: "/workspace", label: "الصياغة والمراجعة" },
      { href: "/contracts", label: "العقود" },
      { href: "/litigation", label: "التقاضي" },
      { href: "/operations", label: "العمليات" },
      { href: "/mail", label: "البريد القانوني" },
      { href: "/corporate", label: "شؤون الشركات" },
    ],
  },
  {
    title: "الموارد",
    links: [
      { href: "/library", label: "مركز المعرفة" },
      { href: "/workpapers", label: "أوراق العمل" },
      { href: "/office", label: "مكتب المحاماة الذكي" },
      { href: "#faq", label: "الأسئلة الشائعة" },
    ],
  },
  {
    title: "قانوني",
    links: [
      { href: "/credits", label: "الإسناد والرخص" },
      { href: "#faq-advice", label: "حدود الاستخدام" },
      { href: "#faq-scope", label: "البيانات والصلاحيات" },
    ],
  },
] as const;

export function LandingFooter() {
  const year = new Date().getFullYear();
  return (
    <footer className="lp-footer">
      <div className="lp-container">
        <div className="lp-footer-grid">
          <div className="lp-footer-brand">
            <Link href="/" className="lp-brand" aria-label="LEGAL BRAIN — الصفحة الرئيسية">
              <span className="lp-brand-mark" aria-hidden="true">
                <Scale size={18} strokeWidth={1.7} />
              </span>
              <span className="lp-brand-word" dir="ltr">
                LEGAL <b>BRAIN</b>
              </span>
            </Link>
            <p>مساحة عمل قانونية عربية للبحث والصياغة والمراجعة وإدارة ملفات المكتب.</p>
          </div>

          {columns.map((column) => (
            <nav key={column.title} aria-label={column.title} className="lp-footer-col">
              <h2 className="lp-footer-title">{column.title}</h2>
              <ul className="lp-footer-links">
                {column.links.map((link) => (
                  <li key={link.href + link.label}>
                    <Link href={link.href}>{link.label}</Link>
                  </li>
                ))}
              </ul>
            </nav>
          ))}
        </div>

        <div className="lp-footer-bottom">
          <p>
            <span dir="ltr">© {year} LEGAL BRAIN</span> — جميع الحقوق محفوظة.
          </p>
          <Link href="/credits">الإسناد والرخص</Link>
        </div>
      </div>
    </footer>
  );
}
