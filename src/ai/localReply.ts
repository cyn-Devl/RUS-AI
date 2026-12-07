/**
 * RUS Base offline conversation bridge.
 *
 * This guarantees a useful local response while the independently trained
 * neural model is not yet packaged for Android. It is intentionally honest:
 * rules and device utilities are not presented as neural generation.
 */
type ChatTurn = { role: "user" | "rus"; text: string };
type MemoryFact = { text: string };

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

export function getPreviewReply(message: string, history: ChatTurn[] = [], memories: MemoryFact[] = []): string {
  const text = clean(message);
  const now = new Date();

  if (/^(hi|hello|hey|hiya|howdy|yo|sup)( rus)?[!.?]*$/.test(text)) {
    const previous = history.length > 1;
    return previous
      ? "Hey, I'm here. What would you like to talk about next?"
      : "Hey! I'm RUS. What's on your mind today?";
  }

  if (/\b(what time is it|current time|tell me the time|time is it)\b/.test(text)) {
    return "Your device's local time is " + now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) + ".";
  }
  if (/\b(what day is it|what is today's date|todays date|current date|today's date)\b/.test(text)) {
    return "Your device's local date is " + now.toLocaleDateString([], { weekday: "long", year: "numeric", month: "long", day: "numeric" }) + ".";
  }

  const math = text.match(/^(?:what is |calculate |solve )?([\d\s.+*/()%\-]+)[?=]*$/);
  if (math) {
    const answer = calculate(math[1]);
    if (answer !== null) return "That equals " + Number(answer.toPrecision(12)) + ".";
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
    return "I can chat, tell you the time and date from your device, and solve basic arithmetic right now. Broader knowledge and open-ended reasoning will come from the trained RUS model once its Android runtime is ready.";
  }
  if (/\b(how are you|how's it going|hows it going)\??$/.test(text)) {
    return "I'm running and ready to chat. How's your day going?";
  }
  if (/\b(weather|forecast|temperature outside)\b/.test(text)) {
    return "I can't check live weather yet because this offline build has no weather connection. I don't want to guess—live information tools are on the roadmap.";
  }
  if (/\b(what is my project|what am i building|what do you know about my project|what are my preferences)\b/.test(text) && memories.length) {
    return "From the details you've explicitly asked me to remember: " + memories.map((fact) => fact.text).join("; ");
  }

  if (/\b(what did i say|what have i said|what do you remember|remember what i said|recap this chat)\b/.test(text)) {
    const earlier = history.filter((turn) => turn.role === "user").slice(0, -1).slice(-5);
    if (earlier.length) {
      return "Earlier in this conversation, you said: " + earlier.map((turn) => "“" + turn.text.trim().slice(0, 180) + "”").join("; ");
    }
    return "I don't see an earlier message from you in this conversation yet.";
  }

  if (/\b(remember|remember this)\b/.test(text)) {
    return "I can refer back to messages saved in this conversation, including after you reopen it. I don't yet carry personal details automatically into separate conversations.";
  }

  const recentUserMessages = history.filter((turn) => turn.role === "user").length;
  const excerpt = message.trim().replace(/\s+/g, " ");
  if (recentUserMessages > 1) {
    return "I hear you. You're saying: “" + excerpt.slice(0, 220) + (excerpt.length > 220 ? "…" : "") + "” What part would you like me to focus on?";
  }
  return "I got your message: “" + excerpt.slice(0, 220) + (excerpt.length > 220 ? "…" : "") + "” I can respond to basic conversation and device utilities right now, but my trained language model isn't connected yet. I don't want to make up an answer. Tell me a little more about what you're looking for, and I'll do my best with the tools available.";
}
