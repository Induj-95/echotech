const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("echo_token");
}

export function setToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem("echo_token", token);
  } else {
    localStorage.removeItem("echo_token");
  }
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || errBody.message || detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }

  if (res.status === 204) return undefined as T;
  return res.json();
}

export async function streamAskAssistant(
  payload: {
    query: string;
    session_id?: string | null;
    filters?: Record<string, string>;
  },
  handlers: {
    onMeta: (meta: any) => void;
    onToken: (text: string) => void;
    onDone: (info: any) => void;
    onError: (err: Error) => void;
  }
): Promise<void> {
  try {
    const token = getToken();
    const res = await fetch(`${API_BASE}/search/ask/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(payload),
    });
    if (!res.ok || !res.body) {
      throw new Error(`Streaming request failed (${res.status})`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let currentEvent = "message";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (line.startsWith("event:")) {
          currentEvent = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          const dataStr = line.slice(5).trim();
          if (!dataStr) continue;
          const parsed = JSON.parse(dataStr);
          if (currentEvent === "meta") handlers.onMeta(parsed);
          else if (currentEvent === "token") handlers.onToken(parsed.text || "");
          else if (currentEvent === "done") handlers.onDone(parsed);
        }
      }
    }
  } catch (err: any) {
    handlers.onError(err instanceof Error ? err : new Error(String(err)));
  }
}

export { API_BASE };
