//! Opt-in JSON-RPC 2.0 stdio MCP server for `sculta-roblox` (3 compact tools).

use crate::request::Params;
use crate::{build, limits_text, summary_text, Result};
use serde_json::{json, Value};
use std::io::{self, Write};
use std::path::PathBuf;

pub fn tools_list_json() -> Value {
    let common = json!({
        "code": {"type": "string", "description": "Sculta-Pipe script; sizes are studs, Z-up"},
        "path": {"type": "string", "description": "script or .glb/.obj/.stl file instead of code"},
        "unit": {"type": "string", "description": "stud|scene|m|cm|mm|in|ft"},
        "scale": {"type": "number"},
        "max_tris": {"type": "integer"},
        "fit": {"type": "boolean", "description": "decimate parts over the triangle budget"}
    });
    let mut build_props = common.as_object().cloned().unwrap_or_default();
    for (k, v) in [
        ("out_dir", json!({"type": "string"})),
        ("name", json!({"type": "string"})),
        (
            "formats",
            json!({"type": "string", "description": "obj,glb,luau,all"}),
        ),
        (
            "pivot",
            json!({"type": "string", "enum": ["center", "bottom", "origin"]}),
        ),
        (
            "view",
            json!({"type": "string", "enum": ["quad", "iso", "front", "back", "left", "right", "top"]}),
        ),
        (
            "preview",
            json!({"type": "boolean", "description": "default true"}),
        ),
        (
            "no_ref",
            json!({"type": "boolean", "description": "hide the reference avatar"}),
        ),
    ] {
        build_props.insert(k.into(), v);
    }
    json!([
        {
            "name": "roblox_build",
            "description": "Build Roblox-ready MeshParts from a script: studs, Y-up, split by material, budget audit; writes .obj/.glb/.luau/manifest to out_dir and returns a scale-referenced preview image.",
            "inputSchema": {"type": "object", "properties": build_props}
        },
        {
            "name": "roblox_check",
            "description": "Audit a script or mesh against Roblox MeshPart budgets (triangles, extent, UVs, collision) without writing files.",
            "inputSchema": {"type": "object", "properties": common}
        },
        {
            "name": "roblox_limits",
            "description": "Roblox conventions: studs, axes, budgets, scripting tips.",
            "inputSchema": {"type": "object", "properties": {}}
        }
    ])
}

fn s(args: &Value, k: &str) -> Option<String> {
    args.get(k).and_then(Value::as_str).map(str::to_string)
}

fn b(args: &Value, k: &str) -> bool {
    args.get(k).and_then(Value::as_bool).unwrap_or(false)
}

fn params(args: &Value, writing: bool) -> Params {
    Params {
        code: s(args, "code"),
        path: s(args, "path"),
        out_dir: if writing { s(args, "out_dir") } else { None },
        name: s(args, "name"),
        formats: s(args, "formats"),
        unit: s(args, "unit"),
        scale: args.get("scale").and_then(Value::as_f64),
        pivot: s(args, "pivot"),
        max_tris: args
            .get("max_tris")
            .and_then(Value::as_u64)
            .map(|v| v as usize),
        max_extent: None,
        fit: b(args, "fit"),
        no_ground: false,
        y_up: false,
        preview_path: None,
        want_preview: writing && args.get("preview").and_then(Value::as_bool).unwrap_or(true),
        view: s(args, "view"),
        size: None,
        no_ref: b(args, "no_ref"),
        eye: s(args, "eye"),
        look: s(args, "look"),
        fov: args.get("fov").and_then(Value::as_f64),
    }
}

const B64: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

