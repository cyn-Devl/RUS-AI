import AsyncStorage from "@react-native-async-storage/async-storage";
import * as Keychain from "react-native-keychain";

export type McpTool = { name: string; description?: string; inputSchema?: Record<string, unknown> };
export type McpServer = {
  id: string;
  name: string;
  url: string;
  status: "saved" | "connected" | "error";
  tools: McpTool[];
  error?: string;
  sessionId?: string;
};
const STORAGE_KEY = "rus_mcp_servers_v1";
const PROTOCOL_VERSION = "2025-03-26";
const credentialService = (id: string) => "rus-mcp:" + id;

export async function saveMcpCredential(id: string, token: string): Promise<void> {
  if (token.trim()) await Keychain.setGenericPassword("mcp-token", token.trim(), {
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
  if (/[?&](?:access_token|token|api_key|key|secret)=/i.test(match[3])) throw new Error("Do not put tokens in URL query parameters. Use the secure bearer-token field instead.");
  const hostname = authority.startsWith("[")
    ? authority.slice(1, authority.indexOf("]")).toLowerCase()
    : authority.split(":")[0].toLowerCase();
  if (hostname === "0.0.0.0") throw new Error("Use your computer's LAN IP address, not 0.0.0.0.");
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

export function parseMcpInput(input: string): { name: string; url: string } {
  const raw = input.trim().replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
  if (!raw) throw new Error("Paste an MCP endpoint URL or its JSON configuration.");
  if (/^https?:\/\//i.test(raw)) return { name: "MCP server", url: normalizeUrl(raw) };
  let data: any;
  try { data = JSON.parse(raw); } catch { throw new Error("That doesn't look like a URL or valid JSON."); }
  if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error("MCP configuration must be a JSON object.");
  const candidates: Array<[string, any]> = [
    ["url", data.url], ["endpoint", data.endpoint], ["serverUrl", data.serverUrl],
    ["endpointUrl", data.endpointUrl], ["remoteRelayEndpointUrl", data.remoteRelayEndpointUrl ?? data.remote_relay_endpoint_url],
    ["streamableHttp", data.streamableHttp?.url ?? data.streamableHttp?.endpoint ?? data.streamable_http?.url ?? data.streamable_http?.endpoint ?? data.streamableHttp ?? data.streamable_http],
    ["remoteStreamableHttp", data.remoteStreamableHttp?.url ?? data.remoteStreamableHttp?.endpoint ?? data.remote_streamable_http?.url ?? data.remote_streamable_http?.endpoint ?? data.remoteStreamableHttp ?? data.remote_streamable_http],
    ["localStreamableHttp", data.localStreamableHttp?.url ?? data.localStreamableHttp?.endpoint ?? data.local_streamable_http?.url ?? data.local_streamable_http?.endpoint ?? data.localStreamableHttp ?? data.local_streamable_http],
    ["transport", data.transport?.url ?? data.transport?.endpoint],
    ["remoteRelay", data.remoteRelay?.url ?? data.remoteRelay?.endpoint],
    ["relay", data.relay?.url ?? data.relay?.endpoint ?? data.relay],
  ];
  let endpoint = candidates.find(([, value]) => typeof value === "string" && /^https?:\/\//i.test(value.trim()))?.[1];
  if (!endpoint && data.mcpServers && typeof data.mcpServers === "object") {
    const entry = Object.values(data.mcpServers).find((item: any) => item && typeof item.url === "string");
    endpoint = (entry as any)?.url;
  }
  if (!endpoint) {
    if (data.command || data.args || data.transport === "stdio") throw new Error("This is a local stdio MCP configuration. RUS mobile currently supports Streamable HTTP endpoints and remote relay URLs, not launching desktop commands.");
    throw new Error("I couldn't find an HTTP Streamable MCP endpoint in that JSON. Include a url, endpoint, serverUrl, remoteRelayEndpointUrl, or streamableHttp.url field.");
  }
  const url = normalizeUrl(endpoint);
  return { name: typeof data.name === "string" ? data.name.slice(0, 60) : "MCP server", url };
}

export async function readMcpServers(): Promise<McpServer[]> {
  try {
    const stored = JSON.parse((await AsyncStorage.getItem(STORAGE_KEY)) ?? "[]") as McpServer[];
    return stored.map((server) => ({ ...server, status: "saved" as const, sessionId: undefined }));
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

async function rpc(url: string, method: string, params: Record<string, unknown> = {}, sessionId?: string, notification = false, token?: string): Promise<{ result?: any; sessionId?: string }> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json, text/event-stream",
        "MCP-Protocol-Version": PROTOCOL_VERSION,
        ...(sessionId ? { "MCP-Session-Id": sessionId } : {}),
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      body: JSON.stringify({ jsonrpc: "2.0", ...(notification ? {} : { id: Date.now() }), method, params }),
      signal: controller.signal,
    });
    if (!response.ok) throw new Error("MCP server returned HTTP " + response.status + ".");
    const nextSession = response.headers.get("MCP-Session-Id") ?? sessionId;
    const body = await response.text();
    if (!body.trim()) return { sessionId: nextSession };
    let message: any;
    if (body.trimStart().startsWith("data:") || body.includes("data:")) {
      const events = body.split(/\r?\n/).filter((line) => line.startsWith("data:"))
        .map((line) => { try { return JSON.parse(line.slice(5).trim()); } catch { return null; } })
        .filter((entry) => entry !== null);
      message = events.find((entry) => entry.id !== undefined) ?? events[events.length - 1];
    } else message = JSON.parse(body);
    if (message?.error) throw new Error(message.error.message ?? "MCP request failed.");
    return { result: message?.result, sessionId: nextSession };
  } catch (error) {
    if (error instanceof Error && error.name === "AbortError") throw new Error("MCP connection timed out.");
    throw error;
  } finally { clearTimeout(timer); }
}

export async function connectMcpServer(server: McpServer): Promise<McpServer> {
  const token = await readMcpCredential(server.id);
  const initialized = await rpc(server.url, "initialize", {
    protocolVersion: PROTOCOL_VERSION,
    capabilities: {},
    clientInfo: { name: "RUS", version: "0.0.4-RT" },
  }, undefined, false, token);
  await rpc(server.url, "notifications/initialized", {}, initialized.sessionId, true, token);
  const listed = await rpc(server.url, "tools/list", {}, initialized.sessionId, false, token);
  const tools = Array.isArray(listed.result?.tools) ? listed.result.tools.map((tool: any) => {
    const schema = tool.inputSchema && typeof tool.inputSchema === "object" ? tool.inputSchema : {};
    const schemaText = JSON.stringify(schema) ?? "{}";
    return {
      name: String(tool.name ?? "").slice(0, 100),
      description: typeof tool.description === "string" ? tool.description.slice(0, 1000) : "",
      inputSchema: schemaText.length <= 1500 ? schema : { type: "object", description: "Schema omitted because it exceeded the preview limit. Check the MCP server documentation." },
    };
  }).filter((tool: McpTool) => tool.name).slice(0, 100) : [];
  return { ...server, status: "connected", tools, sessionId: listed.sessionId ?? initialized.sessionId, error: undefined };
}

export async function callMcpTool(server: McpServer, toolName: string, args: Record<string, unknown>): Promise<string> {
  if (server.status !== "connected") throw new Error("Connect this MCP server first.");
  const token = await readMcpCredential(server.id);
  const result = await rpc(server.url, "tools/call", { name: toolName, arguments: args }, server.sessionId, false, token);
  return JSON.stringify(result.result?.content ?? result.result ?? {}, null, 2).slice(0, 12000);
}
