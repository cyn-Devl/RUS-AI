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

export function isDeterministicReply(message: string): boolean {
  const text = clean(message);
  const math = text.match(/^(?:(?:what(?:'s| is)|calculate|compute|evaluate|solve)\s+)?([\d\s.+*/()%\-]+)[?=]*$/);
  return Boolean(math && calculate(math[1]) !== null);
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

  const math = text.match(/^(?:(?:what(?:'s| is)|calculate|compute|evaluate|solve)\s+)?([\d\s.+*/()%\-]+)[?=]*$/);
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

  const quickAnswers: Record<string, string> = {
    "what is ai": "Artificial intelligence (AI) is software designed to perform tasks that usually require human-like abilities, such as understanding language, recognizing patterns, or making predictions.",
    "what is artificial intelligence": "Artificial intelligence is software designed to perform tasks such as understanding language, recognizing patterns, and making predictions.",
    "what is a cpu": "A CPU is the main general-purpose processor in a computer. It handles instructions and coordinates many of the computer's tasks.",
    "what is a gpu": "A GPU is a processor built to handle many calculations in parallel. That makes it especially useful for graphics and many machine-learning workloads.",
    "what is a neural network": "A neural network is a machine-learning system made of connected mathematical units. During training, it adjusts numerical weights to learn patterns from examples.",
    "what is a language model": "A language model learns patterns in text and uses them to predict likely next tokens. Larger training datasets and better training can improve its abilities, but size alone does not guarantee quality.",
    "what is a tokenizer": "A tokenizer turns text into smaller units called tokens so a language model can process it as numbers. Tokens can be whole words, word pieces, or individual characters.",
    "what is python": "Python is a general-purpose programming language known for readable syntax. It is widely used for automation, websites, data science, and machine learning.",
    "what is lua": "Lua is a lightweight scripting language designed to be embedded in applications and games. It is known for a small, simple language core and tables as its main data structure.",
    "what is luau": "Luau is a gradually typed, high-performance language derived from Lua and used by Roblox. It adds features such as optional type annotations and is used for Roblox gameplay, UI, and tools.",
    "what is html": "HTML (HyperText Markup Language) is the markup language used to structure web pages. Elements such as headings, paragraphs, links, images, and forms describe the page content.",
    "what is css": "CSS (Cascading Style Sheets) controls how web pages look, including colors, spacing, typography, layout, and responsive design.",
    "what is javascript": "JavaScript is a programming language used to add behavior to websites and build server, desktop, and mobile applications.",
    "what is typescript": "TypeScript is JavaScript with a static type system. It helps catch many mistakes during development and compiles to JavaScript.",
    "what is sql": "SQL (Structured Query Language) is used to query and manage data in relational databases, including selecting, inserting, updating, and deleting rows.",
    "what is git": "Git is a version-control system that records changes to files so developers can review history, create branches, and collaborate safely.",
    "what is an api": "An API (Application Programming Interface) is a defined way for software systems to communicate, often by sending requests and receiving structured responses.",
    "what is luau": "Luau is Roblox's scripting language, derived from Lua. It supports optional type annotations and is used for scripts, gameplay systems, UI, and tools in Roblox Studio.",
    "what is rbxmx": "An .rbxmx file is Roblox's XML model format. It can contain instances and properties such as scripts, objects, and animation-related data. You can inspect it as XML and import it into a place you own.",
    "what is rbxm": "An .rbxm file is a Roblox binary model file. It is intended for importing Roblox instances into Studio; unlike .rbxmx, it is not plain text.",
    "what is rbxm animation": "Roblox animation assets are commonly represented as animation IDs or KeyframeSequence data. For an animation file you own, identify whether it is an XML .rbxmx/.rbxlx or a binary .rbxm, then import it into Studio and verify that its rig type matches the character (R6 or R15).",
    "what is mcp": "MCP (Model Context Protocol) is a standard that lets an AI client connect to external tools and resources. RUS can discover tools from Streamable HTTP MCP servers, but it should ask before executing a tool that changes anything.",
    "what is programming": "Programming is writing instructions that tell a computer what to do. You build a program by breaking a task into clear steps and expressing them in a language the computer can run.",
    "what is machine learning": "Machine learning is a field of AI where a system learns patterns from examples instead of relying only on hand-written rules.",
    "what is the internet": "The internet is a worldwide network of connected computer networks. It lets devices exchange information using shared communication standards.",
    "what is ram": "RAM is short-term working memory used by a computer while programs are running. More available RAM lets a system keep more active data ready to use.",
    "what is an algorithm": "An algorithm is a clear sequence of steps for solving a problem or completing a task."
  };
  const directQuestion = text.replace(/[?!.]+$/g, "").trim();
  if (quickAnswers[directQuestion]) return quickAnswers[directQuestion];

  if (/^(my name is|i am called)\s+(.+)/.test(text)) {
    const name = message.trim().replace(/^(my name is|i am called)\s+/i, "").replace(/[.!?]+$/, "");
    return "Nice to meet you, " + name + ". What would you like to work on today?";
  }
  if (/^(i like|i love|i enjoy)\s+(.+)/.test(text)) {
    const interest = message.trim().replace(/^(i like|i love|i enjoy)\s+/i, "").replace(/[.!?]+$/, "");
    return "That's cool that you're interested in " + interest + ". What do you enjoy most about it?";
  }
  if (/^(i am|i'm) (sad|upset|stressed|frustrated|tired|excited|happy)\b/.test(text)) {
    const feeling = text.match(/^(?:i am|i'm) (sad|upset|stressed|frustrated|tired|excited|happy)/)?.[1];
    return feeling === "sad" || feeling === "upset" || feeling === "stressed" || feeling === "frustrated"
      ? "I'm sorry things feel that way right now. Want to tell me what's been going on? I can listen and help you think through it."
      : "Thanks for telling me. What's been happening today?";
  }
  if (/^(how do i learn|how can i learn) (programming|coding|python)\b/.test(text)) {
    return "A good way to start is to learn variables, conditions, loops, and functions, then build a tiny project that uses each one. Practice by changing the project and predicting what the code will do.";
  }
  if (/^(explain|teach me) (variables|loops|functions|if statements)\b/.test(text)) {
    const topic = text.match(/^(?:explain|teach me) (variables|loops|functions|if statements)/)?.[1];
    const explanations: Record<string, string> = {
      "variables": "A variable is a named place to store a value. For example, in Python, score = 10 stores the number 10 under the name score.",
      "loops": "A loop repeats a block of code. A for loop is useful when you know what items to go through; a while loop repeats as long as its condition stays true.",
      "functions": "A function is a reusable block of code. It can accept inputs, perform a task, and return a result.",
      "if statements": "An if statement runs code only when a condition is true. You can add elif for another condition and else for the fallback."
    };
    if (topic && explanations[topic]) return explanations[topic];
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
  return "I understand your message is about: “" + excerpt.slice(0, 220) + (excerpt.length > 220 ? "…" : "") + "” I don't have a reliable answer stored for that yet. Could you rephrase it or give me a little more context? I'll be clear when I don't know rather than inventing an answer.";
}
