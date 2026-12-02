import { cookies } from "next/headers";
import { Profile, SCOPE_COOKIE, SESSION_COOKIE, sessionToken, upstreamSession } from "@/lib/enterprise-server";
import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";
import "./preview.css";
import { SiteNav } from "@/components/site-nav";
import { Letterhead } from "@/components/letterhead";
// ⚠️ غلاف تفضيل الحركة — مكوّن عميل لأن `MotionConfig` سياقٌ في React،
// و`layout.tsx` مكوّن خادم. وهو يلفّ الشجرة كما هي بلا تغيير في بنيتها.
import { MotionPreference } from "@/components/motion-preference";
import { DemoNotice } from "@/components/demo-notice";
import { DEMO_MODE } from "@/lib/preview";

/**
 * الترويسة والإطار العام — هوية «المحفوظات».
 * ============================================================================
 * ⚠️ ما تغيّر عن التصميم السابق، ولماذا:
 *
 *   ١) **الخط.** كان `Tajawal` — وهو خطّ هندسي حديث يُقرأ كخطّ تطبيق تقني.
 *      والبديل: **`Amiri`** للعناوين، وهو إحياء خطّ **مطبعة بولاق** التي طبعت
 *      بها الحكومة المصرية — أي **خطّ الوثيقة القانونية المطبوعة نفسها**. و
 *      **`Noto Kufi Arabic`** لواجهة الاستخدام: زواياه الهندسية تُقرأ كنقش لا
 *      كتطبيق.
 *
 *   ٢) **الزجاجية.** كان في الشريط العلوي `backdrop-blur-md` — وهي من أوضح
 *      بصمات واجهات SaaS. أُزيلت: الشريط مصمت ومفصول بخطّ.
 *
 *   ٣) **الزوايا الدائرية** في الشعار والصورة الرمزية والجرس → قائمة، كما في
 *      الورقة والمصنّف.
 *
 *   ٤) **الشعار** صار أقرب إلى **ترويسة خطاب**: رمز نحاسي صغير، ثم الاسم بخطّ
 *      العرض، ثم خطّ رفيع تحته — بدل أيقونة برتقالية داخل مربّع.
 *
 * وكل الألوان تأتي من `globals.css` وحده (تجاوز `slate` و`amber`)، فلا لون
 * مكتوب في هذا الملف.
 */

// خطّ الوثيقة — مطبعة بولاق
const amiri = localFont({
  src: [
    { path: "./fonts/amiri/Amiri-Regular.ttf", weight: "400", style: "normal" },
    { path: "./fonts/amiri/Amiri-Bold.ttf", weight: "700", style: "normal" },
  ],
  variable: "--font-amiri",
  display: "swap",
});

// خطّ الواجهة — كوفي هندسي
const kufi = localFont({
  src: [{ path: "./fonts/noto-kufi-arabic/NotoKufiArabic-Variable.ttf", weight: "100 900", style: "normal" }],
  variable: "--font-kufi",
  display: "swap",
});

