"use client";

import Link from "next/link";
import { ChatSession } from "@/lib/chat-session";
import { LEGAL_CLIENT_TIMEOUT_MS } from "@/lib/legal-timeouts";
import { useWords } from "@/components/workspace-locale";
import { previewFetch } from "@/lib/preview-fetch";
import { DEMO_MODE, DEMO_QUESTION } from "@/lib/preview";

/**
 * المحادثة القانونية — سؤالٌ يُسأل، وجوابٌ يُعرَض **بما له من سند**.
 * ============================================================================
 * ⚠️ ما يبنيه هذا الملف، ولماذا بهذا الترتيب:
 *
 *   • المحاورة مرتبطة بهوية المالك ونطاق العمل عند الخادم. يحتفظ المتصفح
 *     بمعرّف الخادم في ذاكرة الصفحة فقط؛ إعادة فتحها تبدأ محاورة جديدة.
 *
 *   • **السؤال يُكتب في شريط مثبَّت أسفل الشاشة** — كما في كل محادثة، ولأنّ
 *     السؤال التالي هو الفعل المتوقَّع دائماً فلا يجوز أن يُطلب بالتمرير إلى
 *     أعلى. **ولهذا الموضع سبب ثانٍ**: حال الانتظار تبدو في الشريط نفسه الذي
 *     كتب فيه السؤال (الحقل يُعطَّل، والزرّ يصير «يتوقّف»، وسطر الحال تحته)،
 *     فلا يبدو الحقل خاملاً والخادم يعمل.
 *
 *   • **والجواب وما استُند إليه في `components/chat-answer.tsx`** — القاعدة
 *     التي تحكم الفرق بين مسنود وبلا سند هناك في موضع واحد، والملف هنا للحالة
 *     والطلب لا للحكم.
 *
 * ⚠️ **ولا بثّ هنا**: `/chat` يُرجع ردّاً واحداً كاملاً (بخلاف `/generate`)،
 *    ولهذا لا مراحل تُعرَض ولا نسبة تقدّم — **حالٌ واحدة صادقة** تقول إنّ
 *    المنصّة تبحث في المكتبة. واختلاق تقدّم في نداءٍ لا يُبلغ عن تقدّمه كذبٌ
 *    صغير في صفحةٍ كل قيمتها الصدق.
 *
 * ⚠️ **والطلبات كلها عبر `/api`** — الوسيط في `app/api/[...path]/route.ts`
 *    وحده يعرف `BACKEND_URL` ويضيف `API_TOKEN` على الخادم. ولا `NEXT_PUBLIC_`
 *    هنا ولا في أي موضع: كل قيمة حاملة لها تُحزَّم في جافاسكربت المتصفح.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Loader2, Send, Square } from "lucide-react";
import { EngravedIcon } from "@/components/engraved-icon";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { DataNotice } from "@/components/data-notice";
import { ChatAnswerView, readAnswer, type ChatAnswer } from "@/components/chat-answer";

/** الوسيط على نفس الأصل — انظر `app/api/[...path]/route.ts`. */
const API_URL = "/api";

/** Browser budget includes the bounded gateway operation and identity checks. */
const CHAT_TIMEOUT_MS = LEGAL_CLIENT_TIMEOUT_MS;

type Turn = {
  id: string;
  question: string;
  /** `null` ما دام السؤال بلا جواب بعد. */
  answer: ChatAnswer | null;
};

