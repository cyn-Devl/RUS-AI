export type NeuralTurn = { role: "user" | "rus"; text: string };
export type NeuralReply = { reply: string; checkpoint_step: number };

const API_URL = (process.env.EXPO_PUBLIC_RUS_API_URL ?? "").replace(/\/$/, "");
const API_TOKEN = process.env.EXPO_PUBLIC_RUS_API_TOKEN ?? "";

export function isNeuralEndpointConfigured(): boolean {
  return Boolean(API_URL && API_TOKEN);
}

export async function requestNeuralReply(history: NeuralTurn[]): Promise<NeuralReply | null> {
  if (!isNeuralEndpointConfigured()) return null;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 180000);
  try {
    const response = await fetch(API_URL + "/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + API_TOKEN
      },
      body: JSON.stringify({ history: history.slice(-24), max_new_tokens: 160, temperature: 0.75 }),
      signal: controller.signal
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null) as { detail?: string } | null;
      throw new Error(body?.detail ?? "RUS neural service returned HTTP " + response.status);
    }
    const result = await response.json() as { reply?: unknown; checkpoint_step?: unknown };
    if (typeof result.reply !== "string" || !result.reply.trim()) {
      throw new Error("RUS neural service returned an empty reply.");
    }
    return {
      reply: result.reply.trim(),
      checkpoint_step: typeof result.checkpoint_step === "number" ? result.checkpoint_step : 0
    };
  } finally {
    clearTimeout(timeout);
  }
}
