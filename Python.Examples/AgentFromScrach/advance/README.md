# Agent from scratch: vLLM tutorial

A single-user, single-process Python 3.10+ educational agent. No agent framework or OpenAI SDK. Uses HTTP, SQLite and JSON Schema.

## Quick start

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your real model ID and key.
python main.py
```

`VLLM_URL` includes `/v1`, not `/chat/completions`. The example uses `https://chat.healthing.ai/qwen/v1`. Type `/models` to inspect the actual model IDs. If you get HTTP 405, check that your reverse proxy routes POST requests to vLLM rather than a web frontend. Tool calling requires a compatible model/chat template and server configuration (`--enable-auto-tool-choice` and the appropriate `--tool-call-parser` for your model/version). Do not blindly select a parser.

## Reading order

1. `llm.py`: HTTP request/response. `infer` sends messages and tools, returns one choice.
2. `tools.py`: JSON Schema declarations, function registry, validation, execution. Add a schema and matching callable to register a new tool.
3. `agent.py`: the inner agent loop. Append user message, call model, append assistant tool requests, execute each tool, append corresponding tool results, repeat until final text. Eight inference steps maximum.
4. `session.py`: saves completed conversation turns in SQLite. A session ID allows resuming after restart. System prompt is added on every inference, not stored in history.
5. `memory.py`: durable facts shared between sessions. Keyword search, not vector search. Empty query returns recent facts.
6. `artifacts.py`: immutable versions of text documents/code. The same artifact ID points to all its versions. Bytes, metadata and SHA-256 stored atomically in SQLite. Export creates a real file, refusing to overwrite existing files.
7. `storage.py`: common SQLite connection helper.
8. `main.py`: outer interactive loop, storage setup, human approval and commands.
9. `test_agent.py`: local tests with simulated model responses.

## Try it

- Ask: `What is the current local time?`
- Ask: `Use the calculator to multiply 6 by 7.`
- Ask: `Remember that my preferred language is Rust.` Approve the write with `y`.
- Type `/new` to start a new conversation; then ask `Search memory for Rust. What do I prefer?`
- Ask: `Create a hello.rs artifact with a Rust hello world program.` Approve the write.
- Ask: `Find the hello.rs artifact and create a new version printing Hello agent.` Approve the write.
- Type `/artifacts` to see IDs and versions. `/export ID hello.rs 1` exports version 1. Omit the version for latest.
- Type `/sessions`, then `/resume ID` to restore a previous conversation.

## CLI commands

| Command | Meaning |
|---|---|
| `/help` | Show commands |
| `/new` | Start new session |
| `/sessions` | List sessions |
| `/resume ID` | Resume saved conversation |
| `/history` | Show current conversation including tool calls/results |
| `/memory` | List recent persistent facts |
| `/artifacts` | List recent artifact versions |
| `/export ID PATH [VERSION]` | Export text artifact to a new local file |
| `/models` | Query server model list |
| `/exit` | Exit |

All stores are created under `data/` beside the scripts. No automatic memory injection: the LLM requests a memory search explicitly. Memory and artifacts are global to this local installation, not tenant-isolated.

## Tool protocol

`tools` contains descriptions, not Python implementation. The inference server formats these into the prompt using its model-specific template. The assistant returns `tool_calls` containing IDs, names and JSON arguments. The runtime executes only registered, schema-validated functions and appends `{"role":"tool","tool_call_id":"...","content":"..."}` for each call. The next inference receives the whole history.

## Tests

```sh
python -m unittest -v
```

Tests cover memory save/search/delete, artifact versioning/export, tool-call loop, session resume, denied writes and invalid arguments. They use a fake model and do not contact vLLM.

## Limits and security

This is a tutorial, not a production server. SQLite is unencrypted and local to a single trusted user. Do not store secrets. Approval is required for model-requested memory/artifact writes and deletions; it does not guarantee sensitive data detection. The model sees session contents and any retrieved tool results. Session history is not token-trimmed; start a new session before exceeding model context. Text artifact limit is 64 KiB; large artifacts or histories may still exceed model context. No binary parsing, RAG, MCP, authentication, multi-tenant isolation, streaming, background work or durable in-flight checkpoints. Completed conversation turns persist; approved writes may survive an interrupted/failed turn even if its history is not committed. Do not retry side-effecting operations blindly. No actual model endpoint has been tested. Keep the `.env` private and use HTTPS for remote servers.