pub fn base64(data: &[u8]) -> String {
    let mut out = String::with_capacity(data.len().div_ceil(3) * 4);
    for c in data.chunks(3) {
        let n = (u32::from(c[0]) << 16)
            | (u32::from(*c.get(1).unwrap_or(&0)) << 8)
            | u32::from(*c.get(2).unwrap_or(&0));
        out.push(B64[(n >> 18) as usize & 63] as char);
        out.push(B64[(n >> 12) as usize & 63] as char);
        out.push(if c.len() > 1 {
            B64[(n >> 6) as usize & 63] as char
        } else {
            '='
        });
        out.push(if c.len() > 2 {
            B64[n as usize & 63] as char
        } else {
            '='
        });
    }
    out
}

fn tool_call(name: &str, args: &Value, roots: &[PathBuf]) -> Result<Vec<Value>> {
    match name {
        "roblox_limits" => Ok(vec![json!({"type": "text", "text": limits_text()})]),
        "roblox_check" | "roblox_build" => {
            let writing = name == "roblox_build";
            let mut req = params(args, writing).into_request(roots)?;
            if writing && req.out_dir.is_none() {
                // Without a folder there is nothing to write, but the preview image still comes back.
                req.formats.clear();
            }
            let report = build(req)?;
            let mut content = vec![json!({"type": "text", "text": summary_text(&report)})];
            if let Some(png) = &report.preview_png {
                content
                    .push(json!({"type": "image", "data": base64(png), "mimeType": "image/png"}));
            }
            Ok(content)
        }
        other => Err(crate::RobloxError::Usage(format!("unknown tool '{other}'"))),
    }
}

pub fn handle_jsonrpc_value_with_roots(req: &Value, roots: &[PathBuf]) -> Option<Value> {
    let id = req.get("id").cloned();
    let method = req.get("method").and_then(Value::as_str).unwrap_or("");
    id.as_ref()?;
    let result = match method {
        "initialize" => json!({
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "sculta-roblox", "version": env!("CARGO_PKG_VERSION")}
        }),
        "ping" => json!({}),
        "tools/list" => json!({"tools": tools_list_json()}),
        "tools/call" => {
            let params = req.get("params").cloned().unwrap_or(Value::Null);
            let Some(name) = params.get("name").and_then(Value::as_str) else {
                return Some(json!({"jsonrpc": "2.0", "id": id,
                    "error": {"code": -32602, "message": "invalid params: missing tool name"}}));
            };
            let args = params
                .get("arguments")
                .cloned()
                .unwrap_or_else(|| json!({}));
            match tool_call(name, &args, roots) {
                Ok(content) => json!({"content": content, "isError": false}),
                Err(e) => {
                    json!({"content": [{"type": "text", "text": format!("ERR: {e}")}], "isError": true})
                }
            }
        }
        _ => {
            return Some(json!({"jsonrpc": "2.0", "id": id,
                "error": {"code": -32601, "message": format!("method not found: {method}")}}))
        }
    };
    Some(json!({"jsonrpc": "2.0", "id": id, "result": result}))
}

pub fn handle_jsonrpc_request_with_roots(line: &str, roots: &[PathBuf]) -> Option<String> {
    let t = line.trim();
    if t.is_empty() {
        return None;
    }
    match serde_json::from_str::<Value>(t) {
        Ok(v) => handle_jsonrpc_value_with_roots(&v, roots).map(|r| r.to_string()),
        Err(e) => Some(
            json!({"jsonrpc": "2.0", "id": null, "error": {"code": -32700, "message": format!("parse error: {e}")}})
                .to_string(),
        ),
    }
}

/// Serve JSON-RPC over stdio; `roots` limits file access (empty = unrestricted).
pub fn run_mcp_stdio_with_roots(roots: &[PathBuf]) -> Result<()> {
    let stdin = io::stdin();
    let stdout = io::stdout();
    loop {
        let mut line = String::new();
        if stdin.read_line(&mut line)? == 0 {
            break;
        }
        if let Some(resp) = handle_jsonrpc_request_with_roots(&line, roots) {
            let mut out = io::BufWriter::new(stdout.lock());
            writeln!(out, "{resp}")?;
            out.flush()?;
        }
    }
    Ok(())
}
