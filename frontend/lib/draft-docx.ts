/**
 * تصدير مسودة مولَّدة إلى ملف Word (.docx) داخل المتصفّح.
 *
 * لماذا في المتصفّح لا في الخادم؟ الخادم يعمل بذاكرة 1GB ويتوقف عند الخمول،
 * وبناء الملف نصٌّ خالص لا يحتاج الخادم. فلا حمل إضافيّاً عليه ولا نداء شبكة،
 * ولا يغادر نصُّ المسودة المتصفّحَ.
 *
 * - اتجاه الفقرات من اليمين لليسار، وخطّ يدعم العربية.
 * - تُعلَّم الورقة صراحةً «مسودة للمراجعة البشرية — غير معتمدة»؛ فالتصدير
 *   المباشر لا يمرّ بالاعتماد البشري في الاستوديو.
 * - المكتبة تُحمَّل عند الضغط فقط (import ديناميكي) فلا تثقل صفحة الصياغة.
 */

const FONT = "Arial";
const BODY_SIZE = 26; // نصف نقطة: 13pt
const TITLE_SIZE = 32;

/** سطر عنوان: قصير، لا ينتهي بنقطة، ويبدأ بترقيم أو ينتهي بنقطتين، أو كلّه عنوان بند. */
function isHeading(line: string): boolean {
  const text = line.trim();
  if (!text || text.length > 70) return false;
  if (/[.؛،]$/.test(text)) return false;
  return (
    (/[:：]$/.test(text) && text.length <= 28) ||
    /^(المادة|البند|الفصل|تمهيد|الديباجة|المقدمة|الطلبات|الأسانيد|الوقائع|الأسباب|الختام)(?=$|[\s(:،])/.test(text)
  );
}

export function draftFileName(docType: string, now: Date = new Date()): string {
  const safe = docType.replace(/[\\/:*?"<>|\u0000-\u001f]/g, " ").replace(/\s+/g, " ").trim() || "مسودة";
  const day = now.toISOString().slice(0, 10);
  return `${safe} - مسودة ${day}.docx`;
}

export async function buildDraftDocx(text: string, docType: string): Promise<Blob> {
  const { AlignmentType, Document, Footer, Header, Packer, PageNumber, Paragraph, TextRun } = await import("docx");

  const run = (value: string, extra: { bold?: boolean; size?: number; color?: string } = {}) =>
    new TextRun({ text: value, font: FONT, rightToLeft: true, size: extra.size ?? BODY_SIZE, bold: extra.bold, color: extra.color });

  const lines = text.replace(/\r\n?/g, "\n").split("\n");
  // أول سطر قصير هو عنوان المستند نفسه: يصير العنوان، وإلا فعنوان النوع.
  const firstIndex = lines.findIndex((line) => line.trim());
  const first = firstIndex >= 0 ? lines[firstIndex].trim() : "";
  const firstIsTitle = first.length > 0 && first.length <= 80 && !/[.؛،:]$/.test(first);
  const title = firstIsTitle ? first : docType;
  if (firstIsTitle) lines.splice(firstIndex, 1);
  const body: InstanceType<typeof Paragraph>[] = [
    new Paragraph({
      bidirectional: true,
      alignment: AlignmentType.CENTER,
      spacing: { after: 280 },
      children: [run(title, { bold: true, size: TITLE_SIZE })],
    }),
  ];

  let blank = 0;
  for (const raw of lines) {
    const line = raw.trimEnd();
    if (!line.trim()) {
      blank += 1;
      continue;
    }
    const heading = isHeading(line);
    body.push(
      new Paragraph({
        bidirectional: true,
        alignment: AlignmentType.START,
        spacing: { before: heading || blank ? 200 : 0, after: heading ? 80 : 120, line: 360 },
        keepNext: heading,
        children: [run(line.trim(), { bold: heading })],
      }),
    );
    blank = 0;
  }

  const doc = new Document({
    creator: "LEGAL BRAIN",
    title: docType,
    styles: { default: { document: { run: { font: FONT, rightToLeft: true, size: BODY_SIZE } } } },
    sections: [
      {
        properties: {
          page: {
            size: { width: 11906, height: 16838 }, // A4
            margin: { top: 1440, bottom: 1440, left: 1300, right: 1300 },
          },
        },
        headers: {
          default: new Header({
            children: [
              new Paragraph({
                bidirectional: true,
                alignment: AlignmentType.CENTER,
                children: [run("مسودة للمراجعة البشرية — غير معتمدة", { size: 18, color: "8A5A00" })],
              }),
            ],
          }),
        },
        footers: {
          default: new Footer({
            children: [
              new Paragraph({
                alignment: AlignmentType.CENTER,
                children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18 })],
              }),
            ],
          }),
        },
        children: body,
      },
    ],
  });
  return Packer.toBlob(doc);
}

export async function downloadDraftDocx(text: string, docType: string): Promise<void> {
  const blob = await buildDraftDocx(text, docType);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = draftFileName(docType);
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
