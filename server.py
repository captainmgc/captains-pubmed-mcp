from __future__ import annotations

import json
import os
import re
import sys
import traceback
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import requests


SERVER_NAME = "pubmed-search"
SERVER_VERSION = "0.1.0"
SUPPORTED_PROTOCOL_VERSIONS = (
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
)
DEFAULT_EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
DEFAULT_RESULT_LIMIT = 50
MAX_RESULT_LIMIT = 50


class MCPError(Exception):
    def __init__(self, message: str, code: int = -32000, data: Any | None = None):
        super().__init__(message)
        self.code = code
        self.data = data


class PubMedError(Exception):
    pass


def json_dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def eprint(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def require_string(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise MCPError(f'"{field_name}" must be a non-empty string', code=-32602)
    return value.strip()


def require_int(value: Any, field_name: str, *, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise MCPError(f'"{field_name}" must be an integer', code=-32602)
    if value < minimum or value > maximum:
        raise MCPError(f'"{field_name}" must be between {minimum} and {maximum}', code=-32602)
    return value


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def element_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    return normalize_whitespace("".join(node.itertext()))


class PubMedClient:
    def __init__(self, auth_file: Path, eutils_base: str = DEFAULT_EUTILS_BASE):
        self.auth_file = auth_file
        self.eutils_base = eutils_base.rstrip("/")
        self.session = requests.Session()
        self._auth_data: dict[str, str] | None = None

    def _load_auth_data(self) -> dict[str, str]:
        if self._auth_data is not None:
            return self._auth_data
        if not self.auth_file.exists():
            raise PubMedError(
                f"Auth file not found: {self.auth_file}. Set PUBMED_AUTH_FILE to a valid auth.json path."
            )
        try:
            auth_data = json.loads(self.auth_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise PubMedError(f"Failed to parse auth file {self.auth_file}: {exc}") from exc

        api_key = auth_data.get("api_key")
        if not isinstance(api_key, str) or not api_key.strip():
            raise PubMedError(f'Auth file {self.auth_file} must contain a non-empty "api_key".')

        email = auth_data.get("email")
        loaded = {"api_key": api_key.strip()}
        if isinstance(email, str) and email.strip():
            loaded["email"] = email.strip()
        self._auth_data = loaded
        return loaded

    def _request_params(self, extra: dict[str, Any]) -> dict[str, Any]:
        auth_data = self._load_auth_data()
        params: dict[str, Any] = {
            "api_key": auth_data["api_key"],
            "tool": SERVER_NAME,
        }
        if "email" in auth_data:
            params["email"] = auth_data["email"]
        params.update(extra)
        return params

    def _get_json(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        response = self.session.get(
            f"{self.eutils_base}/{endpoint}",
            params=self._request_params(params),
            timeout=60,
        )
        if not response.ok:
            raise PubMedError(f"PubMed request failed at {endpoint} ({response.status_code}): {response.text[:500]}")
        try:
            return response.json()
        except json.JSONDecodeError as exc:
            raise PubMedError(f"PubMed returned invalid JSON from {endpoint}: {exc}") from exc

    def _get_xml(self, endpoint: str, params: dict[str, Any]) -> ET.Element:
        response = self.session.get(
            f"{self.eutils_base}/{endpoint}",
            params=self._request_params(params),
            timeout=60,
        )
        if not response.ok:
            raise PubMedError(f"PubMed request failed at {endpoint} ({response.status_code}): {response.text[:500]}")
        try:
            return ET.fromstring(response.content)
        except ET.ParseError as exc:
            raise PubMedError(f"PubMed returned invalid XML from {endpoint}: {exc}") from exc

    def search(self, query: str, limit: int = DEFAULT_RESULT_LIMIT) -> dict[str, Any]:
        search_result = self._get_json(
            "esearch.fcgi",
            {
                "db": "pubmed",
                "retmode": "json",
                "retmax": limit,
                "term": query,
            },
        )
        esearch = search_result.get("esearchresult")
        if not isinstance(esearch, dict):
            raise PubMedError(f"Unexpected esearch response: {search_result}")

        raw_count = esearch.get("count", "0")
        try:
            total_count = int(raw_count)
        except (TypeError, ValueError) as exc:
            raise PubMedError(f"Unexpected PubMed result count: {raw_count}") from exc

        id_list = esearch.get("idlist", [])
        if not isinstance(id_list, list) or not all(isinstance(item, str) for item in id_list):
            raise PubMedError(f"Unexpected PubMed ID list: {id_list}")

        if not id_list:
            return {
                "query": query,
                "total_count": total_count,
                "returned_count": 0,
                "results": [],
            }

        article_map = self._fetch_articles(id_list)
        ordered_results = [article_map[pmid] for pmid in id_list if pmid in article_map]
        return {
            "query": query,
            "total_count": total_count,
            "returned_count": len(ordered_results),
            "results": ordered_results,
        }

    def _fetch_articles(self, pmids: list[str]) -> dict[str, dict[str, str]]:
        root = self._get_xml(
            "efetch.fcgi",
            {
                "db": "pubmed",
                "retmode": "xml",
                "rettype": "abstract",
                "id": ",".join(pmids),
            },
        )
        results: dict[str, dict[str, str]] = {}
        for article in root.findall("./PubmedArticle"):
            parsed = self._parse_pubmed_article(article)
            if parsed is not None:
                results[parsed["pmid"]] = parsed
        for article in root.findall("./PubmedBookArticle"):
            parsed = self._parse_pubmed_book_article(article)
            if parsed is not None:
                results[parsed["pmid"]] = parsed
        return results

    def _parse_pubmed_article(self, article: ET.Element) -> dict[str, str] | None:
        pmid = element_text(article.find("./MedlineCitation/PMID"))
        title = element_text(article.find("./MedlineCitation/Article/ArticleTitle"))
        abstract = self._collect_abstract(
            article.findall("./MedlineCitation/Article/Abstract/AbstractText")
        ) or self._collect_abstract(article.findall("./MedlineCitation/OtherAbstract/AbstractText"))
        if not pmid or not title:
            return None
        return {
            "pmid": pmid,
            "title": title,
            "abstract": abstract,
        }

    def _parse_pubmed_book_article(self, article: ET.Element) -> dict[str, str] | None:
        pmid = element_text(article.find("./BookDocument/PMID"))
        title = element_text(article.find("./BookDocument/ArticleTitle")) or element_text(
            article.find("./BookDocument/BookTitle")
        )
        abstract = self._collect_abstract(article.findall("./BookDocument/Abstract/AbstractText"))
        if not pmid or not title:
            return None
        return {
            "pmid": pmid,
            "title": title,
            "abstract": abstract,
        }

    def _collect_abstract(self, nodes: list[ET.Element]) -> str:
        parts: list[str] = []
        for node in nodes:
            text = element_text(node)
            if not text:
                continue
            label = normalize_whitespace(node.attrib.get("Label", ""))
            if label and not text.lower().startswith(f"{label.lower()}:"):
                parts.append(f"{label}: {text}")
            else:
                parts.append(text)
        return "\n\n".join(parts)


@dataclass
class ToolDefinition:
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], dict[str, Any]]


class PubMedMCPServer:
    def __init__(self) -> None:
        script_dir = Path(__file__).resolve().parent
        default_auth_file = script_dir / "auth.json"
        auth_file = Path(os.environ.get("PUBMED_AUTH_FILE", str(default_auth_file))).resolve()
        eutils_base = os.environ.get("PUBMED_EUTILS_BASE", DEFAULT_EUTILS_BASE)
        self.client = PubMedClient(auth_file=auth_file, eutils_base=eutils_base)
        self.initialized = False
        self.protocol_version = SUPPORTED_PROTOCOL_VERSIONS[0]
        self.instructions = (
            "Use this server to search PubMed through NCBI E-utilities. "
            "The search_pubmed tool returns up to 50 PubMed results with title and abstract. "
            "Auth is read from PUBMED_AUTH_FILE or ./auth.json and never returned by the server."
        )
        self.tools: dict[str, ToolDefinition] = {}
        self._register_tools()

    def _register(self, tool: ToolDefinition) -> None:
        self.tools[tool.name] = tool

    def _register_tools(self) -> None:
        self._register(
            ToolDefinition(
                name="search_pubmed",
                description="Search PubMed and return up to 50 papers with PMID, title, and abstract.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": MAX_RESULT_LIMIT},
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
                handler=self._tool_search_pubmed,
            )
        )

    def _tool_search_pubmed(self, args: dict[str, Any]) -> dict[str, Any]:
        query = require_string(args.get("query"), "query")
        limit_raw = args.get("limit", DEFAULT_RESULT_LIMIT)
        limit = require_int(limit_raw, "limit", minimum=1, maximum=MAX_RESULT_LIMIT)
        return self.client.search(query=query, limit=limit)

    def _initialize_result(self, client_protocol_version: str) -> dict[str, Any]:
        if client_protocol_version in SUPPORTED_PROTOCOL_VERSIONS:
            self.protocol_version = client_protocol_version
        else:
            self.protocol_version = SUPPORTED_PROTOCOL_VERSIONS[0]
        self.initialized = True
        return {
            "protocolVersion": self.protocol_version,
            "capabilities": {
                "tools": {
                    "listChanged": False,
                }
            },
            "serverInfo": {
                "name": SERVER_NAME,
                "version": SERVER_VERSION,
            },
            "instructions": self.instructions,
        }

    def _tools_list_result(self) -> dict[str, Any]:
        return {
            "tools": [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.input_schema,
                }
                for tool in self.tools.values()
            ]
        }

    def _tool_call_result(self, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name")
        if not isinstance(name, str) or not name:
            raise MCPError('tools/call requires a non-empty "name"', code=-32602)
        tool = self.tools.get(name)
        if tool is None:
            raise MCPError(f'Unknown tool "{name}"', code=-32601)
        arguments = params.get("arguments", {})
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise MCPError('"arguments" must be an object', code=-32602)
        try:
            result = tool.handler(arguments)
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(result, ensure_ascii=False, indent=2),
                    }
                ],
                "structuredContent": result,
                "isError": False,
            }
        except (MCPError, PubMedError) as exc:
            error_result = {
                "error": str(exc),
                "tool": name,
            }
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(error_result, ensure_ascii=False, indent=2),
                    }
                ],
                "structuredContent": error_result,
                "isError": True,
            }

    def handle_request(self, message: dict[str, Any]) -> dict[str, Any] | None:
        method = message.get("method")
        if not isinstance(method, str):
            raise MCPError("Request is missing a string method", code=-32600)

        if method == "notifications/initialized":
            return None

        if method == "initialize":
            params = message.get("params", {})
            if not isinstance(params, dict):
                raise MCPError('"initialize.params" must be an object', code=-32602)
            client_protocol_version = params.get("protocolVersion")
            if not isinstance(client_protocol_version, str):
                raise MCPError('"initialize.params.protocolVersion" must be a string', code=-32602)
            return self._initialize_result(client_protocol_version)

        if method == "ping":
            return {}

        if not self.initialized:
            raise MCPError("Server is not initialized", code=-32002)

        if method == "tools/list":
            return self._tools_list_result()

        if method == "tools/call":
            params = message.get("params", {})
            if not isinstance(params, dict):
                raise MCPError('"tools/call.params" must be an object', code=-32602)
            return self._tool_call_result(params)

        raise MCPError(f'Method "{method}" is not supported', code=-32601)


