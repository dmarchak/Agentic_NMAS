# The assistant's cost and wait: measured, then cut (C4388)

The operator, 2026-11-29: "Cost is now a design problem. … Nobody will pay $0.38, or wait 24 s,
to change a description. That pushes people back to the CLI, which defeats Mercury's purpose."

## 1. Measured (the host's call ledger, 2026-11-29; input split by each part's characters)

The walk's description change on Opus 5.5: two calls, $0.3793, 16.7 s of model time (24 s
from Send). The same plan on Haiku 5.5 (the default): one call, $0.0014, 2.7 s. No call was
cached (cache reads 0): the assistant sends no cache mark (C2261, 2026-11-01).

| Part | Haiku call | Opus call 1 | Opus call 2 |
|---|---|---|---|
| System prompt (11,123 chars) | 4,431 tok · $0.0004 | 4,062 tok · $0.0162 | 4,241 tok · $0.0170 |
| Context: the read set (6,030) | 2,402 · $0.0002 | 2,202 · $0.0088 | 2,299 · $0.0092 |
| Context: the plans (5,852) | 2,331 · $0.0002 | 2,137 · $0.0085 | 2,231 · $0.0089 |
| Output schema (5,389) | 2,147 · $0.0002 | 1,968 · $0.0079 | 2,054 · $0.0082 |
| Reads format, question, place, pass (≈1,200) | 476 · $0.0000 | 431 · $0.0017 | 444 · $0.0018 |
| **Manual passages** (82,169: 59 passages, ~30 pages) | none | **30,010 · $0.1200** | **31,326 · $0.1253** |
| **Reads**: `intent`, r2's whole intent (10,047) | none | none | **3,830 · $0.0153** |
| Conversation history | none | none | none |
| Output | 388 · $0.0002 | 682 · $0.0136 | 836 · $0.0167 |
| **Total** | 11,788 in · **$0.0014** | 40,811 in · **$0.1769** | 46,425 in · **$0.2024** |

Prices from the ledger's own rows (`profiles` table, as of 2026-10-27): Haiku $0.10 in, $0.50
out; Opus $4 in, $20 out, per million tokens. The token split is an estimate (each part's share
of the characters); the totals are the provider's. **Where the money went:** the manual
passages, 64% of the Opus exchange, sent to a change request; a fixed prefix of about 11,000
tokens sent twice uncached (23%); r2's whole intent for one interface's description (4%); the
second round trip, which doubles the fixed part.

## 2. What changes

1. **Common changes need no AI** (`device page`, interface rows): Edit description…, Shut /
   No shut, Access VLAN…, each building THE plan a model's change builds (`plan_engine` CHANGE:
   one intent change, then the deploy), drawn by the same plan card, the same preview, hash and
   Approve, with no model call. The short list proposed beside them: trunk allowed VLANs, an
   interface's IPv4/IPv6 address, BPDU guard and port security on an access port (each a later
   item, on the operator's word).
2. **The assistant opens that form instead of asking a model** when a request is one of them
   (a device and an interface Mercury holds, and the change's words: "change/set the
   description of …", "shut / no shut …", "put … in VLAN n"): the answer is the form pre-filled,
   $0, no plan from a model. Anything else goes to the model as today.
3. **The diet, every assistant call:**
   - a read returns the part asked: `intent` with an interface returns that interface's stanza
     (and the hostname), not the whole document;
   - manual passages only for a how-to question: none for a change request or a device
     question, and at most 6 when sent;
   - the fixed prefix cached (the prompt, the contexts and the schema; C2261 amended for the
     assistant: a two-pass exchange, a retry and a follow-up within 5 minutes read it at 5% of
     the input price);
   - one round trip where possible: the device or interface in view or named goes in the first
     pass's data (its stanza), so a change needs no read pass;
   - shorter answers: max_tokens sized to the answer (2,000, not the model's 128K), the prompt
     asking for two or three sentences when a plan card carries the detail. **The 2,000 cap is
     removed (the operator, 2026-12-01: "Remove token caps, I need it to work as well as
     possible"; then "I want this assistant to run at full capability, the only limit should be
     no changes without human approval. Don't limit number of reads, tokens, costs"):** with
     Opus thinking it cut an answer off with nothing written. Every assistant call asks the
     model's maximum (`gateway.UNCAPPED`); the targets below no longer bind the assistant's
     answers.

## 3. Expected after, and the targets (checked on every release)

| Case | Today | After (estimate) | Target |
|---|---|---|---|
| Description change, direct action or opened form | n/a | $0, no call, <1 s | <$0.01, <5 s |
| Simple change, Haiku (default), one pass | $0.0014, 2.7 s | ~$0.0012 uncached, ~$0.0003 cached, ~2 s | <$0.01, <5 s |
| Simple change, Opus, one pass | $0.38, 24 s | ~$0.046 first (prefix written), ~$0.011 cached, ~6 s | (not the default) |
| Diagnosis, Haiku, three passes with reads | (unmeasured) | ~$0.004 | <$0.05 |
| Diagnosis, Opus, three passes | (unmeasured) | ~$0.07 | <$0.05: missed until the fixed prefix shrinks |

The check (`tests/test_ai_cost_targets.py`): the assistant's real request for a fixed simple
change and a fixed diagnosis is built (no model call), its tokens estimated at the measured
0.40 tokens a character, priced by the default model's row and checked against the targets;
the ledger's real figures are reported against them in each release's report.
