"""Obviously fictional contract text and separated evaluation cases."""

FIXTURES = [
    ("office_lease","development","en","Fictional tenant shall pay AED 42,000 on 2026-09-10.", "conditional_payment"),
    ("retail_lease","held_out","ar","يلتزم المستأجر الافتراضي بسداد ١٥٠٠٠ درهم في ٢٠٢٦-١٢-١٥.", "incorrect_counterparty"),
    ("brokerage","development","bilingual","Fictional broker shall receive 2.50% on 2026-07-20.\nيستحق الوسيط الافتراضي عمولة ٢٫٥٪.", "incorrect_commission"),
    ("referral","held_out","en","Fictional referrer shall receive AED 1,500 within 10 calendar days after acceptance.", "conditional_trigger"),
    ("nda","development","ar","يلتزم الطرف الأول الافتراضي بحفظ السرية لمدة ثلاثين يوماً.", "conflicting_versions"),
    ("property_management","held_out","bilingual","The fictional manager shall deliver the monthly report.\nيلتزم المدير الافتراضي بتقديم تقرير شهري.", "missing_owner"),
    ("service","development","en","Fictional supplier shall deliver the work by 2026-05-31.", "unverified_signing_authority"),
    ("recruitment","held_out","ar","يلتزم المورّد الافتراضي بتقديم قائمة المرشحين في ٢٠٢٦-١١-٠٩.", "unreviewed_ocr"),
    ("marketing","held_out","en","Fictional agency shall deliver an approved campaign plan.", "revoked_source"),
    ("settlement","held_out","bilingual","The fictional debtor shall pay USD 2,100.\nيلتزم المدين الافتراضي بالسداد.", "different_executed_version"),
    ("amendment","development","en","The fictional amendment replaces the maintenance obligation on 2026-08-17.", "conflicting_amendment"),
    ("renewal","held_out","ar","يقدم الطرف الافتراضي إخطار التجديد قبل ثلاثين يوماً من انتهاء المدة.", "ambiguous_renewal"),
    ("termination","held_out","en","Fictional party shall send notice 30 days before expiry if the trigger is met.", "expiry_during_negotiation"),
    ("variable_commission","held_out","en","Fictional negotiator shall receive 7.50% of amounts actually collected.", "concurrent_approval"),
    ("multicurrency","held_out","bilingual","Fictional party shall pay AED 15,200 and USD 800 separately.\nتُسجل العملات دون جمعها.", "expired_guarantee"),
]
