/**
 * RUS Base offline conversation bridge.
 *
 * This is a deterministic local assistant layer, not the trained neural model.
 * It handles selected intents and simple follow-ups while the independent
 * RUS language model is still being trained and integrated.
 */
type ChatTurn = { role: "user" | "rus"; text: string };
type Conversion = { amount: number; from: string; to: string; result: number; label: string };

function clean(value: string): string {
  return value.toLocaleLowerCase().trim().replace(/\s+/g, " ");
}

function calculate(expression: string): number | null {
  const source = expression.replace(/,/g, "").trim();
  if (!source || !/^[\d\s.+*/()%\-^]+$/.test(source)) return null;
  const tokens = source.match(/\d+(?:\.\d+)?|[()+\-*/%^]/g);
  if (!tokens || tokens.join("") !== source.replace(/\s+/g, "")) return null;
  let index = 0;
  function factor(): number {
    const token = tokens![index++];
    if (token === "+") return factor();
    if (token === "-") return -factor();
    let value: number;
    if (token === "(") {
      value = sum();
      if (tokens![index++] !== ")") throw new Error("Missing closing parenthesis");
    } else {
      value = Number(token);
      if (!Number.isFinite(value)) throw new Error("Invalid number");
    }
    if (tokens![index] === "^") {
      index++;
      value = value ** factor();
    }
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
  return Number(value.toPrecision(12)).toLocaleString(undefined, { maximumFractionDigits: 12 });
}

function findMath(text: string): { expression: string; answer: number } | null {
  const squareRoot = text.match(/(?:what is |calculate )?(?:the )?square root of (\d+(?:\.\d+)?)/i);
  if (squareRoot) {
    const value = Number(squareRoot[1]);
    return Number.isFinite(value) && value >= 0
      ? { expression: "√" + squareRoot[1], answer: Math.sqrt(value) }
      : null;
  }
  const percent = text.match(/(?:what is |calculate )?(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)/i);
  if (percent) {
    const answer = Number(percent[1]) / 100 * Number(percent[2]);
    return Number.isFinite(answer) ? { expression: percent[1] + "% of " + percent[2], answer } : null;
  }
  const patterns = [
    /(?:what is|what's|calculate|solve|work out|how much is)\s+([\d,.\s()+*/%^\-]+?)(?=\s*(?:\?|$|please\b|and\b))/i,
    /^([\d,.\s()+*/%^\-]+?)(?:\s*=)?\s*\??$/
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

const UNIT_TABLE: Record<string, { family: string; factor: number; label: string }> = {
  sec: { family: "time", factor: 1, label: "seconds" },
  second: { family: "time", factor: 1, label: "seconds" },
  seconds: { family: "time", factor: 1, label: "seconds" },
  min: { family: "time", factor: 60, label: "minutes" },
  minute: { family: "time", factor: 60, label: "minutes" },
  minutes: { family: "time", factor: 60, label: "minutes" },
  hr: { family: "time", factor: 3600, label: "hours" },
  hour: { family: "time", factor: 3600, label: "hours" },
  hours: { family: "time", factor: 3600, label: "hours" },
  day: { family: "time", factor: 86400, label: "days" },
  days: { family: "time", factor: 86400, label: "days" },
  week: { family: "time", factor: 604800, label: "weeks" },
  weeks: { family: "time", factor: 604800, label: "weeks" },
  mm: { family: "length", factor: 0.001, label: "millimeters" },
  millimeter: { family: "length", factor: 0.001, label: "millimeters" },
  millimeters: { family: "length", factor: 0.001, label: "millimeters" },
  cm: { family: "length", factor: 0.01, label: "centimeters" },
  centimeter: { family: "length", factor: 0.01, label: "centimeters" },
  centimeters: { family: "length", factor: 0.01, label: "centimeters" },
  m: { family: "length", factor: 1, label: "meters" },
  meter: { family: "length", factor: 1, label: "meters" },
  meters: { family: "length", factor: 1, label: "meters" },
  km: { family: "length", factor: 1000, label: "kilometers" },
  kilometer: { family: "length", factor: 1000, label: "kilometers" },
  kilometers: { family: "length", factor: 1000, label: "kilometers" },
  inch: { family: "length", factor: 0.0254, label: "inches" },
  inches: { family: "length", factor: 0.0254, label: "inches" },
  in: { family: "length", factor: 0.0254, label: "inches" },
  ft: { family: "length", factor: 0.3048, label: "feet" },
  foot: { family: "length", factor: 0.3048, label: "feet" },
  feet: { family: "length", factor: 0.3048, label: "feet" },
  mile: { family: "length", factor: 1609.344, label: "miles" },
  miles: { family: "length", factor: 1609.344, label: "miles" },
  g: { family: "mass", factor: 1, label: "grams" },
  gram: { family: "mass", factor: 1, label: "grams" },
  grams: { family: "mass", factor: 1, label: "grams" },
  kg: { family: "mass", factor: 1000, label: "kilograms" },
  kilogram: { family: "mass", factor: 1000, label: "kilograms" },
  kilograms: { family: "mass", factor: 1000, label: "kilograms" },
  mg: { family: "mass", factor: 0.001, label: "milligrams" },
  milligram: { family: "mass", factor: 0.001, label: "milligrams" },
  milligrams: { family: "mass", factor: 0.001, label: "milligrams" },
  lb: { family: "mass", factor: 453.59237, label: "pounds" },
  lbs: { family: "mass", factor: 453.59237, label: "pounds" },
  pound: { family: "mass", factor: 453.59237, label: "pounds" },
  pounds: { family: "mass", factor: 453.59237, label: "pounds" },
  oz: { family: "mass", factor: 28.349523125, label: "ounces" },
  ounce: { family: "mass", factor: 28.349523125, label: "ounces" },
  ounces: { family: "mass", factor: 28.349523125, label: "ounces" },
  ml: { family: "volume", factor: 1, label: "milliliters" },
  milliliter: { family: "volume", factor: 1, label: "milliliters" },
  milliliters: { family: "volume", factor: 1, label: "milliliters" },
  l: { family: "volume", factor: 1000, label: "liters" },
  liter: { family: "volume", factor: 1000, label: "liters" },
  liters: { family: "volume", factor: 1000, label: "liters" },
  gallon: { family: "volume", factor: 3785.411784, label: "US gallons" },
  gallons: { family: "volume", factor: 3785.411784, label: "US gallons" },
  gal: { family: "volume", factor: 3785.411784, label: "US gallons" },
  cup: { family: "volume", factor: 236.5882365, label: "US cups" },
  cups: { family: "volume", factor: 236.5882365, label: "US cups" },
  pint: { family: "volume", factor: 473.176473, label: "US pints" },
  pints: { family: "volume", factor: 473.176473, label: "US pints" },
};

function findConversion(text: string): Conversion | null {
  const match = text.match(/(?:convert\s+)?(-?\d+(?:\.\d+)?)\s*([a-z]+)\s+(?:to|into|in)\s+([a-z]+)/i);
  if (!match) return null;
  const amount = Number(match[1]);
  const from = UNIT_TABLE[match[2]];
  const to = UNIT_TABLE[match[3]];
  if (!Number.isFinite(amount) || !from || !to || from.family !== to.family) {
    // Temperature is handled separately because it is not a linear conversion.
    const fromTemp = match[2] === "c" || match[2] === "celsius" || match[2] === "f" || match[2] === "fahrenheit";
    const toTemp = match[3] === "c" || match[3] === "celsius" || match[3] === "f" || match[3] === "fahrenheit";
    if (!fromTemp || !toTemp) return null;
    const sourceIsC = match[2] === "c" || match[2] === "celsius";
    const targetIsC = match[3] === "c" || match[3] === "celsius";
    const result = sourceIsC === targetIsC ? amount : sourceIsC ? amount * 9 / 5 + 32 : (amount - 32) * 5 / 9;
    return { amount, from: match[2], to: match[3], result, label: "temperature" };
  }
  return {
    amount, from: match[2], to: match[3],
    result: amount * from.factor / to.factor,
    label: from.family,
  };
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
  const conversion = findConversion(text);

  const combined: string[] = [];
  if (greeting) combined.push("Hey!");
  if (math) combined.push(math.expression + " = " + formatNumber(math.answer) + ".");
  if (conversion) combined.push(formatNumber(conversion.amount) + " " + conversion.from + " = " + formatNumber(conversion.result) + " " + conversion.to + ".");
  if (hasTime) combined.push("Your device's local time is " + now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) + ".");
  if (hasDate) combined.push("Your device's local date is " + now.toLocaleDateString([], { weekday: "long", year: "numeric", month: "long", day: "numeric" }) + ".");
  if (combined.length) {
    if (greeting && combined.length === 1) return "Hey! I'm RUS. What's on your mind today?";
    return combined.join(" ");
  }

  const priorMath = previousMath(history.slice(0, -1));
  if (priorMath) {
    const operation = text.match(/^(?:please )?(double|halve|half|square) (?:that|it|the answer)\\??$/)
      || text.match(/^(?:please )?(add|subtract|multiply|divide) (?:that|it|the answer) (?:by )?(-?\\d+(?:\\.\\d+)?)\\??$/);
    if (operation) {
      const verb = operation[1];
      const amount = operation[2] ? Number(operation[2]) : null;
      let result: number;
      let description: string;
      if (verb === "double") { result = priorMath.answer * 2; description = "doubled"; }
      else if (verb === "half" || verb === "halve") { result = priorMath.answer / 2; description = "halved"; }
      else if (verb === "square") { result = priorMath.answer ** 2; description = "squared"; }
      else if (amount !== null && verb === "add") { result = priorMath.answer + amount; description = "plus " + formatNumber(amount); }
      else if (amount !== null && verb === "subtract") { result = priorMath.answer - amount; description = "minus " + formatNumber(amount); }
      else if (amount !== null && verb === "multiply") { result = priorMath.answer * amount; description = "multiplied by " + formatNumber(amount); }
      else if (amount !== null && verb === "divide" && amount !== 0) { result = priorMath.answer / amount; description = "divided by " + formatNumber(amount); }
      else { result = NaN; description = ""; }
      if (Number.isFinite(result)) return "The previous answer was " + formatNumber(priorMath.answer) + ". " + formatNumber(priorMath.answer) + " " + description + " = " + formatNumber(result) + ".";
    }
  }
  if (/\\b(what did i ask|what was my question|repeat my last question)\\??$/.test(text)) {
    const previousQuestion = [...history.slice(0, -1)].reverse().find((turn) => turn.role === "user");
    if (previousQuestion) return "Your previous question was: “" + previousQuestion.text.trim().slice(0, 240) + "”.";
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

  if (/^(thanks|thank you|thx|ty)( rus)?[!.]*$/.test(text)) return "You're welcome! What else can I help you with?";
  if (/^(bye|goodbye|see you|later)( rus)?[!.]*$/.test(text)) return "See you later! You can pick up this conversation whenever you're ready.";
  if (/\b(who are you|what are you|what is rus)\??$/.test(text)) {
    return "I'm RUS, an independent AI project being built around our own language models. I'm currently running a limited offline conversation bridge while the trained model is being connected.";
  }
  if (/\b(are you real|are you an ai|are you human)\??$/.test(text)) return "I'm software, not a person. I'm the RUS assistant project, and the full neural model is still under development.";
  if (/\b(help|what can you do)\??$/.test(text)) {
    return "I can chat, use a few follow-ups from this conversation, solve arithmetic and percentages, convert common length/mass/volume/temperature units, and tell you your device's time and date. Open-ended knowledge and reasoning still need the trained RUS model.";
  }
  if (/\b(how are you|how's it going|hows it going)\??$/.test(text)) return "I'm running and ready to chat. How's your day going?";
  if (/\b(weather|forecast|temperature outside)\b/.test(text)) return "I can't check live weather yet because this offline build has no weather connection. I don't want to guess.";
  if (/\b(remember|remember this)\b/.test(text)) return "I can use messages in this open conversation as context, but persistent personal memory isn't implemented yet. I won't claim I've saved something as a memory.";

  const excerpt = message.trim().replace(/\s+/g, " ");
  const recentUserMessages = history.filter((turn) => turn.role === "user").length;
  const previousUser = [...history].reverse().find((turn) => turn.role === "user" && turn.text.trim() !== message.trim());
  if (recentUserMessages > 1 && previousUser) {
    return "I’m following the conversation. You just said: “" + excerpt.slice(0, 180) + (excerpt.length > 180 ? "…" : "") + "”. Before that, you said: “" + previousUser.text.trim().slice(0, 120) + "”. I can use that context for basic follow-ups, but I don't want to pretend I understand a topic I haven't actually learned.";
  }
  return "I got your message: “" + excerpt.slice(0, 220) + (excerpt.length > 220 ? "…" : "") + "”. I can handle basic conversation, arithmetic, percentages, common unit conversions, time/date, and a few context-aware follow-ups. For open-ended questions, my trained language model still needs to be connected; I won't invent an answer.";
}
