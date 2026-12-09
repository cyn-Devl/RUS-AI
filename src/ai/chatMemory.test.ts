import assert from "node:assert/strict";
import test from "node:test";
import {
  deleteGuestChat,
  readGuestChats,
  upsertGuestChat,
  type KeyValueStorage,
  type GuestConversation
} from "./chatMemory.ts";

function memoryStorage(): KeyValueStorage {
  const values = new Map<string, string>();
  return {
    async getItem(key) { return values.get(key) ?? null; },
    async setItem(key, value) { values.set(key, value); }
  };
}

const sample: GuestConversation = {
  id: "chat-1",
  title: "Remember this",
  updated_at: "2026-12-06T12:00:00.000Z",
  messages: [
    { id: "m1", role: "user", text: "My project is RUS." },
    { id: "m2", role: "rus", text: "I'll keep that in this saved chat." }
  ]
};

test("guest chat can be saved and restored after a new storage read", async () => {
  const storage = memoryStorage();
  await upsertGuestChat(storage, sample);
  assert.deepEqual(await readGuestChats(storage), [sample]);
});

test("upserting a chat updates it instead of creating duplicates", async () => {
  const storage = memoryStorage();
  await upsertGuestChat(storage, sample);
  const updated = { ...sample, title: "Updated title" };
  const chats = await upsertGuestChat(storage, updated);
  assert.equal(chats.length, 1);
  assert.equal(chats[0].title, "Updated title");
});

test("guest chat deletion persists", async () => {
  const storage = memoryStorage();
  await upsertGuestChat(storage, sample);
  assert.deepEqual(await deleteGuestChat(storage, sample.id), []);
  assert.deepEqual(await readGuestChats(storage), []);
});

test("corrupt local storage safely returns an empty history", async () => {
  const storage = memoryStorage();
  await storage.setItem("rus.guest-chats.v1", "{not-json");
  assert.deepEqual(await readGuestChats(storage), []);
});
