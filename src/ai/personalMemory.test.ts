import assert from "node:assert/strict";
import test from "node:test";
import { handlePersonalMemory, readPersonalFacts, type MemoryStorage } from "./personalMemory.ts";

function store(): MemoryStorage {
  const data = new Map<string, string>();
  return { async getItem(key) { return data.get(key) ?? null; }, async setItem(key, value) { data.set(key, value); } };
}

test("explicit remember saves a non-sensitive fact and it survives reads", async () => {
  const storage = store();
  const reply = await handlePersonalMemory("Remember that my project is called RUS", storage);
  assert.match(reply ?? "", /I'll remember this on this device/);
  assert.equal((await readPersonalFacts(storage))[0].text, "my project is called RUS");
});

test("memory can be recalled in a separate conversation", async () => {
  const storage = store();
  await handlePersonalMemory("Remember that I prefer concise answers", storage);
  const reply = await handlePersonalMemory("What do you remember about me?", storage);
  assert.match(reply ?? "", /prefer concise answers/);
});

test("sensitive details are not stored", async () => {
  const storage = store();
  const reply = await handlePersonalMemory("Remember that my password is hunter123", storage);
  assert.match(reply ?? "", /won't save passwords/i);
  assert.equal((await readPersonalFacts(storage)).length, 0);
});

test("user can clear personal facts without deleting transcripts", async () => {
  const storage = store();
  await handlePersonalMemory("Remember that I build RUS", storage);
  const reply = await handlePersonalMemory("Forget everything", storage);
  assert.match(reply ?? "", /chat transcripts are separate/i);
  assert.equal((await readPersonalFacts(storage)).length, 0);
});

test("ordinary messages are not automatically stored", async () => {
  const storage = store();
  assert.equal(await handlePersonalMemory("My project is RUS", storage), null);
  assert.equal((await readPersonalFacts(storage)).length, 0);
});
