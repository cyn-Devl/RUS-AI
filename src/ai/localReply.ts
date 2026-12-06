/**
 * RUS Base offline conversation bridge.
 *
 * This is a deterministic local assistant layer, not the trained neural model.
 * It handles several intents in one message and uses recent chat turns for
 * simple follow-ups until the independent RUS language model is integrated.
 */
type ChatTurn = { role: "user" | "rus"; text: string };

function clean(value: string): string {
  return value.toLocaleLowerCase().trim().replace(/\s+/g, " ");
}

function calculate(expression: string): number | null {
  const source = expression.replace(/,/g, "").trim();
  if (!source || !/^[\d\s.+*/()%\-]+$/.test(source)) return null;
  const tokens = source.match(/\d+(?:\.\d+)?|[()+\-*/%]/g);
  if (!tokens || tokens.join("") !== source.replace(/\s+/g, "")) return null;
  let index = 0;
  function factor(): number {
    const token = tokens![index++];
    if (token === "+") return factor();
    if (token === "-") return -factor();
    if (token === "(") {
      const value = sum();
      if (tokens![index++] !== ")") throw new Error("Missing closing parenthesis");
      return value;
    }
    const value = Number(token);
    if (!Number.isFinite(value)) throw new Error("Invalid number");
    return value;
  }
  function product(): number {
    let value = factor();
    while (index < tokens!.length && ["*", "/", "%"].includes(tokens![index])) {
      const op = tokens![index++];
      const right = factor();
      if ((op === "/" || op === "%") && right === 0) throw new Error("Division by zero");
      value = op === "*" ? value * right : op === "/" ? value / right : value % right;
    }
    return value;
  }
  function sum(): number {
    let value = product();
    while (index < tokens!.length && ["+", "-"].includes(tokens![index])) {
      const op = tokens![index++];
      const right = product();
      value = op === "+" ? value + right : value - right;
    }
    return value;
  }
  try {
    const result = sum();
    return index === tokens.length && Number.isFinite(result) ? result : null;
  } catch {
    return null;
  }
}

function formatNumber(value: number): string {
  return Number(value.toPrecision(12)).toLocaleString();
}

function findMath(text: string): { expression: string; answer: number } | null {
  // Match math embedded in ordinary sentences, not just messages containing math alone.
  const patterns = [
    /(?:what is|what's|calculate|solve|work out|how much is)\s+([\d,.\s()+*/%\-]+?)(?=\s*(?:\?|$|please\b|and\b))/i,
    /^([\d,.\s()+*/%\-]+?)(?:\s*=)?\s*\??$/
  ];
  for (const pattern of patterns) {
    const match = text.match(pattern);
    if (!match?.[1]) continue;
    const expression = match[1].trim().replace(/[,.]+$/, "");
    const answer = calculate(expression);
    if (answer !== null) return { expression, answer };
  }
  return null;
}

function previousMath(history: ChatTurn[]): { expression: string; answer: number } | null {
  for (let i = history.length - 1; i >= 0; i--) {
    if (history[i].role !== "user") continue;
    const found = findMath(history[i].text);
    if (found) return found;
  }
  return null;
}

export function getPreviewReply(message: string, history: ChatTurn[] = []): string {
  const text = clean(message);
  const now = new Date();
  const greeting = /\b(hi|hello|hey|hiya|howdy|yo|sup)\b/i.test(text);
  const hasTime = /\b(what time is it|current time|tell me the time|time is it)\b/.test(text);
  const hasDate = /\b(what day is it|what is today's date|todays date|current date|today's date)\b/.test(text);
  const math = findMath(text);

  // Combine independent intents, so "Hello RUS, what is 2 + 2?" gets one useful reply.
  const combined: string[] = [];
  if (greeting) combined.push("Hey!");
  if (math) combined.push(math.expression + " = " + formatNumber(math.answer) + ".");
  if (hasTime) combined.push("Your device's local time is " + now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) + ".");
  if (hasDate) combined.push("Your device's local date is " + now.toLocaleDateString([], { weekday: "long", year: "numeric", month: "long", day: "numeric" }) + ".");
  if (combined.length) {
    if (greeting && combined.length === 1) return "Hey! I'm RUS. What's on your mind today?";
    return combined.join(" ");
  }

  if (/\b(what was the answer|repeat that answer|what did you get|and the answer|what about that)\??$/.test(text)) {
    const prior = previousMath(history.slice(0, -1));
    if (prior) return "The answer to " + prior.expression + " was " + formatNumber(prior.answer) + ".";
  }
  if (/\b(explain that|explain the answer|how did you get that)\??$/.test(text)) {
    const prior = previousMath(history.slice(0, -1));
    if (prior) return "I evaluated " + prior.expression + " using normal arithmetic order: multiplication and division before addition and subtraction. The result is " + formatNumber(prior.answer) + ".";
  }
  if (/\b(what do you mean|say more|tell me more)\??$/.test(text)) {
    const lastRus = [...history].reverse().find((turn) => turn.role === "rus");
    if (lastRus) return "I was referring to this: " + lastRus.text;
  }

  if (/^(thanks|thank you|thx|ty)( rus)?[!.]*$/.test(text)) {
    return "You're welcome! What else can I help you with?";
  }
  if (/^(bye|goodbye|see you|later)( rus)?[!.]*$/.test(text)) {
    return "See you later! You can pick up this conversation whenever you're ready.";
  }
  if (/\b(who are you|what are you|what is rus)\??$/.test(text)) {
    return "I'm RUS, an independent AI project being built around our own language models. I'm currently running a limited offline conversation bridge while the trained model is being connected.";
  }
  if (/\b(are you real|are you an ai|are you human)\??$/.test(text)) {
    return "I'm software, not a person. I'm the RUS assistant project, and the full neural model is still under development.";
  }
  if (/\b(help|what can you do)\??$/.test(text)) {
    return "I can chat, understand a few follow-up questions using this conversation, tell you the time and date from your device, and solve arithmetic—even when those requests are combined in one message. Broader knowledge and open-ended reasoning still need the trained RUS model.";
  }
  if (/\b(how are you|how's it going|hows it going)\??$/.test(text)) {
    return "I'm running and ready to chat. How's your day going?";
  }
  if (/\b(weather|forecast|temperature outside)\b/.test(text)) {
    return "I can't check live weather yet because this offline build has no weather connection. I don't want to guess.";
  }
  if (/\b(remember|remember this)\b/.test(text)) {
    return "I can use messages in this open conversation as context, but persistent personal memory isn't implemented yet. I won't claim I've saved something as a memory.";
  }

  const recentUserMessages = history.filter((turn) => turn.role === "user").length;
  const previousUser = [...history].reverse().find((turn) => turn.role === "user" && turn.text.trim() !== message.trim());
  const excerpt = message.trim().replace(/\s+/g, " ");
  if (recentUserMessages > 1 && previousUser) {
    return "I’m following the conversation. You just said: “" + excerpt.slice(0, 180) + (excerpt.length > 180 ? "…" : "") + "”. Before that, you said: “" + previousUser.text.trim().slice(0, 120) + "”. I can use that context for basic follow-ups, but I don't want to pretend I understand a topic I haven't actually learned.";
  }
  return "I got your message: “" + excerpt.slice(0, 220) + (excerpt.length > 220 ? "…" : "") + "”. I can handle basic conversation, arithmetic, time/date, and a few context-aware follow-ups. For open-ended questions, my trained language model still needs to be connected; I won't invent an answer.";
}
