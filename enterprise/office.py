"""حالة العمل الحقيقية لكل اختصاصي في المكتب.

============================================================================
لماذا هذا الملف: صفحة المكتب كانت دليل اختصاصيين — صور وأدوار وروابط. وحالة
العمل الحقيقية (اعتمادات معلقة، مواعيد، متأخرات) كانت في صفحات أخرى، فيسأل
المحامي «مين شغال على إيه؟» ولا يجد جواباً في المكان الذي يسمّي الموظفين.

⚠️ **ولا تُختلق حالة**: كل رقم هنا من صفٍّ قائم في قاعدة البيانات، وكل قراءة
    تمرّ بسياسة الصفوف الخاصة بالوحدة المصدر (العرض `ops_source_feed` يعمل
    بصلاحيات القارئ `security_invoker`)، فلا يظهر للمستخدم عملٌ لا يملك رؤيته.
    والاختصاصي الذي لا مصدر له لا يُذكر أصلاً — الصمت أصدق من صفرٍ مصطنع.
"""

from datetime import UTC, datetime, timedelta

#: الوحدة المصدر ← الاختصاصي المسؤول عنها.
MODULE_OWNERS = {
    "litigation": "litigation_strategist",
    "contracts": "contract_counsel",
    "clm": "contract_counsel",
    "mail": "mail_courier",
    "corporate": "corporate_records_officer",
    "knowledge": "library",
    "studio": "drafter",
}

#: روابط الفتح لكل اختصاصي — نفس مسارات صفحة المكتب.
LINKS = {
    "library": "/library",
    "drafter": "/workspace",
    "inspector": "/operations?view=requests",
    "contract_counsel": "/contracts?view=office",
    "litigation_strategist": "/litigation?view=office",
    "mail_courier": "/mail?view=office",
    "corporate_records_officer": "/corporate?view=office",
    "deadline_controller": "/operations",
}


#: الخطوة التالية لكل اختصاصي — كلمةٌ واحدة تُقرأ في الدرج، لا جملة تسويقية.
NEXT_STEPS = {
    "inspector": "approve",
    "deadline_controller": "confirm_dates",
    "contract_counsel": "review_contract",
    "litigation_strategist": "review_case",
    "mail_courier": "review_mail",
    "corporate_records_officer": "review_records",
    "library": "open_sources",
    "drafter": "open_draft",
}


def status(access):
    """لكل اختصاصي: كم عملاً مفتوحاً، وأقرب استحقاق، وثلاثة عناوين."""
    scope = access.scope
    tenant = (scope.organization, scope.entity)
    with access.transaction() as conn:
        modules = conn.execute("""
            select module, count(*) as open_items, min(due) as next_due,
                   max(created_at) as last_update,
                   count(*) filter (where due < current_date) as overdue
            from legal_brain.ops_source_feed
            where (org_id, entity_id) = (%s, %s)
            group by module""", tenant).fetchall()
        titles = conn.execute("""
            select module, title from (
              select module, title, row_number() over (partition by module order by due nulls last, created_at desc) as rank
              from legal_brain.ops_source_feed
              where (org_id, entity_id) = (%s, %s)) ranked
            where rank <= 3""", tenant).fetchall()
        approvals = conn.execute("""
            select count(*) as pending from legal_brain.approvals
            where (org_id, entity_id) = (%s, %s) and status = 'pending'""", tenant).fetchone()
        overdue = conn.execute("""
            select count(*) as overdue from legal_brain.ops_items
            where (org_id, entity_id) = (%s, %s) and due_at < now()
              and state not in ('done','closed','rejected')""", tenant).fetchone()
        upcoming = conn.execute("""
            select count(*) as soon from legal_brain.ops_items
            where (org_id, entity_id) = (%s, %s) and due_at >= now()
              and due_at < now() + interval '14 days' and state not in ('done','closed','rejected')""",
            tenant).fetchone()
        # الهوية المفتوحة المشتركة ترى الحالات والأعداد فقط. العناوين تُحجب في
        # الخادم لا في الواجهة، فلا تصل إلى المتصفح أصلاً.
        from . import memory
        detailed = not memory._anonymous(conn, access)

    by_module = {row["module"]: row for row in modules}
    samples = {}
    for row in titles:
        samples.setdefault(row["module"], []).append(row["title"])

    agents = {}
    for module, owner in MODULE_OWNERS.items():
        row = by_module.get(module)
        if not row or not row["open_items"]:
            continue
        agents[owner] = {
            "agent": owner,
            "active": int(row["open_items"]),
            "next_due": row["next_due"].isoformat() if row["next_due"] else None,
            "last_update": row["last_update"].isoformat() if row["last_update"] else None,
            "blocked": int(row["overdue"] or 0),
            "samples": samples.get(module, [])[:3],
            "link": LINKS.get(owner, "/operations"),
        }
    if approvals and approvals["pending"]:
        agents["inspector"] = {
            "agent": "inspector",
            "active": int(approvals["pending"]),
            "next_due": None,
            "last_update": None,
            "blocked": 0,
            "samples": [],
            "link": LINKS["inspector"],
        }
    overdue_count = int(overdue["overdue"]) if overdue else 0
    upcoming_count = int(upcoming["soon"]) if upcoming else 0
    if overdue_count or upcoming_count:
        agents["deadline_controller"] = {
            "agent": "deadline_controller",
            "active": overdue_count + upcoming_count,
            "next_due": None,
            "last_update": None,
            "blocked": overdue_count,
            "samples": [],
            "overdue": overdue_count,
            "link": LINKS["deadline_controller"],
        }
    # Staleness is stated, never simulated: a state older than two days is
    # marked, and nothing in this endpoint moves on its own.
    stale_after = timedelta(days=2)
    now = datetime.now(UTC)
    for entry in agents.values():
        stamp = entry.get("last_update")
        entry["stale"] = bool(stamp) and (now - datetime.fromisoformat(stamp)) > stale_after
        entry["task"] = (entry.get("samples") or [None])[0]
        entry["since"] = stamp
        if entry.get("blocked"):
            entry["state"] = "blocked"
        elif entry["agent"] == "inspector":
            entry["state"] = "waiting"
        elif entry["stale"]:
            entry["state"] = "stale"
        else:
            entry["state"] = "working"
        entry["next_step"] = NEXT_STEPS.get(entry["agent"], "open")
    if not detailed:
        for entry in agents.values():
            entry["task"] = None
            entry["samples"] = []
    return {"agents": sorted(agents.values(), key=lambda item: -item["active"]),
            "detailed": detailed,
            "as_of": now.isoformat(),
            "totals": {"open": sum(int(entry["active"]) for entry in agents.values()),
                       "waiting": sum(int(entry["active"]) for entry in agents.values()
                                      if entry["state"] == "waiting"),
                       "blocked": sum(int(entry.get("blocked") or 0) for entry in agents.values())}}
