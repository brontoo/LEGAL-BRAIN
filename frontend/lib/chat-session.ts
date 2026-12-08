/** Conversation IDs are server-issued; never persist them across browser identities. */
export class ChatSession {
  id = "";
  context = "";
  clear() { this.id = ""; }
  useContext(context: string): boolean {
    const changed = !!this.context && this.context !== context;
    if (changed) this.clear();
    this.context = context;
    return changed;
  }
  body(prompt: string) {
    return { prompt, ...(this.id ? { session_id: this.id } : {}) };
  }
  accept(payload: unknown) {
    if (typeof payload !== "object" || payload === null) return;
    const id = (payload as { session_id?: unknown }).session_id;
    if (typeof id === "string" && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id)) this.id = id;
  }
  reject(status: number) {
    if ([401, 403, 404, 409].includes(status)) this.clear();
  }
}
