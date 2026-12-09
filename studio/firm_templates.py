"""Firm-practice structures for the Drafting Studio.

Built from the structure and wording habits of the owner's own contracts and notices.
Nothing here carries client data: names, amounts, ids, dates and references are placeholders.
Statutory references are drafting candidates and must be checked against the current text before use.
"""

STATUS = "FIRM_PRACTICE_TEMPLATE"

NEW_TYPES = {
    "contract": [
        ("investment", "Investment agreement", "عقد استثمار"),
        ("commission_sharing", "Commission sharing agreement", "اتفاقية تقاسم عمولة"),
        ("sale_mou", "Preliminary property sale agreement", "عقد بيع مبدئي لعقار"),
        ("employment", "Employment contract", "عقد عمل"),
        ("legal_services", "Legal services agreement", "اتفاقية خدمات قانونية"),
        ("repayment_undertaking", "Undertaking to repay", "تعهد بالسداد"),
        ("non_compete", "Non-compete undertaking", "تعهد بعدم المنافسة"),
    ],
    "corporate": [
        ("share_assignment", "Share assignment and constitution amendment", "تنازل عن حصص وتعديل عقد التأسيس"),
    ],
    "advisory": [
        ("notice_payment", "Payment demand notice", "إنذار بسداد مبلغ"),
        ("notice_performance", "Notice to perform a contract", "إنذار بتنفيذ التزام تعاقدي"),
        ("notice_employment_dues", "Employment dues notice", "إنذار بسداد مستحقات عمالية"),
        ("notice_rent_increase", "Rent increase notice", "إنذار بتعديل القيمة الإيجارية"),
        ("notice_non_renewal", "Lease non-renewal and vacate notice", "إنذار بعدم تجديد عقد الإيجار والإخلاء"),
        ("notice_eviction", "Lease termination and eviction notice", "إنذار بفسخ عقد الإيجار والإخلاء"),
    ],
}

# Reused names keep the intake field mapping in templates.assemble working.
PARTIES = ("Parties and capacity", "الأطراف والصفة")
SIGN = ("Signatures", "التوقيعات")
GENERAL = ("General provisions", "أحكام عامة")
LAW = ("Governing law and disputes", "القانون وتسوية المنازعات")
NOTICE_FROM = ("To and from", "المرسل والمرسل إليه")
NOTICE_SUBJECT = ("Subject and reference", "الموضوع والمرجع")
NOTICE_FACTS = ("Background", "الوقائع")
NOTICE_DEMAND = ("Demand and response", "المطالبة والرد")
NOTICE_RIGHTS = ("Consequences and reservation of rights", "الأثر وحفظ الحقوق")

SECTIONS_BY_TYPE = {
    "investment": [PARTIES, ("Recitals", "التمهيد"), ("Subject and amount", "موضوع العقد والمبلغ"),
                   ("Return and payment", "العائد وطريقة السداد"), ("Security", "الضمانات"),
                   ("Use of funds and reporting", "استخدام المبلغ والتقارير"),
                   ("Term, renewal and termination", "المدة والتجديد والإنهاء"), LAW, GENERAL, SIGN],
    "commission_sharing": [PARTIES, ("Purpose", "الغرض"), ("Commission structure", "هيكل العمولة وتوزيعها"),
                           ("Payment terms", "شروط السداد"), ("Term and post-term protection", "المدة وحماية ما بعد الانتهاء"),
                           ("Independent status and compliance", "الاستقلال والامتثال"),
                           ("Confidentiality and non-circumvention", "السرية وعدم الالتفاف"), LAW, SIGN],
    "sale_mou": [PARTIES, ("Property and price", "العقار والثمن"), ("Deposit and payment schedule", "الدفعة المقدمة وجدول السداد"),
                 ("Seller undertakings", "التزامات البائع"), ("Buyer undertakings", "التزامات المشتري"),
                 ("Transfer", "نقل الملكية"), ("Default and compensation", "الإخلال والتعويض"),
                 ("Agency role and disclaimer", "دور الوسيط وإخلاء المسؤولية"), LAW, SIGN],
    "employment": [PARTIES, ("Role", "الوظيفة"), ("Compensation and benefits", "الأجر والمزايا"),
                   ("Working hours and probation", "ساعات العمل وفترة التجربة"),
                   ("Conduct and confidentiality", "السلوك والسرية"), ("Term and termination", "المدة وإنهاء العقد"),
                   LAW, SIGN],
    "legal_services": [PARTIES, ("Scope of services", "نطاق الخدمات"), ("Fees and expenses", "الأتعاب والمصروفات"),
                       ("Client duties", "التزامات العميل"), ("Confidentiality and conflicts", "السرية وتعارض المصالح"),
                       ("Term and termination", "المدة والإنهاء"), LAW, SIGN],
    "repayment_undertaking": [("Undertaking party", "بيانات المتعهد"), ("Basis of the undertaking", "أساس التعهد"),
                              ("Amount and due date", "المبلغ وموعد السداد"), ("Effect and breach", "الأثر والإخلال"),
                              SIGN],
    "non_compete": [("Undertaking party", "بيانات المتعهد"), ("Awareness of the legal basis", "الإقرار بالعلم بالأساس القانوني"),
                    ("Restricted activity, area and period", "النشاط والنطاق والمدة"),
                    ("Remedies", "الجزاء والتعويض"), SIGN],
    "share_assignment": [PARTIES, ("Company details", "بيانات الشركة"), ("Assignment of shares", "التنازل عن الحصص"),
                         ("Resulting capital and shareholding", "رأس المال والحصص بعد التعديل"),
                         ("Management and authority", "الإدارة والصلاحيات"), ("Settlement of rights", "تسوية الحقوق"), SIGN],
    "notice_payment": [NOTICE_FROM, NOTICE_SUBJECT, NOTICE_FACTS, NOTICE_DEMAND, NOTICE_RIGHTS],
    "notice_performance": [NOTICE_FROM, NOTICE_SUBJECT, NOTICE_FACTS, NOTICE_DEMAND, NOTICE_RIGHTS],
    "notice_employment_dues": [NOTICE_FROM, NOTICE_SUBJECT, NOTICE_FACTS, NOTICE_DEMAND, NOTICE_RIGHTS],
    "notice_rent_increase": [NOTICE_FROM, NOTICE_SUBJECT, NOTICE_FACTS, NOTICE_DEMAND, NOTICE_RIGHTS],
    "notice_non_renewal": [NOTICE_FROM, NOTICE_SUBJECT, NOTICE_FACTS, NOTICE_DEMAND, NOTICE_RIGHTS],
    "notice_eviction": [NOTICE_FROM, NOTICE_SUBJECT, NOTICE_FACTS, NOTICE_DEMAND, NOTICE_RIGHTS],
}

