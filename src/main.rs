use flagbrary::{flags_root_dir, read_flag_png_by_code, roll_flag};
use serde_json::json;
use std::collections::HashMap;
use std::io::{BufRead, BufReader, Write};
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};

fn countries_json_path() -> PathBuf {
    if let Ok(root) = std::env::var("FLAGBRARY_ROOT") {
        return PathBuf::from(root).join("countries.json");
    }
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("countries.json")
}

struct HttpResponse {
    status: &'static str,
    content_type: &'static str,
    body: Vec<u8>,
}

impl HttpResponse {
    fn text(status: &'static str, body: &str) -> Self {
        Self {
            status,
            content_type: "text/plain; charset=utf-8",
            body: body.as_bytes().to_vec(),
        }
    }

    fn json(status: &'static str, body: impl Into<Vec<u8>>) -> Self {
        Self {
            status,
            content_type: "application/json",
            body: body.into(),
        }
    }

    fn bytes(status: &'static str, content_type: &'static str, body: Vec<u8>) -> Self {
        Self {
            status,
            content_type,
            body,
        }
    }
}

// Parse query string from a request path (e.g. "/flag?code=en")
fn parse_query(path: &str) -> HashMap<String, String> {
    let mut map = HashMap::new();
    if let Some((_p, q)) = path.split_once('?') {
        for pair in q.split('&') {
            if pair.is_empty() {
                continue;
            }
            let (k, v) = pair.split_once('=').unwrap_or((pair, ""));
            map.insert(urlencoding_decode(k), urlencoding_decode(v));
        }
    }
    map
}

// Minimal percent-decode for query values (handles %xx and '+').
fn urlencoding_decode(s: &str) -> String {
    let mut out = Vec::new();
    let bytes = s.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'%' && i + 2 < bytes.len() {
            if let Ok(v) = u8::from_str_radix(&s[i + 1..i + 3], 16) {
                out.push(v);
                i += 3;
                continue;
            }
        }
        if bytes[i] == b'+' {
            out.push(b' ');
        } else {
            out.push(bytes[i]);
        }
        i += 1;
    }
    String::from_utf8_lossy(&out).to_string()
}

// Write a raw HTTP response with given status, content-type, and body bytes
fn write_http_response(stream: &mut TcpStream, response: &HttpResponse) {
    let header = format!(
        "HTTP/1.1 {}\r\nContent-Type: {}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        response.status,
        response.content_type,
        response.body.len()
    );
    let _ = stream.write_all(header.as_bytes());
    let _ = stream.write_all(&response.body);
    let _ = stream.flush();
}

fn route_request(path: &str, root: &Path, countries_path: &Path) -> HttpResponse {
    // Roll endpoint
    if path == "/" || path == "/roll" {
        match roll_flag(root) {
            Ok((rarity, flag)) => {
                let body = json!({ "flag": flag, "rarity": rarity }).to_string();
                return HttpResponse::json("200 OK", body);
            }
            Err(error) => {
                eprintln!("failed to roll a flag: {error}");
                return HttpResponse::text("500 Internal Server Error", "internal server error");
            }
        }
    }

    // GET /countries - returns countries.json
    if path == "/countries" {
        match std::fs::read(countries_path) {
            Ok(bytes) => return HttpResponse::json("200 OK", bytes),
            Err(error) => {
                eprintln!("failed to read countries.json: {error}");
                return HttpResponse::text("500 Internal Server Error", "internal server error");
            }
        }
    }

    // GET /flag?code=en
    if path.starts_with("/flag") && (path == "/flag" || path.starts_with("/flag?")) {
        let query = parse_query(path);
        let code = query.get("code").map(|s| s.as_str()).unwrap_or("").trim();
        if code.is_empty() {
            return HttpResponse::text("400 Bad Request", "missing query parameter: code");
        }
        match read_flag_png_by_code(code, root) {
            Ok(Some((_rarity, bytes))) => {
                let content_type = if bytes.starts_with(b"RIFF") && bytes.get(8..12) == Some(b"WEBP") {
                    "image/webp"
                } else {
                    "image/png"
                };
                return HttpResponse::bytes("200 OK", content_type, bytes);
            }
            Ok(None) => return HttpResponse::text("404 Not Found", "flag not found"),
            Err(error) => {
                eprintln!("failed to read flag image: {error}");
                return HttpResponse::text("500 Internal Server Error", "internal server error");
            }
        }
    }

    // GET /flags/<code> or /flags/<code>.png
    if let Some(rest) = path.strip_prefix("/flags/") {
        let mut code = rest.trim();
        if let Some(stripped) = code.strip_suffix(".png") {
            code = stripped;
        }
        if code.is_empty() {
            return HttpResponse::text("400 Bad Request", "missing flag code");
        }
        match read_flag_png_by_code(code, root) {
            Ok(Some((_rarity, bytes))) => {
                let content_type = if bytes.starts_with(b"RIFF") && bytes.get(8..12) == Some(b"WEBP") {
                    "image/webp"
                } else {
                    "image/png"
                };
                return HttpResponse::bytes("200 OK", content_type, bytes);
            }
            Ok(None) => return HttpResponse::text("404 Not Found", "flag not found"),
            Err(error) => {
                eprintln!("failed to read flag image: {error}");
                return HttpResponse::text("500 Internal Server Error", "internal server error");
            }
        }
    }

    HttpResponse::text("404 Not Found", "not found")
}

