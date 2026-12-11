use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use std::fmt;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ProtocolError {
    InvalidJson(String),
    InvalidEnvelope(&'static str),
    WrongServer,
    ToolNotAdvertised,
    ArgumentsMustBeObject,
    MissingRequiredArgument(String),
}

impl fmt::Display for ProtocolError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidJson(message) => write!(f, "invalid JSON: {message}"),
            Self::InvalidEnvelope(message) => write!(f, "invalid JSON-RPC envelope: {message}"),
            Self::WrongServer => write!(f, "proposal targets a different MCP server"),
            Self::ToolNotAdvertised => write!(f, "tool was not advertised by the server"),
            Self::ArgumentsMustBeObject => write!(f, "tool arguments must be a JSON object"),
            Self::MissingRequiredArgument(name) => write!(f, "missing required argument: {name}"),
        }
    }
}

impl std::error::Error for ProtocolError {}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct McpTool {
    pub name: String,
    #[serde(default)]
    pub input_schema: Value,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct McpCallProposal {
    pub server: String,
    pub tool: String,
    #[serde(default)]
    pub arguments: Value,
}

pub fn parse_json_rpc_message(input: &str) -> Result<Value, ProtocolError> {
    let value: Value = serde_json::from_str(input)
        .map_err(|error| ProtocolError::InvalidJson(error.to_string()))?;
    let object = value.as_object().ok_or(ProtocolError::InvalidEnvelope(
        "top-level message must be an object",
    ))?;
    if object.get("jsonrpc").and_then(Value::as_str) != Some("2.0") {
        return Err(ProtocolError::InvalidEnvelope("jsonrpc must equal 2.0"));
    }
    let has_method = object.get("method").and_then(Value::as_str).is_some();
    let has_result = object.contains_key("result");
    let has_error = object.contains_key("error");
    if !has_method && !has_result && !has_error {
        return Err(ProtocolError::InvalidEnvelope(
            "message must contain method, result, or error",
        ));
    }
    if has_result && has_error {
        return Err(ProtocolError::InvalidEnvelope(
            "message cannot contain both result and error",
        ));
    }
    Ok(value)
}

pub fn parse_sse_data(body: &str) -> Result<Vec<Value>, ProtocolError> {
    let mut messages = Vec::new();
    for event in body.split("\n\n") {
        let data = event
            .lines()
            .filter_map(|line| line.strip_prefix("data:"))
            .map(str::trim_start)
            .collect::<Vec<_>>()
            .join("\n");
        if data.is_empty() || data == "[DONE]" {
            continue;
        }
        messages.push(parse_json_rpc_message(&data)?);
    }
    Ok(messages)
}

pub fn validate_tool_proposal(
    proposal: &McpCallProposal,
    expected_server: &str,
    advertised_tools: &[McpTool],
) -> Result<(), ProtocolError> {
    if proposal.server != expected_server {
        return Err(ProtocolError::WrongServer);
    }
    let tool = advertised_tools
        .iter()
        .find(|tool| tool.name == proposal.tool)
        .ok_or(ProtocolError::ToolNotAdvertised)?;
    let arguments: &Map<String, Value> = proposal
        .arguments
        .as_object()
        .ok_or(ProtocolError::ArgumentsMustBeObject)?;

    if let Some(required) = tool.input_schema.get("required").and_then(Value::as_array) {
        for name in required.iter().filter_map(Value::as_str) {
            if !arguments.contains_key(name) {
                return Err(ProtocolError::MissingRequiredArgument(name.to_owned()));
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn accepts_json_rpc_response() {
        let parsed = parse_json_rpc_message(r#"{"jsonrpc":"2.0","id":7,"result":{"tools":[]}}"#);
        assert!(parsed.is_ok());
    }

    #[test]
    fn rejects_non_json_rpc_payload() {
        let parsed = parse_json_rpc_message(r#"{"status":"connected"}"#);
        assert!(matches!(parsed, Err(ProtocolError::InvalidEnvelope(_))));
    }

    #[test]
    fn parses_streamable_http_sse_events() {
        let body = "event: message\ndata: {\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{\"ok\":true}}\n\n";
        let events = parse_sse_data(body).expect("valid SSE response");
        assert_eq!(events.len(), 1);
        assert_eq!(events[0]["result"]["ok"], true);
    }

    #[test]
    fn validates_only_advertised_tool_and_required_arguments() {
        let tools = vec![McpTool {
            name: "get_tree".to_owned(),
            input_schema: json!({"type":"object","required":["path"]}),
        }];
        let proposal = McpCallProposal {
            server: "Rustudio".to_owned(),
            tool: "get_tree".to_owned(),
            arguments: json!({"path":"Workspace"}),
        };
        assert!(validate_tool_proposal(&proposal, "Rustudio", &tools).is_ok());

        let missing = McpCallProposal { arguments: json!({}), ..proposal.clone() };
        assert!(matches!(
            validate_tool_proposal(&missing, "Rustudio", &tools),
            Err(ProtocolError::MissingRequiredArgument(_))
        ));

        let unknown = McpCallProposal { tool: "delete_everything".to_owned(), ..proposal };
        assert_eq!(
            validate_tool_proposal(&unknown, "Rustudio", &tools),
            Err(ProtocolError::ToolNotAdvertised)
        );
    }
}
