"""Check an example or a Markdown file through the MCP stdio interface."""
import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SAMPLE = """Retrieval practice was studied (Roediger & Karpicke, 2006).

## Kaynakça

Roediger, H. L., & Karpicke, J. D. (2006). Test-enhanced learning: Taking memory tests improves long-term retention. Psychological Science, 17(3), 249–255. https://doi.org/10.1111/j.1467-9280.2006.01693.x PMID: 16507066
"""


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--online", action="store_true")
    args = parser.parse_args()
    draft = args.file.read_text(encoding="utf8") if args.file else SAMPLE
    params = StdioServerParameters(command=sys.executable,
                                   args=[str(Path(__file__).resolve().with_name("server.py"))])
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        name = "audit_pubmed_citations"
        assert name in {tool.name for tool in (await session.list_tools()).tools}
        result = await session.call_tool(name, {"markdown": draft, "lookup": args.online})
        if result.is_error:
            raise SystemExit(result.content[0].text)
        print(json.dumps(result.structured_content, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