# (kind, English section label) -> (English text, Arabic text). Used when the intake gives nothing for the section.
SKELETON = {}


def _s(kind, section, en, ar):
    SKELETON[(kind, section)] = (en, ar)


# ---- notices ----------------------------------------------------------------
def _notice_from(kind, notifier_en, notifier_ar, recipient_en, recipient_ar):
    _s(kind, "To and from",
       f"Date: [date]\nFrom: [name], [nationality], Emirates ID [number] ({notifier_en}), address [address], email [email].\n"
       f"Against: [name or company], [nationality or licence no.], ({recipient_en}), address [address], email [email].",
       f"التاريخ: [التاريخ]\nمقدم من: [الاسم] – [الجنسية] – هوية إماراتية رقم [الرقم] ({notifier_ar})، العنوان: [العنوان]، البريد الإلكتروني: [البريد].\n"
       f"ضد: [الاسم أو الشركة] – [الجنسية أو رقم الرخصة] ({recipient_ar})، العنوان: [العنوان]، البريد الإلكتروني: [البريد].")


_notice_from("notice_payment", "the Notifier", "المنذِر", "the Addressee", "المنذَر إليه")
_s("notice_payment", "Subject and reference",
   "Subject: Formal notice to pay AED [amount] ([amount in words]) due under [contract, invoice or cheque reference].",
   "الموضوع: إنذار قانوني بسداد مبلغ وقدره [المبلغ] درهم ([المبلغ كتابة]) المستحق بموجب [العقد أو الفاتورة أو الشيك رقم].")
_s("notice_payment", "Background",
   "Under [the agreement or dealings between us dated [date]], the Notifier performed [obligation] in full. The Addressee "
   "[issued cheque no. [no.] for AED [amount], which was returned for [reason] / failed to pay invoice no. [no.]]. The amount "
   "remains unpaid despite [reminders on [dates]].",
   "بموجب [الاتفاق أو التعاملات بين الطرفين بتاريخ [التاريخ]]، أتم المنذر [الالتزام] على أكمل وجه. ولكن المنذر إليه "
   "[أصدر الشيك رقم [الرقم] بمبلغ [المبلغ] درهم وارتد لسبب [السبب] / امتنع عن سداد الفاتورة رقم [الرقم]]، ولم يُسدَّد المبلغ "
   "رغم [التذكيرات المؤرخة [التواريخ]].")
_s("notice_payment", "Demand and response",
   "You are required to pay AED [amount] in full by [bank transfer to [account]] within [number] days of receiving this notice.",
   "وعليه ننذركم بسداد كامل المبلغ وقدره [المبلغ] درهم عن طريق [التحويل البنكي إلى الحساب [الحساب]] خلال [العدد] أيام من تاريخ تسلّمكم هذا الإنذار.")
_s("notice_payment", "Consequences and reservation of rights",
   "Failing that, the Notifier will take all legal action without further notice, including claiming the amount, "
   "compensation, court fees and legal fees [and, where a cheque was returned, the criminal complaint available under the "
   "applicable law, to be confirmed]. This notice is served without prejudice to all other rights.",
   "وفي حال عدم الامتثال، سيتخذ المنذر كافة الإجراءات القانونية دون إخطار آخر، بما في ذلك المطالبة بالمبلغ والتعويض والرسوم وأتعاب المحاماة "
   "[وعند ارتداد الشيك، اتخاذ الإجراء الجزائي المتاح وفق القانون النافذ، يُراجع قبل الإصدار]. ويُرسل هذا الإنذار دون الإخلال بأي حق آخر. وقد أعذر من أنذر.")

_notice_from("notice_performance", "the Notifier", "المنذِر", "the Addressee", "المنذَر إليه")
_s("notice_performance", "Subject and reference",
   "Subject: Notice to perform the obligations under [agreement name and number] dated [date].",
   "الموضوع: إنذار بتنفيذ الالتزامات الواردة في [اسم الاتفاقية ورقمها] المؤرخة في [التاريخ].")
_s("notice_performance", "Background",
   "The parties signed [agreement] under which the Addressee undertook to [obligation]. The Notifier performed its side "
   "[and is ready to complete]. The Addressee has refused or failed to perform since [date].",
   "أبرم الطرفان [الاتفاقية] وتعهد بموجبها المنذر إليه بـ [الالتزام]. وقد نفّذ المنذر التزاماته [وهو جاهز لاستكمال التنفيذ]، "
   "بينما امتنع المنذر إليه أو تخلف عن التنفيذ منذ [التاريخ].")
_s("notice_performance", "Demand and response",
   "The Notifier calls on you to perform [obligation] within [number] days of receiving this notice.",
   "ينذركم المنذر بالمضي في تنفيذ [الالتزام] خلال [العدد] أيام من تاريخ بلوغ هذا الإنذار إليكم.")
_s("notice_performance", "Consequences and reservation of rights",
   "If you persist in refusing, the Notifier will treat it as [the consequence set by the agreement, for example forfeiture of "
   "the security amount], and will take the legal steps to protect its rights, including compensation. This is a final notice "
   "and all rights are reserved.",
   "وفي حال الاستمرار في الرفض، يعتبر المنذر ذلك [الأثر المنصوص عليه في الاتفاقية، مثل التنازل عن مبلغ الضمان]، "
   "وسيتخذ الإجراءات القانونية لحفظ حقوقه بما فيها التعويض. ويُعتبر هذا الإنذار إشعاراً نهائياً مع حفظ كافة الحقوق.")

_notice_from("notice_employment_dues", "the Employee", "العامل", "the Employer", "صاحب العمل")
_s("notice_employment_dues", "Subject and reference",
   "Subject: Final notice to pay overdue salaries and commission of AED [amount] for [months].",
   "الموضوع: إنذار قانوني نهائي بسداد رواتب وعمولة متأخرة وقدرها [المبلغ] درهم عن [الأشهر].")
_s("notice_employment_dues", "Background",
   "An employment relationship exists under [contract] since [date]. The Employee kept performing the duties in good faith "
   "with no breach or disciplinary record. The Employer did not pay [salary for months] and [commission on transaction [ref]], "
   "which its management acknowledged as payable [on [date]].",
   "تقوم علاقة العمل بموجب [العقد] منذ [التاريخ]. واستمر العامل في أداء مهامه بحسن نية ودون إخلال أو جزاءات. "
   "وامتنع صاحب العمل عن سداد [رواتب أشهر] و[عمولة الصفقة [المرجع]]، وقد أقرّت إدارته باستحقاقها [بتاريخ [التاريخ]].")
_s("notice_employment_dues", "Demand and response",
   "The Employer has a final period of [number] working days from receipt to pay AED [amount] by a documented payment method.",
   "نمهلكم مهلة نهائية مدتها [العدد] أيام عمل من تاريخ الاستلام لسداد مبلغ [المبلغ] درهم بوسيلة دفع رسمية ومثبتة.")