def write_message(payload: dict[str, Any]) -> None:
    sys.stdout.write(json_dump(payload) + "\n")
    sys.stdout.flush()


def configure_stdio() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")


def main() -> int:
    configure_stdio()
    server = PubMedMCPServer()
    eprint(f"Starting {SERVER_NAME} {SERVER_VERSION}")
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        message: dict[str, Any] | None = None
        try:
            message = json.loads(line)
            if not isinstance(message, dict):
                raise MCPError("JSON-RPC message must be an object", code=-32600)
            request_id = message.get("id")
            is_request = "id" in message
            result = server.handle_request(message)
            if is_request and result is not None:
                write_message({"jsonrpc": "2.0", "id": request_id, "result": result})
        except MCPError as exc:
            if isinstance(message, dict) and "id" in message:
                write_message(
                    {
                        "jsonrpc": "2.0",
                        "id": message.get("id"),
                        "error": {
                            "code": exc.code,
                            "message": str(exc),
                            **({"data": exc.data} if exc.data is not None else {}),
                        },
                    }
                )
            else:
                eprint(f"MCPError without request id: {exc}")
        except Exception as exc:
            eprint("".join(traceback.format_exception(exc)).rstrip())
            if isinstance(message, dict) and "id" in message:
                write_message(
                    {
                        "jsonrpc": "2.0",
                        "id": message.get("id"),
                        "error": {
                            "code": -32603,
                            "message": str(exc),
                        },
                    }
                )
    eprint(f"Stopping {SERVER_NAME}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)
