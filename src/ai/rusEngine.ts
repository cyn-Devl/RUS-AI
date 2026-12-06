import * as FileSystem from "expo-file-system/legacy";
import * as ort from "onnxruntime-react-native";

declare const process: {
  env: {
    EXPO_PUBLIC_RUS_MODEL_URL?: string;
    EXPO_PUBLIC_RUS_TOKENIZER_URL?: string;
    EXPO_PUBLIC_RUS_MANIFEST_URL?: string;
  };
};

type TokenizerFile = {
  version: number;
  vocab: number[][];
  merges: number[][];
};

type ModelManifest = {
  format_version: number;
  checkpoint_step: number;
  vocab_size: number;
  context: number;
  model_file: string;
  tokenizer_file: string;
};

type Runtime = {
  session: ort.InferenceSession;
  tokenizer: TokenizerFile;
  context: number;
  vocabSize: number;
};

type ChatTurn = { role: "user" | "rus"; text: string };

const MODEL_URL = process.env.EXPO_PUBLIC_RUS_MODEL_URL;
const TOKENIZER_URL = process.env.EXPO_PUBLIC_RUS_TOKENIZER_URL;
const MANIFEST_URL = process.env.EXPO_PUBLIC_RUS_MANIFEST_URL;

let runtimePromise: Promise<Runtime> | null = null;

function requireHttpsUrl(value: string | undefined, label: string): string {
  if (!value) throw new Error("RUS's model package isn't configured yet. The app is ready for the model, but no model files have been published to it.");
  if (!value.startsWith("https://")) throw new Error(label + " must use HTTPS.");
  return value;
}

async function loadRuntime(): Promise<Runtime> {
  const modelUrl = requireHttpsUrl(MODEL_URL, "Model URL");
  const tokenizerUrl = requireHttpsUrl(TOKENIZER_URL, "Tokenizer URL");
  const manifestUrl = requireHttpsUrl(MANIFEST_URL, "Manifest URL");

  const [manifestResponse, tokenizerResponse] = await Promise.all([
    fetch(manifestUrl),
    fetch(tokenizerUrl),
  ]);
  if (!manifestResponse.ok || !tokenizerResponse.ok) {
    throw new Error("RUS couldn't download its model information. Check the published model URLs.");
  }

  const manifest = await manifestResponse.json() as ModelManifest;
  const tokenizer = await tokenizerResponse.json() as TokenizerFile;

  if (manifest.format_version !== 1 || tokenizer.version !== 1) {
    throw new Error("This RUS model package uses an unsupported format version.");
  }
  if (!Array.isArray(tokenizer.vocab) || !Array.isArray(tokenizer.merges) ||
      tokenizer.vocab.length !== manifest.vocab_size || manifest.context < 8) {
    throw new Error("The RUS model and tokenizer don't match.");
  }

  const documentDirectory = FileSystem.documentDirectory;
  if (!documentDirectory) throw new Error("Local model storage isn't available on this device.");

  const modelPath = documentDirectory + "rus-model-" + manifest.checkpoint_step + ".onnx";
  const modelInfo = await FileSystem.getInfoAsync(modelPath);
  if (!modelInfo.exists) {
    const download = await FileSystem.downloadAsync(modelUrl, modelPath);
    if (download.status < 200 || download.status >= 300) {
      throw new Error("RUS couldn't download its model file.");
    }
  }

  const session = await ort.InferenceSession.create(modelPath);
  return {
    session,
    tokenizer,
    context: manifest.context,
    vocabSize: manifest.vocab_size,
  };
}

async function getRuntime(): Promise<Runtime> {
  if (!runtimePromise) {
    runtimePromise = loadRuntime().catch((error) => {
      runtimePromise = null;
      throw error;
    });
  }
  return runtimePromise;
}

function encodeText(text: string, tokenizer: TokenizerFile): number[] {
  const bytes = Array.from(new TextEncoder().encode(text));
  const ranks = new Map<string, number>();
  tokenizer.merges.forEach(([left, right], rank) => ranks.set(left + "," + right, rank));

  const tokens = bytes;
  while (tokens.length > 1) {
    let bestIndex = -1;
    let bestRank = Number.MAX_SAFE_INTEGER;
    for (let index = 0; index < tokens.length - 1; index += 1) {
      const rank = ranks.get(tokens[index] + "," + tokens[index + 1]);
      if (rank !== undefined && rank < bestRank) {
        bestRank = rank;
        bestIndex = index;
      }
    }
    if (bestIndex < 0) break;
    tokens.splice(bestIndex, 2, 256 + bestRank);
  }
  return tokens;
}

function decodeTokens(tokenIds: number[], tokenizer: TokenizerFile): string {
  const bytes: number[] = [];
  for (const tokenId of tokenIds) {
    const tokenBytes = tokenizer.vocab[tokenId];
    if (!tokenBytes) continue;
    bytes.push(...tokenBytes);
  }
  return new TextDecoder().decode(new Uint8Array(bytes));
}

function chooseNextToken(logits: Float32Array, offset: number, vocabSize: number): number {
  const candidates: Array<{ id: number; score: number }> = [];
  for (let id = 0; id < vocabSize; id += 1) {
    candidates.push({ id, score: logits[offset + id] / 0.8 });
  }
  candidates.sort((a, b) => b.score - a.score);
  const top = candidates.slice(0, Math.min(24, candidates.length));
  const maxScore = top[0].score;
  const weights = top.map((item) => Math.exp(item.score - maxScore));
  const total = weights.reduce((sum, weight) => sum + weight, 0);
  let choice = Math.random() * total;
  for (let index = 0; index < top.length; index += 1) {
    choice -= weights[index];
    if (choice <= 0) return top[index].id;
  }
  return top[0].id;
}

async function nextToken(runtime: Runtime, tokens: number[]): Promise<number> {
  const inputIds = tokens.slice(-runtime.context);
  const tensor = new ort.Tensor(
    "int64",
    BigInt64Array.from(inputIds, (id) => BigInt(id)),
    [1, inputIds.length],
  );
  const outputs = await runtime.session.run({ tokens: tensor }, ["logits"]);
  const output = outputs.logits;
  if (!output || !(output.data instanceof Float32Array)) {
    throw new Error("RUS received an unexpected model output.");
  }
  const offset = (inputIds.length - 1) * runtime.vocabSize;
  return chooseNextToken(output.data, offset, runtime.vocabSize);
}

export async function generateRusReply(
  message: string,
  history: ChatTurn[] = [],
): Promise<string> {
  const runtime = await getRuntime();
  const recentTurns = history.slice(-6);
  const transcript = recentTurns
    .map((turn) => (turn.role === "user" ? "User: " : "RUS: ") + turn.text)
    .join("\n");
  const prompt = (transcript ? transcript + "\n" : "") + "User: " + message + "\nRUS:";
  const tokens = encodeText(prompt, runtime.tokenizer).slice(-runtime.context);
  const startingLength = tokens.length;
  const maxNewTokens = Math.min(120, runtime.context);

  for (let index = 0; index < maxNewTokens; index += 1) {
    const token = await nextToken(runtime, tokens);
    tokens.push(token);
    const partial = decodeTokens(tokens.slice(startingLength), runtime.tokenizer);
    if (partial.includes("\nUser:")) break;
  }

  let answer = decodeTokens(tokens.slice(startingLength), runtime.tokenizer);
  const nextTurn = answer.indexOf("\nUser:");
  if (nextTurn >= 0) answer = answer.slice(0, nextTurn);
  answer = answer.trim();
  if (!answer) throw new Error("RUS didn't generate a readable response. This model version needs more training.");
  return answer;
}