_s("notice_employment_dues", "Consequences and reservation of rights",
   "Failing payment, the Employee will refer the matter to [the competent labour authority or court under the applicable labour "
   "law, to be confirmed] and claim the dues, damages, fees and costs. Served without prejudice to all rights.",
   "وفي حال عدم السداد، سيتقدم العامل إلى [الجهة أو المحكمة العمالية المختصة وفق قانون العمل النافذ، يُراجع] للمطالبة بالمستحقات والتعويض والرسوم والأتعاب. "
   "ويُرسل هذا الإنذار حفظاً لكافة الحقوق.")

_notice_from("notice_rent_increase", "the Landlord", "المؤجر", "the Tenant", "المستأجر")
_s("notice_rent_increase", "Subject and reference",
   "Subject: Notice of rent adjustment on renewal of the tenancy.\nReference: lease no. [no.] dated [date], premises [address], Ejari no. [no.].",
   "الموضوع: إنذار قانوني بتعديل القيمة الإيجارية عند تجديد عقد الإيجار.\nالمرجع: عقد الإيجار رقم [الرقم] المؤرخ [التاريخ]، العين المؤجرة [العنوان]، رقم إيجاري [الرقم].")
_s("notice_rent_increase", "Background",
   "The lease expires on [date]. The Landlord wishes to renew for a term from [date] to [date] at an annual rent of AED [new rent] "
   "instead of AED [current rent]. [Basis for the new rent: rental index or comparable rents, to be attached.]",
   "ينتهي عقد الإيجار بتاريخ [التاريخ]. ويرغب المؤجر في تجديده لمدة من [التاريخ] إلى [التاريخ] بأجرة سنوية قدرها [الأجرة الجديدة] درهم "
   "بدلاً من [الأجرة الحالية] درهم. [أساس الأجرة الجديدة: المؤشر الإيجاري أو إيجارات مماثلة، يُرفق.]")
_s("notice_rent_increase", "Demand and response",
   "Please reply, accepting the new rent, within [15] days of receiving this notice so a new lease can be signed.",
   "نرجو الرد بالموافقة على القيمة الإيجارية الجديدة خلال [15] يوماً من تاريخ استلام هذا الإنذار تمهيداً لإبرام عقد إيجار جديد.")
_s("notice_rent_increase", "Consequences and reservation of rights",
   "If there is no reply, or you refuse, the Landlord may apply to [the rental disputes body of the emirate] to fix the fair "
   "rent or for an eviction decision as the law allows. [Check the notice period and the increase rules of the emirate before issue.]",
   "وفي حال عدم الرد أو عدم الموافقة، قد يلجأ المؤجر إلى [جهة فض المنازعات الإيجارية في الإمارة] لتحديد بدل المثل أو لاستصدار قرار بالإخلاء وفق القانون. "
   "[تُراجع مدة الإخطار وضوابط الزيادة في الإمارة قبل الإصدار.]")

_notice_from("notice_non_renewal", "the Lessor", "المؤجر", "the Lessee", "المستأجر")
_s("notice_non_renewal", "Subject and reference",
   "Subject: Notice of non-renewal of the tenancy for unit [no.], [building], and vacating on expiry.",
   "الموضوع: إنذار بعدم تجديد عقد الإيجار للوحدة رقم [الرقم] في [المبنى] وإخلاء العين عند انتهاء المدة.")
_s("notice_non_renewal", "Background",
   "Under tenancy contract no. [no.] for a fixed term from [date] to [date] at annual rent AED [amount], the Lessor does not wish "
   "to renew. The tenancy ends on [expiry date] and is not renewed, extended or deemed renewed, expressly or impliedly. "
   "This is served under [article and law of the emirate on the notice period before expiry, to be confirmed] and the contract's notice clause.",
   "بموجب عقد الإيجار رقم [الرقم] لمدة محددة من [التاريخ] إلى [التاريخ] بأجرة سنوية [المبلغ] درهم، لا يرغب المؤجر في التجديد. "
   "وتنتهي العلاقة الإيجارية في [تاريخ الانتهاء] ولا يتجدد العقد ولا يمتد ولا يُعتبر مجدداً صراحة أو ضمناً. "
   "ويصدر هذا الإنذار استناداً إلى [المادة والقانون المنظم لمدة الإخطار قبل الانتهاء في الإمارة، يُراجع] وبند الإخطار في العقد.")
_s("notice_non_renewal", "Demand and response",
   "Vacate and hand over the premises on or before [date], free of persons and belongings and in the original condition subject to "
   "ordinary wear, with all keys and access cards. Settle all rent, utility, service and cooling charges to the handover date and "
   "give proof of clearance and cancellation of services.",
   "يُطلب إخلاء العين وتسليمها في موعد أقصاه [التاريخ] خالية من الأشخاص والمنقولات وبحالتها الأصلية عدا الاستهلاك العادي، مع تسليم جميع المفاتيح وبطاقات الدخول. "
   "وسداد كافة مستحقات الإيجار والمرافق والخدمات والتبريد حتى تاريخ التسليم وتقديم ما يثبت المخالصة وإلغاء الخدمات.")
_s("notice_non_renewal", "Consequences and reservation of rights",
   "If the premises are not vacated, the Lessor will apply to [the rental disputes body] for eviction and claim rent for the "
   "period of overstay, damages, fees and costs. All rights are reserved.",
   "وإذا لم يتم الإخلاء، سيتقدم المؤجر إلى [جهة فض المنازعات الإيجارية] لطلب الإخلاء والمطالبة بالأجرة عن مدة التأخير والتعويض والرسوم والأتعاب، مع حفظ كافة الحقوق.")

_s("notice_eviction", "To and from",
   "Date: [date]\nFrom: [landlord name], Emirates ID [no.] (Landlord) [and [agent company] (Landlord's agent)].\n"
   "Against: [tenant name], Emirates ID [no.] (Tenant) [and any representatives of the Tenant].",
   "التاريخ: [التاريخ]\nمقدم من: [اسم المؤجر] – هوية إماراتية رقم [الرقم] (المؤجر) [و[شركة الوكيل العقاري] (الوكيل العقاري)].\n"
   "ضد: [اسم المستأجر] – هوية إماراتية رقم [الرقم] (المستأجر) [وأي وكلاء عن المستأجر].")
_s("notice_eviction", "Subject and reference",
   "Subject: Notice of termination of the lease and eviction for breach of the law and the contract.\nReference: lease dated [date], Ejari no. [no.], unit [no.] in [building], [area], annual rent AED [amount] payable [terms].",
   "الموضوع: إنذار قانوني بفسخ عقد الإيجار وإخلاء العين المؤجرة لمخالفة أحكام القانون والعقد.\nالمرجع: عقد الإيجار المؤرخ [التاريخ]، رقم إيجاري [الرقم]، الوحدة رقم [الرقم] في [المبنى]، [المنطقة]، أجرة سنوية [المبلغ] درهم تُسدد [الطريقة].")
