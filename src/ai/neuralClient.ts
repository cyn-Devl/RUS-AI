import Config from "react-native-config";
import { supabase } from "../lib/supabase";

export type NeuralImage = { filename: string; mime_type: string; data_base64: string };
export type NeuralMcpTool = { server_name: string; name: string; description: string; input_schema: Record<string, unknown> };
export type NeuralTurn = { role: "user" | "rus"; text: string };
export type NeuralReply = { reply: string; generation_time_ms?: number; usage?: { input_tokens: number; output_tokens: number; rus_tokens_used: number }; message_quota?: { limit: number; used: number; remaining: number; window_seconds: number | null; resets_at: number | null; daily_limit: number; daily_used: number; daily_remaining: number; daily_resets_at: number | null; unit: "rus_tokens" } };
export type NeuralHealth = { ready?: boolean; qwen_configured?: boolean; qwen_backend?: string | null; qwen_model?: string | null; groq_api_key_configured?: boolean; generator?: string | null; product_name?: string; product_model?: string; product_backend?: string; model_tiers?: string[] };

const API_URL = (Config.RUS_API_URL ?? "").replace(/\/$/, "");


export function isNeuralEndpointConfigured(): boolean {
  return Boolean(API_URL);
}

export async function requestNeuralReply(history: NeuralTurn[], userAccessToken?: string, guestId?: string, images: NeuralImage[] = [], mcpTools: NeuralMcpTool[] = [], personalMemory: string[] = []): Promise<NeuralReply | null> {
  if (!isNeuralEndpointConfigured()) return null;
  let accessToken = userAccessToken;
  if (!accessToken) {
    const current = await supabase.auth.getSession();
    if (current.error) throw new Error("RUS couldn't restore its secure guest session: " + current.error.message);
    let activeSession = current.data.session;
    if (!activeSession) {
      const created = await supabase.auth.signInAnonymously();
      if (created.error || !created.data.session) {
        throw new Error("RUS guest sign-in is unavailable. Enable Anonymous Sign-Ins in the Supabase Auth settings, then try again.");
      }
      activeSession = created.data.session;
    }
    accessToken = activeSession.access_token;
  }
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 180000);
  try {
    const response = await fetch(API_URL + "/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + accessToken,
        ...(guestId ? { "X-RUS-Guest-ID": guestId } : {})
      },
      body: JSON.stringify({ history: history.slice(-40).map((turn, index, turns) => ({
        ...turn,
        ...(index === turns.length - 1 && images.length ? { attachments: images.slice(0, 4) } : {}),
      })), mcp_tools: mcpTools.slice(0, 60), personal_memory: personalMemory.slice(0, 100), max_new_tokens: 4096, temperature: 0.7 }),
      signal: controller.signal
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null) as { detail?: string | { message?: string; retry_after_seconds?: number } } | null;
      const detail = typeof body?.detail === "string" ? body.detail : body?.detail?.message;
      const retry = typeof body?.detail === "object" && body.detail ? body.detail.retry_after_seconds : undefined;
      const wait = typeof retry === "number" && retry > 0 ? " Try again in " + (retry >= 86400 ? Math.ceil(retry / 86400) + " day(s)." : Math.ceil(retry / 60) + " minute(s).") : "";
      throw new Error((detail ?? "RUS API returned HTTP " + response.status) + wait);
    }
    const result = await response.json() as { reply?: unknown; generation_time_ms?: number; usage?: NeuralReply["usage"]; message_quota?: NeuralReply["message_quota"] };
    if (typeof result.reply !== "string" || !result.reply.trim()) throw new Error("RUS API returned an empty reply.");
    return { reply: result.reply.trim(), generation_time_ms: result.generation_time_ms, usage: result.usage, message_quota: result.message_quota };
  } finally {
    clearTimeout(timeout);
  }
}


export async function checkNeuralHealth(): Promise<NeuralHealth> {
  if (!API_URL) throw new Error("RUS API URL is missing from this build.");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch(API_URL + "/health", { method: "GET", signal: controller.signal });
    if (!response.ok) throw new Error("RUS API health check returned HTTP " + response.status + ".");
    const result = await response.json() as NeuralHealth;
    return result;
  } finally {
    clearTimeout(timeout);
  }
}
