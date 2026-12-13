import AsyncStorage from "@react-native-async-storage/async-storage";
import * as Keychain from "react-native-keychain";

export type McpTool = {
  name: string;
  description?: string;
  inputSchema?: Record<string, unknown>;
};
export type McpServer = {
  id: string;
  name: string;
  url: string;
  status: "saved" | "connected" | "error";
  tools: McpTool[];
  error?: string;
  sessionId?: string;
  protocolVersion?: string;
  sessionInfo?: string;
};
export type ParsedMcpInput = { name: string; url: string; token?: string };

const STORAGE_KEY = "rus_mcp_servers_v1";
const PROTOCOL_VERSION = "2025-11-25";
const credentialService = (id: string) => "rus-mcp:" + id;
let rpcSequence = 0;

export async function saveMcpCredential(id: string, token: string): Promise<void> {
  const value = token.trim();
  if (!value) return;
  await Keychain.setGenericPassword("mcp-token", value, {
    service: credentialService(id),
    accessible: Keychain.ACCESSIBLE.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
  });
}
async function readMcpCredential(id: string): Promise<string | undefined> {
  const credentials = await Keychain.getGenericPassword({ service: credentialService(id) });
  return credentials ? credentials.password : undefined;
}
export async function removeMcpCredential(id: string): Promise<void> {
  await Keychain.resetGenericPassword({ service: credentialService(id) });
}

