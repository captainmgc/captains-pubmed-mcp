# PubMed MCP

一个基于 `stdio` 的轻量级 MCP Server，用于通过 NCBI E-utilities 检索 PubMed。

这个开源版本已经去掉了机器相关的绝对路径，也不会包含任何认证信息。

## 功能

- `search_pubmed`
- 单次最多返回 50 条结果
- 返回字段包含 `pmid`、`title`、`abstract`
- 不依赖 Python `mcp` 包

## 环境要求

- Python 3.10+
- `requests`
- NCBI API Key

## 安装

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 认证配置

默认读取当前项目下的 `./auth.json`。

也可以通过环境变量 `PUBMED_AUTH_FILE` 指定认证文件路径。

建议步骤：

1. 将 `auth.example.json` 复制为 `auth.json`
2. 填入你自己的凭据
3. 不要把 `auth.json` 提交到 Git

示例：

```json
{
  "api_key": "your_ncbi_api_key",
  "email": "your_email@example.com"
}
```

## 运行

```powershell
python server.py
```

## Codex MCP 配置示例

```toml
[mcp_servers.pubmed-search]
command = "python"
args = ["/path/to/pubmed-mcp/server.py"]

[mcp_servers.pubmed-search.env]
PUBMED_AUTH_FILE = "/path/to/pubmed-mcp/auth.json"
```

## 说明

- 凭据只在本地读取，不会通过工具结果返回。
- `limit` 取值范围为 `1` 到 `50`。
- 默认上游接口为 `https://eutils.ncbi.nlm.nih.gov/entrez/eutils`。

## 文件说明

- `server.py`：MCP 服务实现
- `auth.example.json`：本地认证模板
- `README.md`：英文说明
- `LICENSE`：MIT 许可证

## 许可证

MIT，详见 [LICENSE](./LICENSE)。
