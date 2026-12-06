import test from "node:test";
import assert from "node:assert/strict";
import { getPreviewReply } from "./localReply.ts";

test("answers arithmetic embedded in a greeting", () => {
  assert.equal(getPreviewReply("Hello RUS, what is 8598 + 3939?"), "Hey! 8598 + 3939 = 12,537.");
});

test("answers percentage questions", () => {
  assert.equal(getPreviewReply("What is 15% of 80?"), "15% of 80 = 12.");
});

test("converts common units", () => {
  assert.equal(getPreviewReply("Convert 5 km to miles"), "5 km = 3.10685596119 miles.");
});

test("combines independent time and greeting intents", () => {
  const reply = getPreviewReply("Hi, what time is it?");
  assert.match(reply, /^Hey! Your device's local time is /);
});

test("uses earlier turns for arithmetic follow-ups", () => {
  const history = [
    { role: "user", text: "What is 20 * 4?" },
    { role: "rus", text: "20 * 4 = 80." },
    { role: "user", text: "What was the answer?" },
  ];
  assert.equal(getPreviewReply("What was the answer?", history), "The answer to 20 * 4 was 80.");
});

test("does not claim to know unsupported live weather", () => {
  assert.match(getPreviewReply("What's the weather outside?"), /can't check live weather/i);
});

test("converts time units", () => {
  assert.equal(getPreviewReply("Convert 2 hours to minutes"), "2 hours = 120 minutes.");
});

test("can transform a previous arithmetic answer", () => {
  const history = [
    { role: "user", text: "What is 20 * 4?" },
    { role: "rus", text: "20 * 4 = 80." },
    { role: "user", text: "Double that" },
  ];
  assert.equal(getPreviewReply("Double that", history), "The previous answer was 80. 80 doubled = 160.");
});

test("can recall the previous user question", () => {
  const history = [
    { role: "user", text: "What is the capital of France?" },
    { role: "rus", text: "I don't have that fact available in this offline build." },
    { role: "user", text: "What did I ask?" },
  ];
  assert.equal(getPreviewReply("What did I ask?", history), "Your previous question was: “What is the capital of France?”.");
});

test("supports powers and grouped expressions", () => {
  assert.equal(getPreviewReply("What is (2 + 3)^2?"), "(2 + 3)^2 = 25.");
});

test("supports square roots", () => {
  assert.equal(getPreviewReply("What is the square root of 81?"), "√81 = 9.");
});
