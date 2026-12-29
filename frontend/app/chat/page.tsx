import { redirect } from "next/navigation";

/**
 * المساعد صار تبويباً داخل «اعمل» (`/workspace?tab=assistant`).
 * التحويل هنا لا حذفٌ للصفحة: الروابط القديمة إلى `/chat` تبقى صالحة.
 */
export default function ChatPage() {
  redirect("/workspace?tab=assistant");
}