_s("notice_eviction", "Background",
   "The Landlord has learned that the Tenant committed the following material breaches: [1. breach, with evidence]; [2. breach, with evidence]. "
   "These breaches are [not capable of remedy]. They entitle the Landlord to terminate under [article of the applicable lease law, to be confirmed].",
   "نما إلى علم المؤجر ارتكاب المستأجر مخالفات جوهرية تتمثل في: [1. المخالفة وأدلتها]؛ [2. المخالفة وأدلتها]. "
   "وهذه المخالفات [لا يمكن تصحيحها]، وتمنح المؤجر حق الفسخ استناداً إلى [المادة من قانون الإيجار النافذ، تُراجع].")
_s("notice_eviction", "Demand and response",
   "The Landlord formally terminates the lease with effect from [date] and requires the Tenant to vacate and hand over the "
   "premises, free of persons and in the condition received, within [7] days of notice.",
   "نُخطركم رسمياً بفسخ عقد الإيجار اعتباراً من [التاريخ]، ونطالبكم بإخلاء العين المؤجرة وتسليمها خالية من الشواغل وبالحالة التي استلمتموها عليها خلال [7] أيام من تاريخ التبلغ.")
_s("notice_eviction", "Consequences and reservation of rights",
   "If you do not comply, the Landlord will file an urgent eviction claim before [the rental disputes body], with all fees and legal "
   "costs on you. The Landlord reserves the right to claim returned cheques, arrears and damages to the premises.",
   "وفي حال عدم الامتثال، سنتقدم بدعوى إخلاء مستعجلة أمام [جهة فض المنازعات الإيجارية] مع تحميلكم الرسوم والمصاريف وأتعاب المحاماة، ونحتفظ بحقنا في المطالبة بقيمة الشيكات المرتجعة والمتأخرات وتعويض أضرار العين. وقد أعذر من أنذر.")

# ---- contracts ----------------------------------------------------------------
_s("investment", "Parties and capacity",
   "This agreement is made on [date] in [emirate] between: (1) First Party: [company], licence no. [no.], represented by [name], "
   "[nationality], Emirates ID [no.], as manager and authorised signatory [and the individual guarantor [name], ID [no.]]; "
   "address [address], mobile [no.], email [email]. And (2) Second Party: [investor], [nationality], passport or ID no. [no.].",
   "تحرر هذا العقد بتاريخ [التاريخ] في إمارة [الإمارة] بين: (1) الطرف الأول: [الشركة] رخصة تجارية رقم [الرقم] ويمثلها [الاسم] – [الجنسية] – هوية رقم [الرقم] "
   "بصفته المدير والمخول بالتوقيع [والضامن الشخصي [الاسم] هوية رقم [الرقم]]، العنوان: [العنوان]، الجوال: [الرقم]، البريد: [البريد]. "
   "و(2) الطرف الثاني: [المستثمر] – [الجنسية] – رقم الهوية أو جواز السفر [الرقم].")
_s("investment", "Recitals",
   "The First Party carries on [activity] under the applicable laws. The parties wish to regulate the investment of the amount below. "
   "The recitals form an integral part of this agreement and are read with it.",
   "يمارس الطرف الأول نشاط [النشاط] وفق القوانين المرعية. ويرغب الطرفان في تنظيم استثمار المبلغ الوارد أدناه. وتُعتبر المقدمة جزءاً لا يتجزأ من هذا العقد يُقرأ ويُفسَّر معه.")
_s("investment", "Subject and amount",
   "The Second Party delivers to the First Party AED [amount] ([in words]) to invest in [purpose and area].",
   "يسلّم الطرف الثاني للطرف الأول مبلغاً قدره [المبلغ] درهم ([كتابة]) بغرض استثماره في [الغرض والمنطقة].")
_s("investment", "Return and payment",
   "The First Party shall pay AED [total] after [period] from signing, being the principal AED [amount] and a fixed return of AED [return]. "
   "Payment is by bank transfer to the account the Second Party gives in writing, immediately on expiry of the period. [The return is fixed, not an estimate: confirm that wording with the client.]",
   "يلتزم الطرف الأول بسداد مبلغ [الإجمالي] درهم بعد مرور [المدة] من تاريخ التوقيع، ويشمل أصل الاستثمار [المبلغ] درهم وعائداً ثابتاً [العائد] درهم. "
   "ويتم السداد بحوالة بنكية إلى الحساب الذي يحدده الطرف الثاني كتابة فور انقضاء المدة. [العائد ثابت وغير تقريبي: يُؤكَّد هذا النص مع الموكل.]")
_s("investment", "Security",
   "The First Party gives a receipt for the amount on receipt and a security cheque for AED [amount] drawn on [account holder]. "
   "The Second Party returns the original cheque immediately on receiving the full amount and return, and shall not present, endorse, "
   "circulate or pledge it except on the First Party's express breach of a material obligation.",
   "يسلّم الطرف الأول إيصالاً بالمبلغ فور استلامه وشيك ضمان بمبلغ [المبلغ] درهم من حساب [صاحب الحساب]. "
   "ويُعيد الطرف الثاني أصل الشيك فور استلام كامل المبلغ والعائد، ولا يجوز له تقديمه للصرف أو تظهيره أو تداوله أو رهنه إلا عند إخلال الطرف الأول الصريح بالتزام جوهري.")
_s("investment", "Use of funds and reporting",
   "The First Party shall use the amount only for the stated purpose, not for unlawful or unlicensed activity, shall not assign or "
   "securitise the investment without written consent, and shall send a written report at mid-term on the use of funds and the expected payment position.",
   "يلتزم الطرف الأول باستخدام المبلغ في الغرض المحدد فقط ودون أي نشاط مخالف أو غير مرخص، وبعدم تحويل الاستثمار أو توريقه دون موافقة خطية، وبإرسال تقرير كتابي عند منتصف المدة عن كيفية الاستثمار والموقف المالي المتوقع للسداد.")
_s("investment", "Term, renewal and termination",
   "The agreement ends automatically on full payment. Unless either party notifies the other at least [10] days before the due date, "
   "it renews for a like period on the same terms [and the Second Party earns the return for the first period at once]. Force majeure "
   "excuses delay only if notified within [7] days; the principal is always returned.",
   "ينتهي العقد تلقائياً بسداد كامل المبلغ المستحق. وما لم يخطر أحد الطرفين الآخر قبل [10] أيام على الأقل من تاريخ الاستحقاق، يتجدد العقد لمدة مماثلة بنفس الشروط [مع استحقاق الطرف الثاني للعائد عن الفترة الأولى مباشرة]. "
   "ولا تُعفي القوة القاهرة إلا بإخطار خلال [7] أيام، ويبقى رد أصل المبلغ واجباً في جميع الأحوال.")

