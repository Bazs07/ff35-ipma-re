//! Minimal Ford VBF parser (v2.x) to extract binary payload blocks directly from `.VBF` files.

use std::path::Path;

#[derive(Debug, Clone)]
pub struct VbfBlock {
    pub addr: u32,
    pub data: Vec<u8>,
    pub checksum: u16,
}

/// Load either a raw `.bin` file (at `default_addr`) or a Ford `.VBF` file.
pub fn load_bin_or_vbf(path: &Path, default_addr: u32) -> Result<Vec<VbfBlock>, String> {
    let raw = std::fs::read(path).map_err(|e| format!("failed to read {}: {e}", path.display()))?;
    if raw.starts_with(b"vbf_version") || raw.starts_with(b"//") || raw.starts_with(b"/*") {
        parse_vbf(&raw)
    } else {
        Ok(vec![VbfBlock {
            addr: default_addr,
            data: raw,
            checksum: 0,
        }])
    }
}

pub fn parse_vbf(raw: &[u8]) -> Result<Vec<VbfBlock>, String> {
    // Find the end of the ASCII header: matching top-level '}' after "header"
    let mut i = 0usize;
    let mut depth = 0i32;
    let mut in_str = false;
    let mut in_line_comment = false;
    let mut in_block_comment = false;
    let mut saw_open = false;

    while i < raw.len() {
        let b = raw[i];
        if in_line_comment {
            if b == b'\n' {
                in_line_comment = false;
            }
            i += 1;
            continue;
        }
        if in_block_comment {
            if b == b'*' && i + 1 < raw.len() && raw[i + 1] == b'/' {
                in_block_comment = false;
                i += 2;
                continue;
            }
            i += 1;
            continue;
        }
        if in_str {
            if b == b'\\' && i + 1 < raw.len() {
                i += 2;
                continue;
            }
            if b == b'"' {
                in_str = false;
            }
            i += 1;
            continue;
        }
        if b == b'/' && i + 1 < raw.len() {
            if raw[i + 1] == b'/' {
                in_line_comment = true;
                i += 2;
                continue;
            }
            if raw[i + 1] == b'*' {
                in_block_comment = true;
                i += 2;
                continue;
            }
        }
        match b {
            b'"' => in_str = true,
            b'{' => {
                depth += 1;
                saw_open = true;
            }
            b'}' => {
                depth -= 1;
                if saw_open && depth == 0 {
                    i += 1;
                    break;
                }
            }
            _ => {}
        }
        i += 1;
    }

    if !saw_open || depth != 0 {
        return Err("invalid VBF header (unbalanced braces)".to_string());
    }

    let mut blocks = Vec::new();
    while i + 8 <= raw.len() {
        let addr = u32::from_be_bytes([raw[i], raw[i + 1], raw[i + 2], raw[i + 3]]);
        let len = u32::from_be_bytes([raw[i + 4], raw[i + 5], raw[i + 6], raw[i + 7]]) as usize;
        i += 8;
        if i + len + 2 > raw.len() {
            return Err(format!(
                "truncated VBF block at addr=0x{addr:08X} len=0x{len:X}"
            ));
        }
        let data = raw[i..i + len].to_vec();
        i += len;
        let checksum = u16::from_be_bytes([raw[i], raw[i + 1]]);
        i += 2;
        blocks.push(VbfBlock {
            addr,
            data,
            checksum,
        });
    }

    if blocks.is_empty() {
        return Err("no binary blocks found in VBF".to_string());
    }
    Ok(blocks)
}