// Minimal HTTP handler: supports /, /roll, /flag?code=..., /flags/<code>[.png], /countries.
fn handle_connection(mut stream: TcpStream) {
    let mut reader = BufReader::new(&mut stream);
    let mut request_line = String::new();

    if reader.read_line(&mut request_line).is_err() {
        return;
    }

    // Read headers until blank line.
    loop {
        let mut line = String::new();
        match reader.read_line(&mut line) {
            Ok(0) => break,
            Ok(_) if line == "\r\n" || line == "\n" => break,
            Ok(_) => {}
            Err(_) => return,
        }
    }
    drop(reader);

    let path = request_line.split_whitespace().nth(1).unwrap_or("/");
    let root = flags_root_dir();
    let response = route_request(path, &root, &countries_json_path());
    write_http_response(&mut stream, &response);
}

fn main() {
    let addr = std::env::var("BIND_ADDR").unwrap_or_else(|_| "127.0.0.1:5000".to_string());
    let listener = TcpListener::bind(&addr).unwrap();
    println!("listening on http://{addr}");

    for stream in listener.incoming() {
        match stream {
            Ok(stream) => handle_connection(stream),
            Err(error) => eprintln!("connection failed: {error}"),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn temp_dir(name: &str) -> PathBuf {
        let base = std::env::temp_dir().join(format!(
            "flagbrary_main_test_{}_{}_{}",
            name,
            std::process::id(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::create_dir_all(&base).unwrap();
        base
    }

    #[test]
    fn countries_endpoint_returns_countries_json() {
        let dir = temp_dir("countries_ok");
        let countries_path = dir.join("countries.json");
        let body = r#"[{"code":"us","name":"United States"}]"#;
        fs::write(&countries_path, body).unwrap();

        let flags_root = dir.join("flags");
        fs::create_dir_all(&flags_root).unwrap();

        let response = route_request("/countries", &flags_root, &countries_path);
        assert_eq!(response.status, "200 OK");
        assert_eq!(response.content_type, "application/json");
        assert_eq!(response.body, body.as_bytes());

        let _ = fs::remove_dir_all(dir);
    }

    #[test]
    fn countries_endpoint_returns_500_when_file_missing() {
        let dir = temp_dir("countries_missing");
        let countries_path = dir.join("missing.json");
        let flags_root = dir.join("flags");
        fs::create_dir_all(&flags_root).unwrap();

        let response = route_request("/countries", &flags_root, &countries_path);
        assert_eq!(response.status, "500 Internal Server Error");
        assert_eq!(response.content_type, "text/plain; charset=utf-8");
        assert_eq!(response.body, b"internal server error".to_vec());

        let _ = fs::remove_dir_all(dir);
    }
}