function normalizeUrl(value: string): string {
  const raw = value.trim();
  const match = raw.match(/^(https?):\/\/([^/?#]+)([^#]*)$/i);
  if (!match) throw new Error("Enter a valid HTTP or HTTPS MCP endpoint URL.");
  const protocol = match[1].toLowerCase();
  const authority = match[2];
  if (authority.includes("@")) throw new Error("Do not put credentials inside an MCP URL.");
  if (/[?&](?:access_token|token|api_key|key|secret)=/i.test(match[3])) {
    throw new Error("Do not put tokens in URL query parameters. Use the secure bearer-token field instead.");
  }
  const hostname = authority.startsWith("[")
    ? authority.slice(1, authority.indexOf("]")).toLowerCase()
    : authority.split(":")[0].toLowerCase();
  if (hostname === "0.0.0.0") throw new Error("Use your computer's LAN IP address, not 0.0.0.0.");
  if (hostname === "localhost" || hostname === "127.0.0.1" || hostname === "::1") {
    throw new Error("On Android, localhost points to the phone, not your computer. Use your computer's reachable LAN IP address or a secure remote MCP relay URL.");
  }
  if (protocol === "http") {
    const octets = hostname.split(".").map(Number);
    const validIpv4 = octets.length === 4 && octets.every((part: number) => Number.isInteger(part) && part >= 0 && part <= 255);
    const privateIp = validIpv4 && (octets[0] === 10 || (octets[0] === 192 && octets[1] === 168) ||
      (octets[0] === 172 && octets[1] >= 16 && octets[1] <= 31) || octets[0] === 127);
    const localHost = hostname === "localhost" || hostname.endsWith(".local") || hostname === "::1" || privateIp;
    if (!localHost) throw new Error("Use HTTPS for remote MCP servers. Unencrypted HTTP is allowed only for local/private-network endpoints.");
  }
  return (protocol + "://" + authority + match[3]).replace(/\/$/, "");
}

function bearerFrom(value: unknown): string | undefined {
  if (typeof value !== "string") return undefined;
  const match = value.trim().match(/^Bearer\s+(.+)$/i);
  return match?.[1]?.trim();
}

export function parseMcpInput(input: string): ParsedMcpInput {
  const raw = input.trim().replace(/^\`\`\`(?:json)?\s*/i, "").replace(/\s*\`\`\`$/, "");
  if (!raw) throw new Error("Paste an MCP endpoint URL or its JSON configuration.");
  if (/^https?:\/\//i.test(raw)) {
    const url = normalizeUrl(raw);
    const host: string = url.match(/^https?:\/\/([^/:]+)/i)?.[1]?.replace(/^www\./i, "") ?? "MCP server";
    const smartName = host.split(".").slice(0, -1).join(".").replace(/[._-]+/g, " ").replace(/\b\w/g, (letter: string) => letter.toUpperCase()) || host;
    return { name: smartName.slice(0, 60), url };
  }

  let data: any;
  try { data = JSON.parse(raw); }
  catch { throw new Error("That doesn't look like a URL or valid JSON."); }
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    throw new Error("MCP configuration must be a JSON object.");
  }

  let entry: any = data;
  let serverName = typeof data.name === "string" && data.name.trim() ? data.name.trim() : "";
  if (data.mcpServers && typeof data.mcpServers === "object" && !Array.isArray(data.mcpServers)) {
    const entries = Object.entries(data.mcpServers);
    const selected = entries.find(([name]) => name.toLowerCase() === "rustudio") ?? entries[0];
    if (selected) {
      serverName = selected[0];
      entry = selected[1];
    }
  }

  const candidates: unknown[] = [
    entry?.url, entry?.endpoint, entry?.serverUrl, entry?.endpointUrl,
    entry?.remoteRelayEndpointUrl, entry?.remote_relay_endpoint_url,
    entry?.remoteStreamableHttp?.url, entry?.remoteStreamableHttp?.endpoint,
    entry?.remote_streamable_http?.url, entry?.remote_streamable_http?.endpoint,
    entry?.localStreamableHttp?.url, entry?.localStreamableHttp?.endpoint,
    entry?.local_streamable_http?.url, entry?.local_streamable_http?.endpoint,
    entry?.streamableHttp?.url, entry?.streamableHttp?.endpoint,
    entry?.streamable_http?.url, entry?.streamable_http?.endpoint,
    entry?.transport?.url, entry?.transport?.endpoint,
    entry?.remoteRelay?.url, entry?.remoteRelay?.endpoint,
    entry?.relay?.url, entry?.relay?.endpoint, entry?.relay,
    data?.url, data?.endpoint, data?.remoteRelayEndpointUrl,
  ];
  const endpoint = candidates.find((value) => typeof value === "string" && /^https?:\/\//i.test(value.trim()));
  if (typeof endpoint !== "string") {
    if (entry?.command || entry?.args || entry?.transport === "stdio") {
      throw new Error("This is a local stdio MCP configuration. RUS on Android supports Streamable HTTP endpoints and remote relay URLs, not launching desktop commands.");
    }
    throw new Error("I couldn't find an HTTP Streamable MCP endpoint in that JSON. Include a url, endpoint, remoteRelayEndpointUrl, or streamableHttp.url field.");
  }

  const token = bearerFrom(entry?.headers?.Authorization ?? entry?.headers?.authorization ??
    data?.headers?.Authorization ?? data?.headers?.authorization) ??
    (typeof entry?.authorization === "string" ? bearerFrom(entry.authorization) : undefined);

  const normalizedEndpoint = normalizeUrl(endpoint);
  const endpointHost: string = normalizedEndpoint.match(/^https?:\/\/([^/:]+)/i)?.[1]?.replace(/^www\./i, "") ?? "MCP server";
  const endpointName = endpointHost.split(".").slice(0, -1).join(".").replace(/[._-]+/g, " ").replace(/\b\w/g, (letter: string) => letter.toUpperCase()) || endpointHost;
  return {
    name: (serverName || endpointName).slice(0, 60),
    url: normalizedEndpoint,
    ...(token ? { token } : {}),
  };
}

export async function readMcpServers(): Promise<McpServer[]> {
  try {
    const stored = JSON.parse((await AsyncStorage.getItem(STORAGE_KEY)) ?? "[]") as McpServer[];
    if (!Array.isArray(stored)) return [];
    return stored.filter((server) => server && typeof server.id === "string" && typeof server.url === "string")
      .map((server) => ({ ...server, status: "saved" as const, sessionId: undefined, sessionInfo: undefined }));
  } catch { return []; }
}
export async function saveMcpServer(server: McpServer): Promise<McpServer[]> {
  const current = await readMcpServers();
  const next = [server, ...current.filter((item) => item.url !== server.url)].slice(0, 12);
  await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  return next;
}
export async function removeMcpServer(id: string): Promise<McpServer[]> {
  const next = (await readMcpServers()).filter((item) => item.id !== id);
  await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  return next;
}

function parseSse(body: string): any {
  const events = body.split(/\r?\n\r?\n/);
  const messages: any[] = [];
  for (const event of events) {
    const data = event.split(/\r?\n/)
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).replace(/^ /, ""))
      .join("\n");
    if (!data || data === "[DONE]") continue;
    try { messages.push(JSON.parse(data)); } catch { /* Ignore non-JSON keepalive events. */ }
  }
  return messages.find((message) => message && message.id !== undefined) ?? messages[messages.length - 1];
}

async function rpc(
  url: string,
  method: string,
  params: Record<string, unknown> = {},
  sessionId?: string,
  notification = false,
  token?: string,
  protocolVersion = PROTOCOL_VERSION,
): Promise<{ result?: any; sessionId?: string; protocolVersion?: string }> {
  const id = ++rpcSequence + Date.now();
  // Retry only discovery/handshake requests. Never automatically retry tools/call:
  // a timed-out write may already have run on the remote Studio session.
  const retryable = method === "initialize" || method === "tools/list" || method === "ping";
  const maxAttempts = retryable ? 2 : 1;
  let lastError: unknown;
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json, text/event-stream",
          "MCP-Protocol-Version": protocolVersion,
          ...(sessionId ? { "MCP-Session-Id": sessionId } : {}),
          ...(token ? { Authorization: "Bearer " + token } : {}),
        },
        body: JSON.stringify({ jsonrpc: "2.0", ...(notification ? {} : { id }), method, params }),
        signal: controller.signal,
      });
      if (!response.ok) {
        const detail = (await response.text().catch(() => "")).slice(0, 700);
        const error = new Error("MCP server returned HTTP " + response.status + (detail ? ": " + detail : "."));
        if (retryable && [502, 503, 504, 429].includes(response.status) && attempt < maxAttempts - 1) {
          lastError = error;
          await new Promise<void>((resolve) => setTimeout(resolve, 700 * (attempt + 1)));
          continue;
        }
        throw error;
      }
      const nextSession = response.headers.get("MCP-Session-Id") ?? sessionId;
      const negotiated = response.headers.get("MCP-Protocol-Version") ?? protocolVersion;
      const body = await response.text();
      if (!body.trim()) return { sessionId: nextSession, protocolVersion: negotiated };
      const contentType = response.headers.get("Content-Type")?.toLowerCase() ?? "";
      const message = contentType.includes("text/event-stream") || body.trimStart().startsWith("data:")
        ? parseSse(body)
        : JSON.parse(body);
      if (message?.error) throw new Error(message.error.message ?? "MCP request failed.");
      if (!notification && message?.id !== undefined && String(message.id) !== String(id)) {
        throw new Error("MCP server returned a response for a different request.");
      }
      return { result: message?.result, sessionId: nextSession, protocolVersion: negotiated };
    } catch (error) {
      lastError = error;
      if (error instanceof Error && error.name === "AbortError") {
        lastError = new Error("MCP request timed out after 15 seconds. The server may be slow or unreachable. Your saved connection and previously discovered tools are kept; tap Retry to reconnect.");
      }
      const transient = error instanceof Error && (/Network request failed|timed out|AbortError/i.test(error.message));
      if (!retryable || !transient || attempt >= maxAttempts - 1) throw lastError;
      await new Promise<void>((resolve) => setTimeout(resolve, 700 * (attempt + 1)));
    } finally { clearTimeout(timer); }
  }
  throw lastError instanceof Error ? lastError : new Error("MCP request failed after retrying.");
}

export async function connectMcpServer(server: McpServer): Promise<McpServer> {
  const token = await readMcpCredential(server.id);
  const initialized = await rpc(server.url, "initialize", {
    protocolVersion: PROTOCOL_VERSION,
    capabilities: {},
    clientInfo: { name: "RUS", version: "0.0.1" },
  }, undefined, false, token, PROTOCOL_VERSION);
  const protocolVersion = typeof initialized.result?.protocolVersion === "string"
    ? initialized.result.protocolVersion
    : initialized.protocolVersion ?? PROTOCOL_VERSION;
  await rpc(server.url, "notifications/initialized", {}, initialized.sessionId, true, token, protocolVersion);

  const discovered: McpTool[] = [];
  let cursor: string | undefined;
  do {
    const listed = await rpc(server.url, "tools/list", cursor ? { cursor } : {}, initialized.sessionId, false, token, protocolVersion);
    const tools = Array.isArray(listed.result?.tools) ? listed.result.tools : [];
    for (const tool of tools) {
      if (!tool || typeof tool.name !== "string" || !tool.name.trim()) continue;
      const schema = tool.inputSchema && typeof tool.inputSchema === "object" ? tool.inputSchema : {};
      const schemaText = JSON.stringify(schema) ?? "{}";
      discovered.push({
        name: tool.name.slice(0, 100),
        description: typeof tool.description === "string" ? tool.description.slice(0, 1000) : "",
        inputSchema: schemaText.length <= 5000 ? schema : { type: "object", description: "Schema omitted because it exceeded the preview limit." },
      });
      if (discovered.length >= 600) break;
    }
    cursor = typeof listed.result?.nextCursor === "string" && discovered.length < 600 ? listed.result.nextCursor : undefined;
  } while (cursor);

  // A successful initialize handshake and complete tools/list pagination verify
  // the MCP session. Avoid invoking arbitrary session_info tools during connect:
  // some servers require arguments or permissions for that diagnostic tool.
  const sessionInfo = "MCP session established; tool discovery completed.";

  return {
    ...server,
    status: "connected",
    tools: discovered,
    sessionId: initialized.sessionId,
    protocolVersion,
    sessionInfo,
    error: undefined,
  };
}

export async function callMcpTool(server: McpServer, toolName: string, args: Record<string, unknown>): Promise<string> {
  if (server.status !== "connected") throw new Error("Connect this MCP server first.");
  if (!server.tools.some((tool) => tool.name === toolName)) throw new Error("That tool was not advertised by the connected MCP server.");
  const token = await readMcpCredential(server.id);
  const result = await rpc(server.url, "tools/call", { name: toolName, arguments: args },
    server.sessionId, false, token, server.protocolVersion ?? PROTOCOL_VERSION);
  const payload = result.result ?? {};
  if (payload.isError === true) {
    const detail = Array.isArray(payload.content)
      ? payload.content.map((item: any) => typeof item?.text === "string" ? item.text : JSON.stringify(item)).join("\n")
      : "The MCP server reported that the tool call failed.";
    throw new Error(detail.slice(0, 4000));
  }
  const value = payload.structuredContent ?? payload.content ?? payload;
  return JSON.stringify(value, null, 2).slice(0, 16000);
}


export type SuggestedMcpCall = {
  server: McpServer;
  toolName: string;
  arguments: Record<string, unknown>;
};

export function extractSuggestedMcpCall(reply: string, servers: McpServer[]): {
  reply: string;
  call?: SuggestedMcpCall;
  error?: string;
} {
  const pattern = /```rus-mcp-call\s*([\s\S]*?)```/i;
  const match = reply.match(pattern);
  if (!match) return { reply };
  let payload: any;
  try { payload = JSON.parse(match[1]); }
  catch { return { reply: reply.replace(match[0], "").trim(), error: "RUS suggested an MCP action, but its argument block was not valid JSON." }; }
  const serverHint = String(payload?.server ?? payload?.server_name ?? "");
  const toolName = String(payload?.tool ?? payload?.name ?? "");
  const args = payload?.arguments ?? payload?.args ?? {};
  if (!toolName || !args || typeof args !== "object" || Array.isArray(args)) {
    return { reply: reply.replace(match[0], "").trim(), error: "RUS suggested an MCP action with invalid fields." };
  }
  const server = servers.find((item) =>
    item.status === "connected" &&
    (item.id === serverHint || item.name.toLowerCase() === serverHint.toLowerCase()) &&
    item.tools.some((tool) => tool.name === toolName)
  );
  if (!server) {
    return {
      reply: reply.replace(match[0], "").trim(),
      error: "RUS suggested " + toolName + ", but that server/tool is not currently connected and advertised. Reconnect it before trying again.",
    };
  }
  return {
    reply: reply.replace(match[0], "").trim(),
    call: { server, toolName, arguments: args as Record<string, unknown> },
  };
}


/**
 * Selects the most relevant advertised tools for the current user request.
 * Servers can expose hundreds of tools (Rustudio does), so sending only the
 * first few tools silently hides most editing capabilities from the model.
 */
export function selectMcpToolsForPrompt(
  prompt: string,
  servers: McpServer[],
  limit = 50,
): Array<{ server_name: string; name: string; description: string; input_schema: Record<string, unknown> }> {
  const connected = servers.filter((server) =>
    server?.status === "connected" && Array.isArray(server.tools)
  );
  const words = (value: string) => value.toLowerCase().match(/[a-z0-9_]+/g) ?? [];
  const queryWords = new Set(words(prompt).filter((word) => word.length > 2));
  const aliases: Record<string, string[]> = {
    edit: ["set_source", "set_properties", "create_instance", "move_instance"],
    change: ["set_source", "set_properties", "move_instance", "rename"],
    modify: ["set_source", "set_properties", "move_instance"],
    script: ["get_source", "set_source", "grep_scripts", "script"],
    code: ["get_source", "set_source", "run_luau", "script"],
    write: ["set_source", "create_file"],
    create: ["create_instance", "clone_instance", "insert_model"],
    add: ["create_instance", "clone_instance", "insert_model"],
    delete: ["delete_instances", "remove", "delete"],
    remove: ["delete_instances", "remove", "delete"],
    move: ["move_instance", "set_properties"],
    rename: ["move_instance", "set_properties"],
    run: ["run_luau", "execute"],
    test: ["run_luau", "read_output", "screenshot"],
    inspect: ["get_tree", "get_properties", "get_source", "screenshot"],
    explore: ["get_tree", "get_selection"],
    screenshot: ["screenshot", "get_camera"],
    output: ["read_output", "clear_output"],
    error: ["read_output", "team_create_status"],
    connect: ["session_info", "team_create_status", "file_sync_status"],
    studio: ["session_info", "get_tree", "get_selection"],
    roblox: ["session_info", "get_tree", "get_selection"],
  };
  for (const word of [...queryWords]) {
    for (const alias of aliases[word] ?? []) queryWords.add(alias);
  }

  const candidates = connected.flatMap((server) => server.tools.map((tool) => {
    const name = String(tool?.name ?? "");
    const description = String(tool?.description ?? "");
    const schema = tool?.inputSchema && typeof tool.inputSchema === "object" ? tool.inputSchema : {};
    const searchableText = (name + " " + description + " " + JSON.stringify(schema)).toLowerCase();
    const searchable = new Set(words(searchableText));
    let score = 0;
    for (const word of queryWords) {
      if (searchable.has(word) || searchableText.includes(word)) score += word.includes("_") ? 5 : 2;
      else if ([...searchable].some((candidate) => candidate.includes(word) || word.includes(candidate))) score += 1;
    }
    // Give broadly useful inspection tools a small baseline so RUS can
    // inspect before editing when the request is phrased conversationally.
    if (/^(session_info|get_tree|get_properties|get_source|grep_scripts|read_output|team_create_status)$/.test(name)) score += 1;
    return {
      score,
      item: {
        server_name: String(server.name ?? "MCP server").slice(0, 80),
        name: name.slice(0, 100),
        description: description.slice(0, 500),
        input_schema: JSON.stringify(schema).length <= 2500 ? schema : {},
      },
    };
  }));
  return candidates
    .sort((a, b) => b.score - a.score || a.item.name.localeCompare(b.item.name))
    .slice(0, Math.max(1, Math.min(limit, 60)))
    .map(({ item }) => item);
}