_s("commission_sharing", "Parties and capacity",
   "Between the Agency (First Party): [company], licence no. [no.], and the Second Party (Introducing Company): [company], licence no. [no.], "
   "each licensed to practise real estate brokerage [RERA/ADREC/DLD permit nos.].",
   "بين الوكالة (الطرف الأول): [الشركة] رخصة رقم [الرقم]، والطرف الثاني (الشركة المُحيلة): [الشركة] رخصة رقم [الرقم]، وكلاهما مرخص لمزاولة الوساطة العقارية [أرقام تصاريح الجهات الرقابية].")
_s("commission_sharing", "Purpose",
   "The Second Party has access to potential buyers, investors and clients. This agreement regulates the commission relationship on transactions it introduces to the Agency.",
   "يتوفر لدى الطرف الثاني عملاء ومشترون ومستثمرون محتملون. وتنظم هذه الاتفاقية علاقة العمولة عن الصفقات التي يحيلها إلى الوكالة.")
_s("commission_sharing", "Commission structure",
   "Gross Commission is the total brokerage commission for a transaction. Net Commission is the Gross Commission actually received after "
   "[developer or third-party deductions]. On a closed transaction, the Net Commission is split: [X]% Agency, [Y]% Second Party, [Z]% Sales Agent who handled the client. "
   "No commission is payable on a transaction that is cancelled or whose commission is not received. The Sales Agent is designated in writing per transaction. Percentages change only by written agreement.",
   "العمولة الإجمالية هي إجمالي عمولة الوساطة عن الصفقة، وصافي العمولة هو ما تتسلمه الوكالة فعلياً بعد [خصومات المطوّر أو الغير]. وعند إتمام الصفقة يُقسَّم الصافي: [س]% للوكالة، [ص]% للطرف الثاني، [ع]% لمندوب المبيعات الذي تعامل مع العميل. "
   "ولا تستحق عمولة عن صفقة ملغاة أو لم تُحصَّل عمولتها. ويُعيَّن مندوب المبيعات كتابة لكل صفقة، ولا تُعدَّل النسب إلا باتفاق كتابي.")
_s("commission_sharing", "Payment terms",
   "The Agency calculates the Net Commission on receipt and pays each share within [number] days, after deducting taxes, fees and any amounts due to it. "
   "The Agency has no duty to pay the Sales Agent directly unless agreed in writing.",
   "تحتسب الوكالة صافي العمولة عند استلامها وتسدد كل حصة خلال [العدد] أيام بعد خصم الضرائب والرسوم وأي مبالغ مستحقة لها، ولا تلتزم بالسداد لمندوب المبيعات مباشرة ما لم يُتفق كتابة على غير ذلك.")
_s("commission_sharing", "Term and post-term protection",
   "Valid for [six (6)] months from the effective date, renewing automatically for like periods. After expiry or termination the Second Party and the "
   "Sales Agent keep their share on every transaction introduced during the term, whenever it closes.",
   "مدة الاتفاقية [ستة (6)] أشهر من تاريخ السريان وتتجدد تلقائياً لمدد مماثلة. وبعد الانتهاء أو الإنهاء يحتفظ الطرف الثاني ومندوب المبيعات بحصتهما عن كل صفقة أُحيلت خلال المدة مهما تأخر إتمامها.")
_s("commission_sharing", "Independent status and compliance",
   "The parties are independent contractors. The Second Party cannot bind or represent the Agency. The Second Party warrants that it and any Sales Agent hold the required licences and permits for brokerage in the relevant emirate.",
   "العلاقة بين الطرفين علاقة متعاقدين مستقلين، ولا يملك الطرف الثاني سلطة إلزام الوكالة أو تمثيلها. ويقر الطرف الثاني بأنه ومندوب المبيعات حاصلان على التراخيص والتصاريح اللازمة للوساطة في الإمارة المعنية.")
_s("commission_sharing", "Confidentiality and non-circumvention",
   "Each party keeps client, deal and commission information confidential and shall not bypass the other to deal directly with an introduced client, developer or property for [24] months.",
   "يلتزم كل طرف بسرية بيانات العملاء والصفقات والعمولات وبعدم الالتفاف على الطرف الآخر بالتعامل المباشر مع العميل أو المطوّر أو العقار المُحال لمدة [24] شهراً.")

_s("sale_mou", "Parties and capacity",
   "Seller: [name], [nationality], ID [no.]. Buyer: [name], [nationality], ID [no.]. Agency: [company], licence no. [no.]. "
   "The introduction is part of this agreement.",
   "البائع: [الاسم] – [الجنسية] – هوية رقم [الرقم]. المشتري: [الاسم] – [الجنسية] – هوية رقم [الرقم]. الوسيط العقاري: [الشركة] رخصة رقم [الرقم]. وتعد المقدمة جزءاً لا يتجزأ من هذه الاتفاقية.")
_s("sale_mou", "Property and price",
   "Property: unit [no.], [building/project], [area], [type], [size] sqm, title deed or off-plan reference [no.]. Agreed price: AED [amount] ([in words]), fixed; "
   "neither party may change it.",
   "العقار: الوحدة رقم [الرقم] في [المبنى أو المشروع]، [المنطقة]، [النوع]، المساحة [المساحة] متر مربع، رقم سند الملكية أو المرجع [الرقم]. الثمن المتفق عليه [المبلغ] درهم ([كتابة]) ثمن ثابت لا يجوز لأي طرف تعديله.")
_s("sale_mou", "Deposit and payment schedule",
   "On signing the Buyer pays AED [deposit] by [cheque or transfer] to [holder]. The Seller shall not cash a deposit cheque before [condition]. Balance: [schedule].",
   "يلتزم المشتري عند التوقيع بسداد [الدفعة المقدمة] درهم بموجب [شيك أو تحويل] إلى [الجهة]. ولا يحق للبائع صرف شيك الدفعة قبل [الشرط]. والرصيد يُسدد على [الجدول].")
_s("sale_mou", "Seller undertakings",
   "The Seller confirms current ownership, will provide proof of ownership, will stop marketing the property on signing, will settle all penalties, taxes and charges "
   "due before transfer, and confirms the property is free of disputes, mortgages, attachments and third-party rights [except: [list]].",
   "يقر البائع بأنه المالك الحالي ويلتزم بتقديم ما يثبت ملكيته، وبوقف تسويق العقار فور التوقيع، وبسداد كافة الغرامات والضرائب والرسوم المستحقة قبل النقل، ويؤكد خلو العقار من النزاعات والرهون والحجوزات وحقوق الغير [عدا: [القائمة]].")
