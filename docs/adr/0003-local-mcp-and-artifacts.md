# ADR 0003 · Use local stdio MCP and filesystem artifacts

Status: Accepted for Alpha 0.1

Use the official MCP Python SDK's FastMCP interface on the 1.x API line. Pin the resolved
version in the lockfile. Default to local stdio with no HTTP listener. Expose individual
typed tools and make the same session logic available through the CLI. Return screenshots as
MCP PNG image content and a separate metadata text block. A saved local PNG gives the operator
a fallback when a client does not render image responses.

Audit validated operations before and after execution in a private per-session JSON Lines file.
A request entry with no outcome identifies an operation interrupted by a crash or persistence
failure. Rejected tool schema payloads are validation errors at the transport boundary and
never enter the session audit. Include metadata in screenshots without inventing a recognized
state. Structured experiment storage and a versioned run manifest follow the first research pilot.

[MCP stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports#stdio)
[MCP image and text content](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
