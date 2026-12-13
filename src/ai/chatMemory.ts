export type StoredMessage = { id: string; role: "user" | "rus"; text: string; generationTimeMs?: number };
export type GuestConversation = {
  id: string;
  title: string;
  updated_at: string;
  messages: StoredMessage[];
};

export interface KeyValueStorage {
  getItem(key: string): Promise<string | null>;
  setItem(key: string, value: string): Promise<void>;
}

export const GUEST_CHAT_STORAGE_KEY = "rus.guest-chats.v1";

export async function readGuestChats(storage: KeyValueStorage): Promise<GuestConversation[]> {
  try {
    const raw = await storage.getItem(GUEST_CHAT_STORAGE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item): item is GuestConversation =>
      !!item && typeof item === "object" &&
      typeof item.id === "string" &&
      typeof item.title === "string" &&
      typeof item.updated_at === "string" &&
      Array.isArray(item.messages) &&
      item.messages.every((message: unknown) =>
        !!message && typeof message === "object" &&
        typeof (message as StoredMessage).id === "string" &&
        ["user", "rus"].includes((message as StoredMessage).role) &&
        typeof (message as StoredMessage).text === "string"
      )
    ).slice(0, 30).map((chat) => ({
      ...chat,
      title: chat.title.slice(0, 120),
      messages: chat.messages.slice(-80).map((message) => ({
        ...message,
        text: message.text.slice(0, 24000),
      })),
    }));
  } catch {
    return [];
  }
}

export async function writeGuestChats(
  storage: KeyValueStorage,
  chats: GuestConversation[]
): Promise<void> {
  await storage.setItem(GUEST_CHAT_STORAGE_KEY, JSON.stringify(chats));
}

export async function upsertGuestChat(
  storage: KeyValueStorage,
  chat: GuestConversation
): Promise<GuestConversation[]> {
  const chats = await readGuestChats(storage);
  // Keep local history bounded so a long-running guest chat cannot exhaust
  // Android memory when the entire conversation is rendered or serialized.
  const boundedChat: GuestConversation = {
    ...chat,
    title: chat.title.slice(0, 120),
    messages: chat.messages.slice(-80).map((message) => ({
      id: String(message.id).slice(0, 120),
      role: message.role === "rus" ? "rus" : "user",
      text: String(message.text ?? "").slice(0, 12000),
    })),
  };
  const next = [boundedChat, ...chats.filter((item) => item.id !== chat.id)]
    .sort((a, b) => b.updated_at.localeCompare(a.updated_at))
    .slice(0, 30);
  await writeGuestChats(storage, next);
  return next;
}

export async function deleteGuestChat(
  storage: KeyValueStorage,
  id: string
): Promise<GuestConversation[]> {
  const next = (await readGuestChats(storage)).filter((chat) => chat.id !== id);
  await writeGuestChats(storage, next);
  return next;
}