_s("sale_mou", "Buyer undertakings",
   "The Buyer confirms inspection and acceptance of the property as seen, undertakes to pay on the agreed dates, and to complete the transfer.",
   "يقر المشتري بمعاينته للعقار وقبوله بحالته الراهنة، ويلتزم بالسداد في المواعيد المتفق عليها وبإتمام نقل الملكية.")
_s("sale_mou", "Transfer",
   "Transfer takes place within [30] business days from [event] at [the land department or registration trust centre]. Each party bears [fees as agreed]. The Seller is not liable for [stated exclusions].",
   "يتم نقل الملكية خلال [30] يوم عمل من [الواقعة] لدى [دائرة الأراضي أو مركز تسجيل الملكية]. ويتحمل كل طرف [الرسوم حسب الاتفاق]. ولا يُسأل البائع عن [الاستثناءات المحددة].")
_s("sale_mou", "Default and compensation",
   "If the Buyer fails to pay or complete, [the deposit or security amount is forfeited to the Seller]. If the Seller fails to transfer on the agreed date "
   "other than for a reason outside its control, [the Seller returns the deposit and pays AED [amount] / the double deposit]. Other breaches: [remedy].",
   "إذا أخل المشتري بالسداد أو الإتمام، [يُصادر مبلغ الدفعة أو الضمان لصالح البائع]. وإذا أخل البائع بالنقل في الموعد لسبب غير خارج عن إرادته، [يرد الدفعة ويسدد [المبلغ] درهم / ضعف الدفعة]. وبقية الإخلالات: [الجزاء].")
_s("sale_mou", "Agency role and disclaimer",
   "The Agency is only an intermediary. Neither the Agency nor its staff is liable for any party's breach or for the information the parties supplied.",
   "دور الوسيط وساطة فقط، ولا يتحمل هو أو موظفوه المسؤولية عن إخلال أي طرف أو عن صحة المعلومات التي قدمها الأطراف.")
_s("sale_mou", "Governing law and disputes",
   "Governed by the laws of [emirate] and federal UAE law. Disputes go to the competent courts of [emirate]. The Arabic text prevails on discrepancy [or as agreed]. "
   "The agreement open for acceptance until [date]. Made in [two] originals.",
   "يخضع للقوانين السارية في [الإمارة] والقوانين الاتحادية لدولة الإمارات، وتُحال النزاعات إلى المحاكم المختصة في [الإمارة]. وعند التعارض يُعتمد النص العربي [أو حسب الاتفاق]. "
   "ويبقى العرض مفتوحاً للقبول حتى [التاريخ]. حُرر من [نسختين] أصليتين.")

_s("employment", "Parties and capacity",
   "Employer: [company], licence no. [no.], [address]. Employee: [name], [nationality], passport or ID no. [no.], [address].",
   "صاحب العمل: [الشركة] رخصة رقم [الرقم]، [العنوان]. العامل: [الاسم] – [الجنسية] – رقم الهوية أو الجواز [الرقم]، [العنوان].")
_s("employment", "Role",
   "Job title: [title]. Place of work: [location]. Reports to: [manager]. Start date: [date], subject to [visa, work permit and clearances].",
   "المسمى الوظيفي: [المسمى]. مقر العمل: [المكان]. التبعية: [المدير]. تاريخ المباشرة: [التاريخ] مع مراعاة [التأشيرة وتصريح العمل والإجراءات].")
_s("employment", "Compensation and benefits",
   "Monthly total pay AED [amount] (basic [x], housing [y], other [z]); commission per the commission appendix; health insurance as required by law; annual leave [days]; end-of-service dues per the labour law.",
   "إجمالي الأجر الشهري [المبلغ] درهم (أساسي [س]، سكن [ص]، أخرى [ع])؛ العمولة وفق ملحق العمولة؛ التأمين الصحي وفق القانون؛ الإجازة السنوية [العدد] يوماً؛ مستحقات نهاية الخدمة وفق قانون العمل.")
_s("employment", "Working hours and probation",
   "Working hours: [hours] per [period]. Probation: [up to six months, to be checked against the labour law], with [notice terms] during it.",
   "ساعات العمل: [العدد] ساعة في [الفترة]. فترة التجربة: [لا تزيد على ستة أشهر، تُراجع مع قانون العمل] ويكون الإخطار خلالها [الشروط].")
_s("employment", "Conduct and confidentiality",
   "The Employee shall act professionally and in good faith, follow company policy and keep company and client information confidential during and after employment. [Non-compete: separate undertaking.]",
   "يلتزم العامل بالمهنية وحسن النية واتباع سياسات الشركة والحفاظ على سرية معلومات الشركة وعملائها أثناء العمل وبعده. [عدم المنافسة: بتعهد مستقل.]")
_s("employment", "Term and termination",
   "Term: [fixed term or unlimited, per the labour law]. Either party may terminate on [notice period] written notice. Termination with cause and for unsatisfactory performance follow the labour law and company procedure.",
   "المدة: [محددة أو غير محددة وفق قانون العمل]. يجوز لأي طرف الإنهاء بإخطار كتابي مدته [مدة الإخطار]. ويخضع الإنهاء لسبب مشروع أو لضعف الأداء لقانون العمل وإجراءات الشركة.")
_s("employment", "Governing law and disputes",
   "Governed by the UAE labour law. Disputes go first to [the labour authority] then to the competent court. Arabic and English texts: [precedence]. Two originals.",
   "يخضع لقانون العمل الإماراتي، وتُحال النزاعات أولاً إلى [الجهة العمالية المختصة] ثم إلى المحكمة المختصة. النص العربي والإنجليزي: [أيهما يسود]. حُرر من نسختين.")

_s("legal_services", "Parties and capacity",
   "Between the Firm: [law firm or consultancy], licence no. [no.], and the Client: [name or company], [ID or licence no.], [address].",
   "بين المكتب: [اسم المكتب] رخصة رقم [الرقم]، والعميل: [الاسم أو الشركة] – [الهوية أو الرخصة] – [العنوان].")
_s("legal_services", "Scope of services",
   "The Firm will provide [consultation, drafting, representation before [forum]] on [matter]. Anything outside this scope needs a written addendum.",
   "يقدم المكتب [الاستشارة والصياغة والتمثيل أمام [الجهة]] في [الموضوع]. وأي أعمال خارج هذا النطاق تستلزم ملحقاً كتابياً.")
_s("legal_services", "Fees and expenses",
   "Fees: AED [amount] [fixed / monthly retainer / hourly], payable [schedule]. Court fees, translation and other expenses are for the Client unless stated. "
   "Fees are not contingent on the result [unless agreed in writing and permitted].",
   "الأتعاب: [المبلغ] درهم [مقطوعة / شهرية / بالساعة] تُسدد [الجدول]. وتقع رسوم المحاكم والترجمة وسائر المصروفات على العميل ما لم يُنص على غير ذلك. والأتعاب غير مرتبطة بنتيجة القضية [ما لم يُتفق كتابة ويُجز].")
