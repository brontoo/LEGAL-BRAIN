// Leave room for session lookup/body validation inside the 300-second function.
export const LEGAL_UPSTREAM_TIMEOUT_MS = 270_000;
export const LEGAL_CLIENT_TIMEOUT_MS = 310_000;

export function upstreamTimeout(method: string, route: string): number {
  return method === "POST" && (route === "chat" || route === "generate" || route === "edit" ||
    /\/(office|draft|analysis|analyze|extract|intelligence)$/.test(route))
    ? LEGAL_UPSTREAM_TIMEOUT_MS : 60_000;
}

export function gatewayFailure(error: unknown, cancelled: boolean) {
  if (cancelled) return { status: 499, detail: "request_cancelled" };
  if (error instanceof Error && error.name === "TimeoutError") {
    return { status: 504, detail: "upstream_timeout" };
  }
  return { status: 502, detail: "upstream_network_failure" };
}
