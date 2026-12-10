"use client";

import { useEffect, useState } from "react";

export type MemberOption = { user_id: string; display_name: string; role_id?: string; active?: boolean };

let cache: Promise<MemberOption[] | null> | undefined;

/** يقرأ أعضاء الجهة مرة واحدة. يرجع null لمن لا يملك صلاحية القراءة، فيبقى الحقل نصّاً يدوياً. */
function loadMembers(): Promise<MemberOption[] | null> {
  cache ??= fetch("/api/enterprise/members", { cache: "no-store" })
    .then(async (response) => {
      if (!response.ok) return null;
      const rows = (await response.json()) as MemberOption[];
      return rows.filter((row) => row.active !== false && row.user_id);
    })
    .catch(() => null);
  return cache;
}

export function useMembers(enabled = true): MemberOption[] | null {
  const [members, setMembers] = useState<MemberOption[] | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let live = true;
    void loadMembers().then((rows) => { if (live) setMembers(rows && rows.length ? rows : null); });
    return () => { live = false; };
  }, [enabled]);
  return members;
}