_s("legal_services", "Client duties",
   "The Client will give full and accurate information and documents on time, respond to requests and sign the powers of attorney needed.",
   "يلتزم العميل بتقديم المعلومات والمستندات كاملة وصحيحة في وقتها والرد على طلبات المكتب وتوقيع الوكالات اللازمة.")
_s("legal_services", "Confidentiality and conflicts",
   "The Firm keeps the Client's information confidential, and confirms it has checked for conflicts of interest on this matter.",
   "يلتزم المكتب بسرية معلومات العميل ويقر بأنه فحص تعارض المصالح في هذا الموضوع.")
_s("legal_services", "Term and termination",
   "Effective from [date] until the work ends. Either party may end it on [notice]; fees for work done and expenses stay due.",
   "تسري الاتفاقية من [التاريخ] حتى انتهاء العمل، ولأي طرف إنهاؤها بإخطار [مدة]، وتبقى مستحقة أتعاب ما أُنجز والمصروفات.")
_s("legal_services", "Governing law and disputes",
   "Governed by UAE law. Disputes go to the competent courts of [emirate] after [amicable period].",
   "تخضع لقوانين دولة الإمارات، وتُحال النزاعات إلى المحاكم المختصة في [الإمارة] بعد [مدة ودية].")

_s("repayment_undertaking", "Undertaking party",
   "Date: [date]. I, the undersigned, [name], [nationality], ID no. [no.], mobile [no.], email [email], address [address].",
   "التاريخ: [التاريخ]. أنا الموقع أدناه [الاسم] – [الجنسية] – رقم الهوية [الرقم]، الجوال [الرقم]، البريد [البريد]، العنوان [العنوان].")
_s("repayment_undertaking", "Basis of the undertaking",
   "Under [agreement, advance or loan] no. [no.] dated [date], [description: unit, advance or commission received].",
   "وبموجب [العقد أو السلفة أو القرض] رقم [الرقم] المؤرخ [التاريخ]، [الوصف: الوحدة أو السلفة أو العمولة المستلمة].")
_s("repayment_undertaking", "Amount and due date",
   "I undertake to pay AED [amount] ([in words]) to [creditor], [nationality and ID], [on [date] / after [period] from signing / in instalments [schedule]], no later than [date], by [method].",
   "أتعهد بسداد مبلغ [المبلغ] درهم ([كتابة]) إلى [الدائن] – [الجنسية والهوية] – [في [التاريخ] / بعد [المدة] من التوقيع / على دفعات [الجدول]]، في موعد أقصاه [التاريخ]، بطريقة [الطريقة].")
_s("repayment_undertaking", "Effect and breach",
   "This undertaking is binding and irrevocable. On any breach the creditor may take every legal step to protect his rights without prior notice or warning.",
   "يُعتبر هذا التعهد ملزماً قانوناً ولا يمكن الرجوع عنه، وفي حال الإخلال بأي من بنوده يحق للدائن اتخاذ كافة الإجراءات القانونية لضمان حقوقه دون حاجة إلى إنذار أو إخطار مسبق.")

_s("non_compete", "Undertaking party",
   "I, [name], [nationality], ID no. [no.], employee of [company], position [title], give this undertaking.",
   "أنا [الاسم] – [الجنسية] – هوية رقم [الرقم]، العامل لدى [الشركة] بوظيفة [المسمى]، أتعهد بما يلي.")
_s("non_compete", "Awareness of the legal basis",
   "I am fully aware of the provisions of [article and law on the employee's non-compete undertaking, to be confirmed against the current labour law].",
   "أقر بعلمي التام بأحكام [المادة والقانون الخاص بتعهد العامل بعدم المنافسة، يُراجع مع قانون العمل النافذ].")
_s("non_compete", "Restricted activity, area and period",
   "For [period, not beyond what the law permits] after leaving, in [area], I will not work in [activity] or join or set up a competing business, directly or indirectly.",
   "لمدة [المدة بما لا يتجاوز الحد الجائز قانوناً] بعد انتهاء العمل، وفي نطاق [المنطقة]، لن أعمل في [النشاط] ولن ألتحق بمنافس أو أنشئ نشاطاً منافساً، بصورة مباشرة أو غير مباشرة.")
_s("non_compete", "Remedies",
   "I acknowledge that the employer may seek an injunction and compensation for any breach, [and agreed damages of AED [amount], subject to court review].",
   "أقر بحق صاحب العمل في طلب الوقف والتعويض عن أي إخلال [وبتعويض اتفاقي قدره [المبلغ] درهم مع خضوعه لتقدير المحكمة].")

_s("share_assignment", "Parties and capacity",
   "Between the Assignor: [name], [nationality], ID [no.], and the Assignee: [name], [nationality], ID [no.], [and the remaining partners].",
   "بين المتنازل: [الاسم] – [الجنسية] – هوية رقم [الرقم]، والمتنازل إليه: [الاسم] – [الجنسية] – هوية رقم [الرقم] [وباقي الشركاء].")
_s("share_assignment", "Company details",
   "[Company name] L.L.C., licence no. [no.], issued by [authority], [emirate], activity [activity], share capital AED [capital] in [number] shares.",
   "[اسم الشركة] ذ.م.م رخصة رقم [الرقم] صادرة عن [الجهة]، [الإمارة]، النشاط [النشاط]، رأس المال [المبلغ] درهم موزع على [العدد] حصة.")
_s("share_assignment", "Assignment of shares",
   "The Assignor assigns [number] shares ([percentage]%) to the Assignee for [consideration or without consideration], with all rights and obligations, effective on [date] / registration.",
   "يتنازل المتنازل عن [العدد] حصة ([النسبة]%) للمتنازل إليه مقابل [المقابل أو دون مقابل] بكافة حقوقها والتزاماتها، اعتباراً من [التاريخ] / تاريخ القيد.")
_s("share_assignment", "Resulting capital and shareholding",
   "After the assignment, capital is AED [amount] held as: [partner] [number] shares ([x]%), [partner] [number] shares ([y]%).",
   "بعد التنازل يصبح رأس المال [المبلغ] درهم موزعاً: [الشريك] [العدد] حصة ([س]%)، [الشريك] [العدد] حصة ([ص]%).")
_s("share_assignment", "Management and authority",
   "[Manager] remains or is appointed manager with the powers in the constitution. The articles of the constitution are amended accordingly.",
   "يستمر أو يُعيَّن [المدير] مديراً بالصلاحيات الواردة في عقد التأسيس، وتُعدَّل مواد عقد التأسيس بما يتفق مع ذلك.")
