import Config from "react-native-config";

export type NeuralTurn = { role: "user" | "rus"; text: string };
export type NeuralReply = { reply: string; usage?: { input_tokens: number; output_tokens: number; rus_tokens_used: number }; message_quota?: { limit: number; used: number; remaining: number; window_seconds: number | null; resets_at: number | null }; generation_time_ms?: number };

const API_URL = (Config.RUS_API_URL ?? "").replace(/\/$/, "");
const API_TOKEN = Config.RUS_API_TOKEN ?? "";

export function isNeuralEndpointConfigured(): boolean {
  return Boolean(API_URL && API_TOKEN);
}

export async function requestNeuralReply(history: NeuralTurn[], userAccessToken?: string, guestId?: string, personalMemory: string[] = []): Promise<NeuralReply | null> {
  if (!isNeuralEndpointConfigured()) return null;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 180000);
  try {
    const response = await fetch(API_URL + "/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + (userAccessToken || API_TOKEN),
        ...(guestId ? { "X-RUS-Guest-ID": guestId } : {})
      },
      body: JSON.stringify({ history: history.slice(-40), max_new_tokens: 2048, temperature: 0.65, personal_memory: personalMemory.slice(0, 100) }),
      signal: controller.signal
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null) as { detail?: string | { message?: string } } | null;
      const detail = typeof body?.detail === "string" ? body.detail : body?.detail?.message;
      throw new Error(detail ?? "RUS API returned HTTP " + response.status);
    }
    const result = await response.json() as { reply?: unknown; usage?: NeuralReply["usage"]; message_quota?: NeuralReply["message_quota"]; generation_time_ms?: number };
    if (typeof result.reply !== "string" || !result.reply.trim()) throw new Error("RUS API returned an empty reply.");
    return { reply: result.reply.trim(), usage: result.usage, message_quota: result.message_quota, generation_time_ms: result.generation_time_ms };
  } finally {
    clearTimeout(timeout);
  }
}