export const metadata: Metadata = {
  title: "أحمد عيد · العقل القانوني",
  description: "مساحة عمل قانونية شخصية — صياغة مستندات مسندة إلى الأرشيف",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  let profile: Profile | undefined;
  let permissions: string[] = [];
  if (!DEMO_MODE) {
    const jar = await cookies();
    const token = jar.get(SESSION_COOKIE)?.value ?? "";
    const selected = jar.get(SCOPE_COOKIE)?.value.split(".")[0];
    if (sessionToken.test(token)) {
      const response = await upstreamSession(token).catch(() => null);
      if (response?.ok) {
        profile = await response.json();
        permissions = profile?.organizations.find((org) => org.id === selected)?.permissions ?? [];
      }
    }
  }
  return (
    <html
      lang="ar"
      dir="rtl"
      className={`dark ${amiri.variable} ${kufi.variable}`}
    >
      <body
        data-demo={DEMO_MODE ? "true" : undefined}
        className={`${kufi.className} bg-slate-950 text-slate-50 antialiased flex h-screen overflow-hidden`}
      >
        {/*
          ⚠️ **وتفضيل الحركة يُعلَن هنا مرّة واحدة** — انظر
          `components/motion-preference.tsx` لسبب كونه في الجذر لا في كل موضع،
          ولحدّه المعلن (`animate-spin` و`transition-colors` خارج حكمه).
          وهو غلافٌ شفّاف: لا يُنتج عنصراً في الشجرة ولا يغيّر شيئاً لمن لم
          يُعطّل الحركة في نظامه.
        */}
        <MotionPreference>
        {/* القائمة الجانبية — مصنّف الملفات */}
        <aside className="lb-shell-navigation flex w-72 flex-col border-s border-slate-800 bg-slate-900">
          {/*
            ⚠️ الترويسة صارت **مكوّناً** لا أسطراً مكتوبة هنا.

            والسبب أن الترويسة ستُستعمل في موضعين: رأس القائمة الجانبية،
            **و** رأس المستند المُصدَّر. ونسختان من نفس الترويسة **تنحرفان** —
            وهو العطب الذي تكرّر في هذا المشروع أكثر من غيره.
          */}
          <div className="border-b border-slate-800 px-5 py-6">
            <Letterhead compact />
          </div>

          <SiteNav permissions={permissions} signedIn={!!profile} />
        </aside>

        {/* المساحة الرئيسية */}
        <main className="flex h-screen flex-1 flex-col overflow-hidden">
          <details className="lb-mobile-navigation">
            <summary>التنقل</summary>
            <SiteNav permissions={permissions} signedIn={!!profile} mobile />
          </details>
          <DemoNotice />
          <header className="lb-shell-toolbar z-10 flex h-16 shrink-0 items-center justify-between border-b border-slate-800 bg-slate-950 ps-8 pe-8">
            <div className="font-heading text-sm text-slate-500">
              {DEMO_MODE ? "مرحباً بك، أستاذ أحمد" : profile?.name ?? "العقل القانوني"}
            </div>
            <div className="flex items-center gap-4">
              <button
                type="button"
                aria-label="التنبيهات"
                className="relative border border-slate-800 px-2.5 py-1.5 text-slate-500 transition-colors hover:border-slate-700 hover:text-slate-300"
              >
                <span className="text-[11px] tracking-wider">تنبيهات</span>
                <span className="absolute -top-1 -end-1 h-1.5 w-1.5 bg-amber-500" />
              </button>
              {/*
                ⚠️ الصورة الرمزية — مربّع بزوايا قائمة، كختم على مستند.

                و«البديل الفريد» في دليل الأنماط (`avatar`) هو هذا بعينه: لا صورة
                للمستخدم، فالأحرف الأولى **بدلٌ عنها** لا زينةٌ ناقصة. وما ينقص
                البديلَ في الدليل شيئان، وكلاهما لا يعتمد على الاتجاه:

                  • «Describes the image in alternate text» — فكان المربّع `div`
                    فيه حرفان، يقرؤهما قارئ الشاشة **«أ.ع» وحدها**: حرفان بلا
                    اسم. و`role="img"` + `aria-label` يجعلانه يُنطق صورةً لها
                    اسم («أحمد عيد») لا نصّاً مقطوعاً.
                  • وموضع النقطة (`-end-1`) منطقيّ لا `-right-1`، فيصحّ في RTL.

                ⚠️ وما **لم** يُنقل من الدليل: توليد لونٍ فريد من اسم المستخدم،
                و«Expose multiple sizes». الأول يحتاج مكتبة تجزئة أو دالّة تجزئة
                تُكتب هنا، والثاني يحتاج حجمين — والمنصة **لمستخدم واحد** ولها
                موضع واحد لهذه الصورة. فمكوّنٌ بواجهة `size` و`hash` لا يُستدعى
                بها إلا في موضعٍ واحد هو تعقيدٌ بلا مقابل، وهو خلاف قاعدة
                «أربعة مصادر ولا مصدر خامس» بروحها لا بنصّها.
              */}
              <div
                role="img"
                aria-label={DEMO_MODE ? "أحمد عيد" : profile?.name ?? "العقل القانوني"}
                className="flex h-9 w-9 items-center justify-center border border-slate-700 bg-slate-900 font-heading text-sm text-amber-500"
              >
                {DEMO_MODE ? "أ.ع" : profile?.name.slice(0, 2) ?? "ق"}
              </div>
            </div>
          </header>

          <div className="lb-shell-content flex-1 overflow-y-auto p-8">{children}</div>
        </main>
        </MotionPreference>
      </body>
    </html>
  );
}
