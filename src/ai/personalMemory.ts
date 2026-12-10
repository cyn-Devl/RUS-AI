export type PersonalFact = { id: string; text: string; created_at: string };
export interface MemoryStorage {
  getItem(key: string): Promise<string | null>;
  setItem(key: string, value: string): Promise<void>;
}
export const PERSONAL_MEMORY_KEY = "rus.personal-memory.v1";
const MAX_FACTS = 100;
const SENSITIVE = /\b(password|passcode|secret key|api key|token|social security|ssn|credit card|bank account|home address|street address|phone number|medical diagnosis|medication|病|\bdiagnosis\b)\b/i;

export async function readPersonalFacts(storage: MemoryStorage): Promise<PersonalFact[]> {
  try {
    const raw = await storage.getItem(PERSONAL_MEMORY_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item): item is PersonalFact =>
      !!item && typeof item === "object" &&
      typeof item.id === "string" &&
      typeof item.text === "string" &&
      typeof item.created_at === "string"
    ).slice(0, MAX_FACTS);
  } catch { return []; }
}

async function writeFacts(storage: MemoryStorage, facts: PersonalFact[]) {
  await storage.setItem(PERSONAL_MEMORY_KEY, JSON.stringify(facts.slice(0, MAX_FACTS)));
}

export async function handlePersonalMemory(
  message: string,
  storage: MemoryStorage
): Promise<string | null> {
  const text = message.trim();
  if (/^(forget everything|forget all my memories|delete all memories|clear my memory)$/i.test(text)) {
    await writeFacts(storage, []);
    return "I've cleared the personal facts stored on this device. Your saved chat transcripts are separate and haven't been deleted.";
  }
  if (/^(what do you remember about me|what have you saved about me|show my memories|list my memories)\??$/i.test(text)) {
    const facts = await readPersonalFacts(storage);
    return facts.length
      ? "Here are the facts you've explicitly asked me to remember on this device:\n" + facts.map((fact, index) => (index + 1) + ". " + fact.text).join("\n")
      : "I don't have any personal facts saved yet. You can say, “Remember that …” to save a non-sensitive detail.";
  }
  const match = text.match(/^(?:please )?remember(?: that)?\s+(.{3,1000})$/i);
  if (!match) return null;
  const fact = match[1].trim().replace(/[.!?]+$/, "");
  if (SENSITIVE.test(fact)) {
    return "I won't save passwords, account secrets, contact details, or sensitive personal information. I can remember a non-sensitive preference or project detail instead.";
  }
  const facts = await readPersonalFacts(storage);
  const normalized = fact.toLocaleLowerCase();
  const next = [
    { id: "memory-" + Date.now(), text: fact, created_at: new Date().toISOString() },
    ...facts.filter((item) => item.text.toLocaleLowerCase() !== normalized)
  ].slice(0, MAX_FACTS);
  await writeFacts(storage, next);
  return "I'll remember this on this device: “" + fact + "”. You can ask “What do you remember about me?” or tell me to forget everything. This memory doesn't sync to other devices yet.";
}
