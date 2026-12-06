import assert from "node:assert/strict";
import test from "node:test";
import { getPreviewReply } from "./localReply.ts";

test("RUS responds to a first greeting", () => {
  assert.match(getPreviewReply("hello"), /^Hey! I'm RUS\./);
});

test("RUS handles basic arithmetic with operator precedence", () => {
  assert.equal(getPreviewReply("what is 2 + 3 * 4"), "That equals 14.");
  assert.equal(getPreviewReply("calculate (10 - 4) / 2"), "That equals 3.");
});

test("RUS does not invent an answer for unsupported live information", () => {
  assert.match(getPreviewReply("what is the weather right now"), /can't check live weather/i);
});

test("RUS is honest about persistent memory not being implemented", () => {
  assert.match(getPreviewReply("remember that my project is called RUS"), /persistent personal memory isn't implemented/i);
});

test("RUS uses recent user-turn context without claiming understanding it does not have", () => {
  const history = [
    { role: "user" as const, text: "I am making a mobile game." },
    { role: "rus" as const, text: "What kind?" },
    { role: "user" as const, text: "A soccer game." },
  ];
  const reply = getPreviewReply("A soccer game.", history);
  assert.match(reply, /You're saying:/);
  assert.match(reply, /soccer game/i);
});

test("RUS rejects malformed arithmetic and division by zero", () => {
  assert.notEqual(getPreviewReply("1 / 0"), "That equals Infinity.");
  assert.notEqual(getPreviewReply("2 + (3"), "That equals 5.");
});
