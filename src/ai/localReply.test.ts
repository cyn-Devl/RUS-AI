import assert from "node:assert/strict";
import test from "node:test";
import { getPreviewReply, isDeterministicReply } from "./localReply.ts";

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

test("RUS explains saved conversation history without claiming cross-chat memory", () => {
  const reply = getPreviewReply("remember that my project is called RUS");
  assert.match(reply, /messages saved in this conversation/i);
  assert.match(reply, /separate conversations/i);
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

test("RUS can retrieve earlier user messages from the current conversation", () => {
  const history = [
    { role: "user" as const, text: "My app is called RUS." },
    { role: "rus" as const, text: "Got it." },
    { role: "user" as const, text: "What do you remember from this chat?" }
  ];
  assert.match(getPreviewReply("What do you remember from this chat?", history), /My app is called RUS/);
});

test("RUS does not invent earlier messages when the chat has no history", () => {
  assert.match(getPreviewReply("What did I say earlier?", [
    { role: "user", text: "What did I say earlier?" }
  ]), /don't see an earlier message/i);
});

test("RUS can use explicitly saved facts when answering relevant questions", () => {
  const reply = getPreviewReply("What is my project?", [], [
    { text: "My project is called RUS" }
  ]);
  assert.match(reply, /project is called RUS/i);
});


test("RUS answers foundational AI and computing questions", () => {
  assert.match(getPreviewReply("What is a GPU?"), /processor built to handle many calculations in parallel/i);
  assert.match(getPreviewReply("What is a tokenizer?"), /turns text into smaller units/i);
  assert.match(getPreviewReply("What is a language model?"), /predict likely next tokens/i);
});

test("RUS gives beginner programming explanations", () => {
  assert.match(getPreviewReply("Explain variables"), /named place to store a value/i);
  assert.match(getPreviewReply("How do I learn Python?"), /variables, conditions, loops, and functions/i);
});

test("RUS responds naturally to simple personal statements", () => {
  assert.match(getPreviewReply("My name is Alex"), /Nice to meet you, Alex/i);
  assert.match(getPreviewReply("I like building games"), /interested in building games/i);
});

test("RUS acknowledges difficult feelings without pretending to diagnose", () => {
  assert.match(getPreviewReply("I'm frustrated"), /I'm sorry things feel that way/i);
});

test("RUS is honest when it does not know an answer", () => {
  assert.match(getPreviewReply("Tell me the exact population of a tiny town"), /don't have a reliable answer stored/i);
});

test("RUS calculates natural-language arithmetic exactly and bypasses neural guessing", () => {
  assert.equal(getPreviewReply("what's 6+6"), "That equals 12.");
  assert.equal(getPreviewReply("what is 6 + 6?"), "That equals 12.");
  assert.equal(getPreviewReply("calculate 12 * 3"), "That equals 36.");
  assert.equal(isDeterministicReply("what's 6+6"), true);
  assert.equal(isDeterministicReply("explain how Python works"), false);
});

test("RUS has foundational web and Roblox scripting knowledge offline", () => {
  assert.match(getPreviewReply("What is Luau?"), /Roblox's scripting language/i);
  assert.match(getPreviewReply("What is HTML?"), /structure web pages/i);
  assert.match(getPreviewReply("What is CSS?"), /look/i);
  assert.match(getPreviewReply("What is SQL?"), /relational databases/i);
});

test("RUS recognizes Roblox animation/model file formats and MCP", () => {
  assert.match(getPreviewReply("What is RBXMX?"), /XML model format/i);
  assert.match(getPreviewReply("What is RBXM?"), /binary model file/i);
  assert.match(getPreviewReply("What is MCP?"), /Model Context Protocol/i);
});
