import type { Citation, ChatJob } from "./types";

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`/api${path}`, {
    credentials: "include",
    headers:
      init.body instanceof FormData
        ? init.headers
        : { "Content-Type": "application/json", ...(init.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let message = `请求失败（${res.status}）`;
    try {
      const data = await res.json();
      message = data.detail || data.message || message;
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export type ChatHandlers = {
  onMeta?: (data: {
    intent: string;
    jobs: ChatJob[];
    llm: boolean;
    notice?: string;
    freshness?: {
      category: string;
      label: string;
      note: string;
      campus: boolean | null;
      graduation_year?: number | null;
    };
  }) => void;
  onDelta?: (text: string) => void;
  onCitations?: (items: Citation[]) => void;
  onDone?: (data: { intent: string; jobs: ChatJob[] }) => void;
  onError?: (message: string) => void;
  onNotice?: (message: string) => void;
};

export async function streamChat(message: string, handlers: ChatHandlers): Promise<void> {
  const res = await fetch("/api/chat", {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  if (!res.ok || !res.body) {
    throw new Error(`对话请求失败（${res.status}）`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const dispatch = (block: string) => {
    let event = "message";
    const dataLines: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
    }
    if (!dataLines.length) return;
    let payload: any = {};
    try {
      payload = JSON.parse(dataLines.join("\n"));
    } catch {
      payload = { text: dataLines.join("\n") };
    }
    if (event === "meta") handlers.onMeta?.(payload);
    else if (event === "delta") handlers.onDelta?.(payload.text || "");
    else if (event === "citations") handlers.onCitations?.(payload.items || []);
    else if (event === "done") handlers.onDone?.(payload);
    else if (event === "notice") handlers.onNotice?.(payload.message || "");
    else if (event === "error") handlers.onError?.(payload.message || "未知错误");
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index = buffer.indexOf("\n\n");
    while (index >= 0) {
      const block = buffer.slice(0, index);
      buffer = buffer.slice(index + 2);
      dispatch(block);
      index = buffer.indexOf("\n\n");
    }
  }
}
