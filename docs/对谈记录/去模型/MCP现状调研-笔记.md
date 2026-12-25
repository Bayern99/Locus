# MCP research notes (2026-12-25)
## Spec
- [官方原文] https://modelcontextprotocol.io/specification/versioning : current = 2026-07-28. per-request _meta io.modelcontextprotocol/protocolVersion; server/discover mandatory; back-compat with 2025-11-25 handshake.
- [官方原文] changelog 2026-07-28: stateless (SEP-2575 no initialize), SEP-2567 no sessions; server/discover; subscriptions/listen; remove ping, logging/setLevel; tasks -> extension io.modelcontextprotocol/tasks (SEP-2663); MRTR InputRequiredResult replaces server-initiated sampling/elicitation/roots (SEP-2322); resultType required; deterministic tools/list order SHOULD; ttlMs/cacheScope CacheableResult; resource not found -32602; schemas any JSON Schema 2020-12, structuredContent any JSON value (SEP-2106); Deprecated: Roots, Sampling, Logging (SEP-2577) -> log to stderr; HTTP+SSE deprecated; DCR deprecated in favor of CIMD.
- [官方原文] stdio 2026-07-28: newline-delimited, no embedded newlines, stderr logs, stdout only MCP; server MUST NOT write requests; exit on stdin EOF; back-compat probe server/discover; modern-only server SHOULD name versions in error to initialize. Dual-era server MAY serve both.
- [官方原文] versioning: Modern=2026-07-28+, Legacy=2025-11-25 and earlier; UnsupportedProtocolVersion -32022; extensions: io.modelcontextprotocol/ui (MCP Apps, mimeType text/html;profile=mcp-app), io.modelcontextprotocol/tasks
- [官方原文] tools 2026-07-28: content types text/image/audio/resource_link/resource; structuredContent any JSON + SHOULD also serialized text; outputSchema MUST conform; isError for execution errors; stateful tools via explicit handles; names 1-128 [A-Za-z0-9_.-]; annotations untrusted unless trusted server; deterministic order; InputRequiredResult in tools/call.
- [官方原文] schema.ts 2026-07-28 (raw github main/schema/2026-07-28/schema.ts): LATEST=2026-07-28; ToolAnnotations title/readOnlyHint(def false)/destructiveHint(def true)/idempotentHint(def false)/openWorldHint(def true) all hints; DiscoverResult has supportedVersions, capabilities, instructions(natural-language guidance)
- [官方原文] extensions/overview: stages Experimental/Beta/Stable. MCP Apps (io.modelcontextprotocol/ui) Stable; Tasks Beta->Core; Skills over MCP (ext-skills) Beta; Server Cards Beta; Events Beta; experimental: interceptors, variants, tool-annotations, file-uploads, filesystems. Extensions disabled by default.
- [官方原文] extensions/apps/overview: _meta.ui.resourceUri -> ui:// resource, sandboxed iframe, postMessage; spec 2026-01-26 apps.mdx; supported: Claude, Claude Desktop, VS Code Copilot, M365 Copilot, Goose, Postman, MCPJam, Archestra. Graceful degradation: still return text.
- [官方原文 community-maintained] extensions/client-matrix (raw docs/extensions/client-matrix.mdx main): cols Apps|ClientCred|EntAuth|Skills|Tasks|Events. Claude web: Apps,Skills,Tasks. Claude Desktop: Apps. Claude Code: Skills,Tasks,Events(poll,push) NO Apps. VS Code: Apps,Skills. ChatGPT: Apps, Skills partial, Events webhook. Cursor: Apps. Kiro: Apps partial, CC, EA, Skills, Tasks. Python SDK: none listed.
## Claude Code [官方原文] https://code.claude.com/docs/en/mcp (fetched 2026-12-25)
- v2.1.323+ v2 client runtime on TS SDK 2.x supports 2026-07-28; probes stdio servers; MCP_PROTOCOL_NEGOTIATION auto/legacy; may skip asking stdio server for 7 days after it exits when asked.
- MCP_TIMEOUT startup 30s default stdio? ("more than 30 seconds to start"); MCP_TOOL_TIMEOUT unset ~28h; idle timeout 30 min stdio; >2 min call auto-backgrounded.
- output: warn >10k tokens; MAX_MCP_OUTPUT_TOKENS default 25,000; >limit saved to file and replaced with path; text >50,000 chars persisted to file unless _meta["anthropic/maxResultSizeChars"] (ceiling 500,000); isError text >~11,000 chars truncated to first/last 5000.
- images PNG/JPEG/GIF/WebP seen inline (may be downscaled) + saved to tool-results file (v2.1.283+).
- resources: @server:uri mentions, list/read resource tools auto-provided; ui:// resources excluded.
- prompts as /server:prompt slash commands.
- elicitation form+url; Elicitation hook.
- tool search default: only tool names + server instructions load; no per-server tool cap; truncation: server instructions & upfront tool desc 4,096 chars, deferred tool desc 16,384 chars.
- tasks extension supported; events; skills over MCP ("View skills").
## Codex [官方原文] https://developers.openai.com/codex/mcp(.md) fetched 2026-12-25
- Supported features listed: STDIO, Streamable HTTP (bearer, OAuth CIMD+DCR), server instructions (keep first 512 chars self-contained). Resources/prompts NOT listed on page.
- startup_timeout_sec default 10; tool_timeout_sec default 60; enabled_tools/disabled_tools; default_tools_approval_mode auto|prompt|writes|approve ("writes" prompts for tools not marked read-only => readOnlyHint used); tools.<tool>.output_token_limit; lazy stdio startup with cached catalog.
- [二手 issue #44126] images in MCP results reach model; event persistence truncates >~1MiB. Issue #4819 (Oct 2025) asked image support.
- [二手 MCPJam, "assumed"] Codex no MCP Apps; images seen.
- [二手 danielvaughan blog] v0.119/0.120 (Apr 2026): resource reads, elicitation (approval_policy.granular.mcp_elicitations), outputSchema in code-mode, custom-server tool search.
## Cursor [官方原文] https://cursor.com/docs/mcp -> 308 -> https://docs.grok.com/build/agents-window/mcp (product named "Grok Build"; config still .cursor/mcp.json)
- Table: Tools, Prompts, Resources, Roots, Elicitation, Apps(extension) Supported. Sampling not listed.
- Images: return base64 image content; attached to chat; analyzed if model supports images.
- Approval before MCP tools by default. No tool-count limit mentioned in current page (old 40-tool limit = historical/二手).
- Grok TUI: tools namespaced <server>__<tool>; startup_timeout_sec 30, tool_timeout_sec 6000 defaults.
## Kiro [官方原文] https://kiro.dev/docs/mcp/ (updated 2026-11-27), /docs/mcp/configuration/ (2026-12-22), /docs/mcp/usage/
- surfaces IDE/CLI/Web/Mobile: stdio, remote; server-provided prompts & resources via # mention (not Mobile); elicitation supported; tool search page exists.
- Tool call limits (IDE 1.7.43+/CLI 3.12.0+): total 24h default, idle 5 min remote / 30 min local; requestTimeout; Tasks no idle limit. autoApprove, disabledTools.
- Image content handling: [未核].
- extension matrix: Apps partial, Skills, Tasks.
## VS Code Copilot [官方原文] https://code.visualstudio.com/api/extension-guides/ai/mcp (fetched 2026-12-25)
- Copilot harness = Copilot SDK shared by VS Code, Copilot CLI, Copilot app.
- Tools yes; Sampling (deprecated) supported w/ per-server approval during turn; Elicitation form+URL during active turn (canceled in Autopilot, declined w/o active turn); MCP Apps Experimental; Resources: read only for MCP Apps, not in resource browser in Copilot sessions -> "Return content in a tool result"; Roots deprecated; Prompts not exposed in Copilot sessions -> use skills.
- readOnlyHint affects default pre-execution confirmation; openWorldHint affects confirmation of tool results.
- image handling [未核].
## Gemini CLI [官方原文] raw github google-gemini/gemini-cli main docs/tools/mcp-server.md
- tools, resources (@server://uri injected via resources/read), prompts as slash commands; rich content text/image/audio: images sent as inlineData part.
- timeouts: handshake 60s, discovery 10s, tool exec 600s default; trust bypass confirmations; includeTools/excludeTools.
- elicitation/sampling: not documented in page [未核].
## Pi [官方原文] github earendil-works/pi main packages/coding-agent/docs/mcp.md; [二手] openclawlaunch: Pi 1.0 (2026-10-01) added native MCP; [官方博客] earendil.com/posts/you-said-no-mcp/
- stdio + streamable HTTP; tools + resources (list_mcp_resources/read_mcp_resource; images as images); NO elicitation/sampling (fails such tool calls); roots answered; prompts not mentioned.
- Starts with initialize by default (legacy first); protocol:"2026-07-28" opt-in; timeout 60s default per request.
- Default tool exposure "codemode" (not declared to model; scripts call api()); "direct" / "deferred"(tool_search). config `description` used in system prompt.
- Text results >20KB middle-truncated, full saved to temp file. annotations exposed to permission extensions.
## Image/resource_link pitfalls (issues) [二手-官方仓库 issue]
- openai/codex#10334 (2026-02-01, codex-cli 0.93.0) OPEN as of 2026-12-25: Codex drops content[] (incl. image) when structuredContent present.
- openai/codex#43497 (2026-09-07, app 26.901 / cli 0.153.4): desktop doesn't render ImageContent; model DOES see it.
- openai/codex#44126: >~1MiB image results truncated to text in event logs (model path still ok).
- kirodotdev/Kiro#6292 (2026-03-08, kiro-cli 1.27.0) ImageContent stored as base64 text -> context blowup; closed not planned 2026-08-16.
- kirodotdev/Kiro#8960 resource_link "Unsupported response item type" ; closed 2026-07-10 after pending-response (fix unclear).
- Kiro#6024 (2026-02) mcp cannot return picture to LLM.
## Anthropic [官方博客]
- Writing effective tools for agents, 2025-09-11: few thoughtful tools for high-impact workflows; consolidate; namespacing; response_format concise/detailed; pagination/range/filter/truncation with defaults; Claude Code 25k token default; helpful error messages steering; eval-driven.
- Code execution with MCP, 2025-11-04: tools as code APIs; 150k->2k tokens (98.7%); Cloudflare "Code Mode"; filter data in execution env.
- Agent Skills, 2025-10-16 (update 2025-12-18 open standard): progressive disclosure name/description -> body -> files.
## Security
- [官方原文] docs/2026-07-28/tutorials/security/security_best_practices.md: confused deputy, token passthrough, SSRF, state handle hijacking, local server compromise (stdio recommended for local; sandbox), OAuth URL validation, stdio proxy. Does not dedicate a section to prompt injection via tool results. tools spec: servers MUST validate inputs, sanitize outputs; clients SHOULD validate results before LLM.
- [二手] Simon Willison "lethal trifecta" June 2025 (private data + untrusted content + exfil channel); Invariant Labs tool poisoning / GitHub MCP exploit 2025; toxic flows.
- Claude Code doc warns servers fetching external content -> prompt injection risk [官方原文].
## Python [官方原文] PyPI mcp 2.4.1 (2026-12-23), requires Python>=3.11, deps: anyio, httpx2, jsonschema, mcp-types, opentelemetry-api, pydantic, pyjwt[crypto], python-multipart, sse-starlette, starlette, uvicorn, typing-*. v2 supports 2026-07-28 + earlier; class MCPServer (README). Python SDK = Tier 1 (sdk.md). fastmcp (PrefectHQ) 4.2.11 separate project.
## Misc
- [官方原文] 2025-11-25 changelog: icons, tool-name guidance SEP-986, URL elicitation, sampling tools, CIMD, experimental tasks; input validation errors -> tool execution errors (SEP-1303); stderr for all logging.
- [官方原文] 2025-06-18 changelog: removed batching; structured tool output; elicitation; resource links; MCP-Protocol-Version header.
- [官方原文] draft changelog: only minor so far. release-cycle: releases every 6 months, last Tuesday Mar/Sep -> next likely 2027-03 [推断].
- [官方原文] Skills ext SEP-2640 Final; servers MUST declare resources + io.modelcontextprotocol/skills; reading SKILL.md doesn't activate.
- Steering report claims checked: codex#10334 OPEN (verified), #43497 verified, #44126 verified, Kiro#6292 verified (closed not planned). "Claude Code folds images" NOT confirmed; doc says Claude sees images inline.
