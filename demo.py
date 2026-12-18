"""Live Captains example. Runs over MCP stdio with the official Python SDK."""
import asyncio
import json
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

QUERY = {
    "baseline": '"retrieval practice"[Title] AND 2024:2025[dp]',
    "expanded": '("retrieval practice"[Title] OR "testing effect"[Title]) AND 2024:2025[dp]',
}


async def main():
    params = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).with_name("server.py"))])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print([tool.name for tool in (await session.list_tools()).tools])
            diff = await session.call_tool("compare_pubmed", QUERY)
            data = json.loads(diff.content[0].text)
            if "error" in data:
                raise RuntimeError(data["error"])
            print(data["baseline"]["count"], data["expanded"]["count"],
                  data["added_count"], data["removed_count"])
            print("PMIDs:", [x["pmid"] for x in data["added"]])
            if data["added"]:
                pmid = data["added"][0]["pmid"]
                item = await session.call_tool("search_pubmed", {"query": pmid + "[uid]", "limit": 1})
                record = json.loads(item.content[0].text)["results"][0]
                assert record["pmid"] == pmid
                print(record["title"], record["url"])


if __name__ == "__main__":
    asyncio.run(main())
