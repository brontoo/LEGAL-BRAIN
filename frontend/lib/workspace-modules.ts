export const modules = {
  files: { name: ["All files", "كل الملفات"], group: "management", icon: "Files", summary: ["One list of contracts, cases, corporate records, mail and workpapers, filtered by type.", "قائمة واحدة للعقود والقضايا وسجلات الشركات والبريد وأوراق العمل، مفلترة بالنوع."], views: [] },
  chat: { name: ["Legal Assistant", "المساعد القانوني"], group: "workspace", icon: "MessagesSquare", summary: ["Research a question, review citations and continue prior conversations.", "ابحث في مسألة قانونية وراجع الاستشهادات وتابع محادثاتك."], views: [["Conversations","المحادثات"],["Evidence and citations","الأدلة والاستشهادات"]] },
  office: { name: ["Intelligent Law Office", "مكتب المحاماة الذكي"], group: "workspace", icon: "UsersRound", summary: ["Find the specialist responsible for your next step.", "تعرّف على الاختصاصي المسؤول عن خطوتك التالية."], views: [] },
  library: { name: ["Knowledge Hub", "مركز المعرفة"], group: "research", icon: "LibraryBig", summary: ["Find legal authorities, inspect original passages and verify provenance.", "ابحث عن المراجع القانونية وافحص النصوص الأصلية وسلسلة مصادرها."], views: [["Legal research","البحث القانوني"],["Source provenance","سند المصدر"],["Knowledge administration","إدارة المعرفة"]] },
  workspace: { name: ["Drafting Studio", "استوديو الصياغة"], group: "research", icon: "FilePenLine", summary: ["Draft, revise and review documents with version-bound evidence.", "أنشئ المستندات وراجعها ونقّحها بأدلة مرتبطة بالإصدار."], views: [["Documents","المستندات"],["Editor","المحرر"],["Review and comparison","المراجعة والمقارنة"]] },
  contracts: { name: ["Contracts", "العقود"], group: "management", icon: "Files", summary: ["Follow contracts, approvals, obligations and renewal windows.", "تابع العقود والاعتمادات والالتزامات وفترات التجديد."], views: [["Contract register","سجل العقود"],["Obligations","الالتزامات"],["Renewals","التجديدات"]] },
  litigation: { name: ["Litigation", "التقاضي"], group: "management", icon: "Scale", summary: ["Manage case files, proceedings, evidence and upcoming hearings.", "أدر ملفات القضايا والإجراءات والأدلة والجلسات المقبلة."], views: [["Case register","سجل القضايا"],["Proceedings","الإجراءات"],["Hearings","الجلسات"]] },
  corporate: { name: ["Corporate Affairs", "شؤون الشركات"], group: "management", icon: "Building2", summary: ["Review entities, governance records, licences and signatory authority.", "راجع الكيانات وسجلات الحوكمة والرخص وصلاحيات التوقيع."], views: [["Entities","الكيانات"],["Licences and appointments","الرخص والتعيينات"],["Transactions","المعاملات"]] },
  mail: { name: ["Legal Mail", "البريد القانوني"], group: "management", icon: "Mail", summary: ["Review correspondence, evidence and follow-up actions.", "راجع المراسلات والأدلة وإجراءات المتابعة."], views: [["Correspondence","المراسلات"],["Follow-ups","المتابعات"],["Outbound review","مراجعة المراسلات الصادرة"]] },
  workpapers: { name: ["Workpapers", "أوراق العمل"], group: "management", icon: "Table2", summary: ["Maintain legal registers and linked working records.", "أدر السجلات القانونية وأوراق العمل المرتبطة بها."], views: [["Connected registers","السجلات المرتبطة"],["Custom workpapers","أوراق عمل مخصصة"],["Import and export","الاستيراد والتصدير"]] },
  operations: { name: ["Legal Operations", "العمليات القانونية"], group: "operations", icon: "CalendarDays", summary: ["Plan deadlines, assign work and review internal requests.", "خطط للمواعيد وأسند المهام وراجع الطلبات الداخلية."], views: [["Calendar","التقويم"],["My tasks","مهامي"],["Internal requests","الطلبات الداخلية"],["Notifications","الإشعارات"]] },
} as const;

export type ModuleId = keyof typeof modules;
export type Words = readonly [string, string];
export function isModule(value: string): value is ModuleId {
  return Object.hasOwn(modules, value);
}

/**
 * Four hubs are the primary navigation layer. Modules keep their existing
 * ids, groups, icons and summaries; this is only a grouping read on top of
 * them, so callers cannot drift from the real module map.
 */
export type HubId = "work" | "research" | "files" | "operations";

export const hubs = [
  {
    id: "work",
    name: ["Work", "اعمل"],
    description: ["Assistant, drafting and review.", "المساعد والصياغة والمراجعة."],
    icon: "MessagesSquare",
    modules: ["workspace"],
  },
  {
    id: "research",
    name: ["Research", "ابحث"],
    description: ["Authorities, passages and sources.", "المراجع والمقاطع ومصادرها."],
    icon: "LibraryBig",
    modules: ["library"],
  },
  {
    id: "files",
    name: ["Files", "الملفات"],
    description: ["Contracts, cases, corporate and mail.", "العقود والقضايا والشركات والبريد."],
    icon: "Files",
    modules: ["files", "contracts", "litigation", "corporate", "mail", "workpapers"],
  },
  {
    id: "operations",
    name: ["Operations", "تابِع"],
    description: ["Deadlines, tasks and internal requests.", "المواعيد والمهام والطلبات."],
    icon: "CalendarDays",
    modules: ["operations"],
  },
] as const satisfies readonly {
  id: HubId;
  name: Words;
  description: Words;
  icon: string;
  modules: readonly ModuleId[];
}[];

export function hubForModule(module: ModuleId): HubId | undefined {
  return hubs.find(hub => (hub.modules as readonly ModuleId[]).includes(module))?.id;
}
