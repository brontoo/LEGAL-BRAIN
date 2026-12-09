import Link from "next/link";
import { ArrowLeft, Scale } from "lucide-react";

/**
 * ترويسة الصفحة التعريفية.
 * ============================================================================
 * ⚠️ صفحة `/` وحدها تُعرض خارج هيكل مساحة العمل (انظر `components/app-chrome.tsx`)،
 * فتحتاج ترويستها الملتصقة وروابطها بنفسها. والروابط هنا مراسٍ داخلية (`#…`)
 * لا مسارات، فلا تُحمّل راوتر Next من أجل تمرير الصفحة.
 */
export function LandingHeader() {
  return (
    <header className="lp-header">
      <div className="lp-container lp-header-inner">
        <Link href="/" className="lp-brand" aria-label="LEGAL BRAIN — الصفحة الرئيسية">
          <span className="lp-brand-mark" aria-hidden="true">
            <Scale size={18} strokeWidth={1.7} />
          </span>
          <span className="lp-brand-word" dir="ltr">
            LEGAL <b>BRAIN</b>
          </span>
        </Link>

        <nav className="lp-nav" aria-label="أقسام الصفحة">
          <a href="#platform">المنصة</a>
          <a href="#solutions">الحلول</a>
          <a href="#security">الأمان</a>
          <a href="#faq">الأسئلة</a>
        </nav>

        <Link href="/chat" className="lp-btn lp-btn-primary lp-header-cta">
          <span>افتح مساحة العمل</span>
          <ArrowLeft size={16} aria-hidden="true" />
        </Link>
      </div>
    </header>
  );
}