/** معرّف دورٍ داخل الشاشة — مفتاح React لا علاقة له بمعرّف الجلسة عند الخادم. */
function newTurnId(): string {
  return typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : `t-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/** خطأ الإلغاء ليس فشلاً — لا يُعرض للمستخدم (وهو ما تفعله المكتبة أيضاً). */
function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/**
 * قراءة رسالة الخطأ.
 *
 * ⚠️ وردّ الوسيط عند تعذّر الوصول إلى FastAPI **نصٌّ عربي لا JSON** — فيُقرأ
 *    النصّ ويُفحص، ولا يُفترض JSON. و`detail` من الخادم يُعرض حرفياً كما هو
 *    (القاعدة نفسها في `library/page.tsx`).
 */
async function readError(response: Response): Promise<string> {
  const raw = await response.text();
  try {
    const parsed: unknown = JSON.parse(raw);
    if (
      typeof parsed === "object" &&
      parsed !== null &&
      typeof (parsed as { detail?: unknown }).detail === "string" &&
      (parsed as { detail: string }).detail
    ) {
      return (parsed as { detail: string }).detail;
    }
  } catch {
    /* ليس JSON — يُعرض النصّ كما هو */
  }
  return raw.trim().slice(0, 500) || `HTTP ${response.status}`;
}

export default function Chat({ embedded = false }: { embedded?: boolean } = {}) {
  const t = useWords();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState(DEMO_MODE ? DEMO_QUESTION : "");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  /** الحال المعروضة أثناء الانتظار — تُبنى من مراحل النداء لا من مؤقّت وهمي. */
  const [notice, setNotice] = useState("");

  const sessionRef = useRef(new ChatSession());

  /** إلغاء الطلب الجاري — يُستعمل للخروج من الصفحة ولزرّ التوقّف معاً. */
  const abortRef = useRef<AbortController | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  /**
   * ⚠️ **وإلغاء الطلب عند الخروج من الصفحة ليس تجميلاً**: الطلب يبقى دقائق،
   *    وتركه حيّاً بعد الانتقال يُبقي الاتصال ويُربك الحالة عند العودة.
   *    والإلغاء هنا لا يُلغي العمل عند الخادم (لا سبيل لذلك)، لكنه يُنهي
   *    الانتظار عندنا.
   */
  useEffect(() => {
    return () => abortRef.current?.abort();
  }, []);

  // Revalidate when returning from another tab where login or scope may have changed.
  useEffect(() => {
    if (DEMO_MODE) return;
    const controller = new AbortController();
    const check = async () => {
      if (!sessionRef.current.context) return;
      try {
        const response = await previewFetch("/api/enterprise/session", { cache: "no-store", signal: controller.signal });
        const context = response.headers.get("x-conversation-context");
        if ([401, 403].includes(response.status) || (response.ok && context && sessionRef.current.useContext(context))) {
          abortRef.current?.abort();
          abortRef.current = null;
          sessionRef.current.clear();
          setTurns([]); setSending(false); setNotice("");
          setError(t(["Your session or workspace changed. Start a new conversation.", "تغيرت الجلسة أو مساحة العمل. ابدأ محادثة جديدة."]));
        }
      } catch { /* A network outage does not authorize resubmission. */ }
    };
    window.addEventListener("focus", check);
    return () => { controller.abort(); window.removeEventListener("focus", check); };
  }, [t]);

  /* التمرير إلى آخر دور — عند وصول جواب وعند بدء سؤال جديد. */
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [turns.length, sending]);

  /**
   * إرسال سؤال.
   *
   * أول طلب بلا معرّف؛ معرّف الخادم بعد النجاح وحده يسمح بإكمال المحاورة.
   * لا إعادة إرسال تلقائية عند تغير النطاق أو فشل الاتصال.
   */
  const send = useCallback(async () => {
    const question = draft.trim();
    if (!question || sending || abortRef.current) return;

    const turnId = newTurnId();
    setTurns((current) => [...current, { id: turnId, question, answer: null }]);
    setDraft(DEMO_MODE ? DEMO_QUESTION : "");
    setError("");
    setSending(true);
    setNotice(DEMO_MODE ? "عرض إجابة خيالية ثابتة" : "أبحث في المكتبة وصياغة الجواب...");

    const controller = new AbortController();
    abortRef.current = controller;
    let timedOut = false;
    const timeoutId = window.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, CHAT_TIMEOUT_MS);

    try {
      if (!DEMO_MODE) {
        const identity = await previewFetch("/api/enterprise/session", { cache: "no-store", signal: controller.signal });
        if (!identity.ok) {
          sessionRef.current.reject(identity.status);
          setTurns([]);
          throw new Error(await readError(identity));
        }
        const context = identity.headers.get("x-conversation-context");
        if (!context) throw new Error("session_unavailable");
        if (sessionRef.current.useContext(context)) {
          setTurns([]);
          throw new Error(t(["Your session or workspace changed. Send your question as a new conversation.", "تغيرت الجلسة أو مساحة العمل. أرسل السؤال في محادثة جديدة."]));
        }
      }
      const response = await previewFetch(`${API_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(DEMO_MODE ? {} : sessionRef.current.body(question)),
        signal: controller.signal,
        cache: "no-store",
      });

      if (!response.ok) {
        sessionRef.current.reject(response.status);
        if ([401, 403, 404, 409].includes(response.status)) setTurns([]);
        throw new Error(await readError(response));
      }

      const payload: unknown = await response.json();
      const answer = readAnswer(payload);

      controller.signal.throwIfAborted();
      if (!DEMO_MODE) {
        const identity = await previewFetch("/api/enterprise/session", { cache: "no-store", signal: controller.signal });
        const context = identity.headers.get("x-conversation-context");
        if (!identity.ok || !context || sessionRef.current.useContext(context)) {
          sessionRef.current.clear(); setTurns([]);
          throw new Error(t(["The response cannot be displayed in the current session or workspace.", "لا يمكن عرض الرد في الجلسة أو مساحة العمل الحالية."]));
        }
      }
      controller.signal.throwIfAborted();
      sessionRef.current.accept(payload);

      setTurns((current) =>
        current.map((turn) => (turn.id === turnId ? { ...turn, answer } : turn))
      );
      setNotice("");
    } catch (e) {
      if (abortRef.current !== controller) return;
      setDraft(question);
      if (isAbort(e)) {
        /**
         * ⚠️ **والتوقّف يُقال سببُه**: مهلة أم إلغاء المستخدم — وهما حالان
         *    مختلفان، وترك السؤال بلا جواب صامتاً يُقرأ خطأً في المنصّة.
         */
        if (timedOut) {
          setError(
            "انتهت مدة الانتظار قبل أن يصل الجواب. قد يكون الخادم ما زال يعمل. تحقق من النتيجة قبل إعادة الإرسال."
          );
        } else {
          setError("أُوقف الطلب قبل وصول الجواب. قد يستمر الخادم في معالجة الطلب.");
        }
        /* السؤال بلا جواب: يُرفع من الشاشة بدل أن يُترك معلّقاً بلا نهاية. */
        setTurns((current) => current.filter((turn) => turn.id !== turnId));
        setNotice("");
      } else {
        setError(e instanceof Error ? e.message : "تعذّر الوصول إلى المنصّة.");
        setNotice("");
        setTurns((current) => current.filter((turn) => turn.id !== turnId));
      }
    } finally {
      window.clearTimeout(timeoutId);
      if (abortRef.current === controller) { abortRef.current = null; setSending(false); }
    }
  }, [draft, sending, t]);

  /** كتابة جديدة ثم إرسال — والجلسة هي نفسها، فالمحاورة تستمرّ. */
  const onKeyDown = useCallback(
    (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
      /* ⚠️ Enter يُرسل وShift+Enter يُنزل سطراً: سؤال المحامي قد يكون فقرة،
         وإرساله عند كل سطر يقطعه. والعكس (الإرسال بـCtrl) غير معتاد عربياً. */
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        void send();
      }
    },
    [send]
  );

  /** بدء محاورة جديدة — لا يمسح شيئاً من الأرشيف، ويسقط السياق وحده. */
  const startNewSession = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setSending(false);
    sessionRef.current.clear();
    setTurns([]);
    setError("");
    setNotice("");
  }, []);

  const hasTurns = turns.length > 0;

  return (
    <div className="lb-assistant space-y-6">
      {/* ── ١ · الترويسة وحال الجلسة ───────────────────────────────────── */}
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          {/* العنوان يُخفى حين يكون المساعد تبويباً داخل «اعمل»، لأن عنوان
              الصفحة هناك يقول الموضع أصلاً. */}
          {!embedded && <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            {t(["Legal Assistant","المساعد القانوني"])}
          </h1>}
          <p className="mt-1 text-sm leading-relaxed text-slate-400">
            {t(["Ask a legal question and inspect the sources behind the answer.","اطرح سؤالاً قانونياً وافحص المصادر التي يستند إليها الجواب."])}
          </p>
        </div>

        {/* زرّ المحاورة الجديدة — يظهر حين توجد محاورة، فلا زرّ لا يفعل شيئاً. */}
        {hasTurns && (
          <button
            type="button"
            onClick={startNewSession}
            title={t(["Start a new conversation","ابدأ محادثة جديدة"])}
            className="border border-slate-800 px-4 py-2 text-xs text-slate-300 transition-colors hover:border-amber-500/40 hover:text-amber-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-500/40"
          >
            {t(["New conversation","محادثة جديدة"])}
          </button>
        )}
      </header>

      <div className="lb-assistant-grid"><div className="min-w-0 space-y-4">
      {/* ── ٢ · المحاورة ──────────────────────────────────────────────── */}
      {!hasTurns && !error && (
        <Card className="gap-3 border border-slate-800 bg-slate-900 p-5 ring-0">
          <EngravedIcon name="quill-ink" className="size-7 text-amber-500" />
          <p className="font-heading text-xl text-slate-100">{t(["Start a conversation","ابدأ محادثة"])}</p>
          <p className="max-w-2xl text-sm leading-relaxed text-slate-400">
            {t(["Enter your question below. Source passages appear alongside the response when available.","اكتب سؤالك أدناه. تظهر مقاطع المصادر بجانب الجواب عند توفرها."])}
          </p>
        </Card>
      )}

      {turns.map((turn) => (
        <section key={turn.id} id={`turn-${turn.id}`} className="space-y-4">
          {/* السؤال — كتلة واحدة تُقرأ كمدخل في ملف، لا فقاعة محادثة */}
          <div className="border border-slate-800 bg-slate-900/60 p-4">
            <p className="text-[10px] tracking-[0.2em] text-slate-600">{t(["Question","السؤال"])}</p>
            <p className="mt-2 whitespace-pre-line break-words text-sm leading-relaxed text-slate-100">
              {turn.question}
            </p>
          </div>

          {turn.answer ? (
            <ChatAnswerView answer={turn.answer} />
          ) : (
            <div className="border border-slate-800 bg-slate-900 p-4">
              <p className="flex items-center gap-2 text-xs text-slate-400">
                <Loader2 className="size-3.5 animate-spin text-amber-500" aria-hidden="true" />
                {notice || t(["Waiting for response…","في انتظار الجواب…"])}
              </p>
            </div>
          )}
        </section>
      ))}

      {error && (
        <DataNotice
          tone="error"
          title={t(["Request failed","تعذّر إتمام الطلب"])}
          detail={error}
        />
      )}

      <div ref={bottomRef} />

      {/* ── ٣ · شريط السؤال — مثبَّت أسفل الشاشة، وهو حال الانتظار نفسه ── */}
      <div className="sticky bottom-0 border-t border-slate-800 bg-slate-950 py-4">
        {/*
          ⚠️ **والحقل يُعطَّل أثناء الانتظار** — لا يبقى قابلاً للكتابة فوق
          سؤالٍ لم يُجب عنه. وهذا هو ما يمنع أن يبدو الإدخال خاملاً والخادم
          يعمل: التعطيل ظاهر، والزرّ يعلن «إيقاف»، والسطر تحته يقول ما يجري.
        */}
        <Textarea
          value={draft}
          readOnly={DEMO_MODE}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
          disabled={sending}
          rows={3}
          aria-label={t(["Your legal question","اكتب سؤالك القانوني"])}
          placeholder={t(["Ask a question… Enter to send · Shift+Enter for a new line","اكتب سؤالك… Enter للإرسال · Shift+Enter لسطر جديد"])}
          className="min-h-[84px] resize-none border-slate-800 bg-slate-900 text-slate-100 focus-visible:border-amber-500/40"
        />

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p
            role="status"
            className={`flex items-center gap-2 text-xs ${
              sending ? "text-amber-500" : "text-slate-500"
            }`}
          >
            {sending ? (
              <>
                <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                {notice || t(["Researching your question…","جارٍ البحث في سؤالك…"])}
                <span className="text-slate-500">
                  {t(["The request may take a few minutes.","قد يستغرق الطلب بضع دقائق."])}
                </span>
              </>
            ) : (
              <>
                <AlertTriangle className="size-3.5 text-slate-600" aria-hidden="true" />
                {t(["Review citations and any passages marked as unsupported.","راجع الاستشهادات والمقاطع المشار إليها على أنها غير مسندة."])}
              </>
            )}
          </p>

          {sending ? (
            <Button
              type="button"
              variant="outline"
              size="lg"
              onClick={() => abortRef.current?.abort()}
              className="border-slate-700 px-5 text-slate-200"
            >
              <Square className="size-3.5" aria-hidden="true" />
              {t(["Stop waiting","أوقف الانتظار"])}
            </Button>
          ) : (
            <Button
              type="button"
              size="lg"
              onClick={() => void send()}
              disabled={!draft.trim()}
              className="bg-[var(--lb-amber)] px-6 font-medium text-[var(--lb-ink)] hover:bg-[#E0920F]"
            >
              <Send className="size-4" aria-hidden="true" />
              {t(["Send question","أرسل السؤال"])}
            </Button>
          )}
        </div>
      </div>
    </div>
    <aside className="lb-panel lb-assistant-side">
      <h2>{t(["Conversation history","سجل المحادثة"])}</h2>
      {hasTurns?<ul className="lb-register">{turns.map(turn=><li key={turn.id}>
        <a href={`#turn-${turn.id}`} dir="auto">{turn.question.slice(0,80)}</a>
      </li>)}</ul>:<p>{t(["Questions in this conversation will appear here.","ستظهر أسئلة هذه المحادثة هنا."])}</p>}
      <Link className="lb-textlink" href="/library?focus=search">{t(["Inspect legal sources","افحص المصادر القانونية"])}</Link>
      <Link className="lb-textlink" href="/office">{t(["Find a legal specialist","ابحث عن اختصاصي قانوني"])}</Link>
    </aside>
    </div></div>
  );
}
