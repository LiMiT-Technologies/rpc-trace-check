# RPC Trace Check

A local Python 3.10+ diagnostic for developers building AI tools, language servers and other [JSON-RPC 2.0](https://www.jsonrpc.org/specification) integrations. Compare requests with replies in both directions. No external dependencies or network traffic.

## Run the examples

```sh
git clone https://github.com/LiMiT-Technologies/rpc-trace-check.git
cd rpc-trace-check
python3 rpc_trace.py examples/clean.jsonl
python3 rpc_trace.py examples/incomplete.jsonl --slow-ms 500
python3 -m unittest -v
```

The clean trace has one notification and one matched request taking 24 ms. The second fixture deliberately produces a slow reply and a missing reply. A missing reply can indicate that logging stopped early. Check capture boundaries before diagnosing a server failure.

## Input format

One UTF-8 JSON object per line, in capture order. Each file represents one session. Wrap each decoded message with its sender and an integer millisecond timestamp from the same clock.

```json
{"from":"client","ms":0,"message":{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}}
```

- **from** is either client or server. Both peers may initiate requests using the same ID.
- **ms** is a non-negative integer. The default slow threshold is 1,000 ms.
- **message** contains a single JSON-RPC message. Split batches before use. Transport headers, HTTP framing and SSE decoding are outside the scope of this tool.

## Interpret the report

The JSON report lists counts, nearest-rank p95 latency, line numbers and rule names. Request bodies, method names, IDs, results and error strings are omitted. Raw traces can still contain personal information. Keep them local and use synthetic examples for bug reports.

| Exit code | Meaning |
| --- | --- |
| 0 | No trace findings. Inspect the error count for valid application errors. |
| 1 | Review malformed messages, timing, incomplete requests or unmatched replies. |
| 2 | Invalid CLI arguments or unreadable input. |

This diagnostic expects integer or string IDs. Null and fractional IDs are flagged as unsupported. Notifications need no reply. A well-formed error response closes the corresponding request. The checker cannot establish that an application result was correct or a remote operation succeeded.

## Contributing

Add a short, synthetic JSON Lines fixture and a regression test. For a related check on the tool definitions themselves, see [MCP catalogue comparison](https://github.com/LiMiT-Technologies/.github/blob/main/AGENT-LAB.md).

[LiMiT Technologies](https://www.limit.ro/) · [Engineering projects](https://github.com/LiMiT-Technologies)
