# AI client connection rules, read from official pages on 2026-12-24

Read by a research agent through page fetches. Quotes are as reported by it. None of these pages shows an absolute update date.

| Client | What the official page states | Source |
|---|---|---|
| ChatGPT | Custom MCP is for Business and Enterprise/Edu on ChatGPT web; Plus and Pro are not listed. Needs a public HTTPS endpoint or its secure tunnel. "Can I connect to a local MCP server? Not directly." OAuth/OIDC described. | https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt |
| Claude (web, Desktop connectors) | Free (one connector), Pro, Max, Ultra, Team, Enterprise. Connects from Anthropic's cloud over public port 443; tunnel is an Enterprise option. OAuth, API key or no sign-in. | https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp |
| Claude Code | `claude mcp add --transport http <name> <url> --header "Authorization: Bearer <token>"`. Whether plain http on localhost is allowed: not stated. | https://code.claude.com/docs/en/mcp |
| DeepSeek | The API documentation does not mention MCP in DeepSeek's own app or web chat. It is listed as a backend model for third-party agents. Unconfirmed either way. | https://api-docs.deepseek.com/ |

Protocol 2026-07-28 ([authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization), [transport](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)): authorization is optional overall; when used, servers must publish protected-resource metadata (RFC 9728), accept only tokens issued for them (RFC 8707), never pass tokens through, and answer 401 to invalid tokens. Servers must validate `Origin`. Clients must send `MCP-Protocol-Version`, `Mcp-Method` and, for calls, `Mcp-Name`. Local servers should bind to 127.0.0.1.
