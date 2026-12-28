# What things cost

Typical figures, the caps and how to change them, and who pays. [Back to the README](../README.md)

## Typical figures

| Command | Its agents | On Sonnet | On Opus |
|---|---|---|---|
| `/research quick` | researcher, then research-verifier | $0.21 to $0.34, 57 to 79 s | $0.52, 52 s |
| `/spec quick` | spec-verifier | $0.05, 16 s | $0.10, 38 s |
| `/cold-review` | cold-reviewer | $0.12 to $0.15, 25 s | $0.24 to $0.29, 32 to 39 s |
| `/implement` | implementer, then implement-verifier | $0.43, 61 s | $0.77, 111 s |

**Add the session you type the command in:** $0.24 to $0.36 a command on Sonnet, and $0.27 to $0.58
on Opus. `/idea` starts no agents, so it costs only that session.

**Real work costs more than these small test cases:**

- A full-depth `/research` note's researcher alone cost $0.50 to $0.58 on Sonnet and $1.23 on Opus.
- A full `/spec` adds a cold review and any spikes.
- On this repo's own two-part spec, on Opus, the implementer cost $7.32 and $9.00 over about an hour
  each. For each part, the checker runs added $1.57 and $1.91, the spec-verifier $0.79 and $0.97, and
  the cold-reviewer $1.34 and $1.57.

The `/research` figures are from this repo's test runs on 2026-12-27, the two-part spec from 7 and 8
October 2026, and the rest from 2026-10-09, on earlier models. All are Claude Code's own estimates at
API prices, not your bill. On a subscription, they measure use against your plan, not money spent.

## Caps

| What | Cap | Change it with |
|---|---|---|
| Each run of the researcher | $10 | `RUN_AGENT_MAX_USD` |
| Each run of another agent | $5 | `RUN_AGENT_MAX_USD` |
| The implementer, across every run of one spec | $20 | `IMPLEMENT_MAX_USD` |
| Each call to the implementer, out of that | $8 | `IMPLEMENT_CALL_MAX_USD` |
| Each of `/implement`'s up to two checker runs | $5 | |
| Each spike | $2 and 60 turns | |

- **A run can go slightly over,** because a cap stops it only after the turn that crosses it. A
  *turn* is one step: Claude replies once, and may use a tool.
- **`RUN_AGENT_MAX_USD` replaces both agent caps,** so setting it to 3 lowers the researcher's to $3
  too.
- **Expect a spike that fetches anything from the web to come close to its cap.**
- **The implementer's spending is kept in a ledger,** `~/.cache/implement-ledger/<repo>--<spec>.jsonl`.
  Don't delete it, or the cap starts again. A call whose cost is never known, such as one stopped
  before it could report, is charged its whole budget, at most $8. If you know what it really cost,
  the message at the cap gives a `ledger.py settle` command to correct it.

## Who pays

Every run uses your Claude account: the one you signed in to with `/login`, or a token from
`claude setup-token` set as `CLAUDE_CODE_OAUTH_TOKEN`.

**An API key is ignored unless you ask for it.** With an `ANTHROPIC_API_KEY` in your shell or
settings, Claude Code would normally bill the key. These runs drop it, saying so in one line, and
switch off an `apiKeyHelper` too. To bill the key, set `CHECKED_PLANS_USE_API_KEY=1`.

`ANTHROPIC_AUTH_TOKEN` and cloud-provider settings work as usual. The agents' sandboxed commands
can't see any of these keys or tokens.

## Choosing the model

Agents run on your default model. Set `RUN_AGENT_MODEL` to `sonnet` or `opus` to pick one for every
agent, `/implement`'s included. Spikes always use your default.

## Where to set these

In the shell that starts Claude Code, or under `env` in `~/.claude/settings.json`:

```json
{
  "env": {
    "RUN_AGENT_MAX_USD": "3",
    "RUN_AGENT_MODEL": "sonnet"
  }
}
```
