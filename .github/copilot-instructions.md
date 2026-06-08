# Copilot instructions for Ocean Wiki MCP

This workspace contains an Obsidian Vault plus a local Python MCP server in `tools/ocean_wiki_mcp`.

- Keep Vault knowledge content under `wiki/`; keep MCP tool code under `tools/`.
- Generated graph/context/lint artifacts belong in `wiki/11_Generated/KnowledgeGraph/`.
- Prefer the current MCP Python SDK documentation: https://github.com/modelcontextprotocol/python-sdk
- The MCP entry point is `tools/ocean_wiki_server.py` and is configured in `.mcp.json` / `.vscode/mcp.json`.
- Do not perform destructive Vault migrations without an external backup and explicit user approval.
