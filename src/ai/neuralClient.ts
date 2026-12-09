import Config from "react-native-config";

export type NeuralTurn = { role: "user" | "rus"; text: string };
export type NeuralReply = { reply: string; usage?: { input_tokens: number; output_tokens: number; rus_tokens_used: number } };

const API_URL = (Config.RUS_API_URL ?? "").replace(/\/$/, "");
const API_TOKEN = Config.RUS_API_TOKEN ?? "";

export function isNeuralEndpointConfigured(): boolean {
  return Boolean(API_URL && API_TOKEN);
}

export async function requestNeuralReply(history: NeuralTurn[], userAccessToken?: string): Promise<NeuralReply | null> {
  if (!isNeuralEndpointConfigured()) return null;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 180000);
  try {
    const response = await fetch(API_URL + "/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + (userAccessToken || API_TOKEN)
      },
      body: JSON.stringify({ history: history.slice(-24), max_new_tokens: 384, temperature: 0.7 }),
      signal: controller.signal
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null) as { detail?: string } | null;
      throw new Error(body?.detail ?? "RUS API returned HTTP " + response.status);
    }
    const result = await response.json() as { reply?: unknown; usage?: NeuralReply["usage"] };
    if (typeof result.reply !== "string" || !result.reply.trim()) throw new Error("RUS API returned an empty reply.");
    return { reply: result.reply.trim(), usage: result.usage };
  } finally {
    clearTimeout(timeout);
  }
}