_s("share_assignment", "Settlement of rights",
   "The Assignor confirms receipt of [AED [amount]] and has no further claim against the company or partners. [If a partner exits: settle profits, loans and liabilities to the date.] Registration formalities are for [party].",
   "يقر المتنازل باستلام [المبلغ] ولا مطالبة له بعد ذلك لدى الشركة أو الشركاء. [عند خروج شريك: تسوية الأرباح والقروض والالتزامات حتى التاريخ.] وإجراءات القيد على [الطرف].")

_s("investment", "Signatures", "First Party signature, name, date. Second Party signature, name, date.",
   "توقيع الطرف الأول: الاسم، التوقيع، التاريخ. توقيع الطرف الثاني: الاسم، التوقيع، التاريخ.")
_s("investment", "General provisions",
   "Each party bears its own taxes and fees. If a clause is void, the rest stays in force. This is the entire agreement and replaces earlier understandings. No assignment without written consent. Made in [two] originals in [language].",
   "يتحمل كل طرف ما يخصه من ضرائب ورسوم. وإذا بطل بند فباقي البنود سارية. وهذا العقد هو الاتفاق الكامل ويلغي أي تفاهمات سابقة. ولا يجوز التنازل عنه دون موافقة كتابية. حُرر من [نسختين] أصليتين باللغة [اللغة].")
_s("investment", "Governing law and disputes",
   "Governed by the laws of [emirate] and federal UAE law; disputes go to the competent courts of [emirate].",
   "يخضع لقوانين إمارة [الإمارة] والقوانين الاتحادية لدولة الإمارات، وتُحال النزاعات إلى محاكم [الإمارة] المختصة.")
for kind in ("commission_sharing", "sale_mou", "employment", "legal_services", "repayment_undertaking",
             "non_compete", "share_assignment"):
    SKELETON.setdefault((kind, "Signatures"), (
        "Signature blocks: name, signature and date for each party [and witnesses].",
        "خانات التوقيع: الاسم والتوقيع والتاريخ لكل طرف [والشهود]."))
SKELETON.setdefault(("commission_sharing", "Governing law and disputes"), (
    "Governed by UAE law; disputes go to the competent courts of [emirate] after [amicable period]. Force majeure and amendments only in writing.",
    "تخضع لقوانين الإمارات وتُحال النزاعات إلى محاكم [الإمارة] المختصة بعد [مدة ودية]. والقوة القاهرة والتعديل بالكتابة فقط."))

NEW_CLAUSES = [
    {"id": "firm-security-cheque", "category": "security", "position": "creditor", "status": "REQUIRES_REVIEW",
     "en": "The security cheque is returned on full payment, and may be presented only on the debtor's express breach of a material obligation.",
     "ar": "يُرد شيك الضمان فور السداد الكامل، ولا يجوز تقديمه للصرف إلا عند الإخلال الصريح من المدين بالتزام جوهري."},
    {"id": "firm-post-term-commission", "category": "commission", "position": "introducer", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "After expiry or termination, the introducer keeps its share on every transaction introduced during the term, whenever it closes.",
     "ar": "بعد الانتهاء أو الإنهاء يحتفظ المُحيل بحصته عن كل صفقة أُحيلت خلال المدة مهما تأخر إتمامها."},
    {"id": "firm-non-circumvention", "category": "commission", "position": "balanced", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "Neither party shall bypass the other to deal directly with an introduced client, developer or property for [24] months.",
     "ar": "لا يجوز لأي طرف الالتفاف على الطرف الآخر بالتعامل المباشر مع العميل أو المطوّر أو العقار المُحال لمدة [24] شهراً."},
    {"id": "firm-independent-contractor", "category": "status", "position": "balanced", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "The parties are independent contractors and neither may bind or represent the other.",
     "ar": "العلاقة بين الطرفين علاقة متعاقدين مستقلين ولا يملك أي منهما إلزام الآخر أو تمثيله."},
    {"id": "firm-auto-renewal", "category": "term", "position": "balanced", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "Unless a party notifies the other at least [10] days before the due date, the agreement renews for a like period on the same terms.",
     "ar": "ما لم يخطر أحد الطرفين الآخر قبل [10] أيام على الأقل من تاريخ الاستحقاق يتجدد العقد لمدة مماثلة بنفس الشروط."},
    {"id": "firm-force-majeure", "category": "force_majeure", "position": "balanced", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "Neither party is liable for failure caused by force majeure if it notifies the other within [7] days of becoming aware.",
     "ar": "لا يتحمل أي طرف المسؤولية عن الإخلال الناتج عن قوة قاهرة إذا أخطر الطرف الآخر خلال [7] أيام من علمه بها."},
    {"id": "firm-severability", "category": "general", "position": "balanced", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "If any clause is held void or unenforceable, the remaining clauses stay in force and binding.",
     "ar": "إذا اعتُبر أي بند باطلاً أو غير قابل للتنفيذ فإن باقي البنود تظل سارية المفعول وملزمة للطرفين."},
    {"id": "firm-language-precedence", "category": "general", "position": "balanced", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "If the Arabic and English texts differ, [the Arabic text] prevails.",
     "ar": "في حال التعارض بين النصين العربي والإنجليزي يُعتد بـ [النص العربي]."},
    {"id": "firm-agency-disclaimer", "category": "brokerage", "position": "broker", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "The agency acts only as an intermediary and is not liable for any party's breach or for information supplied by the parties.",
     "ar": "يقتصر دور الوسيط على الوساطة ولا يسأل عن إخلال أي طرف أو عن صحة المعلومات التي قدمها الأطراف."},
    {"id": "firm-notice-deadline", "category": "notices", "position": "sender", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "Failing compliance within [number] days of receipt, the notifier will take all legal action without further notice, with fees and costs on the addressee. All rights are reserved.",
     "ar": "في حال عدم الامتثال خلال [العدد] أيام من تاريخ الاستلام، سيتخذ المنذر كافة الإجراءات القانونية دون إخطار آخر مع تحميل المنذر إليه الرسوم والأتعاب، مع حفظ كافة الحقوق."},
    {"id": "firm-rights-reserved", "category": "notices", "position": "sender", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "This notice is served without prejudice to all the notifier's existing and future rights.",
     "ar": "يُرسل هذا الإنذار حفظاً لكافة حقوق المنذر الحالية والمستقبلية دون الإخلال بأي منها."},
    {"id": "firm-binding-undertaking", "category": "undertaking", "position": "creditor", "status": "FIRM_PRACTICE_CANDIDATE",
     "en": "This undertaking is binding and irrevocable. On breach the creditor may take all legal steps without prior notice.",
     "ar": "هذا التعهد ملزم ولا رجوع عنه، وعند الإخلال يحق للدائن اتخاذ كافة الإجراءات القانونية دون إخطار مسبق."},
]
