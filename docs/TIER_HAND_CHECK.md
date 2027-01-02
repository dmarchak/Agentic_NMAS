# The irreversible tier's hand checks

The tier's proof for Allow during the Phase 8 sprint (the operator's ruling of 2026-10-25,
PHASE8_PLAN 15.12, docs/TESTING.md "The deploy bar"). It lasts until the sprint's condition is
met (both the SDN Lab 8 slice and Phase 8's AI scope at their done bars; CLAUDE.md, the
mutation rule; the operator, 2026-10-27), not until a date: an earlier "expires Sat 31 Oct"
here was corrected on 2026-11-01. Stage 10 restores the run bar. Each check is a dated section. Each section records:
- every mutant of each function, applied by hand;
- the test that killed each mutant;
- the canary's outcome.

## 2026-10-25: #64's 15 functions, at cfa0822b

**Why by hand.** Tier run #64 measured nothing (C1696), and its continuation, #66, measured
nothing either (C1697): a family of tests fails in mutmut's copy. The other 13 tier functions
were proved by run #65 (tier-63b, on 0163f124): 523 mutants run, 523 killed.

**The method.** It was applied to each function in a clean checkout of cfa0822b, one function
at a time. A second checkout held the other module group, so a module mutated in one checkout
never stood beside a judgement in the other.
1. **The baseline:** the aimed tests pass on the file as committed. Otherwise nothing is judged.
2. **The canary:** the function's body is replaced by a `raise`, and the tests must kill it.
   A canary that survives voids the function's result: it means the tests do not reach the
   function.
3. **Every mutant** mutmut 3.8.0 generates from the committed file (`write_all_mutants_to_file`,
   the same generator the workflow runs) is put in the function's place, one at a time. The
   tests are then run with `-x` in CI's interpreter (Python 3.12.3), confined to loopback by
   `scripts/nmas-test`. A mutant is killed when the run fails, and the first failing test is
   named. A run past 600 s counts as killed by its timeout; none did.
4. **The file is restored** from its copy and compared byte for byte. The checkout is clean by
   `git status` at the end.

This counts more mutants than a workflow run. The workflow never mutates a logging call's
arguments; this check mutates everything mutmut generates.

**The aimed tests.**
- The 14 functions in `modules/ai/`: tests/test_ai_gateway_ask.py, tests/test_ai_gateway.py,
  tests/test_ai_gateway_parts.py, tests/test_ai_profiles.py, tests/test_ai_card.py and
  tests/test_ai_nl_cases.py.
- `redact.redact_positional`: tests/test_sealed_values_masked.py,
  tests/test_provider_redaction.py, tests/test_unmodeled_secrets.py,
  tests/test_reveal_and_log_redaction.py, tests/test_url_userinfo_masked.py and
  tests/test_redact_egress.py.

**The harness shown able to fail, before the check** (the same checkouts and the same code):

| control | function | judged by | result |
|---|---|---|---|
| survivors reported | `gateway.prompt_tokens` | only tests/test_ai_profiles.py | 2 of 4 survived, named |
| survivors reported | `profiles.table` | only tests/test_ai_gateway.py | 24 of 57 survived, named |
| a void reported | `profiles.prices_age_days` | only tests/test_redact_egress.py | the canary survived, so the function's result was void |

The harness and its renderer are scratch tooling, not committed. C1697's fix restores the
workflow as the proof after the sprint.

**The result.**

| function | mutants | killed | survived | canary | baseline | file restored |
|---|---|---|---|---|---|---|
| `modules.ai.gateway.caps` | 11 | 11 | 0 | killed | passed | identical |
| `modules.ai.gateway.prompt_tokens` | 4 | 4 | 0 | killed | passed | identical |
| `modules.ai.gateway.worst_case_usd` | 13 | 13 | 0 | killed | passed | identical |
| `modules.ai.gateway.build_request` | 66 | 66 | 0 | killed | passed | identical |
| `modules.ai.gateway.ask` | 485 | 485 | 0 | killed | passed | identical |
| `modules.ai.profiles.profile` | 4 | 4 | 0 | killed | passed | identical |
| `modules.ai.profiles.task` | 4 | 4 | 0 | killed | passed | identical |
| `modules.ai.profiles.prices_for` | 33 | 33 | 0 | killed | passed | identical |
| `modules.ai.profiles.cost_usd` | 26 | 26 | 0 | killed | passed | identical |
| `modules.ai.profiles.cap_per_call` | 17 | 17 | 0 | killed | passed | identical |
| `modules.ai.profiles.cases_off_pin` | 51 | 51 | 0 | killed | passed | identical |
| `modules.ai.profiles.prices_age_days` | 7 | 7 | 0 | killed | passed | identical |
| `modules.ai.profiles.table` | 57 | 57 | 0 | killed | passed | identical |
| `modules.ai.connection.check` | 60 | 60 | 0 | killed | passed | identical |
| `modules.redact.redact_positional` | 20 | 20 | 0 | killed | passed | identical |
| **all 15** | **858** | **858** | **0** | | | |

### `modules.ai.gateway.caps`

- Baseline: the tests passed on the committed file (3.6 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent`.
- Mutants: 11, killed 11, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- per_day = float(get_setting("ai_cap_usd_per_day"))`<br>`+ per_day = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 2 | `- per_day = float(get_setting("ai_cap_usd_per_day"))`<br>`+ per_day = float(None)` | killed | `tests/test_ai_gateway.py::test_the_day_cap_counts_what_today_spent` |
| 3 | `- per_day = float(get_setting("ai_cap_usd_per_day"))`<br>`+ per_day = float(get_setting(None))` | killed | `tests/test_ai_gateway.py::test_the_day_cap_counts_what_today_spent` |
| 4 | `- per_day = float(get_setting("ai_cap_usd_per_day"))`<br>`+ per_day = float(get_setting("XXai_cap_usd_per_dayXX"))` | killed | `tests/test_ai_gateway.py::test_the_day_cap_counts_what_today_spent` |
| 5 | `- per_day = float(get_setting("ai_cap_usd_per_day"))`<br>`+ per_day = float(get_setting("AI_CAP_USD_PER_DAY"))` | killed | `tests/test_ai_gateway.py::test_the_day_cap_counts_what_today_spent` |
| 6 | `- per_day = DEFAULT_CAP_PER_DAY`<br>`+ per_day = None` | killed | `tests/test_ai_gateway_parts.py::test_the_day_cap_is_the_stored_number_else_its_declared_default[stored3-1.5]` |
| 7 | `- return {"per_call": profiles.cap_per_call(feature), "per_day": per_day}`<br>`+ return {"XXper_callXX": profiles.cap_per_call(feature), "per_day": per_day}` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 8 | `- return {"per_call": profiles.cap_per_call(feature), "per_day": per_day}`<br>`+ return {"PER_CALL": profiles.cap_per_call(feature), "per_day": per_day}` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 9 | `- return {"per_call": profiles.cap_per_call(feature), "per_day": per_day}`<br>`+ return {"per_call": profiles.cap_per_call(None), "per_day": per_day}` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 10 | `- return {"per_call": profiles.cap_per_call(feature), "per_day": per_day}`<br>`+ return {"per_call": profiles.cap_per_call(feature), "XXper_dayXX": per_day}` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 11 | `- return {"per_call": profiles.cap_per_call(feature), "per_day": per_day}`<br>`+ return {"per_call": profiles.cap_per_call(feature), "PER_DAY": per_day}` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |

### `modules.ai.gateway.prompt_tokens`

- Baseline: the tests passed on the committed file (3.5 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier`.
- Mutants: 4, killed 4, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- return int(len(json.dumps(body, ensure_ascii=False)) / CHARS_PER_TOKEN) + 1`<br>`+ return int(len(json.dumps(body, ensure_ascii=False)) / CHARS_PER_TOKEN) - 1` | killed | `tests/test_ai_gateway.py::test_the_worst_case_assumes_no_cache_hit` |
| 2 | `- return int(len(json.dumps(body, ensure_ascii=False)) / CHARS_PER_TOKEN) + 1`<br>`+ return int(None) + 1` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 3 | `- return int(len(json.dumps(body, ensure_ascii=False)) / CHARS_PER_TOKEN) + 1`<br>`+ return int(len(json.dumps(body, ensure_ascii=False)) * CHARS_PER_TOKEN) + 1` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 4 | `- return int(len(json.dumps(body, ensure_ascii=False)) / CHARS_PER_TOKEN) + 1`<br>`+ return int(len(json.dumps(body, ensure_ascii=False)) / CHARS_PER_TOKEN) + 2` | killed | `tests/test_ai_gateway.py::test_the_worst_case_assumes_no_cache_hit` |

### `modules.ai.gateway.worst_case_usd`

- Baseline: the tests passed on the committed file (3.5 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent`.
- Mutants: 13, killed 13, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`+ return profiles.cost_usd(None, 0, int(body["max_tokens"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 2 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`+ return profiles.cost_usd(model, None, int(body["max_tokens"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 3 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`+ return profiles.cost_usd(model, 0, None,` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 4 | `- cache_write_tokens=prompt_tokens(body))`<br>`+ cache_write_tokens=None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 5 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`+ return profiles.cost_usd(0, int(body["max_tokens"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 6 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`+ return profiles.cost_usd(model, int(body["max_tokens"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 7 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`- cache_write_tokens=prompt_tokens(body))`<br>`+ return profiles.cost_usd(model, 0, cache_write_tokens=prompt_tokens(body))` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 8 | `- cache_write_tokens=prompt_tokens(body))`<br>`+ )` | killed | `tests/test_ai_gateway.py::test_the_worst_case_assumes_no_cache_hit` |
| 9 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`+ return profiles.cost_usd(model, 1, int(body["max_tokens"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 10 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`+ return profiles.cost_usd(model, 0, int(None),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 11 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`+ return profiles.cost_usd(model, 0, int(body["XXmax_tokensXX"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 12 | `- return profiles.cost_usd(model, 0, int(body["max_tokens"]),`<br>`+ return profiles.cost_usd(model, 0, int(body["MAX_TOKENS"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 13 | `- cache_write_tokens=prompt_tokens(body))`<br>`+ cache_write_tokens=prompt_tokens(None))` | killed | `tests/test_ai_gateway.py::test_the_worst_case_assumes_no_cache_hit` |

### `modules.ai.gateway.build_request`

- Baseline: the tests passed on the committed file (3.9 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept`.
- Mutants: 66, killed 66, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- system = [{"type": "text", "text": prompt["text"]}]`<br>`+ system = None` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 2 | `- system = [{"type": "text", "text": prompt["text"]}]`<br>`+ system = [{"XXtypeXX": "text", "text": prompt["text"]}]` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 3 | `- system = [{"type": "text", "text": prompt["text"]}]`<br>`+ system = [{"TYPE": "text", "text": prompt["text"]}]` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 4 | `- system = [{"type": "text", "text": prompt["text"]}]`<br>`+ system = [{"type": "XXtextXX", "text": prompt["text"]}]` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 5 | `- system = [{"type": "text", "text": prompt["text"]}]`<br>`+ system = [{"type": "TEXT", "text": prompt["text"]}]` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 6 | `- system = [{"type": "text", "text": prompt["text"]}]`<br>`+ system = [{"type": "text", "XXtextXX": prompt["text"]}]` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 7 | `- system = [{"type": "text", "text": prompt["text"]}]`<br>`+ system = [{"type": "text", "TEXT": prompt["text"]}]` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 8 | `- system = [{"type": "text", "text": prompt["text"]}]`<br>`+ system = [{"type": "text", "text": prompt["XXtextXX"]}]` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 9 | `- system = [{"type": "text", "text": prompt["text"]}]`<br>`+ system = [{"type": "text", "text": prompt["TEXT"]}]` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 10 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append(None)` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 11 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"XXtypeXX": "text", "text": _delimited("context", context)})` | killed | `tests/test_ai_gateway_parts.py::test_the_request_body_is_exactly_what_is_sent` |
| 12 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"TYPE": "text", "text": _delimited("context", context)})` | killed | `tests/test_ai_gateway_parts.py::test_the_request_body_is_exactly_what_is_sent` |
| 13 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "XXtextXX", "text": _delimited("context", context)})` | killed | `tests/test_ai_gateway_parts.py::test_the_request_body_is_exactly_what_is_sent` |
| 14 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "TEXT", "text": _delimited("context", context)})` | killed | `tests/test_ai_gateway_parts.py::test_the_request_body_is_exactly_what_is_sent` |
| 15 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "text", "XXtextXX": _delimited("context", context)})` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 16 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "text", "TEXT": _delimited("context", context)})` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 17 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "text", "text": _delimited(None, context)})` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 18 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "text", "text": _delimited("context", None)})` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 19 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "text", "text": _delimited(context)})` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 20 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "text", "text": _delimited("context", )})` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 21 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "text", "text": _delimited("XXcontextXX", context)})` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 22 | `- system.append({"type": "text", "text": _delimited("context", context)})`<br>`+ system.append({"type": "text", "text": _delimited("CONTEXT", context)})` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 23 | `- system[-1]["cache_control"] = {"type": "ephemeral"}`<br>`+ system[-1]["cache_control"] = None` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 24 | `- system[-1]["cache_control"] = {"type": "ephemeral"}`<br>`+ system[+1]["cache_control"] = {"type": "ephemeral"}` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 25 | `- system[-1]["cache_control"] = {"type": "ephemeral"}`<br>`+ system[-2]["cache_control"] = {"type": "ephemeral"}` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 26 | `- system[-1]["cache_control"] = {"type": "ephemeral"}`<br>`+ system[-1]["XXcache_controlXX"] = {"type": "ephemeral"}` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 27 | `- system[-1]["cache_control"] = {"type": "ephemeral"}`<br>`+ system[-1]["CACHE_CONTROL"] = {"type": "ephemeral"}` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 28 | `- system[-1]["cache_control"] = {"type": "ephemeral"}`<br>`+ system[-1]["cache_control"] = {"XXtypeXX": "ephemeral"}` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 29 | `- system[-1]["cache_control"] = {"type": "ephemeral"}`<br>`+ system[-1]["cache_control"] = {"TYPE": "ephemeral"}` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 30 | `- system[-1]["cache_control"] = {"type": "ephemeral"}`<br>`+ system[-1]["cache_control"] = {"type": "XXephemeralXX"}` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 31 | `- system[-1]["cache_control"] = {"type": "ephemeral"}`<br>`+ system[-1]["cache_control"] = {"type": "EPHEMERAL"}` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 32 | `- "model": model,`<br>`+ "XXmodelXX": model,` | killed | `tests/test_ai_gateway.py::test_the_call_is_the_pinned_model_and_its_row_the_prices_it_was_charged` |
| 33 | `- "model": model,`<br>`+ "MODEL": model,` | killed | `tests/test_ai_gateway.py::test_the_call_is_the_pinned_model_and_its_row_the_prices_it_was_charged` |
| 34 | `- "max_tokens": int(max_tokens),`<br>`+ "XXmax_tokensXX": int(max_tokens),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 35 | `- "max_tokens": int(max_tokens),`<br>`+ "MAX_TOKENS": int(max_tokens),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 36 | `- "max_tokens": int(max_tokens),`<br>`+ "max_tokens": int(None),` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 37 | `- "system": system,`<br>`+ "XXsystemXX": system,` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 38 | `- "system": system,`<br>`+ "SYSTEM": system,` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 39 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "XXmessagesXX": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 40 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "MESSAGES": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 41 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"XXroleXX": "user", "content": _delimited("data", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway_parts.py::test_the_request_body_is_exactly_what_is_sent` |
| 42 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"ROLE": "user", "content": _delimited("data", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway_parts.py::test_the_request_body_is_exactly_what_is_sent` |
| 43 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "XXuserXX", "content": _delimited("data", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway_parts.py::test_the_request_body_is_exactly_what_is_sent` |
| 44 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "USER", "content": _delimited("data", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway_parts.py::test_the_request_body_is_exactly_what_is_sent` |
| 45 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "XXcontentXX": _delimited("data", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 46 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "CONTENT": _delimited("data", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 47 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "content": _delimited("data", parts) and "(no data)"}],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 48 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "content": _delimited(None, parts) or "(no data)"}],` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 49 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "content": _delimited("data", None) or "(no data)"}],` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 50 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "content": _delimited(parts) or "(no data)"}],` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 51 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "content": _delimited("data", ) or "(no data)"}],` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 52 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "content": _delimited("XXdataXX", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 53 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "content": _delimited("DATA", parts) or "(no data)"}],` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 54 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "content": _delimited("data", parts) or "XX(no data)XX"}],` | killed | `tests/test_ai_gateway_parts.py::test_a_call_with_no_data_says_so_and_no_context_marks_the_prompt` |
| 55 | `- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`+ "messages": [{"role": "user", "content": _delimited("data", parts) or "(NO DATA)"}],` | killed | `tests/test_ai_gateway_parts.py::test_a_call_with_no_data_says_so_and_no_context_marks_the_prompt` |
| 56 | `- "output_config": {"format": {"type": "json_schema",`<br>`+ "XXoutput_configXX": {"format": {"type": "json_schema",` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 57 | `- "output_config": {"format": {"type": "json_schema",`<br>`+ "OUTPUT_CONFIG": {"format": {"type": "json_schema",` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 58 | `- "output_config": {"format": {"type": "json_schema",`<br>`+ "output_config": {"XXformatXX": {"type": "json_schema",` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 59 | `- "output_config": {"format": {"type": "json_schema",`<br>`+ "output_config": {"FORMAT": {"type": "json_schema",` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 60 | `- "output_config": {"format": {"type": "json_schema",`<br>`+ "output_config": {"format": {"XXtypeXX": "json_schema",` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 61 | `- "output_config": {"format": {"type": "json_schema",`<br>`+ "output_config": {"format": {"TYPE": "json_schema",` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 62 | `- "output_config": {"format": {"type": "json_schema",`<br>`+ "output_config": {"format": {"type": "XXjson_schemaXX",` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 63 | `- "output_config": {"format": {"type": "json_schema",`<br>`+ "output_config": {"format": {"type": "JSON_SCHEMA",` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 64 | `- "schema": schemas.schema_for(schema_model)}},`<br>`+ "XXschemaXX": schemas.schema_for(schema_model)}},` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 65 | `- "schema": schemas.schema_for(schema_model)}},`<br>`+ "SCHEMA": schemas.schema_for(schema_model)}},` | killed | `tests/test_ai_gateway.py::test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| 66 | `- "schema": schemas.schema_for(schema_model)}},`<br>`+ "schema": schemas.schema_for(None)}},` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |

### `modules.ai.gateway.ask`

- Baseline: the tests passed on the committed file (3.5 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged`.
- Mutants: 485, killed 485, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- call_id = calls.new_id()`<br>`+ call_id = None` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 2 | `- pin = profiles.TASKS.get(feature) or {}`<br>`+ pin = None` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 3 | `- pin = profiles.TASKS.get(feature) or {}`<br>`+ pin = profiles.TASKS.get(feature) and {}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 4 | `- pin = profiles.TASKS.get(feature) or {}`<br>`+ pin = profiles.TASKS.get(None) or {}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 5 | `- model = pin.get("model", "")`<br>`+ model = None` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 6 | `- model = pin.get("model", "")`<br>`+ model = pin.get(None, "")` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 7 | `- model = pin.get("model", "")`<br>`+ model = pin.get("model", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 8 | `- model = pin.get("model", "")`<br>`+ model = pin.get("")` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 9 | `- model = pin.get("model", "")`<br>`+ model = pin.get("model", )` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 10 | `- model = pin.get("model", "")`<br>`+ model = pin.get("XXmodelXX", "")` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 11 | `- model = pin.get("model", "")`<br>`+ model = pin.get("MODEL", "")` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 12 | `- model = pin.get("model", "")`<br>`+ model = pin.get("model", "XXXX")` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 13 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ row = None` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 14 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`+ row = {"XXidXX": call_id, "feature": feature, "actor": actor, "model": model,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 15 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`+ row = {"ID": call_id, "feature": feature, "actor": actor, "model": model,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 16 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`+ row = {"id": call_id, "XXfeatureXX": feature, "actor": actor, "model": model,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 17 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`+ row = {"id": call_id, "FEATURE": feature, "actor": actor, "model": model,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 18 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`+ row = {"id": call_id, "feature": feature, "XXactorXX": actor, "model": model,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 19 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`+ row = {"id": call_id, "feature": feature, "ACTOR": actor, "model": model,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 20 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`+ row = {"id": call_id, "feature": feature, "actor": actor, "XXmodelXX": model,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 21 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`+ row = {"id": call_id, "feature": feature, "actor": actor, "MODEL": model,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 22 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "XXpromptXX": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 23 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "PROMPT": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 24 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[1]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 25 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[2]}", "schema": "", "detail": "", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 26 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "XXschemaXX": "", "detail": "", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 27 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "SCHEMA": "", "detail": "", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 28 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "XXXX", "detail": "", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 29 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "XXdetailXX": "", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 30 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "DETAIL": "", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 31 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "XXXX", "cost_usd": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 32 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "XXcost_usdXX": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 33 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "COST_USD": 0.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 34 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0}`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 1.0}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 35 | `- out = calls.record(dict(row, verdict=kind, detail=detail, **extra))`<br>`+ out = None` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 36 | `- out = calls.record(dict(row, verdict=kind, detail=detail, **extra))`<br>`+ out = calls.record(None)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 37 | `- out = calls.record(dict(row, verdict=kind, detail=detail, **extra))`<br>`+ out = calls.record(dict(None, verdict=kind, detail=detail, **extra))` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 38 | `- out = calls.record(dict(row, verdict=kind, detail=detail, **extra))`<br>`+ out = calls.record(dict(row, verdict=None, detail=detail, **extra))` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 39 | `- out = calls.record(dict(row, verdict=kind, detail=detail, **extra))`<br>`+ out = calls.record(dict(row, verdict=kind, detail=None, **extra))` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 40 | `- out = calls.record(dict(row, verdict=kind, detail=detail, **extra))`<br>`+ out = calls.record(dict(verdict=kind, detail=detail, **extra))` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 41 | `- out = calls.record(dict(row, verdict=kind, detail=detail, **extra))`<br>`+ out = calls.record(dict(row, detail=detail, **extra))` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 42 | `- out = calls.record(dict(row, verdict=kind, detail=detail, **extra))`<br>`+ out = calls.record(dict(row, verdict=kind, **extra))` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 43 | `- out = calls.record(dict(row, verdict=kind, detail=detail, **extra))`<br>`+ out = calls.record(dict(row, verdict=kind, detail=detail, ))` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 44 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info(None, feature, kind, detail)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 45 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info("ai: %s refused for %s: %s", None, kind, detail)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 46 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info("ai: %s refused for %s: %s", feature, None, detail)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 47 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info("ai: %s refused for %s: %s", feature, kind, None)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 48 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info(feature, kind, detail)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 49 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info("ai: %s refused for %s: %s", kind, detail)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 50 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info("ai: %s refused for %s: %s", feature, detail)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 51 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info("ai: %s refused for %s: %s", feature, kind, )` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 52 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info("XXai: %s refused for %s: %sXX", feature, kind, detail)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 53 | `- log.info("ai: %s refused for %s: %s", feature, kind, detail)`<br>`+ log.info("AI: %S REFUSED FOR %S: %S", feature, kind, detail)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 54 | `- return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,`<br>`+ return {"XXokXX": False, "error": kind, "detail": detail, "call_id": call_id,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 55 | `- return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,`<br>`+ return {"OK": False, "error": kind, "detail": detail, "call_id": call_id,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 56 | `- return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,`<br>`+ return {"ok": True, "error": kind, "detail": detail, "call_id": call_id,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 57 | `- return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,`<br>`+ return {"ok": False, "XXerrorXX": kind, "detail": detail, "call_id": call_id,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 58 | `- return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,`<br>`+ return {"ok": False, "ERROR": kind, "detail": detail, "call_id": call_id,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 59 | `- return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,`<br>`+ return {"ok": False, "error": kind, "XXdetailXX": detail, "call_id": call_id,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 60 | `- return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,`<br>`+ return {"ok": False, "error": kind, "DETAIL": detail, "call_id": call_id,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 61 | `- return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,`<br>`+ return {"ok": False, "error": kind, "detail": detail, "XXcall_idXX": call_id,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 62 | `- return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,`<br>`+ return {"ok": False, "error": kind, "detail": detail, "CALL_ID": call_id,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 63 | `- "recorded": out.get("recorded", False)}`<br>`+ "XXrecordedXX": out.get("recorded", False)}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 64 | `- "recorded": out.get("recorded", False)}`<br>`+ "RECORDED": out.get("recorded", False)}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 65 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get(None, False)}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 66 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("recorded", None)}` | killed | `tests/test_ai_gateway_ask.py::test_a_record_that_says_nothing_is_not_recorded` |
| 67 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get(False)}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 68 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("recorded", )}` | killed | `tests/test_ai_gateway_ask.py::test_a_record_that_says_nothing_is_not_recorded` |
| 69 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("XXrecordedXX", False)}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 70 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("RECORDED", False)}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 71 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("recorded", True)}` | killed | `tests/test_ai_gateway_ask.py::test_a_record_that_says_nothing_is_not_recorded` |
| 72 | `- hosted = hosted_allowed()`<br>`+ hosted = None` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 73 | `- if not hosted["allowed"]:`<br>`+ if hosted["allowed"]:` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 74 | `- if not hosted["allowed"]:`<br>`+ if not hosted["XXallowedXX"]:` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 75 | `- if not hosted["allowed"]:`<br>`+ if not hosted["ALLOWED"]:` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 76 | `- return refuse("ai_off", hosted["why"])`<br>`+ return refuse(None, hosted["why"])` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 77 | `- return refuse("ai_off", hosted["why"])`<br>`+ return refuse("ai_off", None)` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 78 | `- return refuse("ai_off", hosted["why"])`<br>`+ return refuse(hosted["why"])` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 79 | `- return refuse("ai_off", hosted["why"])`<br>`+ return refuse("ai_off", )` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 80 | `- return refuse("ai_off", hosted["why"])`<br>`+ return refuse("XXai_offXX", hosted["why"])` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 81 | `- return refuse("ai_off", hosted["why"])`<br>`+ return refuse("AI_OFF", hosted["why"])` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 82 | `- return refuse("ai_off", hosted["why"])`<br>`+ return refuse("ai_off", hosted["XXwhyXX"])` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 83 | `- return refuse("ai_off", hosted["why"])`<br>`+ return refuse("ai_off", hosted["WHY"])` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 84 | `- key = _api_key()`<br>`+ key = None` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 85 | `- if not key:`<br>`+ if key:` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 86 | `- return refuse("no_key", "no Anthropic API key is set (Settings: a person types it)")`<br>`+ return refuse(None, "no Anthropic API key is set (Settings: a person types it)")` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 87 | `- return refuse("no_key", "no Anthropic API key is set (Settings: a person types it)")`<br>`+ return refuse("no_key", None)` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 88 | `- return refuse("no_key", "no Anthropic API key is set (Settings: a person types it)")`<br>`+ return refuse("no Anthropic API key is set (Settings: a person types it)")` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 89 | `- return refuse("no_key", "no Anthropic API key is set (Settings: a person types it)")`<br>`+ return refuse("no_key", )` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 90 | `- return refuse("no_key", "no Anthropic API key is set (Settings: a person types it)")`<br>`+ return refuse("XXno_keyXX", "no Anthropic API key is set (Settings: a person types it)")` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 91 | `- return refuse("no_key", "no Anthropic API key is set (Settings: a person types it)")`<br>`+ return refuse("NO_KEY", "no Anthropic API key is set (Settings: a person types it)")` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 92 | `- return refuse("no_key", "no Anthropic API key is set (Settings: a person types it)")`<br>`+ return refuse("no_key", "XXno Anthropic API key is set (Settings: a person types it)XX")` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 93 | `- return refuse("no_key", "no Anthropic API key is set (Settings: a person types it)")`<br>`+ return refuse("no_key", "no anthropic api key is set (settings: a person types it)")` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 94 | `- return refuse("no_key", "no Anthropic API key is set (Settings: a person types it)")`<br>`+ return refuse("no_key", "NO ANTHROPIC API KEY IS SET (SETTINGS: A PERSON TYPES IT)")` | killed | `tests/test_ai_gateway_ask.py::test_no_key_is_refused_whole` |
| 95 | `- if not pin:`<br>`+ if pin:` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 96 | `- return refuse("unknown_task", f"{feature!r} is not a task profiles.TASKS pins; known: "`<br>`+ return refuse(None, f"{feature!r} is not a task profiles.TASKS pins; known: "` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 97 | `- return refuse("unknown_task", f"{feature!r} is not a task profiles.TASKS pins; known: "`<br>`- f"{', '.join(sorted(profiles.TASKS))}")`<br>`+ return refuse("unknown_task", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 98 | `- return refuse("unknown_task", f"{feature!r} is not a task profiles.TASKS pins; known: "`<br>`+ return refuse(f"{feature!r} is not a task profiles.TASKS pins; known: "` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 99 | `- return refuse("unknown_task", f"{feature!r} is not a task profiles.TASKS pins; known: "`<br>`- f"{', '.join(sorted(profiles.TASKS))}")`<br>`+ return refuse("unknown_task", )` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 100 | `- return refuse("unknown_task", f"{feature!r} is not a task profiles.TASKS pins; known: "`<br>`+ return refuse("XXunknown_taskXX", f"{feature!r} is not a task profiles.TASKS pins; known: "` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 101 | `- return refuse("unknown_task", f"{feature!r} is not a task profiles.TASKS pins; known: "`<br>`+ return refuse("UNKNOWN_TASK", f"{feature!r} is not a task profiles.TASKS pins; known: "` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 102 | `- f"{', '.join(sorted(profiles.TASKS))}")`<br>`+ f"{', '.join(None)}")` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 103 | `- f"{', '.join(sorted(profiles.TASKS))}")`<br>`+ f"{'XX, XX'.join(sorted(profiles.TASKS))}")` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 104 | `- f"{', '.join(sorted(profiles.TASKS))}")`<br>`+ f"{', '.join(sorted(None))}")` | killed | `tests/test_ai_gateway_ask.py::test_a_task_no_pin_names_is_refused_with_every_known_task_and_no_model` |
| 105 | `- max_tokens = int(pin["max_tokens"])`<br>`+ max_tokens = None` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 106 | `- max_tokens = int(pin["max_tokens"])`<br>`+ max_tokens = int(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 107 | `- max_tokens = int(pin["max_tokens"])`<br>`+ max_tokens = int(pin["XXmax_tokensXX"])` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 108 | `- max_tokens = int(pin["max_tokens"])`<br>`+ max_tokens = int(pin["MAX_TOKENS"])` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 109 | `- profile = profiles.profile(model)`<br>`+ profile = None` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 110 | `- profile = profiles.profile(model)`<br>`+ profile = profiles.profile(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 111 | `- return refuse("unknown_model", str(exc))`<br>`+ return refuse(None, str(exc))` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 112 | `- return refuse("unknown_model", str(exc))`<br>`+ return refuse("unknown_model", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 113 | `- return refuse("unknown_model", str(exc))`<br>`+ return refuse(str(exc))` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 114 | `- return refuse("unknown_model", str(exc))`<br>`+ return refuse("unknown_model", )` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 115 | `- return refuse("unknown_model", str(exc))`<br>`+ return refuse("XXunknown_modelXX", str(exc))` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 116 | `- return refuse("unknown_model", str(exc))`<br>`+ return refuse("UNKNOWN_MODEL", str(exc))` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 117 | `- return refuse("unknown_model", str(exc))`<br>`+ return refuse("unknown_model", str(None))` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 118 | `- if profile["provider"] != profiles.ANTHROPIC:`<br>`+ if profile["XXproviderXX"] != profiles.ANTHROPIC:` | killed | `tests/test_ai_gateway_ask.py::test_a_model_another_provider_serves_is_refused` |
| 119 | `- if profile["provider"] != profiles.ANTHROPIC:`<br>`+ if profile["PROVIDER"] != profiles.ANTHROPIC:` | killed | `tests/test_ai_gateway_ask.py::test_a_model_another_provider_serves_is_refused` |
| 120 | `- if profile["provider"] != profiles.ANTHROPIC:`<br>`+ if profile["provider"] == profiles.ANTHROPIC:` | killed | `tests/test_ai_gateway_ask.py::test_a_model_another_provider_serves_is_refused` |
| 121 | `- return refuse("unknown_model", f"{model} is not served by the Anthropic adapter")`<br>`+ return refuse(None, f"{model} is not served by the Anthropic adapter")` | killed | `tests/test_ai_gateway_ask.py::test_a_model_another_provider_serves_is_refused` |
| 122 | `- return refuse("unknown_model", f"{model} is not served by the Anthropic adapter")`<br>`+ return refuse("unknown_model", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_model_another_provider_serves_is_refused` |
| 123 | `- return refuse("unknown_model", f"{model} is not served by the Anthropic adapter")`<br>`+ return refuse(f"{model} is not served by the Anthropic adapter")` | killed | `tests/test_ai_gateway_ask.py::test_a_model_another_provider_serves_is_refused` |
| 124 | `- return refuse("unknown_model", f"{model} is not served by the Anthropic adapter")`<br>`+ return refuse("unknown_model", )` | killed | `tests/test_ai_gateway_ask.py::test_a_model_another_provider_serves_is_refused` |
| 125 | `- return refuse("unknown_model", f"{model} is not served by the Anthropic adapter")`<br>`+ return refuse("XXunknown_modelXX", f"{model} is not served by the Anthropic adapter")` | killed | `tests/test_ai_gateway_ask.py::test_a_model_another_provider_serves_is_refused` |
| 126 | `- return refuse("unknown_model", f"{model} is not served by the Anthropic adapter")`<br>`+ return refuse("UNKNOWN_MODEL", f"{model} is not served by the Anthropic adapter")` | killed | `tests/test_ai_gateway_ask.py::test_a_model_another_provider_serves_is_refused` |
| 127 | `- ident = getattr(schema_model, "__ai_schema__", None)`<br>`+ ident = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 128 | `- ident = getattr(schema_model, "__ai_schema__", None)`<br>`+ ident = getattr(None, "__ai_schema__", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 129 | `- ident = getattr(schema_model, "__ai_schema__", None)`<br>`+ ident = getattr(schema_model, None, None)` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 130 | `- ident = getattr(schema_model, "__ai_schema__", None)`<br>`+ ident = getattr("__ai_schema__", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 131 | `- ident = getattr(schema_model, "__ai_schema__", None)`<br>`+ ident = getattr(schema_model, None)` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 132 | `- ident = getattr(schema_model, "__ai_schema__", None)`<br>`+ ident = getattr(schema_model, "__ai_schema__", )` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 133 | `- ident = getattr(schema_model, "__ai_schema__", None)`<br>`+ ident = getattr(schema_model, "XX__ai_schema__XX", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 134 | `- ident = getattr(schema_model, "__ai_schema__", None)`<br>`+ ident = getattr(schema_model, "__AI_SCHEMA__", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 135 | `- if ident is None or schemas.REGISTRY.get(ident) is not schema_model:`<br>`+ if ident is None and schemas.REGISTRY.get(ident) is not schema_model:` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[claims-an-identity]` |
| 136 | `- if ident is None or schemas.REGISTRY.get(ident) is not schema_model:`<br>`+ if ident is not None or schemas.REGISTRY.get(ident) is not schema_model:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 137 | `- if ident is None or schemas.REGISTRY.get(ident) is not schema_model:`<br>`+ if ident is None or schemas.REGISTRY.get(None) is not schema_model:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 138 | `- if ident is None or schemas.REGISTRY.get(ident) is not schema_model:`<br>`+ if ident is None or schemas.REGISTRY.get(ident) is schema_model:` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[claims-an-identity]` |
| 139 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse(None, f"{getattr(schema_model, '__name__', schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 140 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`- "registered AI schema")`<br>`+ return refuse("schema", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 141 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse(f"{getattr(schema_model, '__name__', schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 142 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`- "registered AI schema")`<br>`+ return refuse("schema", )` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 143 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("XXschemaXX", f"{getattr(schema_model, '__name__', schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 144 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("SCHEMA", f"{getattr(schema_model, '__name__', schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 145 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("schema", f"{getattr(None, '__name__', schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 146 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("schema", f"{getattr(schema_model, None, schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 147 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("schema", f"{getattr(schema_model, '__name__', None)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[not-a-class]` |
| 148 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("schema", f"{getattr('__name__', schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 149 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("schema", f"{getattr(schema_model, schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 150 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("schema", f"{getattr(schema_model, '__name__', )} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[not-a-class]` |
| 151 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("schema", f"{getattr(schema_model, 'XX__name__XX', schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 152 | `- return refuse("schema", f"{getattr(schema_model, '__name__', schema_model)} is not a "`<br>`+ return refuse("schema", f"{getattr(schema_model, '__NAME__', schema_model)} is not a "` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 153 | `- "registered AI schema")`<br>`+ "XXregistered AI schemaXX")` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 154 | `- "registered AI schema")`<br>`+ "registered ai schema")` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 155 | `- "registered AI schema")`<br>`+ "REGISTERED AI SCHEMA")` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 156 | `- row["schema"] = f"{ident[0]}.v{ident[1]}"`<br>`+ row["schema"] = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 157 | `- row["schema"] = f"{ident[0]}.v{ident[1]}"`<br>`+ row["XXschemaXX"] = f"{ident[0]}.v{ident[1]}"` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 158 | `- row["schema"] = f"{ident[0]}.v{ident[1]}"`<br>`+ row["SCHEMA"] = f"{ident[0]}.v{ident[1]}"` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 159 | `- row["schema"] = f"{ident[0]}.v{ident[1]}"`<br>`+ row["schema"] = f"{ident[1]}.v{ident[1]}"` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 160 | `- row["schema"] = f"{ident[0]}.v{ident[1]}"`<br>`+ row["schema"] = f"{ident[0]}.v{ident[2]}"` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 161 | `- prompt_file = prompts.load(*prompt)`<br>`+ prompt_file = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 162 | `- return refuse("prompt", str(exc))`<br>`+ return refuse(None, str(exc))` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 163 | `- return refuse("prompt", str(exc))`<br>`+ return refuse("prompt", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 164 | `- return refuse("prompt", str(exc))`<br>`+ return refuse(str(exc))` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 165 | `- return refuse("prompt", str(exc))`<br>`+ return refuse("prompt", )` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 166 | `- return refuse("prompt", str(exc))`<br>`+ return refuse("XXpromptXX", str(exc))` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 167 | `- return refuse("prompt", str(exc))`<br>`+ return refuse("PROMPT", str(exc))` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 168 | `- return refuse("prompt", str(exc))`<br>`+ return refuse("prompt", str(None))` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_that_does_not_load_is_refused_in_its_words` |
| 169 | `- row["prompt_sha256"] = prompt_file["sha256"]`<br>`+ row["prompt_sha256"] = None` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 170 | `- row["prompt_sha256"] = prompt_file["sha256"]`<br>`+ row["XXprompt_sha256XX"] = prompt_file["sha256"]` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 171 | `- row["prompt_sha256"] = prompt_file["sha256"]`<br>`+ row["PROMPT_SHA256"] = prompt_file["sha256"]` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 172 | `- row["prompt_sha256"] = prompt_file["sha256"]`<br>`+ row["prompt_sha256"] = prompt_file["XXsha256XX"]` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 173 | `- row["prompt_sha256"] = prompt_file["sha256"]`<br>`+ row["prompt_sha256"] = prompt_file["SHA256"]` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 174 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`- max_tokens, context=context))`<br>`+ body = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 175 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`- max_tokens, context=context))`<br>`+ body = redact.egress_payload(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 176 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`+ body = redact.egress_payload(build_request(None, schema_model, parts, model,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 177 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`+ body = redact.egress_payload(build_request(prompt_file, None, parts, model,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 178 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`+ body = redact.egress_payload(build_request(prompt_file, schema_model, None, model,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 179 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`+ body = redact.egress_payload(build_request(prompt_file, schema_model, parts, None,` | killed | `tests/test_ai_gateway.py::test_the_call_is_the_pinned_model_and_its_row_the_prices_it_was_charged` |
| 180 | `- max_tokens, context=context))`<br>`+ None, context=context))` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 181 | `- max_tokens, context=context))`<br>`+ max_tokens, context=None))` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 182 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`+ body = redact.egress_payload(build_request(schema_model, parts, model,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 183 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`+ body = redact.egress_payload(build_request(prompt_file, parts, model,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 184 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`+ body = redact.egress_payload(build_request(prompt_file, schema_model, model,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 185 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, model,`<br>`- max_tokens, context=context))`<br>`+ body = redact.egress_payload(build_request(prompt_file, schema_model, parts, max_tokens, context=context))` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 186 | `- max_tokens, context=context))`<br>`+ context=context))` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 187 | `- max_tokens, context=context))`<br>`+ max_tokens, ))` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 188 | `- leaked = redact.contains_known_secret(body)`<br>`+ leaked = None` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 189 | `- leaked = redact.contains_known_secret(body)`<br>`+ leaked = redact.contains_known_secret(None)` | killed | `tests/test_ai_gateway.py::test_a_stored_secret_left_after_masking_refuses_and_sends_nothing` |
| 190 | `- return refuse("unmasked_secret", "a stored secret is still in the request after "`<br>`+ return refuse(None, "a stored secret is still in the request after "` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 191 | `- return refuse("unmasked_secret", "a stored secret is still in the request after "`<br>`- f"masking ({', '.join(leaked)}); nothing was sent")`<br>`+ return refuse("unmasked_secret", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 192 | `- return refuse("unmasked_secret", "a stored secret is still in the request after "`<br>`+ return refuse("a stored secret is still in the request after "` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 193 | `- return refuse("unmasked_secret", "a stored secret is still in the request after "`<br>`- f"masking ({', '.join(leaked)}); nothing was sent")`<br>`+ return refuse("unmasked_secret", )` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 194 | `- return refuse("unmasked_secret", "a stored secret is still in the request after "`<br>`+ return refuse("XXunmasked_secretXX", "a stored secret is still in the request after "` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 195 | `- return refuse("unmasked_secret", "a stored secret is still in the request after "`<br>`+ return refuse("UNMASKED_SECRET", "a stored secret is still in the request after "` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 196 | `- return refuse("unmasked_secret", "a stored secret is still in the request after "`<br>`+ return refuse("unmasked_secret", "XXa stored secret is still in the request after XX"` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 197 | `- return refuse("unmasked_secret", "a stored secret is still in the request after "`<br>`+ return refuse("unmasked_secret", "A STORED SECRET IS STILL IN THE REQUEST AFTER "` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 198 | `- f"masking ({', '.join(leaked)}); nothing was sent")`<br>`+ f"masking ({', '.join(None)}); nothing was sent")` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 199 | `- f"masking ({', '.join(leaked)}); nothing was sent")`<br>`+ f"masking ({'XX, XX'.join(leaked)}); nothing was sent")` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 200 | `- row["request"] = body`<br>`+ row["request"] = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 201 | `- row["request"] = body`<br>`+ row["XXrequestXX"] = body` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 202 | `- row["request"] = body`<br>`+ row["REQUEST"] = body` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 203 | `- est = prompt_tokens(body)`<br>`+ est = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 204 | `- est = prompt_tokens(body)`<br>`+ est = prompt_tokens(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 205 | `- if est > pin["max_prompt_tokens"]:`<br>`+ if est >= pin["max_prompt_tokens"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 206 | `- if est > pin["max_prompt_tokens"]:`<br>`+ if est > pin["XXmax_prompt_tokensXX"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 207 | `- if est > pin["max_prompt_tokens"]:`<br>`+ if est > pin["MAX_PROMPT_TOKENS"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 208 | `- long_at = profile.get("long_prompt_tokens")`<br>`+ long_at = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 209 | `- long_at = profile.get("long_prompt_tokens")`<br>`+ long_at = profile.get(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 210 | `- long_at = profile.get("long_prompt_tokens")`<br>`+ long_at = profile.get("XXlong_prompt_tokensXX")` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 211 | `- long_at = profile.get("long_prompt_tokens")`<br>`+ long_at = profile.get("LONG_PROMPT_TOKENS")` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 212 | `- return refuse("prompt_too_long", f"this prompt is about {est} tokens, over the task's "`<br>`+ return refuse(None, f"this prompt is about {est} tokens, over the task's "` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 213 | `- return refuse("prompt_too_long", f"this prompt is about {est} tokens, over the task's "`<br>`- f"bound of {pin['max_prompt_tokens']}"`<br>`- + (f" ({model} charges every rate at its long tier over {long_at})"`<br>`- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ return refuse("prompt_too_long", None, prompt_tokens=est)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 214 | `- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ if long_at else "") + "; nothing was sent", prompt_tokens=None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 215 | `- return refuse("prompt_too_long", f"this prompt is about {est} tokens, over the task's "`<br>`+ return refuse(f"this prompt is about {est} tokens, over the task's "` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 216 | `- return refuse("prompt_too_long", f"this prompt is about {est} tokens, over the task's "`<br>`- f"bound of {pin['max_prompt_tokens']}"`<br>`- + (f" ({model} charges every rate at its long tier over {long_at})"`<br>`- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ return refuse("prompt_too_long", prompt_tokens=est)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 217 | `- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ if long_at else "") + "; nothing was sent", )` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 218 | `- return refuse("prompt_too_long", f"this prompt is about {est} tokens, over the task's "`<br>`+ return refuse("XXprompt_too_longXX", f"this prompt is about {est} tokens, over the task's "` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 219 | `- return refuse("prompt_too_long", f"this prompt is about {est} tokens, over the task's "`<br>`+ return refuse("PROMPT_TOO_LONG", f"this prompt is about {est} tokens, over the task's "` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 220 | `- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ if long_at else "") - "; nothing was sent", prompt_tokens=est)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 221 | `- f"bound of {pin['max_prompt_tokens']}"`<br>`- + (f" ({model} charges every rate at its long tier over {long_at})"`<br>`+ f"bound of {pin['max_prompt_tokens']}" - (f" ({model} charges every rate at its long tier over {long_at})"` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 222 | `- f"bound of {pin['max_prompt_tokens']}"`<br>`+ f"bound of {pin['XXmax_prompt_tokensXX']}"` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 223 | `- f"bound of {pin['max_prompt_tokens']}"`<br>`+ f"bound of {pin['MAX_PROMPT_TOKENS']}"` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 224 | `- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ if (long_at) and False else "") + "; nothing was sent", prompt_tokens=est)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 225 | `- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ if (long_at) or True else "") + "; nothing was sent", prompt_tokens=est)` | killed | `tests/test_ai_gateway_ask.py::test_a_model_with_no_long_tier_says_none` |
| 226 | `- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ if long_at else "XXXX") + "; nothing was sent", prompt_tokens=est)` | killed | `tests/test_ai_gateway_ask.py::test_a_model_with_no_long_tier_says_none` |
| 227 | `- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ if long_at else "") + "XX; nothing was sentXX", prompt_tokens=est)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 228 | `- if long_at else "") + "; nothing was sent", prompt_tokens=est)`<br>`+ if long_at else "") + "; NOTHING WAS SENT", prompt_tokens=est)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 229 | `- cap = caps(feature)`<br>`+ cap = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 230 | `- cap = caps(feature)`<br>`+ cap = caps(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 231 | `- worst = worst_case_usd(model, body)`<br>`+ worst = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 232 | `- worst = worst_case_usd(model, body)`<br>`+ worst = worst_case_usd(None, body)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 233 | `- worst = worst_case_usd(model, body)`<br>`+ worst = worst_case_usd(model, None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 234 | `- worst = worst_case_usd(model, body)`<br>`+ worst = worst_case_usd(body)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 235 | `- worst = worst_case_usd(model, body)`<br>`+ worst = worst_case_usd(model, )` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 236 | `- if worst > cap["per_call"]:`<br>`+ if worst >= cap["per_call"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 237 | `- if worst > cap["per_call"]:`<br>`+ if worst > cap["XXper_callXX"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 238 | `- if worst > cap["per_call"]:`<br>`+ if worst > cap["PER_CALL"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 239 | `- return refuse("over_cap", f"this call's worst case ${worst:.4f} is over the "`<br>`+ return refuse(None, f"this call's worst case ${worst:.4f} is over the "` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 240 | `- return refuse("over_cap", f"this call's worst case ${worst:.4f} is over the "`<br>`- f"{feature} task's per-call cap ${cap['per_call']:.4f}", worst_usd=worst)`<br>`+ return refuse("over_cap", None, worst_usd=worst)` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 241 | `- f"{feature} task's per-call cap ${cap['per_call']:.4f}", worst_usd=worst)`<br>`+ f"{feature} task's per-call cap ${cap['per_call']:.4f}", worst_usd=None)` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 242 | `- return refuse("over_cap", f"this call's worst case ${worst:.4f} is over the "`<br>`+ return refuse(f"this call's worst case ${worst:.4f} is over the "` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 243 | `- return refuse("over_cap", f"this call's worst case ${worst:.4f} is over the "`<br>`- f"{feature} task's per-call cap ${cap['per_call']:.4f}", worst_usd=worst)`<br>`+ return refuse("over_cap", worst_usd=worst)` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 244 | `- f"{feature} task's per-call cap ${cap['per_call']:.4f}", worst_usd=worst)`<br>`+ f"{feature} task's per-call cap ${cap['per_call']:.4f}", )` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 245 | `- return refuse("over_cap", f"this call's worst case ${worst:.4f} is over the "`<br>`+ return refuse("XXover_capXX", f"this call's worst case ${worst:.4f} is over the "` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 246 | `- return refuse("over_cap", f"this call's worst case ${worst:.4f} is over the "`<br>`+ return refuse("OVER_CAP", f"this call's worst case ${worst:.4f} is over the "` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 247 | `- f"{feature} task's per-call cap ${cap['per_call']:.4f}", worst_usd=worst)`<br>`+ f"{feature} task's per-call cap ${cap['XXper_callXX']:.4f}", worst_usd=worst)` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 248 | `- f"{feature} task's per-call cap ${cap['per_call']:.4f}", worst_usd=worst)`<br>`+ f"{feature} task's per-call cap ${cap['PER_CALL']:.4f}", worst_usd=worst)` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 249 | `- day = today or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")`<br>`+ day = None` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 250 | `- day = today or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")`<br>`+ day = today and datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_given_the_utc_day_is_counted` |
| 251 | `- day = today or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")`<br>`+ day = today or datetime.datetime.now(datetime.timezone.utc).strftime(None)` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_given_the_utc_day_is_counted` |
| 252 | `- day = today or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")`<br>`+ day = today or datetime.datetime.now(None).strftime("%Y-%m-%d")` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_given_the_utc_day_is_counted` |
| 253 | `- day = today or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")`<br>`+ day = today or datetime.datetime.now(datetime.timezone.utc).strftime("XX%Y-%m-%dXX")` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_given_the_utc_day_is_counted` |
| 254 | `- day = today or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")`<br>`+ day = today or datetime.datetime.now(datetime.timezone.utc).strftime("%y-%m-%d")` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_given_the_utc_day_is_counted` |
| 255 | `- day = today or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")`<br>`+ day = today or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%M-%D")` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_given_the_utc_day_is_counted` |
| 256 | `- spent = calls.spent_usd(day)`<br>`+ spent = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 257 | `- spent = calls.spent_usd(day)`<br>`+ spent = calls.spent_usd(None)` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 258 | `- if spent["state"] == "unreadable":`<br>`+ if spent["XXstateXX"] == "unreadable":` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 259 | `- if spent["state"] == "unreadable":`<br>`+ if spent["STATE"] == "unreadable":` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 260 | `- if spent["state"] == "unreadable":`<br>`+ if spent["state"] != "unreadable":` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 261 | `- if spent["state"] == "unreadable":`<br>`+ if spent["state"] == "XXunreadableXX":` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 262 | `- if spent["state"] == "unreadable":`<br>`+ if spent["state"] == "UNREADABLE":` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 263 | `- return refuse("over_cap", "the record of AI calls cannot be read, so today's spend "`<br>`+ return refuse(None, "the record of AI calls cannot be read, so today's spend "` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 264 | `- return refuse("over_cap", "the record of AI calls cannot be read, so today's spend "`<br>`- f"is unknown ({spent['error']}); nothing was sent")`<br>`+ return refuse("over_cap", None)` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 265 | `- return refuse("over_cap", "the record of AI calls cannot be read, so today's spend "`<br>`+ return refuse("the record of AI calls cannot be read, so today's spend "` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 266 | `- return refuse("over_cap", "the record of AI calls cannot be read, so today's spend "`<br>`- f"is unknown ({spent['error']}); nothing was sent")`<br>`+ return refuse("over_cap", )` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 267 | `- return refuse("over_cap", "the record of AI calls cannot be read, so today's spend "`<br>`+ return refuse("XXover_capXX", "the record of AI calls cannot be read, so today's spend "` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 268 | `- return refuse("over_cap", "the record of AI calls cannot be read, so today's spend "`<br>`+ return refuse("OVER_CAP", "the record of AI calls cannot be read, so today's spend "` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 269 | `- return refuse("over_cap", "the record of AI calls cannot be read, so today's spend "`<br>`+ return refuse("over_cap", "XXthe record of AI calls cannot be read, so today's spend XX"` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 270 | `- return refuse("over_cap", "the record of AI calls cannot be read, so today's spend "`<br>`+ return refuse("over_cap", "the record of ai calls cannot be read, so today's spend "` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 271 | `- return refuse("over_cap", "the record of AI calls cannot be read, so today's spend "`<br>`+ return refuse("over_cap", "THE RECORD OF AI CALLS CANNOT BE READ, SO TODAY'S SPEND "` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 272 | `- f"is unknown ({spent['error']}); nothing was sent")`<br>`+ f"is unknown ({spent['XXerrorXX']}); nothing was sent")` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 273 | `- f"is unknown ({spent['error']}); nothing was sent")`<br>`+ f"is unknown ({spent['ERROR']}); nothing was sent")` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 274 | `- if spent["usd"] + worst > cap["per_day"]:`<br>`+ if spent["usd"] - worst > cap["per_day"]:` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 275 | `- if spent["usd"] + worst > cap["per_day"]:`<br>`+ if spent["XXusdXX"] + worst > cap["per_day"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 276 | `- if spent["usd"] + worst > cap["per_day"]:`<br>`+ if spent["USD"] + worst > cap["per_day"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 277 | `- if spent["usd"] + worst > cap["per_day"]:`<br>`+ if spent["usd"] + worst >= cap["per_day"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_days_spend_reaching_the_cap_exactly_is_sent` |
| 278 | `- if spent["usd"] + worst > cap["per_day"]:`<br>`+ if spent["usd"] + worst > cap["XXper_dayXX"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 279 | `- if spent["usd"] + worst > cap["per_day"]:`<br>`+ if spent["usd"] + worst > cap["PER_DAY"]:` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 280 | `- return refuse("over_cap", f"today's spend ${spent['usd']:.4f} plus this call's worst "`<br>`+ return refuse(None, f"today's spend ${spent['usd']:.4f} plus this call's worst "` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 281 | `- return refuse("over_cap", f"today's spend ${spent['usd']:.4f} plus this call's worst "`<br>`- f"case ${worst:.4f} is over the day cap ${cap['per_day']:.4f}",`<br>`+ return refuse("over_cap", None,` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 282 | `- worst_usd=worst)`<br>`+ worst_usd=None)` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 283 | `- return refuse("over_cap", f"today's spend ${spent['usd']:.4f} plus this call's worst "`<br>`+ return refuse(f"today's spend ${spent['usd']:.4f} plus this call's worst "` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 284 | `- return refuse("over_cap", f"today's spend ${spent['usd']:.4f} plus this call's worst "`<br>`- f"case ${worst:.4f} is over the day cap ${cap['per_day']:.4f}",`<br>`- worst_usd=worst)`<br>`+ return refuse("over_cap", worst_usd=worst)` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 285 | `- worst_usd=worst)`<br>`+ )` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 286 | `- return refuse("over_cap", f"today's spend ${spent['usd']:.4f} plus this call's worst "`<br>`+ return refuse("XXover_capXX", f"today's spend ${spent['usd']:.4f} plus this call's worst "` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 287 | `- return refuse("over_cap", f"today's spend ${spent['usd']:.4f} plus this call's worst "`<br>`+ return refuse("OVER_CAP", f"today's spend ${spent['usd']:.4f} plus this call's worst "` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 288 | `- return refuse("over_cap", f"today's spend ${spent['usd']:.4f} plus this call's worst "`<br>`+ return refuse("over_cap", f"today's spend ${spent['XXusdXX']:.4f} plus this call's worst "` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 289 | `- return refuse("over_cap", f"today's spend ${spent['usd']:.4f} plus this call's worst "`<br>`+ return refuse("over_cap", f"today's spend ${spent['USD']:.4f} plus this call's worst "` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 290 | `- f"case ${worst:.4f} is over the day cap ${cap['per_day']:.4f}",`<br>`+ f"case ${worst:.4f} is over the day cap ${cap['XXper_dayXX']:.4f}",` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 291 | `- f"case ${worst:.4f} is over the day cap ${cap['per_day']:.4f}",`<br>`+ f"case ${worst:.4f} is over the day cap ${cap['PER_DAY']:.4f}",` | killed | `tests/test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 292 | `- reply = (send or anthropic_adapter.send)(body, key)`<br>`+ reply = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 293 | `- reply = (send or anthropic_adapter.send)(body, key)`<br>`+ reply = (send or anthropic_adapter.send)(None, key)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 294 | `- reply = (send or anthropic_adapter.send)(body, key)`<br>`+ reply = (send or anthropic_adapter.send)(body, None)` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 295 | `- reply = (send or anthropic_adapter.send)(body, key)`<br>`+ reply = (send or anthropic_adapter.send)(key)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 296 | `- reply = (send or anthropic_adapter.send)(body, key)`<br>`+ reply = (send or anthropic_adapter.send)(body, )` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 297 | `- reply = (send or anthropic_adapter.send)(body, key)`<br>`+ reply = (send and anthropic_adapter.send)(body, key)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 298 | `- return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers)`<br>`+ return refuse(None, str(exc), attempts=exc.attempts, ratelimit=exc.headers)` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 299 | `- return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers)`<br>`+ return refuse(exc.kind, None, attempts=exc.attempts, ratelimit=exc.headers)` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 300 | `- return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers)`<br>`+ return refuse(exc.kind, str(exc), attempts=None, ratelimit=exc.headers)` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 301 | `- return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers)`<br>`+ return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=None)` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 302 | `- return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers)`<br>`+ return refuse(str(exc), attempts=exc.attempts, ratelimit=exc.headers)` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 303 | `- return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers)`<br>`+ return refuse(exc.kind, attempts=exc.attempts, ratelimit=exc.headers)` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 304 | `- return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers)`<br>`+ return refuse(exc.kind, str(exc), ratelimit=exc.headers)` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 305 | `- return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers)`<br>`+ return refuse(exc.kind, str(exc), attempts=exc.attempts, )` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 306 | `- return refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers)`<br>`+ return refuse(exc.kind, str(None), attempts=exc.attempts, ratelimit=exc.headers)` | killed | `tests/test_ai_gateway_ask.py::test_a_provider_failure_is_refused_with_its_attempts_and_headers` |
| 307 | `- usage = reply.body.get("usage") or {}`<br>`+ usage = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 308 | `- usage = reply.body.get("usage") or {}`<br>`+ usage = reply.body.get("usage") and {}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 309 | `- usage = reply.body.get("usage") or {}`<br>`+ usage = reply.body.get(None) or {}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 310 | `- usage = reply.body.get("usage") or {}`<br>`+ usage = reply.body.get("XXusageXX") or {}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 311 | `- usage = reply.body.get("usage") or {}`<br>`+ usage = reply.body.get("USAGE") or {}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 312 | `- tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",`<br>`- "cache_read_input_tokens",`<br>`- "cache_creation_input_tokens")}`<br>`+ tokens = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 313 | `- tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",`<br>`+ tokens = {k: int(None) for k in ("input_tokens", "output_tokens",` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 314 | `- tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",`<br>`+ tokens = {k: int(usage.get(k) and 0) for k in ("input_tokens", "output_tokens",` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 315 | `- tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",`<br>`+ tokens = {k: int(usage.get(None) or 0) for k in ("input_tokens", "output_tokens",` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 316 | `- tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",`<br>`+ tokens = {k: int(usage.get(k) or 1) for k in ("input_tokens", "output_tokens",` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_with_no_usage_and_no_stop_reason_counts_nothing_and_says_none` |
| 317 | `- tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",`<br>`+ tokens = {k: int(usage.get(k) or 0) for k in ("XXinput_tokensXX", "output_tokens",` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 318 | `- tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",`<br>`+ tokens = {k: int(usage.get(k) or 0) for k in ("INPUT_TOKENS", "output_tokens",` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 319 | `- tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",`<br>`+ tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "XXoutput_tokensXX",` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 320 | `- tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",`<br>`+ tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "OUTPUT_TOKENS",` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 321 | `- "cache_read_input_tokens",`<br>`+ "XXcache_read_input_tokensXX",` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 322 | `- "cache_read_input_tokens",`<br>`+ "CACHE_READ_INPUT_TOKENS",` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 323 | `- "cache_creation_input_tokens")}`<br>`+ "XXcache_creation_input_tokensXX")}` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 324 | `- "cache_creation_input_tokens")}`<br>`+ "CACHE_CREATION_INPUT_TOKENS")}` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 325 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`- cache_write_tokens=tokens["cache_creation_input_tokens"],`<br>`- cache_read_tokens=tokens["cache_read_input_tokens"])`<br>`+ cost = None` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 326 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`+ cost = profiles.cost_usd(None, tokens["input_tokens"], tokens["output_tokens"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 327 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`+ cost = profiles.cost_usd(model, None, tokens["output_tokens"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 328 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`+ cost = profiles.cost_usd(model, tokens["input_tokens"], None,` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 329 | `- cache_write_tokens=tokens["cache_creation_input_tokens"],`<br>`+ cache_write_tokens=None,` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 330 | `- cache_read_tokens=tokens["cache_read_input_tokens"])`<br>`+ cache_read_tokens=None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 331 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`+ cost = profiles.cost_usd(tokens["input_tokens"], tokens["output_tokens"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 332 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`+ cost = profiles.cost_usd(model, tokens["output_tokens"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 333 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`- cache_write_tokens=tokens["cache_creation_input_tokens"],`<br>`+ cost = profiles.cost_usd(model, tokens["input_tokens"], cache_write_tokens=tokens["cache_creation_input_tokens"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 334 | `- cache_write_tokens=tokens["cache_creation_input_tokens"],` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 335 | `- cache_read_tokens=tokens["cache_read_input_tokens"])`<br>`+ )` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 336 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`+ cost = profiles.cost_usd(model, tokens["XXinput_tokensXX"], tokens["output_tokens"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 337 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`+ cost = profiles.cost_usd(model, tokens["INPUT_TOKENS"], tokens["output_tokens"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 338 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`+ cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["XXoutput_tokensXX"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 339 | `- cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],`<br>`+ cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["OUTPUT_TOKENS"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 340 | `- cache_write_tokens=tokens["cache_creation_input_tokens"],`<br>`+ cache_write_tokens=tokens["XXcache_creation_input_tokensXX"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 341 | `- cache_write_tokens=tokens["cache_creation_input_tokens"],`<br>`+ cache_write_tokens=tokens["CACHE_CREATION_INPUT_TOKENS"],` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 342 | `- cache_read_tokens=tokens["cache_read_input_tokens"])`<br>`+ cache_read_tokens=tokens["XXcache_read_input_tokensXX"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 343 | `- cache_read_tokens=tokens["cache_read_input_tokens"])`<br>`+ cache_read_tokens=tokens["CACHE_READ_INPUT_TOKENS"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 344 | `- charged = profiles.prices_for(model, tokens["input_tokens"]`<br>`- + tokens["cache_creation_input_tokens"]`<br>`- + tokens["cache_read_input_tokens"])`<br>`+ charged = None` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 345 | `- charged = profiles.prices_for(model, tokens["input_tokens"]`<br>`+ charged = profiles.prices_for(None, tokens["input_tokens"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 346 | `- charged = profiles.prices_for(model, tokens["input_tokens"]`<br>`- + tokens["cache_creation_input_tokens"]`<br>`- + tokens["cache_read_input_tokens"])`<br>`+ charged = profiles.prices_for(model, None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 347 | `- charged = profiles.prices_for(model, tokens["input_tokens"]`<br>`+ charged = profiles.prices_for(tokens["input_tokens"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 348 | `- charged = profiles.prices_for(model, tokens["input_tokens"]`<br>`- + tokens["cache_creation_input_tokens"]`<br>`- + tokens["cache_read_input_tokens"])`<br>`+ charged = profiles.prices_for(model, )` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 349 | `- + tokens["cache_creation_input_tokens"]`<br>`- + tokens["cache_read_input_tokens"])`<br>`+ + tokens["cache_creation_input_tokens"] - tokens["cache_read_input_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 350 | `- charged = profiles.prices_for(model, tokens["input_tokens"]`<br>`- + tokens["cache_creation_input_tokens"]`<br>`+ charged = profiles.prices_for(model, tokens["input_tokens"] - tokens["cache_creation_input_tokens"]` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 351 | `- charged = profiles.prices_for(model, tokens["input_tokens"]`<br>`+ charged = profiles.prices_for(model, tokens["XXinput_tokensXX"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 352 | `- charged = profiles.prices_for(model, tokens["input_tokens"]`<br>`+ charged = profiles.prices_for(model, tokens["INPUT_TOKENS"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 353 | `- + tokens["cache_creation_input_tokens"]`<br>`+ + tokens["XXcache_creation_input_tokensXX"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 354 | `- + tokens["cache_creation_input_tokens"]`<br>`+ + tokens["CACHE_CREATION_INPUT_TOKENS"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 355 | `- + tokens["cache_read_input_tokens"])`<br>`+ + tokens["XXcache_read_input_tokensXX"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 356 | `- + tokens["cache_read_input_tokens"])`<br>`+ + tokens["CACHE_READ_INPUT_TOKENS"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 357 | `- text = _text_of(reply.body)`<br>`+ text = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 358 | `- text = _text_of(reply.body)`<br>`+ text = _text_of(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 359 | `- sent = dict(row, cost_usd=cost, price=charged, tokens=tokens,`<br>`- latency_s=round(reply.latency_s, 3),`<br>`- attempts=reply.attempts, ratelimit=reply.headers,`<br>`- stop_reason=reply.body.get("stop_reason", ""),`<br>`- response=redact.redact_egress(text))`<br>`+ sent = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 360 | `- sent = dict(row, cost_usd=cost, price=charged, tokens=tokens,`<br>`+ sent = dict(None, cost_usd=cost, price=charged, tokens=tokens,` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 361 | `- sent = dict(row, cost_usd=cost, price=charged, tokens=tokens,`<br>`+ sent = dict(row, cost_usd=None, price=charged, tokens=tokens,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 362 | `- sent = dict(row, cost_usd=cost, price=charged, tokens=tokens,`<br>`+ sent = dict(row, cost_usd=cost, price=None, tokens=tokens,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 363 | `- sent = dict(row, cost_usd=cost, price=charged, tokens=tokens,`<br>`+ sent = dict(row, cost_usd=cost, price=charged, tokens=None,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 364 | `- latency_s=round(reply.latency_s, 3),`<br>`+ latency_s=None,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 365 | `- attempts=reply.attempts, ratelimit=reply.headers,`<br>`+ attempts=None, ratelimit=reply.headers,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 366 | `- attempts=reply.attempts, ratelimit=reply.headers,`<br>`+ attempts=reply.attempts, ratelimit=None,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 367 | `- stop_reason=reply.body.get("stop_reason", ""),`<br>`+ stop_reason=None,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 368 | `- response=redact.redact_egress(text))`<br>`+ response=None)` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 369 | `- sent = dict(row, cost_usd=cost, price=charged, tokens=tokens,`<br>`+ sent = dict(cost_usd=cost, price=charged, tokens=tokens,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 370 | `- sent = dict(row, cost_usd=cost, price=charged, tokens=tokens,`<br>`+ sent = dict(row, price=charged, tokens=tokens,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 371 | `- sent = dict(row, cost_usd=cost, price=charged, tokens=tokens,`<br>`+ sent = dict(row, cost_usd=cost, tokens=tokens,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 372 | `- sent = dict(row, cost_usd=cost, price=charged, tokens=tokens,`<br>`- latency_s=round(reply.latency_s, 3),`<br>`+ sent = dict(row, cost_usd=cost, price=charged, latency_s=round(reply.latency_s, 3),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 373 | `- latency_s=round(reply.latency_s, 3),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 374 | `- attempts=reply.attempts, ratelimit=reply.headers,`<br>`+ ratelimit=reply.headers,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 375 | `- attempts=reply.attempts, ratelimit=reply.headers,`<br>`- stop_reason=reply.body.get("stop_reason", ""),`<br>`+ attempts=reply.attempts, stop_reason=reply.body.get("stop_reason", ""),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 376 | `- stop_reason=reply.body.get("stop_reason", ""),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 377 | `- response=redact.redact_egress(text))`<br>`+ )` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 378 | `- latency_s=round(reply.latency_s, 3),`<br>`+ latency_s=round(None, 3),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 379 | `- latency_s=round(reply.latency_s, 3),`<br>`+ latency_s=round(reply.latency_s, None),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 380 | `- latency_s=round(reply.latency_s, 3),`<br>`+ latency_s=round(3),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 381 | `- latency_s=round(reply.latency_s, 3),`<br>`+ latency_s=round(reply.latency_s, ),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 382 | `- latency_s=round(reply.latency_s, 3),`<br>`+ latency_s=round(reply.latency_s, 4),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 383 | `- stop_reason=reply.body.get("stop_reason", ""),`<br>`+ stop_reason=reply.body.get(None, ""),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 384 | `- stop_reason=reply.body.get("stop_reason", ""),`<br>`+ stop_reason=reply.body.get("stop_reason", None),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_with_no_usage_and_no_stop_reason_counts_nothing_and_says_none` |
| 385 | `- stop_reason=reply.body.get("stop_reason", ""),`<br>`+ stop_reason=reply.body.get(""),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 386 | `- stop_reason=reply.body.get("stop_reason", ""),`<br>`+ stop_reason=reply.body.get("stop_reason", ),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_with_no_usage_and_no_stop_reason_counts_nothing_and_says_none` |
| 387 | `- stop_reason=reply.body.get("stop_reason", ""),`<br>`+ stop_reason=reply.body.get("XXstop_reasonXX", ""),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 388 | `- stop_reason=reply.body.get("stop_reason", ""),`<br>`+ stop_reason=reply.body.get("STOP_REASON", ""),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 389 | `- stop_reason=reply.body.get("stop_reason", ""),`<br>`+ stop_reason=reply.body.get("stop_reason", "XXXX"),` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_with_no_usage_and_no_stop_reason_counts_nothing_and_says_none` |
| 390 | `- response=redact.redact_egress(text))`<br>`+ response=redact.redact_egress(None))` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 391 | `- stop = reply.body.get("stop_reason")`<br>`+ stop = None` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 392 | `- stop = reply.body.get("stop_reason")`<br>`+ stop = reply.body.get(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 393 | `- stop = reply.body.get("stop_reason")`<br>`+ stop = reply.body.get("XXstop_reasonXX")` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 394 | `- stop = reply.body.get("stop_reason")`<br>`+ stop = reply.body.get("STOP_REASON")` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 395 | `- if stop == "refusal":`<br>`+ if stop != "refusal":` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 396 | `- if stop == "refusal":`<br>`+ if stop == "XXrefusalXX":` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 397 | `- if stop == "refusal":`<br>`+ if stop == "REFUSAL":` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 398 | `- details = reply.body.get("stop_details") or {}`<br>`+ details = None` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 399 | `- details = reply.body.get("stop_details") or {}`<br>`+ details = reply.body.get("stop_details") and {}` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 400 | `- details = reply.body.get("stop_details") or {}`<br>`+ details = reply.body.get(None) or {}` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 401 | `- details = reply.body.get("stop_details") or {}`<br>`+ details = reply.body.get("XXstop_detailsXX") or {}` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 402 | `- details = reply.body.get("stop_details") or {}`<br>`+ details = reply.body.get("STOP_DETAILS") or {}` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 403 | `- return _answered(sent, "refusal", "the model declined "`<br>`+ return _answered(None, "refusal", "the model declined "` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 404 | `- return _answered(sent, "refusal", "the model declined "`<br>`+ return _answered(sent, None, "the model declined "` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 405 | `- return _answered(sent, "refusal", "the model declined "`<br>`- f"(category {details.get('category') or 'none given'})")`<br>`+ return _answered(sent, "refusal", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 406 | `- return _answered(sent, "refusal", "the model declined "`<br>`+ return _answered("refusal", "the model declined "` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 407 | `- return _answered(sent, "refusal", "the model declined "`<br>`+ return _answered(sent, "the model declined "` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 408 | `- return _answered(sent, "refusal", "the model declined "`<br>`- f"(category {details.get('category') or 'none given'})")`<br>`+ return _answered(sent, "refusal", )` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 409 | `- return _answered(sent, "refusal", "the model declined "`<br>`+ return _answered(sent, "XXrefusalXX", "the model declined "` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 410 | `- return _answered(sent, "refusal", "the model declined "`<br>`+ return _answered(sent, "REFUSAL", "the model declined "` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 411 | `- return _answered(sent, "refusal", "the model declined "`<br>`+ return _answered(sent, "refusal", "XXthe model declined XX"` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 412 | `- return _answered(sent, "refusal", "the model declined "`<br>`+ return _answered(sent, "refusal", "THE MODEL DECLINED "` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 413 | `- f"(category {details.get('category') or 'none given'})")`<br>`+ f"(category {details.get('category') and 'none given'})")` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 414 | `- f"(category {details.get('category') or 'none given'})")`<br>`+ f"(category {details.get(None) or 'none given'})")` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 415 | `- f"(category {details.get('category') or 'none given'})")`<br>`+ f"(category {details.get('XXcategoryXX') or 'none given'})")` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 416 | `- f"(category {details.get('category') or 'none given'})")`<br>`+ f"(category {details.get('CATEGORY') or 'none given'})")` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 417 | `- f"(category {details.get('category') or 'none given'})")`<br>`+ f"(category {details.get('category') or 'XXnone givenXX'})")` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_with_no_category_says_none_given[extra0]` |
| 418 | `- f"(category {details.get('category') or 'none given'})")`<br>`+ f"(category {details.get('category') or 'NONE GIVEN'})")` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_with_no_category_says_none_given[extra0]` |
| 419 | `- if stop == "max_tokens":`<br>`+ if stop != "max_tokens":` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 420 | `- if stop == "max_tokens":`<br>`+ if stop == "XXmax_tokensXX":` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 421 | `- if stop == "max_tokens":`<br>`+ if stop == "MAX_TOKENS":` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 422 | `- return _answered(sent, "max_tokens", f"the answer ran past max_tokens ({max_tokens})")`<br>`+ return _answered(None, "max_tokens", f"the answer ran past max_tokens ({max_tokens})")` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 423 | `- return _answered(sent, "max_tokens", f"the answer ran past max_tokens ({max_tokens})")`<br>`+ return _answered(sent, None, f"the answer ran past max_tokens ({max_tokens})")` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 424 | `- return _answered(sent, "max_tokens", f"the answer ran past max_tokens ({max_tokens})")`<br>`+ return _answered(sent, "max_tokens", None)` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 425 | `- return _answered(sent, "max_tokens", f"the answer ran past max_tokens ({max_tokens})")`<br>`+ return _answered("max_tokens", f"the answer ran past max_tokens ({max_tokens})")` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 426 | `- return _answered(sent, "max_tokens", f"the answer ran past max_tokens ({max_tokens})")`<br>`+ return _answered(sent, f"the answer ran past max_tokens ({max_tokens})")` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 427 | `- return _answered(sent, "max_tokens", f"the answer ran past max_tokens ({max_tokens})")`<br>`+ return _answered(sent, "max_tokens", )` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 428 | `- return _answered(sent, "max_tokens", f"the answer ran past max_tokens ({max_tokens})")`<br>`+ return _answered(sent, "XXmax_tokensXX", f"the answer ran past max_tokens ({max_tokens})")` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 429 | `- return _answered(sent, "max_tokens", f"the answer ran past max_tokens ({max_tokens})")`<br>`+ return _answered(sent, "MAX_TOKENS", f"the answer ran past max_tokens ({max_tokens})")` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_past_max_tokens_names_the_bound` |
| 430 | `- output = schema_model.model_validate_json(text)`<br>`+ output = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 431 | `- output = schema_model.model_validate_json(text)`<br>`+ output = schema_model.model_validate_json(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 432 | `- first = exc.errors()[0]`<br>`+ first = None` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 433 | `- first = exc.errors()[0]`<br>`+ first = exc.errors()[1]` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 434 | `- where = ".".join(str(p) for p in first["loc"]) or "the answer"`<br>`+ where = None` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 435 | `- where = ".".join(str(p) for p in first["loc"]) or "the answer"`<br>`+ where = ".".join(str(p) for p in first["loc"]) and "the answer"` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 436 | `- where = ".".join(str(p) for p in first["loc"]) or "the answer"`<br>`+ where = ".".join(None) or "the answer"` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 437 | `- where = ".".join(str(p) for p in first["loc"]) or "the answer"`<br>`+ where = "XX.XX".join(str(p) for p in first["loc"]) or "the answer"` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 438 | `- where = ".".join(str(p) for p in first["loc"]) or "the answer"`<br>`+ where = ".".join(str(None) for p in first["loc"]) or "the answer"` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 439 | `- where = ".".join(str(p) for p in first["loc"]) or "the answer"`<br>`+ where = ".".join(str(p) for p in first["XXlocXX"]) or "the answer"` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 440 | `- where = ".".join(str(p) for p in first["loc"]) or "the answer"`<br>`+ where = ".".join(str(p) for p in first["LOC"]) or "the answer"` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 441 | `- where = ".".join(str(p) for p in first["loc"]) or "the answer"`<br>`+ where = ".".join(str(p) for p in first["loc"]) or "XXthe answerXX"` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_that_is_not_json_is_the_answer_at_fault` |
| 442 | `- where = ".".join(str(p) for p in first["loc"]) or "the answer"`<br>`+ where = ".".join(str(p) for p in first["loc"]) or "THE ANSWER"` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_that_is_not_json_is_the_answer_at_fault` |
| 443 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`+ return _answered(None, "schema", f"the answer is not {row['schema']}: {where}: "` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 444 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`+ return _answered(sent, None, f"the answer is not {row['schema']}: {where}: "` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_not_the_schema_names_where_and_why` |
| 445 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`- f"{first['msg']}")`<br>`+ return _answered(sent, "schema", None)` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 446 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`+ return _answered("schema", f"the answer is not {row['schema']}: {where}: "` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 447 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`+ return _answered(sent, f"the answer is not {row['schema']}: {where}: "` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 448 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`- f"{first['msg']}")`<br>`+ return _answered(sent, "schema", )` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 449 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`+ return _answered(sent, "XXschemaXX", f"the answer is not {row['schema']}: {where}: "` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_not_the_schema_names_where_and_why` |
| 450 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`+ return _answered(sent, "SCHEMA", f"the answer is not {row['schema']}: {where}: "` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_not_the_schema_names_where_and_why` |
| 451 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`+ return _answered(sent, "schema", f"the answer is not {row['XXschemaXX']}: {where}: "` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 452 | `- return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "`<br>`+ return _answered(sent, "schema", f"the answer is not {row['SCHEMA']}: {where}: "` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 453 | `- f"{first['msg']}")`<br>`+ f"{first['XXmsgXX']}")` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 454 | `- f"{first['msg']}")`<br>`+ f"{first['MSG']}")` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_wrong_deep_inside_names_its_path` |
| 455 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 456 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 457 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(None, verdict="ok", output=output.model_dump(mode="json")))` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 458 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(sent, verdict=None, output=output.model_dump(mode="json")))` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 459 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(sent, verdict="ok", output=None))` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 460 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(verdict="ok", output=output.model_dump(mode="json")))` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 461 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(sent, output=output.model_dump(mode="json")))` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 462 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(sent, verdict="ok", ))` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 463 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(sent, verdict="XXokXX", output=output.model_dump(mode="json")))` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 464 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(sent, verdict="OK", output=output.model_dump(mode="json")))` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 465 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode=None)))` | killed | `tests/test_ai_gateway_ask.py::test_the_output_is_recorded_as_json_writes_it` |
| 466 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="XXjsonXX")))` | killed | `tests/test_ai_gateway_ask.py::test_the_output_is_recorded_as_json_writes_it` |
| 467 | `- out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))`<br>`+ out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="JSON")))` | killed | `tests/test_ai_gateway_ask.py::test_the_output_is_recorded_as_json_writes_it` |
| 468 | `- return {"ok": True, "output": output, "call_id": call_id, "cost_usd": cost,`<br>`+ return {"XXokXX": True, "output": output, "call_id": call_id, "cost_usd": cost,` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 469 | `- return {"ok": True, "output": output, "call_id": call_id, "cost_usd": cost,`<br>`+ return {"OK": True, "output": output, "call_id": call_id, "cost_usd": cost,` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 470 | `- return {"ok": True, "output": output, "call_id": call_id, "cost_usd": cost,`<br>`+ return {"ok": False, "output": output, "call_id": call_id, "cost_usd": cost,` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 471 | `- return {"ok": True, "output": output, "call_id": call_id, "cost_usd": cost,`<br>`+ return {"ok": True, "XXoutputXX": output, "call_id": call_id, "cost_usd": cost,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 472 | `- return {"ok": True, "output": output, "call_id": call_id, "cost_usd": cost,`<br>`+ return {"ok": True, "OUTPUT": output, "call_id": call_id, "cost_usd": cost,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 473 | `- return {"ok": True, "output": output, "call_id": call_id, "cost_usd": cost,`<br>`+ return {"ok": True, "output": output, "XXcall_idXX": call_id, "cost_usd": cost,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 474 | `- return {"ok": True, "output": output, "call_id": call_id, "cost_usd": cost,`<br>`+ return {"ok": True, "output": output, "CALL_ID": call_id, "cost_usd": cost,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 475 | `- return {"ok": True, "output": output, "call_id": call_id, "cost_usd": cost,`<br>`+ return {"ok": True, "output": output, "call_id": call_id, "XXcost_usdXX": cost,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 476 | `- return {"ok": True, "output": output, "call_id": call_id, "cost_usd": cost,`<br>`+ return {"ok": True, "output": output, "call_id": call_id, "COST_USD": cost,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 477 | `- "recorded": out.get("recorded", False)}`<br>`+ "XXrecordedXX": out.get("recorded", False)}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 478 | `- "recorded": out.get("recorded", False)}`<br>`+ "RECORDED": out.get("recorded", False)}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 479 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get(None, False)}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 480 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("recorded", None)}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_whose_record_says_nothing_is_not_recorded` |
| 481 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get(False)}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 482 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("recorded", )}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_whose_record_says_nothing_is_not_recorded` |
| 483 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("XXrecordedXX", False)}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 484 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("RECORDED", False)}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 485 | `- "recorded": out.get("recorded", False)}`<br>`+ "recorded": out.get("recorded", True)}` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_whose_record_says_nothing_is_not_recorded` |

### `modules.ai.profiles.profile`

- Baseline: the tests passed on the committed file (3.6 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words`.
- Mutants: 4, killed 4, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- raise KeyError(f"no model profile for {model!r}; known: {', '.join(sorted(MODELS))}"`<br>`+ raise KeyError(None` | killed | `tests/test_ai_gateway.py::test_a_long_prompt_is_priced_at_the_long_rate` |
| 2 | `- raise KeyError(f"no model profile for {model!r}; known: {', '.join(sorted(MODELS))}"`<br>`+ raise KeyError(f"no model profile for {model!r}; known: {', '.join(None)}"` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |
| 3 | `- raise KeyError(f"no model profile for {model!r}; known: {', '.join(sorted(MODELS))}"`<br>`+ raise KeyError(f"no model profile for {model!r}; known: {'XX, XX'.join(sorted(MODELS))}"` | killed | `tests/test_ai_profiles.py::test_a_model_with_no_profile_is_refused_naming_every_known_model` |
| 4 | `- raise KeyError(f"no model profile for {model!r}; known: {', '.join(sorted(MODELS))}"`<br>`+ raise KeyError(f"no model profile for {model!r}; known: {', '.join(sorted(None))}"` | killed | `tests/test_ai_gateway_ask.py::test_a_pinned_model_with_no_profile_is_refused_in_the_profiles_words` |

### `modules.ai.profiles.task`

- Baseline: the tests passed on the committed file (3.9 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent`.
- Mutants: 4, killed 4, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- raise KeyError(f"no task {name!r}; known: {', '.join(sorted(TASKS))}") from None`<br>`+ raise KeyError(None) from None` | killed | `tests/test_ai_profiles.py::test_a_task_no_pin_names_is_refused_naming_every_known_task` |
| 2 | `- raise KeyError(f"no task {name!r}; known: {', '.join(sorted(TASKS))}") from None`<br>`+ raise KeyError(f"no task {name!r}; known: {', '.join(None)}") from None` | killed | `tests/test_ai_profiles.py::test_a_task_no_pin_names_is_refused_naming_every_known_task` |
| 3 | `- raise KeyError(f"no task {name!r}; known: {', '.join(sorted(TASKS))}") from None`<br>`+ raise KeyError(f"no task {name!r}; known: {'XX, XX'.join(sorted(TASKS))}") from None` | killed | `tests/test_ai_profiles.py::test_a_task_no_pin_names_is_refused_naming_every_known_task` |
| 4 | `- raise KeyError(f"no task {name!r}; known: {', '.join(sorted(TASKS))}") from None`<br>`+ raise KeyError(f"no task {name!r}; known: {', '.join(sorted(None))}") from None` | killed | `tests/test_ai_profiles.py::test_a_task_no_pin_names_is_refused_naming_every_known_task` |

### `modules.ai.profiles.prices_for`

- Baseline: the tests passed on the committed file (3.6 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent`.
- Mutants: 33, killed 33, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- p = profile(model)`<br>`+ p = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 2 | `- p = profile(model)`<br>`+ p = profile(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 3 | `- long_at = p.get("long_prompt_tokens")`<br>`+ long_at = None` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 4 | `- long_at = p.get("long_prompt_tokens")`<br>`+ long_at = p.get(None)` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 5 | `- long_at = p.get("long_prompt_tokens")`<br>`+ long_at = p.get("XXlong_prompt_tokensXX")` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 6 | `- long_at = p.get("long_prompt_tokens")`<br>`+ long_at = p.get("LONG_PROMPT_TOKENS")` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 7 | `- tier = "long" if long_at and prompt_tokens > long_at else "base"`<br>`+ tier = None` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 8 | `- tier = "long" if long_at and prompt_tokens > long_at else "base"`<br>`+ tier = "long" if (long_at and prompt_tokens > long_at) and False else "base"` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 9 | `- tier = "long" if long_at and prompt_tokens > long_at else "base"`<br>`+ tier = "long" if (long_at and prompt_tokens > long_at) or True else "base"` | killed | `tests/test_ai_gateway.py::test_each_row_records_the_cache_and_is_priced_by_it` |
| 10 | `- tier = "long" if long_at and prompt_tokens > long_at else "base"`<br>`+ tier = "XXlongXX" if long_at and prompt_tokens > long_at else "base"` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 11 | `- tier = "long" if long_at and prompt_tokens > long_at else "base"`<br>`+ tier = "LONG" if long_at and prompt_tokens > long_at else "base"` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 12 | `- tier = "long" if long_at and prompt_tokens > long_at else "base"`<br>`+ tier = "long" if long_at or prompt_tokens > long_at else "base"` | killed | `tests/test_ai_gateway.py::test_each_row_records_the_cache_and_is_priced_by_it` |
| 13 | `- tier = "long" if long_at and prompt_tokens > long_at else "base"`<br>`+ tier = "long" if long_at and prompt_tokens >= long_at else "base"` | killed | `tests/test_ai_gateway.py::test_a_cache_write_and_read_are_priced_at_their_own_rates` |
| 14 | `- tier = "long" if long_at and prompt_tokens > long_at else "base"`<br>`+ tier = "long" if long_at and prompt_tokens > long_at else "XXbaseXX"` | killed | `tests/test_ai_gateway.py::test_the_call_is_the_pinned_model_and_its_row_the_prices_it_was_charged` |
| 15 | `- tier = "long" if long_at and prompt_tokens > long_at else "base"`<br>`+ tier = "long" if long_at and prompt_tokens > long_at else "BASE"` | killed | `tests/test_ai_gateway.py::test_the_call_is_the_pinned_model_and_its_row_the_prices_it_was_charged` |
| 16 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 17 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = p["long_price"] if (tier == "long") and False else p["price"]` | killed | `tests/test_ai_gateway.py::test_a_cache_write_and_read_are_priced_at_their_own_rates` |
| 18 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = p["long_price"] if (tier == "long") or True else p["price"]` | killed | `tests/test_ai_gateway.py::test_each_row_records_the_cache_and_is_priced_by_it` |
| 19 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = p["XXlong_priceXX"] if tier == "long" else p["price"]` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 20 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = p["LONG_PRICE"] if tier == "long" else p["price"]` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 21 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = p["long_price"] if tier != "long" else p["price"]` | killed | `tests/test_ai_gateway.py::test_each_row_records_the_cache_and_is_priced_by_it` |
| 22 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = p["long_price"] if tier == "XXlongXX" else p["price"]` | killed | `tests/test_ai_gateway.py::test_a_cache_write_and_read_are_priced_at_their_own_rates` |
| 23 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = p["long_price"] if tier == "LONG" else p["price"]` | killed | `tests/test_ai_gateway.py::test_a_cache_write_and_read_are_priced_at_their_own_rates` |
| 24 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = p["long_price"] if tier == "long" else p["XXpriceXX"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 25 | `- rates = p["long_price"] if tier == "long" else p["price"]`<br>`+ rates = p["long_price"] if tier == "long" else p["PRICE"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 26 | `- return dict(rates, tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)`<br>`+ return dict(None, tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 27 | `- return dict(rates, tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)`<br>`+ return dict(rates, tier=None, as_of=PRICES_AS_OF, source=PRICES_SOURCE)` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 28 | `- return dict(rates, tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)`<br>`+ return dict(rates, tier=tier, as_of=None, source=PRICES_SOURCE)` | killed | `tests/test_ai_gateway.py::test_the_call_is_the_pinned_model_and_its_row_the_prices_it_was_charged` |
| 29 | `- return dict(rates, tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)`<br>`+ return dict(rates, tier=tier, as_of=PRICES_AS_OF, source=None)` | killed | `tests/test_ai_gateway.py::test_the_call_is_the_pinned_model_and_its_row_the_prices_it_was_charged` |
| 30 | `- return dict(rates, tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)`<br>`+ return dict(tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 31 | `- return dict(rates, tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)`<br>`+ return dict(rates, as_of=PRICES_AS_OF, source=PRICES_SOURCE)` | killed | `tests/test_ai_gateway_ask.py::test_the_prices_charged_are_the_tier_of_every_prompt_token_counted` |
| 32 | `- return dict(rates, tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)`<br>`+ return dict(rates, tier=tier, source=PRICES_SOURCE)` | killed | `tests/test_ai_gateway.py::test_the_call_is_the_pinned_model_and_its_row_the_prices_it_was_charged` |
| 33 | `- return dict(rates, tier=tier, as_of=PRICES_AS_OF, source=PRICES_SOURCE)`<br>`+ return dict(rates, tier=tier, as_of=PRICES_AS_OF, )` | killed | `tests/test_ai_gateway.py::test_the_call_is_the_pinned_model_and_its_row_the_prices_it_was_charged` |

### `modules.ai.profiles.cost_usd`

- Baseline: the tests passed on the committed file (3.4 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent`.
- Mutants: 26, killed 26, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- cache_write_tokens: int = 0, cache_read_tokens: int = 0) -> float:`<br>`+ cache_write_tokens: int = 1, cache_read_tokens: int = 0) -> float:` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 2 | `- cache_write_tokens: int = 0, cache_read_tokens: int = 0) -> float:`<br>`+ cache_write_tokens: int = 0, cache_read_tokens: int = 1) -> float:` | killed | `tests/test_ai_gateway_ask.py::test_a_refusal_is_said_with_its_category` |
| 3 | `- rates = prices_for(model, input_tokens + cache_write_tokens + cache_read_tokens)`<br>`+ rates = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 4 | `- rates = prices_for(model, input_tokens + cache_write_tokens + cache_read_tokens)`<br>`+ rates = prices_for(None, input_tokens + cache_write_tokens + cache_read_tokens)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 5 | `- rates = prices_for(model, input_tokens + cache_write_tokens + cache_read_tokens)`<br>`+ rates = prices_for(model, None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 6 | `- rates = prices_for(model, input_tokens + cache_write_tokens + cache_read_tokens)`<br>`+ rates = prices_for(input_tokens + cache_write_tokens + cache_read_tokens)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 7 | `- rates = prices_for(model, input_tokens + cache_write_tokens + cache_read_tokens)`<br>`+ rates = prices_for(model, )` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 8 | `- rates = prices_for(model, input_tokens + cache_write_tokens + cache_read_tokens)`<br>`+ rates = prices_for(model, input_tokens + cache_write_tokens - cache_read_tokens)` | killed | `tests/test_ai_gateway.py::test_a_cache_write_and_read_are_priced_at_their_own_rates` |
| 9 | `- rates = prices_for(model, input_tokens + cache_write_tokens + cache_read_tokens)`<br>`+ rates = prices_for(model, input_tokens - cache_write_tokens + cache_read_tokens)` | killed | `tests/test_ai_profiles.py::test_the_long_tier_counts_cache_writes_into_the_prompt` |
| 10 | `- + output_tokens * rates["output"]) / 1_000_000`<br>`+ + output_tokens * rates["output"]) * 1_000_000` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 11 | `- + cache_read_tokens * rates["cache_read"]`<br>`- + output_tokens * rates["output"]) / 1_000_000`<br>`+ + cache_read_tokens * rates["cache_read"] - output_tokens * rates["output"]) / 1_000_000` | killed | `tests/test_ai_gateway.py::test_each_row_records_the_cache_and_is_priced_by_it` |
| 12 | `- return (input_tokens * rates["input"] + cache_write_tokens * rates["cache_write"]`<br>`- + cache_read_tokens * rates["cache_read"]`<br>`+ return (input_tokens * rates["input"] + cache_write_tokens * rates["cache_write"] - cache_read_tokens * rates["cache_read"]` | killed | `tests/test_ai_gateway.py::test_each_row_records_the_cache_and_is_priced_by_it` |
| 13 | `- return (input_tokens * rates["input"] + cache_write_tokens * rates["cache_write"]`<br>`+ return (input_tokens * rates["input"] - cache_write_tokens * rates["cache_write"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 14 | `- return (input_tokens * rates["input"] + cache_write_tokens * rates["cache_write"]`<br>`+ return (input_tokens / rates["input"] + cache_write_tokens * rates["cache_write"]` | killed | `tests/test_ai_gateway.py::test_each_row_records_the_cache_and_is_priced_by_it` |
| 15 | `- return (input_tokens * rates["input"] + cache_write_tokens * rates["cache_write"]`<br>`+ return (input_tokens * rates["XXinputXX"] + cache_write_tokens * rates["cache_write"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 16 | `- return (input_tokens * rates["input"] + cache_write_tokens * rates["cache_write"]`<br>`+ return (input_tokens * rates["INPUT"] + cache_write_tokens * rates["cache_write"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 17 | `- return (input_tokens * rates["input"] + cache_write_tokens * rates["cache_write"]`<br>`+ return (input_tokens * rates["input"] + cache_write_tokens / rates["cache_write"]` | killed | `tests/test_ai_gateway.py::test_a_cache_write_and_read_are_priced_at_their_own_rates` |
| 18 | `- return (input_tokens * rates["input"] + cache_write_tokens * rates["cache_write"]`<br>`+ return (input_tokens * rates["input"] + cache_write_tokens * rates["XXcache_writeXX"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 19 | `- return (input_tokens * rates["input"] + cache_write_tokens * rates["cache_write"]`<br>`+ return (input_tokens * rates["input"] + cache_write_tokens * rates["CACHE_WRITE"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 20 | `- + cache_read_tokens * rates["cache_read"]`<br>`+ + cache_read_tokens / rates["cache_read"]` | killed | `tests/test_ai_gateway.py::test_each_row_records_the_cache_and_is_priced_by_it` |
| 21 | `- + cache_read_tokens * rates["cache_read"]`<br>`+ + cache_read_tokens * rates["XXcache_readXX"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 22 | `- + cache_read_tokens * rates["cache_read"]`<br>`+ + cache_read_tokens * rates["CACHE_READ"]` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 23 | `- + output_tokens * rates["output"]) / 1_000_000`<br>`+ + output_tokens / rates["output"]) / 1_000_000` | killed | `tests/test_ai_gateway.py::test_each_row_records_the_cache_and_is_priced_by_it` |
| 24 | `- + output_tokens * rates["output"]) / 1_000_000`<br>`+ + output_tokens * rates["XXoutputXX"]) / 1_000_000` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 25 | `- + output_tokens * rates["output"]) / 1_000_000`<br>`+ + output_tokens * rates["OUTPUT"]) / 1_000_000` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 26 | `- + output_tokens * rates["output"]) / 1_000_000`<br>`+ + output_tokens * rates["output"]) / 1000001` | killed | `tests/test_ai_profiles.py::test_a_cost_is_its_rates_per_million_exactly` |

### `modules.ai.profiles.cap_per_call`

- Baseline: the tests passed on the committed file (3.5 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent`.
- Mutants: 17, killed 17, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- t = task(name)`<br>`+ t = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 2 | `- t = task(name)`<br>`+ t = task(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 3 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(None, 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 4 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], None, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 5 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], 0, None, cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 6 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 7 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 8 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 9 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], 0, cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 10 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], 0, t["max_tokens"], )` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 11 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["XXmodelXX"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 12 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["MODEL"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 13 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], 1, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway.py::test_each_task_s_cap_is_its_pinned_model_s_worst_case_at_its_bounds` |
| 14 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], 0, t["XXmax_tokensXX"], cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 15 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], 0, t["MAX_TOKENS"], cache_write_tokens=t["max_prompt_tokens"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 16 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["XXmax_prompt_tokensXX"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 17 | `- return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["max_prompt_tokens"])`<br>`+ return cost_usd(t["model"], 0, t["max_tokens"], cache_write_tokens=t["MAX_PROMPT_TOKENS"])` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |

### `modules.ai.profiles.cases_off_pin`

- Baseline: the tests passed on the committed file (3.6 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model`.
- Mutants: 51, killed 51, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- out = []`<br>`+ out = None` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 2 | `- if not os.path.isdir(root):`<br>`+ if os.path.isdir(root):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 3 | `- if not os.path.isdir(root):`<br>`+ if not os.path.isdir(None):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 4 | `- for name in sorted(os.listdir(root)):`<br>`+ for name in sorted(None):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 5 | `- for name in sorted(os.listdir(root)):`<br>`+ for name in sorted(os.listdir(None)):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 6 | `- folder = os.path.join(root, name)`<br>`+ folder = None` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 7 | `- folder = os.path.join(root, name)`<br>`+ folder = os.path.join(None, name)` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 8 | `- folder = os.path.join(root, name)`<br>`+ folder = os.path.join(root, None)` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 9 | `- folder = os.path.join(root, name)`<br>`+ folder = os.path.join(name)` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 10 | `- folder = os.path.join(root, name)`<br>`+ folder = os.path.join(root, )` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 11 | `- if not os.path.isdir(folder):`<br>`+ if os.path.isdir(folder):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 12 | `- if not os.path.isdir(folder):`<br>`+ if not os.path.isdir(None):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 13 | `- continue`<br>`+ break` | killed | `tests/test_ai_profiles.py::test_a_file_beside_the_task_folders_is_passed_over_and_the_folders_still_read` |
| 14 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = None` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 15 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = (TASKS.get(name) or {}).get(None, "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 16 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = (TASKS.get(name) or {}).get("model", None)` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 17 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = (TASKS.get(name) or {}).get("")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 18 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = (TASKS.get(name) or {}).get("model", )` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 19 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = (TASKS.get(name) and {}).get("model", "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 20 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = (TASKS.get(None) or {}).get("model", "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 21 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = (TASKS.get(name) or {}).get("XXmodelXX", "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 22 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = (TASKS.get(name) or {}).get("MODEL", "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 23 | `- pinned = (TASKS.get(name) or {}).get("model", "")`<br>`+ pinned = (TASKS.get(name) or {}).get("model", "XXXX")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 24 | `- for case in sorted(f for f in os.listdir(folder) if f.endswith(".json")):`<br>`+ for case in sorted(None):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 25 | `- for case in sorted(f for f in os.listdir(folder) if f.endswith(".json")):`<br>`+ for case in sorted(f for f in os.listdir(None) if f.endswith(".json")):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 26 | `- for case in sorted(f for f in os.listdir(folder) if f.endswith(".json")):`<br>`+ for case in sorted(f for f in os.listdir(folder) if f.endswith(None)):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 27 | `- for case in sorted(f for f in os.listdir(folder) if f.endswith(".json")):`<br>`+ for case in sorted(f for f in os.listdir(folder) if f.endswith("XX.jsonXX")):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 28 | `- for case in sorted(f for f in os.listdir(folder) if f.endswith(".json")):`<br>`+ for case in sorted(f for f in os.listdir(folder) if f.endswith(".JSON")):` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 29 | `- path = os.path.join(folder, case)`<br>`+ path = None` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 30 | `- path = os.path.join(folder, case)`<br>`+ path = os.path.join(None, case)` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 31 | `- path = os.path.join(folder, case)`<br>`+ path = os.path.join(folder, None)` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 32 | `- path = os.path.join(folder, case)`<br>`+ path = os.path.join(case)` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 33 | `- path = os.path.join(folder, case)`<br>`+ path = os.path.join(folder, )` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 34 | `- with open(path, "rb") as fh:`<br>`+ with open(None, "rb") as fh:` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 35 | `- with open(path, "rb") as fh:`<br>`+ with open(path, None) as fh:` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 36 | `- with open(path, "rb") as fh:`<br>`+ with open("rb") as fh:` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 37 | `- with open(path, "rb") as fh:`<br>`+ with open(path, ) as fh:` | killed | `tests/test_ai_profiles.py::test_a_case_saved_with_a_byte_order_mark_is_read` |
| 38 | `- with open(path, "rb") as fh:`<br>`+ with open(path, "XXrbXX") as fh:` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 39 | `- with open(path, "rb") as fh:`<br>`+ with open(path, "RB") as fh:` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 40 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = None` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 41 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = (json.load(fh) or {}).get(None, "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 42 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = (json.load(fh) or {}).get("model", None)` | killed | `tests/test_ai_profiles.py::test_a_case_naming_no_model_is_off_its_pin_with_no_model` |
| 43 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = (json.load(fh) or {}).get("")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 44 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = (json.load(fh) or {}).get("model", )` | killed | `tests/test_ai_profiles.py::test_a_case_naming_no_model_is_off_its_pin_with_no_model` |
| 45 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = (json.load(fh) and {}).get("model", "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 46 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = (json.load(None) or {}).get("model", "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 47 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = (json.load(fh) or {}).get("XXmodelXX", "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 48 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = (json.load(fh) or {}).get("MODEL", "")` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 49 | `- recorded = (json.load(fh) or {}).get("model", "")`<br>`+ recorded = (json.load(fh) or {}).get("model", "XXXX")` | killed | `tests/test_ai_profiles.py::test_a_case_naming_no_model_is_off_its_pin_with_no_model` |
| 50 | `- if recorded != pinned:`<br>`+ if recorded == pinned:` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |
| 51 | `- out.append((path, recorded, pinned))`<br>`+ out.append(None)` | killed | `tests/test_ai_gateway.py::test_every_recorded_case_was_recorded_on_its_task_s_pinned_model` |

### `modules.ai.profiles.prices_age_days`

- Baseline: the tests passed on the committed file (3.8 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale`.
- Mutants: 7, killed 7, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- day = (datetime.date.fromisoformat(today) if today`<br>`- else datetime.datetime.now(datetime.timezone.utc).date())`<br>`+ day = None` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 2 | `- day = (datetime.date.fromisoformat(today) if today`<br>`+ day = (datetime.date.fromisoformat(today) if (today) and False` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 3 | `- day = (datetime.date.fromisoformat(today) if today`<br>`+ day = (datetime.date.fromisoformat(today) if (today) or True` | killed | `tests/test_ai_profiles.py::test_the_prices_age_is_counted_by_the_utc_day` |
| 4 | `- day = (datetime.date.fromisoformat(today) if today`<br>`+ day = (datetime.date.fromisoformat(None) if today` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 5 | `- else datetime.datetime.now(datetime.timezone.utc).date())`<br>`+ else datetime.datetime.now(None).date())` | killed | `tests/test_ai_profiles.py::test_the_prices_age_is_counted_by_the_utc_day` |
| 6 | `- return (day - datetime.date.fromisoformat(PRICES_AS_OF)).days`<br>`+ return (day + datetime.date.fromisoformat(PRICES_AS_OF)).days` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 7 | `- return (day - datetime.date.fromisoformat(PRICES_AS_OF)).days`<br>`+ return (day - datetime.date.fromisoformat(None)).days` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |

### `modules.ai.profiles.table`

- Baseline: the tests passed on the committed file (3.6 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale`.
- Mutants: 57, killed 57, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- rows = []`<br>`+ rows = None` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 2 | `- for name in sorted(TASKS):`<br>`+ for name in sorted(None):` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 3 | `- t = TASKS[name]`<br>`+ t = None` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 4 | `- p = profile(t["model"])`<br>`+ p = None` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 5 | `- p = profile(t["model"])`<br>`+ p = profile(None)` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 6 | `- p = profile(t["model"])`<br>`+ p = profile(t["XXmodelXX"])` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 7 | `- p = profile(t["model"])`<br>`+ p = profile(t["MODEL"])` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 8 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`- "model_words": p["words"], "price": p["price"],`<br>`- "long_prompt_tokens": p.get("long_prompt_tokens"),`<br>`- "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],`<br>`- "cap_usd": cap_per_call(name)})`<br>`+ rows.append(None)` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 9 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"XXtaskXX": name, "words": t["words"], "model": t["model"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 10 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"TASK": name, "words": t["words"], "model": t["model"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 11 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"task": name, "XXwordsXX": t["words"], "model": t["model"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 12 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"task": name, "WORDS": t["words"], "model": t["model"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 13 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"task": name, "words": t["XXwordsXX"], "model": t["model"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 14 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"task": name, "words": t["WORDS"], "model": t["model"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 15 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"task": name, "words": t["words"], "XXmodelXX": t["model"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 16 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"task": name, "words": t["words"], "MODEL": t["model"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 17 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"task": name, "words": t["words"], "model": t["XXmodelXX"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 18 | `- rows.append({"task": name, "words": t["words"], "model": t["model"],`<br>`+ rows.append({"task": name, "words": t["words"], "model": t["MODEL"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 19 | `- "model_words": p["words"], "price": p["price"],`<br>`+ "XXmodel_wordsXX": p["words"], "price": p["price"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 20 | `- "model_words": p["words"], "price": p["price"],`<br>`+ "MODEL_WORDS": p["words"], "price": p["price"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 21 | `- "model_words": p["words"], "price": p["price"],`<br>`+ "model_words": p["XXwordsXX"], "price": p["price"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 22 | `- "model_words": p["words"], "price": p["price"],`<br>`+ "model_words": p["WORDS"], "price": p["price"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 23 | `- "model_words": p["words"], "price": p["price"],`<br>`+ "model_words": p["words"], "XXpriceXX": p["price"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 24 | `- "model_words": p["words"], "price": p["price"],`<br>`+ "model_words": p["words"], "PRICE": p["price"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 25 | `- "model_words": p["words"], "price": p["price"],`<br>`+ "model_words": p["words"], "price": p["XXpriceXX"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 26 | `- "model_words": p["words"], "price": p["price"],`<br>`+ "model_words": p["words"], "price": p["PRICE"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 27 | `- "long_prompt_tokens": p.get("long_prompt_tokens"),`<br>`+ "XXlong_prompt_tokensXX": p.get("long_prompt_tokens"),` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 28 | `- "long_prompt_tokens": p.get("long_prompt_tokens"),`<br>`+ "LONG_PROMPT_TOKENS": p.get("long_prompt_tokens"),` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 29 | `- "long_prompt_tokens": p.get("long_prompt_tokens"),`<br>`+ "long_prompt_tokens": p.get(None),` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 30 | `- "long_prompt_tokens": p.get("long_prompt_tokens"),`<br>`+ "long_prompt_tokens": p.get("XXlong_prompt_tokensXX"),` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 31 | `- "long_prompt_tokens": p.get("long_prompt_tokens"),`<br>`+ "long_prompt_tokens": p.get("LONG_PROMPT_TOKENS"),` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 32 | `- "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],`<br>`+ "XXmax_prompt_tokensXX": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 33 | `- "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],`<br>`+ "MAX_PROMPT_TOKENS": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 34 | `- "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],`<br>`+ "max_prompt_tokens": t["XXmax_prompt_tokensXX"], "max_tokens": t["max_tokens"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 35 | `- "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],`<br>`+ "max_prompt_tokens": t["MAX_PROMPT_TOKENS"], "max_tokens": t["max_tokens"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 36 | `- "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],`<br>`+ "max_prompt_tokens": t["max_prompt_tokens"], "XXmax_tokensXX": t["max_tokens"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 37 | `- "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],`<br>`+ "max_prompt_tokens": t["max_prompt_tokens"], "MAX_TOKENS": t["max_tokens"],` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 38 | `- "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],`<br>`+ "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["XXmax_tokensXX"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 39 | `- "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["max_tokens"],`<br>`+ "max_prompt_tokens": t["max_prompt_tokens"], "max_tokens": t["MAX_TOKENS"],` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 40 | `- "cap_usd": cap_per_call(name)})`<br>`+ "XXcap_usdXX": cap_per_call(name)})` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 41 | `- "cap_usd": cap_per_call(name)})`<br>`+ "CAP_USD": cap_per_call(name)})` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 42 | `- "cap_usd": cap_per_call(name)})`<br>`+ "cap_usd": cap_per_call(None)})` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 43 | `- age = prices_age_days(today)`<br>`+ age = None` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 44 | `- age = prices_age_days(today)`<br>`+ age = prices_age_days(None)` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 45 | `- return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,`<br>`+ return {"XXrowsXX": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 46 | `- return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,`<br>`+ return {"ROWS": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 47 | `- return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,`<br>`+ return {"rows": rows, "XXas_ofXX": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 48 | `- return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,`<br>`+ return {"rows": rows, "AS_OF": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 49 | `- return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,`<br>`+ return {"rows": rows, "as_of": PRICES_AS_OF, "XXsourceXX": PRICES_SOURCE, "age_days": age,` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 50 | `- return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,`<br>`+ return {"rows": rows, "as_of": PRICES_AS_OF, "SOURCE": PRICES_SOURCE, "age_days": age,` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 51 | `- return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,`<br>`+ return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "XXage_daysXX": age,` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 52 | `- return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "age_days": age,`<br>`+ return {"rows": rows, "as_of": PRICES_AS_OF, "source": PRICES_SOURCE, "AGE_DAYS": age,` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 53 | `- "stale": age > PRICES_STALE_DAYS, "stale_days": PRICES_STALE_DAYS}`<br>`+ "XXstaleXX": age > PRICES_STALE_DAYS, "stale_days": PRICES_STALE_DAYS}` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 54 | `- "stale": age > PRICES_STALE_DAYS, "stale_days": PRICES_STALE_DAYS}`<br>`+ "STALE": age > PRICES_STALE_DAYS, "stale_days": PRICES_STALE_DAYS}` | killed | `tests/test_ai_gateway.py::test_the_prices_are_the_pricing_page_s_and_the_table_says_when_they_are_stale` |
| 55 | `- "stale": age > PRICES_STALE_DAYS, "stale_days": PRICES_STALE_DAYS}`<br>`+ "stale": age >= PRICES_STALE_DAYS, "stale_days": PRICES_STALE_DAYS}` | killed | `tests/test_ai_profiles.py::test_prices_are_stale_only_past_their_bound` |
| 56 | `- "stale": age > PRICES_STALE_DAYS, "stale_days": PRICES_STALE_DAYS}`<br>`+ "stale": age > PRICES_STALE_DAYS, "XXstale_daysXX": PRICES_STALE_DAYS}` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |
| 57 | `- "stale": age > PRICES_STALE_DAYS, "stale_days": PRICES_STALE_DAYS}`<br>`+ "stale": age > PRICES_STALE_DAYS, "STALE_DAYS": PRICES_STALE_DAYS}` | killed | `tests/test_ai_profiles.py::test_the_cards_table_is_each_task_s_pin_its_model_and_its_cap_whole` |

### `modules.ai.connection.check`

- Baseline: the tests passed on the committed file (3.4 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back`.
- Mutants: 60, killed 60, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- word = "mercury-" + secrets.token_hex(4)`<br>`+ word = None` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 2 | `- word = "mercury-" + secrets.token_hex(4)`<br>`+ word = "mercury-" - secrets.token_hex(4)` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 3 | `- word = "mercury-" + secrets.token_hex(4)`<br>`+ word = "XXmercury-XX" + secrets.token_hex(4)` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 4 | `- word = "mercury-" + secrets.token_hex(4)`<br>`+ word = "MERCURY-" + secrets.token_hex(4)` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 5 | `- word = "mercury-" + secrets.token_hex(4)`<br>`+ word = "mercury-" + secrets.token_hex(None)` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 6 | `- word = "mercury-" + secrets.token_hex(4)`<br>`+ word = "mercury-" + secrets.token_hex(5)` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 7 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`- today=today)`<br>`+ got = None` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 8 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(None, PROMPT, Ping, {"word": word}, actor=actor, send=send,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 9 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, None, Ping, {"word": word}, actor=actor, send=send,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 10 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, PROMPT, None, {"word": word}, actor=actor, send=send,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 11 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, PROMPT, Ping, None, actor=actor, send=send,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 12 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=None, send=send,` | killed | `tests/test_ai_card.py::test_a_test_allowed_and_keyed_is_one_recorded_call_as_the_person` |
| 13 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=None,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 14 | `- today=today)`<br>`+ today=None)` | killed | `tests/test_ai_profiles.py::test_the_check_counts_the_day_it_is_given` |
| 15 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(PROMPT, Ping, {"word": word}, actor=actor, send=send,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 16 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, Ping, {"word": word}, actor=actor, send=send,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 17 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, PROMPT, {"word": word}, actor=actor, send=send,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 18 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, PROMPT, Ping, actor=actor, send=send,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 19 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, send=send,` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 20 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`- today=today)`<br>`+ got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, today=today)` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 21 | `- today=today)`<br>`+ )` | killed | `tests/test_ai_profiles.py::test_the_check_counts_the_day_it_is_given` |
| 22 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, PROMPT, Ping, {"XXwordXX": word}, actor=actor, send=send,` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 23 | `- got = gateway.ask(FEATURE, PROMPT, Ping, {"word": word}, actor=actor, send=send,`<br>`+ got = gateway.ask(FEATURE, PROMPT, Ping, {"WORD": word}, actor=actor, send=send,` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 24 | `- if not got["ok"]:`<br>`+ if got["ok"]:` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 25 | `- if not got["ok"]:`<br>`+ if not got["XXokXX"]:` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 26 | `- if not got["ok"]:`<br>`+ if not got["OK"]:` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 27 | `- if got["output"].echo != word:`<br>`+ if got["XXoutputXX"].echo != word:` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 28 | `- if got["output"].echo != word:`<br>`+ if got["OUTPUT"].echo != word:` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 29 | `- if got["output"].echo != word:`<br>`+ if got["output"].echo == word:` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 30 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"XXokXX": False, "error": "schema", "call_id": got["call_id"],` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 31 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"OK": False, "error": "schema", "call_id": got["call_id"],` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 32 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"ok": True, "error": "schema", "call_id": got["call_id"],` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 33 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"ok": False, "XXerrorXX": "schema", "call_id": got["call_id"],` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 34 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"ok": False, "ERROR": "schema", "call_id": got["call_id"],` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 35 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"ok": False, "error": "XXschemaXX", "call_id": got["call_id"],` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 36 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"ok": False, "error": "SCHEMA", "call_id": got["call_id"],` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 37 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"ok": False, "error": "schema", "XXcall_idXX": got["call_id"],` | killed | `tests/test_ai_profiles.py::test_a_wrong_echo_is_refused_naming_both_its_first_40_characters` |
| 38 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"ok": False, "error": "schema", "CALL_ID": got["call_id"],` | killed | `tests/test_ai_profiles.py::test_a_wrong_echo_is_refused_naming_both_its_first_40_characters` |
| 39 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"ok": False, "error": "schema", "call_id": got["XXcall_idXX"],` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 40 | `- return {"ok": False, "error": "schema", "call_id": got["call_id"],`<br>`+ return {"ok": False, "error": "schema", "call_id": got["CALL_ID"],` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 41 | `- "detail": f"the answer echoed {got['output'].echo[:40]!r}, not {word!r}"}`<br>`+ "XXdetailXX": f"the answer echoed {got['output'].echo[:40]!r}, not {word!r}"}` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 42 | `- "detail": f"the answer echoed {got['output'].echo[:40]!r}, not {word!r}"}`<br>`+ "DETAIL": f"the answer echoed {got['output'].echo[:40]!r}, not {word!r}"}` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 43 | `- "detail": f"the answer echoed {got['output'].echo[:40]!r}, not {word!r}"}`<br>`+ "detail": f"the answer echoed {got['XXoutputXX'].echo[:40]!r}, not {word!r}"}` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 44 | `- "detail": f"the answer echoed {got['output'].echo[:40]!r}, not {word!r}"}`<br>`+ "detail": f"the answer echoed {got['OUTPUT'].echo[:40]!r}, not {word!r}"}` | killed | `tests/test_ai_gateway.py::test_the_connection_check_wants_its_own_word_back` |
| 45 | `- "detail": f"the answer echoed {got['output'].echo[:40]!r}, not {word!r}"}`<br>`+ "detail": f"the answer echoed {got['output'].echo[:41]!r}, not {word!r}"}` | killed | `tests/test_ai_profiles.py::test_a_wrong_echo_is_refused_naming_both_its_first_40_characters` |
| 46 | `- return {"ok": True, "detail": f"answered, ${got['cost_usd']:.5f}",`<br>`+ return {"XXokXX": True, "detail": f"answered, ${got['cost_usd']:.5f}",` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 47 | `- return {"ok": True, "detail": f"answered, ${got['cost_usd']:.5f}",`<br>`+ return {"OK": True, "detail": f"answered, ${got['cost_usd']:.5f}",` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 48 | `- return {"ok": True, "detail": f"answered, ${got['cost_usd']:.5f}",`<br>`+ return {"ok": False, "detail": f"answered, ${got['cost_usd']:.5f}",` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 49 | `- return {"ok": True, "detail": f"answered, ${got['cost_usd']:.5f}",`<br>`+ return {"ok": True, "XXdetailXX": f"answered, ${got['cost_usd']:.5f}",` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 50 | `- return {"ok": True, "detail": f"answered, ${got['cost_usd']:.5f}",`<br>`+ return {"ok": True, "DETAIL": f"answered, ${got['cost_usd']:.5f}",` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 51 | `- return {"ok": True, "detail": f"answered, ${got['cost_usd']:.5f}",`<br>`+ return {"ok": True, "detail": f"answered, ${got['XXcost_usdXX']:.5f}",` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 52 | `- return {"ok": True, "detail": f"answered, ${got['cost_usd']:.5f}",`<br>`+ return {"ok": True, "detail": f"answered, ${got['COST_USD']:.5f}",` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 53 | `- "call_id": got["call_id"], "cost_usd": got["cost_usd"]}`<br>`+ "XXcall_idXX": got["call_id"], "cost_usd": got["cost_usd"]}` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 54 | `- "call_id": got["call_id"], "cost_usd": got["cost_usd"]}`<br>`+ "CALL_ID": got["call_id"], "cost_usd": got["cost_usd"]}` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 55 | `- "call_id": got["call_id"], "cost_usd": got["cost_usd"]}`<br>`+ "call_id": got["XXcall_idXX"], "cost_usd": got["cost_usd"]}` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 56 | `- "call_id": got["call_id"], "cost_usd": got["cost_usd"]}`<br>`+ "call_id": got["CALL_ID"], "cost_usd": got["cost_usd"]}` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 57 | `- "call_id": got["call_id"], "cost_usd": got["cost_usd"]}`<br>`+ "call_id": got["call_id"], "XXcost_usdXX": got["cost_usd"]}` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 58 | `- "call_id": got["call_id"], "cost_usd": got["cost_usd"]}`<br>`+ "call_id": got["call_id"], "COST_USD": got["cost_usd"]}` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 59 | `- "call_id": got["call_id"], "cost_usd": got["cost_usd"]}`<br>`+ "call_id": got["call_id"], "cost_usd": got["XXcost_usdXX"]}` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |
| 60 | `- "call_id": got["call_id"], "cost_usd": got["cost_usd"]}`<br>`+ "call_id": got["call_id"], "cost_usd": got["COST_USD"]}` | killed | `tests/test_ai_profiles.py::test_the_check_sends_one_word_of_its_own_as_the_data_named_word` |

### `modules.redact.redact_positional`

- Baseline: the tests passed on the committed file (5.0 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token`.
- Mutants: 20, killed 20, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- if not text:`<br>`+ if text:` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 2 | `- token = match.group(2)`<br>`+ token = None` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 3 | `- token = match.group(2)`<br>`+ token = match.group(None)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 4 | `- token = match.group(2)`<br>`+ token = match.group(3)` | killed | `tests/test_provider_redaction.py::TestPositionalRedaction::test_a_missing_secret_marker_is_not_re_wrapped` |
| 5 | `- if _ALREADY.match(token):`<br>`+ if _ALREADY.match(None):` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 6 | `- return match.group(0)`<br>`+ return match.group(None)` | killed | `tests/test_provider_redaction.py::TestPositionalRedaction::test_it_is_idempotent` |
| 7 | `- return match.group(0)`<br>`+ return match.group(1)` | killed | `tests/test_provider_redaction.py::TestPositionalRedaction::test_it_is_idempotent` |
| 8 | `- return match.group(1) + PLACEHOLDER.format(label=label) + match.group(3)`<br>`+ return match.group(1) + PLACEHOLDER.format(label=label) - match.group(3)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 9 | `- return match.group(1) + PLACEHOLDER.format(label=label) + match.group(3)`<br>`+ return match.group(1) - PLACEHOLDER.format(label=label) + match.group(3)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 10 | `- return match.group(1) + PLACEHOLDER.format(label=label) + match.group(3)`<br>`+ return match.group(None) + PLACEHOLDER.format(label=label) + match.group(3)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 11 | `- return match.group(1) + PLACEHOLDER.format(label=label) + match.group(3)`<br>`+ return match.group(2) + PLACEHOLDER.format(label=label) + match.group(3)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 12 | `- return match.group(1) + PLACEHOLDER.format(label=label) + match.group(3)`<br>`+ return match.group(1) + PLACEHOLDER.format(label=None) + match.group(3)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 13 | `- return match.group(1) + PLACEHOLDER.format(label=label) + match.group(3)`<br>`+ return match.group(1) + PLACEHOLDER.format(label=label) + match.group(None)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 14 | `- return match.group(1) + PLACEHOLDER.format(label=label) + match.group(3)`<br>`+ return match.group(1) + PLACEHOLDER.format(label=label) + match.group(4)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 15 | `- text = pattern.sub(_sub(label), text)`<br>`+ text = None` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 16 | `- text = pattern.sub(_sub(label), text)`<br>`+ text = pattern.sub(None, text)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 17 | `- text = pattern.sub(_sub(label), text)`<br>`+ text = pattern.sub(_sub(label), None)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 18 | `- text = pattern.sub(_sub(label), text)`<br>`+ text = pattern.sub(text)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 19 | `- text = pattern.sub(_sub(label), text)`<br>`+ text = pattern.sub(_sub(label), )` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |
| 20 | `- text = pattern.sub(_sub(label), text)`<br>`+ text = pattern.sub(_sub(None), text)` | killed | `tests/test_sealed_values_masked.py::test_a_sealed_settings_value_keeps_its_prefix_and_loses_its_token` |

## 2026-10-26: the batched gateway change and the pin files, changed lines only, at b06d8046

**Why only the changed lines.** The operator's sprint ruling of 2026-10-25 (PHASE8_PLAN 15.12,
the same expiry): for a change to tier code, the hand check covers the mutants on the lines
changed since the last proved commit, plus a must-die canary per changed function, logged as
before. cfa0822b's full check (the section above) stands for every other line while their
tests are unchanged.

**What changed in the tier since cfa0822b.**
- `gateway.build_request` reads the request's settings from the task's pin: model,
  `max_tokens`, `thinking` (sent in the model's own form only when off) and `temperature`
  (sent only when named).
- `gateway.ask` builds the effective pin, with a measurement's thinking replacing the file's.
  It refuses a thinking or a temperature the model cannot take, records the thinking asked,
  and passes the pin on.
- `profiles.load_pins` is new: the pin files read, a file whose keys are not exactly
  `PIN_KEYS` refused.
- The changes to `profiles.MODELS` (`thinking_off`, `temperatures`) are data, read by the
  functions above, and no function of `connection` or `redact` changed.

**The method**, as the section above, with one step added:
- Step 3's mutants are only those altering a line in `git diff -U0 cfa0822b <commit>`'s added
  ranges.
- A mutant's lines are found by comparing the committed function's text with the mutant's,
  from the function's def line. mutmut's own diff costs about 5 s a mutant, and agreed on
  every one of 17 sampled across `build_request` and `ask`.
- The aimed tests are the section above's six files.

**The first run, at 222c3686.** 146 mutants on changed lines: 134 killed, 12 survived, and
all three canaries killed.
- 4 survivors in `ask` lay in a dead default (`asked.get("thinking", "adaptive")`): every pin
  names its thinking, so the default could never run. It was removed, and temperature is
  read the same way.
- 4 survivors in `ask` were on a model profile listing no temperatures, a case never asked.
  A test was added: a pin's temperature there is refused, saying "none".
- 1 survivor in `load_pins` (`continue` made `break`) was a file that is not a pin, never
  asked. A test was added: it is passed over and every pin after it loads.
- 3 survivors in `load_pins` change `encoding="utf-8"` to the platform's default or to
  "UTF-8".

The fix is b06d8046, and the check was run again on it.

**The result, at b06d8046.** 139 mutants on changed lines: 136 killed, 3 survived. All
three canaries killed, every baseline passed, and every file restored identical; the
checkout was clean by `git status` at the end.

**The 3 survivors, ruled equivalent by the operator (2026-10-26 ~00:5x UTC).** They are
`load_pins` 10, 12 and 18: `encoding="utf-8"` made `encoding=None`, made absent, and made
`"UTF-8"`. They read the pin files, not egress, masking or a secret.
- **18:** encoding names are case-insensitive, so "UTF-8" is "utf-8".
- **10 and 12:** Python 3.7 and later on Linux reads UTF-8 by default, the C locale included
  (PEP 538 and PEP 540), and Mercury supports Linux containers only.

With the ruling, the change is proved: every mutant on a changed line is killed or ruled
equivalent.

| function | mutants | killed | survived | canary | baseline | file restored |
|---|---|---|---|---|---|---|
| `modules.ai.gateway.build_request` | 32 | 32 | 0 | killed | passed | identical |
| `modules.ai.gateway.ask` | 79 | 79 | 0 | killed | passed | identical |
| `modules.ai.profiles.load_pins` | 28 | 25 | 3 | killed | passed | identical |
| **all 3** | **139** | **136** | **3** | | | |

### `modules.ai.gateway.build_request`

- Baseline: the tests passed on the committed file (3.1 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept`.
- Mutants: 32, killed 32, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 32 | `- body = {`<br>`- "model": pin["model"],`<br>`- "max_tokens": int(pin["max_tokens"]),`<br>`- "system": system,`<br>`- "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],`<br>`- "output_config": {"format": {"type": "json_schema",`<br>`- "schema": schemas.schema_for(schema_model)}},`<br>`- }`<br>`+ body = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 33 | `- "model": pin["model"],`<br>`+ "XXmodelXX": pin["model"],` | killed | `tests/test_ai_gateway_ask.py::test_a_task_naming_no_thinking_sends_none_and_its_request_is_unchanged` |
| 34 | `- "model": pin["model"],`<br>`+ "MODEL": pin["model"],` | killed | `tests/test_ai_gateway_ask.py::test_a_task_naming_no_thinking_sends_none_and_its_request_is_unchanged` |
| 35 | `- "model": pin["model"],`<br>`+ "model": pin["XXmodelXX"],` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 36 | `- "model": pin["model"],`<br>`+ "model": pin["MODEL"],` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 37 | `- "max_tokens": int(pin["max_tokens"]),`<br>`+ "XXmax_tokensXX": int(pin["max_tokens"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 38 | `- "max_tokens": int(pin["max_tokens"]),`<br>`+ "MAX_TOKENS": int(pin["max_tokens"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent` |
| 39 | `- "max_tokens": int(pin["max_tokens"]),`<br>`+ "max_tokens": int(None),` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 40 | `- "max_tokens": int(pin["max_tokens"]),`<br>`+ "max_tokens": int(pin["XXmax_tokensXX"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 41 | `- "max_tokens": int(pin["max_tokens"]),`<br>`+ "max_tokens": int(pin["MAX_TOKENS"]),` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 72 | `- if pin.get("thinking") == "off":`<br>`+ if pin.get(None) == "off":` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 73 | `- if pin.get("thinking") == "off":`<br>`+ if pin.get("XXthinkingXX") == "off":` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 74 | `- if pin.get("thinking") == "off":`<br>`+ if pin.get("THINKING") == "off":` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 75 | `- if pin.get("thinking") == "off":`<br>`+ if pin.get("thinking") != "off":` | killed | `tests/test_ai_gateway_ask.py::test_a_model_with_no_long_tier_says_none` |
| 76 | `- if pin.get("thinking") == "off":`<br>`+ if pin.get("thinking") == "XXoffXX":` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 77 | `- if pin.get("thinking") == "off":`<br>`+ if pin.get("thinking") == "OFF":` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 78 | `- body["thinking"] = dict((profile or {})["thinking_off"])`<br>`+ body["thinking"] = None` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 79 | `- body["thinking"] = dict((profile or {})["thinking_off"])`<br>`+ body["XXthinkingXX"] = dict((profile or {})["thinking_off"])` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 80 | `- body["thinking"] = dict((profile or {})["thinking_off"])`<br>`+ body["THINKING"] = dict((profile or {})["thinking_off"])` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 81 | `- body["thinking"] = dict((profile or {})["thinking_off"])`<br>`+ body["thinking"] = dict(None)` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 82 | `- body["thinking"] = dict((profile or {})["thinking_off"])`<br>`+ body["thinking"] = dict((profile and {})["thinking_off"])` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 83 | `- body["thinking"] = dict((profile or {})["thinking_off"])`<br>`+ body["thinking"] = dict((profile or {})["XXthinking_offXX"])` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 84 | `- body["thinking"] = dict((profile or {})["thinking_off"])`<br>`+ body["thinking"] = dict((profile or {})["THINKING_OFF"])` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 85 | `- if pin.get("temperature") is not None:`<br>`+ if pin.get(None) is not None:` | killed | `tests/test_ai_gateway_ask.py::test_build_request_sends_the_pin_s_settings_only_when_it_names_them` |
| 86 | `- if pin.get("temperature") is not None:`<br>`+ if pin.get("XXtemperatureXX") is not None:` | killed | `tests/test_ai_gateway_ask.py::test_build_request_sends_the_pin_s_settings_only_when_it_names_them` |
| 87 | `- if pin.get("temperature") is not None:`<br>`+ if pin.get("TEMPERATURE") is not None:` | killed | `tests/test_ai_gateway_ask.py::test_build_request_sends_the_pin_s_settings_only_when_it_names_them` |
| 88 | `- if pin.get("temperature") is not None:`<br>`+ if pin.get("temperature") is None:` | killed | `tests/test_ai_gateway_ask.py::test_a_task_naming_no_thinking_sends_none_and_its_request_is_unchanged` |
| 89 | `- body["temperature"] = pin["temperature"]`<br>`+ body["temperature"] = None` | killed | `tests/test_ai_gateway_ask.py::test_build_request_sends_the_pin_s_settings_only_when_it_names_them` |
| 90 | `- body["temperature"] = pin["temperature"]`<br>`+ body["XXtemperatureXX"] = pin["temperature"]` | killed | `tests/test_ai_gateway_ask.py::test_build_request_sends_the_pin_s_settings_only_when_it_names_them` |
| 91 | `- body["temperature"] = pin["temperature"]`<br>`+ body["TEMPERATURE"] = pin["temperature"]` | killed | `tests/test_ai_gateway_ask.py::test_build_request_sends_the_pin_s_settings_only_when_it_names_them` |
| 92 | `- body["temperature"] = pin["temperature"]`<br>`+ body["temperature"] = pin["XXtemperatureXX"]` | killed | `tests/test_ai_gateway_ask.py::test_build_request_sends_the_pin_s_settings_only_when_it_names_them` |
| 93 | `- body["temperature"] = pin["temperature"]`<br>`+ body["temperature"] = pin["TEMPERATURE"]` | killed | `tests/test_ai_gateway_ask.py::test_build_request_sends_the_pin_s_settings_only_when_it_names_them` |

### `modules.ai.gateway.ask`

- Baseline: the tests passed on the committed file (3.1 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged`.
- Mutants: 79, killed 79, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 127 | `- asked = dict(pin, thinking=thinking) if thinking is not None else pin`<br>`+ asked = None` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 128 | `- asked = dict(pin, thinking=thinking) if thinking is not None else pin`<br>`+ asked = dict(pin, thinking=thinking) if (thinking is not None) and False else pin` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 129 | `- asked = dict(pin, thinking=thinking) if thinking is not None else pin`<br>`+ asked = dict(pin, thinking=thinking) if (thinking is not None) or True else pin` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 130 | `- asked = dict(pin, thinking=thinking) if thinking is not None else pin`<br>`+ asked = dict(None, thinking=thinking) if thinking is not None else pin` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 131 | `- asked = dict(pin, thinking=thinking) if thinking is not None else pin`<br>`+ asked = dict(pin, thinking=None) if thinking is not None else pin` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 132 | `- asked = dict(pin, thinking=thinking) if thinking is not None else pin`<br>`+ asked = dict(thinking=thinking) if thinking is not None else pin` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 133 | `- asked = dict(pin, thinking=thinking) if thinking is not None else pin`<br>`+ asked = dict(pin, ) if thinking is not None else pin` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 134 | `- asked = dict(pin, thinking=thinking) if thinking is not None else pin`<br>`+ asked = dict(pin, thinking=thinking) if thinking is None else pin` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 135 | `- mode = asked["thinking"]                    # every pin names it (profiles.PIN_KEYS)`<br>`+ mode = None                    # every pin names it (profiles.PIN_KEYS)` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 136 | `- mode = asked["thinking"]                    # every pin names it (profiles.PIN_KEYS)`<br>`+ mode = asked["XXthinkingXX"]                    # every pin names it (profiles.PIN_KEYS)` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 137 | `- mode = asked["thinking"]                    # every pin names it (profiles.PIN_KEYS)`<br>`+ mode = asked["THINKING"]                    # every pin names it (profiles.PIN_KEYS)` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 138 | `- row["thinking"] = mode`<br>`+ row["thinking"] = None` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 139 | `- row["thinking"] = mode`<br>`+ row["XXthinkingXX"] = mode` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 140 | `- row["thinking"] = mode`<br>`+ row["THINKING"] = mode` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 141 | `- if mode not in profiles.THINKING:`<br>`+ if mode in profiles.THINKING:` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 142 | `- return refuse("thinking", f"thinking {mode!r} is not one of "`<br>`+ return refuse(None, f"thinking {mode!r} is not one of "` | killed | `tests/test_ai_gateway_ask.py::test_a_thinking_not_known_is_refused_before_anything_is_sent` |
| 143 | `- return refuse("thinking", f"thinking {mode!r} is not one of "`<br>`- f"{', '.join(profiles.THINKING)}; nothing was sent")`<br>`+ return refuse("thinking", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_thinking_not_known_is_refused_before_anything_is_sent` |
| 144 | `- return refuse("thinking", f"thinking {mode!r} is not one of "`<br>`+ return refuse(f"thinking {mode!r} is not one of "` | killed | `tests/test_ai_gateway_ask.py::test_a_thinking_not_known_is_refused_before_anything_is_sent` |
| 145 | `- return refuse("thinking", f"thinking {mode!r} is not one of "`<br>`- f"{', '.join(profiles.THINKING)}; nothing was sent")`<br>`+ return refuse("thinking", )` | killed | `tests/test_ai_gateway_ask.py::test_a_thinking_not_known_is_refused_before_anything_is_sent` |
| 146 | `- return refuse("thinking", f"thinking {mode!r} is not one of "`<br>`+ return refuse("XXthinkingXX", f"thinking {mode!r} is not one of "` | killed | `tests/test_ai_gateway_ask.py::test_a_thinking_not_known_is_refused_before_anything_is_sent` |
| 147 | `- return refuse("thinking", f"thinking {mode!r} is not one of "`<br>`+ return refuse("THINKING", f"thinking {mode!r} is not one of "` | killed | `tests/test_ai_gateway_ask.py::test_a_thinking_not_known_is_refused_before_anything_is_sent` |
| 148 | `- f"{', '.join(profiles.THINKING)}; nothing was sent")`<br>`+ f"{', '.join(None)}; nothing was sent")` | killed | `tests/test_ai_gateway_ask.py::test_a_thinking_not_known_is_refused_before_anything_is_sent` |
| 149 | `- f"{', '.join(profiles.THINKING)}; nothing was sent")`<br>`+ f"{'XX, XX'.join(profiles.THINKING)}; nothing was sent")` | killed | `tests/test_ai_gateway_ask.py::test_a_thinking_not_known_is_refused_before_anything_is_sent` |
| 150 | `- if mode == "off" and not profile.get("thinking_off"):`<br>`+ if mode == "off" or not profile.get("thinking_off"):` | killed | `tests/test_ai_gateway_ask.py::test_a_model_with_no_long_tier_says_none` |
| 151 | `- if mode == "off" and not profile.get("thinking_off"):`<br>`+ if mode != "off" and not profile.get("thinking_off"):` | killed | `tests/test_ai_gateway_ask.py::test_a_model_with_no_long_tier_says_none` |
| 152 | `- if mode == "off" and not profile.get("thinking_off"):`<br>`+ if mode == "XXoffXX" and not profile.get("thinking_off"):` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 153 | `- if mode == "off" and not profile.get("thinking_off"):`<br>`+ if mode == "OFF" and not profile.get("thinking_off"):` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 154 | `- if mode == "off" and not profile.get("thinking_off"):`<br>`+ if mode == "off" and profile.get("thinking_off"):` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 155 | `- if mode == "off" and not profile.get("thinking_off"):`<br>`+ if mode == "off" and not profile.get(None):` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 156 | `- if mode == "off" and not profile.get("thinking_off"):`<br>`+ if mode == "off" and not profile.get("XXthinking_offXX"):` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 157 | `- if mode == "off" and not profile.get("thinking_off"):`<br>`+ if mode == "off" and not profile.get("THINKING_OFF"):` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 158 | `- return refuse("thinking", f"{model}'s profile names no way to turn thinking off; "`<br>`+ return refuse(None, f"{model}'s profile names no way to turn thinking off; "` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 159 | `- return refuse("thinking", f"{model}'s profile names no way to turn thinking off; "`<br>`- "nothing was sent")`<br>`+ return refuse("thinking", None)` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 160 | `- return refuse("thinking", f"{model}'s profile names no way to turn thinking off; "`<br>`+ return refuse(f"{model}'s profile names no way to turn thinking off; "` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 161 | `- return refuse("thinking", f"{model}'s profile names no way to turn thinking off; "`<br>`- "nothing was sent")`<br>`+ return refuse("thinking", )` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 162 | `- return refuse("thinking", f"{model}'s profile names no way to turn thinking off; "`<br>`+ return refuse("XXthinkingXX", f"{model}'s profile names no way to turn thinking off; "` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 163 | `- return refuse("thinking", f"{model}'s profile names no way to turn thinking off; "`<br>`+ return refuse("THINKING", f"{model}'s profile names no way to turn thinking off; "` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 164 | `- "nothing was sent")`<br>`+ "XXnothing was sentXX")` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 165 | `- "nothing was sent")`<br>`+ "NOTHING WAS SENT")` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_on_a_model_with_no_way_to_turn_it_off_is_refused` |
| 166 | `- temperature = asked["temperature"]`<br>`+ temperature = None` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 167 | `- temperature = asked["temperature"]`<br>`+ temperature = asked["XXtemperatureXX"]` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 168 | `- temperature = asked["temperature"]`<br>`+ temperature = asked["TEMPERATURE"]` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 169 | `- if temperature is not None and temperature not in profile.get("temperatures", ()):`<br>`+ if temperature is not None or temperature not in profile.get("temperatures", ()):` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 170 | `- if temperature is not None and temperature not in profile.get("temperatures", ()):`<br>`+ if temperature is None and temperature not in profile.get("temperatures", ()):` | killed | `tests/test_ai_gateway_ask.py::test_a_schema_that_is_not_the_registered_one_is_refused_naming_it[unregistered]` |
| 171 | `- if temperature is not None and temperature not in profile.get("temperatures", ()):`<br>`+ if temperature is not None and temperature in profile.get("temperatures", ()):` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_takes_is_sent` |
| 172 | `- if temperature is not None and temperature not in profile.get("temperatures", ()):`<br>`+ if temperature is not None and temperature not in profile.get(None, ()):` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_takes_is_sent` |
| 173 | `- if temperature is not None and temperature not in profile.get("temperatures", ()):`<br>`+ if temperature is not None and temperature not in profile.get("temperatures", None):` | killed | `tests/test_ai_gateway_ask.py::test_a_temperature_on_a_model_that_lists_none_is_refused_saying_none` |
| 174 | `- if temperature is not None and temperature not in profile.get("temperatures", ()):`<br>`+ if temperature is not None and temperature not in profile.get(()):` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_takes_is_sent` |
| 175 | `- if temperature is not None and temperature not in profile.get("temperatures", ()):`<br>`+ if temperature is not None and temperature not in profile.get("temperatures", ):` | killed | `tests/test_ai_gateway_ask.py::test_a_temperature_on_a_model_that_lists_none_is_refused_saying_none` |
| 176 | `- if temperature is not None and temperature not in profile.get("temperatures", ()):`<br>`+ if temperature is not None and temperature not in profile.get("XXtemperaturesXX", ()):` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_takes_is_sent` |
| 177 | `- if temperature is not None and temperature not in profile.get("temperatures", ()):`<br>`+ if temperature is not None and temperature not in profile.get("TEMPERATURES", ()):` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_takes_is_sent` |
| 178 | `- return refuse("temperature", f"the pin's temperature {temperature!r} is not one "`<br>`+ return refuse(None, f"the pin's temperature {temperature!r} is not one "` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 179 | `- return refuse("temperature", f"the pin's temperature {temperature!r} is not one "`<br>`- f"{model} takes ({profile.get('temperatures') or 'none'}); nothing "`<br>`- "was sent")`<br>`+ return refuse("temperature", None)` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 180 | `- return refuse("temperature", f"the pin's temperature {temperature!r} is not one "`<br>`+ return refuse(f"the pin's temperature {temperature!r} is not one "` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 181 | `- return refuse("temperature", f"the pin's temperature {temperature!r} is not one "`<br>`- f"{model} takes ({profile.get('temperatures') or 'none'}); nothing "`<br>`- "was sent")`<br>`+ return refuse("temperature", )` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 182 | `- return refuse("temperature", f"the pin's temperature {temperature!r} is not one "`<br>`+ return refuse("XXtemperatureXX", f"the pin's temperature {temperature!r} is not one "` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 183 | `- return refuse("temperature", f"the pin's temperature {temperature!r} is not one "`<br>`+ return refuse("TEMPERATURE", f"the pin's temperature {temperature!r} is not one "` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 184 | `- f"{model} takes ({profile.get('temperatures') or 'none'}); nothing "`<br>`+ f"{model} takes ({profile.get('temperatures') and 'none'}); nothing "` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 185 | `- f"{model} takes ({profile.get('temperatures') or 'none'}); nothing "`<br>`+ f"{model} takes ({profile.get(None) or 'none'}); nothing "` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 186 | `- f"{model} takes ({profile.get('temperatures') or 'none'}); nothing "`<br>`+ f"{model} takes ({profile.get('XXtemperaturesXX') or 'none'}); nothing "` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 187 | `- f"{model} takes ({profile.get('temperatures') or 'none'}); nothing "`<br>`+ f"{model} takes ({profile.get('TEMPERATURES') or 'none'}); nothing "` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 188 | `- f"{model} takes ({profile.get('temperatures') or 'none'}); nothing "`<br>`+ f"{model} takes ({profile.get('temperatures') or 'XXnoneXX'}); nothing "` | killed | `tests/test_ai_gateway_ask.py::test_a_temperature_on_a_model_that_lists_none_is_refused_saying_none` |
| 189 | `- f"{model} takes ({profile.get('temperatures') or 'none'}); nothing "`<br>`+ f"{model} takes ({profile.get('temperatures') or 'NONE'}); nothing "` | killed | `tests/test_ai_gateway_ask.py::test_a_temperature_on_a_model_that_lists_none_is_refused_saying_none` |
| 190 | `- "was sent")`<br>`+ "XXwas sentXX")` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 191 | `- "was sent")`<br>`+ "WAS SENT")` | killed | `tests/test_ai_gateway_ask.py::test_a_pin_s_temperature_its_model_refuses_is_refused_before_anything_is_sent` |
| 239 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`- context=context, profile=profile))`<br>`+ body = None` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 240 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`- context=context, profile=profile))`<br>`+ body = redact.egress_payload(None)` | killed | `tests/test_ai_gateway_ask.py::test_a_prompt_over_its_bound_is_refused_with_its_estimate_and_the_long_tier` |
| 241 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`+ body = redact.egress_payload(build_request(None, schema_model, parts, asked,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 242 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`+ body = redact.egress_payload(build_request(prompt_file, None, parts, asked,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 243 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`+ body = redact.egress_payload(build_request(prompt_file, schema_model, None, asked,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 244 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`+ body = redact.egress_payload(build_request(prompt_file, schema_model, parts, None,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 245 | `- context=context, profile=profile))`<br>`+ context=None, profile=profile))` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 246 | `- context=context, profile=profile))`<br>`+ context=context, profile=None))` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |
| 247 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`+ body = redact.egress_payload(build_request(schema_model, parts, asked,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 248 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`+ body = redact.egress_payload(build_request(prompt_file, parts, asked,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 249 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`+ body = redact.egress_payload(build_request(prompt_file, schema_model, asked,` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 250 | `- body = redact.egress_payload(build_request(prompt_file, schema_model, parts, asked,`<br>`- context=context, profile=profile))`<br>`+ body = redact.egress_payload(build_request(prompt_file, schema_model, parts, context=context, profile=profile))` | killed | `tests/test_ai_gateway_ask.py::test_a_stored_secret_left_after_masking_is_refused_before_the_request_is_kept` |
| 251 | `- context=context, profile=profile))`<br>`+ profile=profile))` | killed | `tests/test_ai_gateway.py::test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| 252 | `- context=context, profile=profile))`<br>`+ context=context, ))` | killed | `tests/test_ai_gateway_ask.py::test_thinking_off_sends_the_model_s_own_form_and_records_it` |

### `modules.ai.profiles.load_pins`

- Baseline: the tests passed on the committed file (3.1 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py`.
- Mutants: 28, killed 25, survived 3 (modules.ai.profiles.x_load_pins__mutmut_10, modules.ai.profiles.x_load_pins__mutmut_12, modules.ai.profiles.x_load_pins__mutmut_18).

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- out = {}`<br>`+ out = None` | killed | `tests/test_ai_gateway_ask.py` |
| 2 | `- for name in sorted(os.listdir(folder)):`<br>`+ for name in sorted(None):` | killed | `tests/test_ai_gateway_ask.py` |
| 3 | `- for name in sorted(os.listdir(folder)):`<br>`+ for name in sorted(os.listdir(None)):` | killed | `tests/test_ai_gateway_ask.py` |
| 4 | `- if not name.endswith(".json"):`<br>`+ if name.endswith(".json"):` | killed | `tests/test_ai_gateway_ask.py` |
| 5 | `- if not name.endswith(".json"):`<br>`+ if not name.endswith(None):` | killed | `tests/test_ai_gateway_ask.py` |
| 6 | `- if not name.endswith(".json"):`<br>`+ if not name.endswith("XX.jsonXX"):` | killed | `tests/test_ai_gateway_ask.py` |
| 7 | `- if not name.endswith(".json"):`<br>`+ if not name.endswith(".JSON"):` | killed | `tests/test_ai_gateway_ask.py` |
| 8 | `- continue`<br>`+ break` | killed | `tests/test_ai_gateway_ask.py::test_a_file_that_is_not_a_pin_is_passed_over_and_the_rest_still_load` |
| 9 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(None, encoding="utf-8") as fh:` | killed | `tests/test_ai_gateway_ask.py` |
| 10 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(os.path.join(folder, name), encoding=None) as fh:` | survived |  |
| 11 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(encoding="utf-8") as fh:` | killed | `tests/test_ai_gateway_ask.py` |
| 12 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(os.path.join(folder, name), ) as fh:` | survived |  |
| 13 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(os.path.join(None, name), encoding="utf-8") as fh:` | killed | `tests/test_ai_gateway_ask.py` |
| 14 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(os.path.join(folder, None), encoding="utf-8") as fh:` | killed | `tests/test_ai_gateway_ask.py` |
| 15 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(os.path.join(name), encoding="utf-8") as fh:` | killed | `tests/test_ai_gateway_ask.py` |
| 16 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(os.path.join(folder, ), encoding="utf-8") as fh:` | killed | `tests/test_ai_gateway_ask.py` |
| 17 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(os.path.join(folder, name), encoding="XXutf-8XX") as fh:` | killed | `tests/test_ai_gateway_ask.py` |
| 18 | `- with open(os.path.join(folder, name), encoding="utf-8") as fh:`<br>`+ with open(os.path.join(folder, name), encoding="UTF-8") as fh:` | survived |  |
| 19 | `- pin = json.load(fh)`<br>`+ pin = None` | killed | `tests/test_ai_gateway_ask.py` |
| 20 | `- pin = json.load(fh)`<br>`+ pin = json.load(None)` | killed | `tests/test_ai_gateway_ask.py` |
| 21 | `- if sorted(pin) != sorted(PIN_KEYS):`<br>`+ if sorted(None) != sorted(PIN_KEYS):` | killed | `tests/test_ai_gateway_ask.py` |
| 22 | `- if sorted(pin) != sorted(PIN_KEYS):`<br>`+ if sorted(pin) == sorted(PIN_KEYS):` | killed | `tests/test_ai_gateway_ask.py` |
| 23 | `- if sorted(pin) != sorted(PIN_KEYS):`<br>`+ if sorted(pin) != sorted(None):` | killed | `tests/test_ai_gateway_ask.py` |
| 24 | `- raise ValueError(f"pin {name}: keys {sorted(pin)}, expected {sorted(PIN_KEYS)}")`<br>`+ raise ValueError(None)` | killed | `tests/test_ai_gateway_ask.py::test_every_pin_file_is_exactly_its_keys_and_every_task_has_one` |
| 25 | `- raise ValueError(f"pin {name}: keys {sorted(pin)}, expected {sorted(PIN_KEYS)}")`<br>`+ raise ValueError(f"pin {name}: keys {sorted(None)}, expected {sorted(PIN_KEYS)}")` | killed | `tests/test_ai_gateway_ask.py::test_every_pin_file_is_exactly_its_keys_and_every_task_has_one` |
| 26 | `- raise ValueError(f"pin {name}: keys {sorted(pin)}, expected {sorted(PIN_KEYS)}")`<br>`+ raise ValueError(f"pin {name}: keys {sorted(pin)}, expected {sorted(None)}")` | killed | `tests/test_ai_gateway_ask.py::test_every_pin_file_is_exactly_its_keys_and_every_task_has_one` |
| 27 | `- out[name[:-len(".json")]] = pin`<br>`+ out[name[:-len(".json")]] = None` | killed | `tests/test_ai_gateway_ask.py` |
| 28 | `- out[name[:-len(".json")]] = pin`<br>`+ out[name[:+len(".json")]] = pin` | killed | `tests/test_ai_gateway_ask.py` |

## 2026-10-26: History's AI-call record (15.14 part A), changed lines only, at 16c65d1b

**What changed in the tier since b06d8046** (the last proved commit, the section above):
`gateway.ask` takes `subject` (what the call is about: the device, the alert or the query)
and writes it on the call's row, sent or refused (PHASE8_PLAN 15.14: "recorded at the source").
The signature (lines 132 to 133), its docstring (140 to 142) and the row (149 to 150); no
other function of the tier changed (`git diff b06d8046 16c65d1b` over `gateway.py`,
`profiles.py`, `connection.py` and `redact.py`: 7 lines added, 3 removed, all in `ask`).

**The method**, as the section above (the operator's sprint ruling of 2026-10-25): the mutants
on the changed lines only, plus a must-die canary, in a clean checkout of 16c65d1b, one at a
time, the aimed tests `tests/test_ai_gateway_ask.py` (the subject written with the call, sent
or refused) and `tests/test_ai_gateway.py`, the file restored from its copy and compared.

**The result: no survivor.** The deploy that carries it waited for this.

| function | mutants | killed | survived | canary | baseline | file restored |
|---|---|---|---|---|---|---|
| `modules.ai.gateway.ask` | 18 | 18 | 0 | killed | passed | identical |
| **all 1** | **18** | **18** | **0** | | | |

### `modules.ai.gateway.ask`

- Baseline: the tests passed on the committed file (1.5 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged`.
- Mutants: 18, killed 18, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 13 | `- row = {"id": call_id, "feature": feature, "actor": actor, "model": model,`<br>`- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`- "subject": dict(subject or {})}`<br>`+ row = None` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 22 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "XXpromptXX": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 23 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "PROMPT": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 24 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[1]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 25 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[2]}", "schema": "", "detail": "", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 26 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "XXschemaXX": "", "detail": "", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 27 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "SCHEMA": "", "detail": "", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 28 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "XXXX", "detail": "", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 29 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "XXdetailXX": "", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 30 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "DETAIL": "", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 31 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "XXXX", "cost_usd": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_an_answer_is_returned_and_recorded_whole` |
| 32 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "XXcost_usdXX": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 33 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "COST_USD": 0.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 34 | `- "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,`<br>`+ "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 1.0,` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 35 | `- "subject": dict(subject or {})}`<br>`+ "XXsubjectXX": dict(subject or {})}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 36 | `- "subject": dict(subject or {})}`<br>`+ "SUBJECT": dict(subject or {})}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 37 | `- "subject": dict(subject or {})}`<br>`+ "subject": dict(None)}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |
| 38 | `- "subject": dict(subject or {})}`<br>`+ "subject": dict(subject and {})}` | killed | `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged` |

## 2026-10-26: the AI day cap's stated boundary, changed lines only, at e87f1dd8

**What changed in the tier since 16c65d1b** (the last proved commit, the section above):
`gateway.ask` reads the cap's day from its one home, `calls.today()` (the stated boundary's
midnight, UTC by default; the operator's order of 2026-10-26 ~07:4x UTC, item 2), where it had
computed the UTC day inline (lines 220 to 222: the comment and `day = today or
calls.today()`), and the module's now-unused `import datetime` is removed. No other function
of the tier changed (`git diff 16c65d1b e87f1dd8` over `gateway.py`, `profiles.py`,
`connection.py` and `redact.py`: 3 lines added, 3 removed, all in `gateway.py`).

**The method**, as the sections above: the mutants on the changed lines only, plus a must-die
canary, in a clean checkout of e87f1dd8, one at a time, the aimed tests
`tests/test_ai_gateway_ask.py`, `tests/test_ai_gateway.py` and `tests/test_ai_day_boundary.py`
(the counter and the gateway counting the stated day), the file restored from its copy and
compared.

**The result: no survivor.** The deploy that carries it waited for this.

| function | mutants | killed | survived | canary | baseline | file restored |
|---|---|---|---|---|---|---|
| `modules.ai.gateway.ask` | 2 | 2 | 0 | killed | passed | identical |
| **all 1** | **2** | **2** | **0** | | | |

### `modules.ai.gateway.ask`

- Baseline: the tests passed on the committed file (4.3 s).
- Canary: the body replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged`.
- Mutants: 2, killed 2, survived 0.

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 318 | `- day = today or calls.today()`<br>`+ day = None` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |
| 319 | `- day = today or calls.today()`<br>`+ day = today and calls.today()` | killed | `tests/test_ai_gateway_ask.py::test_an_unreadable_record_is_refused_in_its_words` |

## 2026-10-27: the AI spend caps with no program maximum, changed lines only, on the change's tree

**What changed in the tier since e87f1dd8** (the last proved change, the section above): the
operator's cap order of 2026-10-27 (C1861). `gateway.day_cap()` is new: the installation's day
cap in US dollars, or None, an admin's explicit "no cap" stored as null, never read from a key
that was not set. `gateway.caps` reads it. `gateway.ask` skips the day cap's comparison when it
is None and says "no day cap is set" in every cap refusal. No other function of the tier
changed (`git diff` over `gateway.py`, `profiles.py`, `connection.py` and `redact.py`: only
`gateway.py`, lines 22 to 23, 59 to 85, 233 to 240 and 247 to 248).

**The method**, as the sections above: the mutants mutmut 3.8.0 generates on those lines, plus
a must-die canary, one at a time, the aimed tests `tests/test_ai_gateway_ask.py`,
`tests/test_ai_gateway.py`, `tests/test_ai_gateway_parts.py`, `tests/test_ai_day_cap.py` and
`tests/test_ai_card.py`, the file restored from its copy and compared. It ran in a throwaway
worktree of e314aec9 with the change applied (its `gateway.py` the one committed with C1861),
before the commit, so the deploy waits for nothing.

**The result: 53 mutants, 51 killed, 2 survived, both equivalent.** Every canary was killed.

| function | mutants | killed | survived | canary | baseline | file restored |
|---|---|---|---|---|---|---|
| `modules.ai.gateway.day_cap` | 9 | 7 | 2 (equivalent) | killed | passed | identical |
| `modules.ai.gateway.caps` | 5 | 5 | 0 | killed | passed | identical |
| `modules.ai.gateway.ask` | 39 | 39 | 0 | killed | passed | identical |
| **all 3** | **53** | **51** | **2** | | | |

**The two survivors are equivalent, listed by hand (CLAUDE.md: never chased with a test).**
Mutants 3 and 5 of `day_cap` change only the fallback argument of
`get_setting("ai_cap_usd_per_day", DEFAULT_CAP_PER_DAY)` (to None, or to nothing). `get_setting`
returns the stored value, else `DEFAULTS.get(key, default)`, and the schema declares this key's
default (1.5, read from `settings_schema.DEFAULTS` on the change's tree), so the argument is
never reached. It is kept as a second statement of "a key never set is never no cap"; were the
schema's default removed, `tests/test_ai_gateway_parts.py`'s stored-value cases would read it.

### `modules.ai.gateway.day_cap`

- Baseline: the tests passed on the file as committed (5.5 s).
- Canary: the body replaced by a raise, **killed** by `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent`.
- Mutants: 9, killed 7, survived 2 (equivalent, above).

| # | change (− committed, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- raw = get_setting("ai_cap_usd_per_day", DEFAULT_CAP_PER_DAY)`<br>`+ raw = None` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 2 | `- raw = get_setting("ai_cap_usd_per_day", DEFAULT_CAP_PER_DAY)`<br>`+ raw = get_setting(None, DEFAULT_CAP_PER_DAY)` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_cap_a_call_is_sent_whatever_today_s_spend` |
| 3 | `- raw = get_setting("ai_cap_usd_per_day", DEFAULT_CAP_PER_DAY)`<br>`+ raw = get_setting("ai_cap_usd_per_day", None)` | survived, equivalent | |
| 4 | `- raw = get_setting("ai_cap_usd_per_day", DEFAULT_CAP_PER_DAY)`<br>`+ raw = get_setting(DEFAULT_CAP_PER_DAY)` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 5 | `- raw = get_setting("ai_cap_usd_per_day", DEFAULT_CAP_PER_DAY)`<br>`+ raw = get_setting("ai_cap_usd_per_day", )` | survived, equivalent | |
| 6 | `- raw = get_setting("ai_cap_usd_per_day", DEFAULT_CAP_PER_DAY)`<br>`+ raw = get_setting("XXai_cap_usd_per_dayXX", DEFAULT_CAP_PER_DAY)` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_cap_a_call_is_sent_whatever_today_s_spend` |
| 7 | `- raw = get_setting("ai_cap_usd_per_day", DEFAULT_CAP_PER_DAY)`<br>`+ raw = get_setting("AI_CAP_USD_PER_DAY", DEFAULT_CAP_PER_DAY)` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_cap_a_call_is_sent_whatever_today_s_spend` |
| 8 | `- if raw is None:`<br>`+ if raw is not None:` | killed | `tests/test_ai_gateway_ask.py::test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 9 | `- return float(raw)`<br>`+ return float(None)` | killed | `tests/test_ai_gateway_ask.py::test_with_no_day_cap_a_call_is_sent_whatever_today_s_spend` |

### `modules.ai.gateway.caps`

- Baseline: the tests passed on the file as committed (4.3 s).
- Canary: the body replaced by a raise, **killed** by `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent`.
- Mutants: 5, killed 5, survived 0: each renames a key of the returned dict (`per_call` or
  `per_day`, to `XX…XX` or upper case) or passes None for the feature, and each is killed by
  `tests/test_ai_gateway_ask.py::test_a_prompt_at_its_bound_is_sent`.

### `modules.ai.gateway.ask`

- Baseline: the tests passed on the file as committed (4.3 s).
- Canary: the body replaced by a raise, **killed** by `tests/test_ai_gateway_ask.py::test_hosted_ai_off_is_refused_whole_and_logged`.
- Mutants: 39 (numbers 300 to 324, 335, 337, 343 to 354), killed 39, survived 0.

| # | change (− committed, + mutant) | killed by |
|---|---|---|
| 300 to 306 | `uncapped = "" if cap["per_day"] is not None else f"; {NO_DAY_CAP_WORDS}"`: None; the condition forced either way; "XXXX"; the key renamed (2); `is None` | `test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` (300, 301, 303, 306), `test_with_no_day_cap_a_cap_s_refusal_says_no_day_cap_is_set` (302), `test_a_prompt_at_its_bound_is_sent` (304, 305) |
| 307 to 311 | `worst = worst_case_usd(model, body)`: None, either argument None or dropped | `test_a_prompt_at_its_bound_is_sent` |
| 312 to 314 | `if worst > cap["per_call"]`: `>=`, the key renamed (2) | `test_a_prompt_at_its_bound_is_sent` |
| 315 to 324 | the per-call refusal: its kind None, dropped or renamed (2); its words None, dropped or the key renamed (2); `worst_usd` None or dropped | `test_a_worst_case_over_the_call_cap_is_refused_with_both_operands` |
| 335, 337, 343, 344 | the unreadable record's refusal: its words None or dropped; `spent["error"]` renamed (2) | `test_an_unreadable_record_is_refused_in_its_words` |
| 345 to 354 | `if cap["per_day"] is not None and spent["usd"] + worst > cap["per_day"]`: `or`; the keys renamed (6); `is None`; `-` for `+`; `>=` | `test_a_prompt_at_its_bound_is_sent` (345, 346, 347, 350, 351, 353, 354), `test_the_day_cap_is_refused_with_its_three_operands` (348, 349), `test_a_days_spend_reaching_the_cap_exactly_is_sent` (352) |

(All in `tests/test_ai_gateway_ask.py`. The machine log, one JSON line per step, is scratch
tooling, as above.)

## 2026-10-27: an SDN controller's answer masked whole, changed lines only, on the change's tree

**What changed in the tier:** `modules/sdn/drivers/base.py`'s `ControllerDriver._scrub`, the
masking of every answer an SDN controller gives (S1). It replaced the connection's own
credential values in every string but ran `redact_text` on the `error` and `detail` words
alone; the masking scan (tests/test_url_userinfo_masked.py, with `_scrub` added as an entry
point) found a URL's user part in a list's string unmasked. Now every string is masked: its
credential values replaced, then `redact_text` (`return redact_text(node) if node else node`),
and the walk's result returned (`return walk(answer)`, the separate `error`/`detail` pass gone).

**The method:** `_scrub` is a class method, which the harness's function finder does not reach,
so each mutant of the changed lines was applied by hand (`scrub_mut.py`, scratch tooling), one
at a time, in a throwaway worktree of the working state (`scripts/nmas-control`, the untracked
SDN files staged there as the gate's snapshot does), the aimed tests run with `-x`:
tests/test_url_userinfo_masked.py, tests/test_sdn_drivers.py, tests/test_sdn_ryu.py,
tests/test_sdn_collect.py.

**The result: 5 mutants, 5 killed, the canary killed, one equivalent.**

| mutant | change | outcome | killed by |
|---|---|---|---|
| baseline | none | passed (567) | |
| canary | the body replaced by a raise | killed | `test_every_masking_entry_point_masks_a_url_s_user_part[modules/sdn/drivers/base.py:_scrub]` |
| no_mask | `return node` (no `redact_text`) | killed | the same |
| cond_inverted | `if not node` | killed | the same |
| no_walk | `return answer` | killed | the same |
| walk_none | `return walk(None)` | killed | the same |
| mask_raw | a line after the `return` | equivalent | (unreachable: the hand-written mutant put a statement after the return, so nothing changed) |

The machine log is scratch tooling, as above.

## 2026-10-27: one press, one provider call (C1854) with the operator's request identity, changed lines only, on the change's tree

**What changed in the tier:** the gateway's egress path (`modules/ai/gateway.py` `ask`, `from_row`,
the new `_joined`; `modules/ai/presses.py`, new: `_sha`, `request_digest`, `current_press`,
`_prune`, `_done_call`, `_join`, `once`, `_Slot`), `modules/identity.py`'s new `access_scope`, and
`modules/ai/calls.py`'s `spent_usd`. A press carries a key; a key already seen returns its call;
an identical request in flight is joined; the request's identity is explicit (the operator's
design, 2026-10-27 ~06:3x UTC: feature, network, subject, prompt version, model and the
requester's access scope, `presses.IDENTITY`); a join across access scopes is refused
(`other_scope`, recorded, nothing returned or sent); each joiner has its own row in the record of
AI calls (verdict `joined`, cost 0, the call it joined), which replaced `calls.record_use` on the
call. One defect found by the check and fixed: `request_digest` dumped with `ensure_ascii=False`,
so a lone surrogate in a call's data raised before anything was recorded; it is `ensure_ascii=True`,
which is also what the adapter sends.

**The method:** `scratchpad/hand_check.py` over each top-level function holding changed lines
(the changed lines' mutants and a canary that must die), in a throwaway worktree of the change
(ec01d2d5 plus C1852's commit plus this change), the aimed tests: tests/test_ai_presses.py,
tests/test_explain_kept.py, tests/test_ai_gateway_ask.py, tests/test_ai_gateway.py,
tests/test_ai_gateway_parts.py, tests/test_identity.py, tests/test_history_ai_calls.py. `_Slot`'s
methods, which the harness's function finder does not reach, by hand (`slot_mut.py`).
`history_sources.ai_calls`'s changed lines draw History rows (not the tier); its harness run was
stopped at 18 GiB (the harness builds every mutant of a large module in memory) and its lines are
held by four hand controls instead (the join drawn as an ordinary call; its outcome not the
call's; its row opening itself; no "Joined by").

**The result: every non-equivalent mutant killed; every canary killed; every file restored
identical.**

| function | mutants | killed | equivalent (survived) |
|---|---|---|---|
| presses `_sha` | 8 | 6 | 2 |
| presses `request_digest` | 34 | 32 | 2 |
| presses `current_press` | 32 | 29 | 3 |
| presses `_prune` | 13 | 13 | 0 |
| presses `_done_call` | 11 | 11 | 0 |
| presses `_join` | 44 | 44 | 0 |
| presses `once` | 146 | 135 | 11 |
| gateway `ask` (changed lines) | 67 | 67 | 0 |
| gateway `from_row` | 57 | 51 | 6 |
| gateway `_joined` | 38 | 34 | 4 |
| identity `access_scope` | 38 | 37 | 1 |
| calls `spent_usd` | 24 | 24 | 0 |
| `_Slot` (by hand, with two canaries) | 9 | 8 | 1 |

**Each equivalent, and why nothing observable changes:**
- `_sha`: the codec named `"UTF-8"` (codec names are case-insensitive); the separator `b"XX\0XX"`
  (within one program equal parts hash equal and different parts different; nothing outside the
  process computes the digest).
- `request_digest`: `ensure_ascii` omitted, twice (`True` is the default).
- `current_press`: `or "XXXX"` (four characters still fail `KEY_SHAPE`, so the press has no key);
  the `"XXkey-XX"` and `"KEY-"` prefixes (nothing reads slot names by prefix; both still differ
  from `req-`).
- `once`: the "running" marks on the request and key slots (a marker is read only after its lock
  is taken, and only `done` with a string id is compared, so any other state reads as no finished
  call); `slots[1]` marked running (differs only when a holder died after a `done` naming a call
  missing from the record, where the press still makes its own call with one true warning);
  `or "XXXX"` on the call id (every `make()` result carries a non-empty one).
- `from_row`: the `id` default, three (the row comes from `calls.find(id)`, which matches on it);
  `"unknown"`, two (every recorded row has a verdict); the detail's `or "XXXX"` (every failure's
  detail is non-empty).
- `_joined`: the explicit cost 0 dropped (the row's own `cost_usd` is 0.0, no send having priced
  it); the `recorded` default, three (`calls.record` always returns `recorded`).
- `access_scope`: the defensive `except` (`request_identity()` and `viewer()` already catch
  everything).
- `_Slot.release` without its unlock: `os.close` of the slot's only descriptor releases its
  `flock`. (`claim_never_times_out` is killed by the process bound, the slot-held test never
  returning, exit 124 at `NMAS_TEST_TIMEOUT=60`, not by an assertion.)

The machine logs are scratch tooling (`hc-c1852.jsonl`, `c1854-kill3.jsonl`).

## 2026-10-27: secrets compared by keyed hash (C1693, C1792), on the change's tree

**What changed in the tier:** a new module, `modules/secret_compare.py` (C1792's design, built
for C1693's Normalise proof; C924 reuses it), which reads the values in masked positions and
compares them by HMAC under a per-process key; `modules/nsot/intent_normalise.py`'s
`_masked_compared`, which hydrates each document's secrets from the credential store and
renders the true configuration to hand it the values; and `modules/nsot/hostvars.py`'s
`write_committed_text`, the leak check before committed intent is written, whose changed lines
now check the text given and the canonical text written.

**The method.** In a throwaway worktree of the working state (`scripts/nmas-control`), one
function at a time. `secret_compare.py` is small: the harness (`hand_check.py`, mutmut 3.8.0's
generator) ran every mutant of each function, with tests/test_secret_compare.py. The two larger
modules were not given to the harness (it builds every mutant of the whole file in memory):
their changed lines were mutated by hand (`c1693_hand_mutants.py`, scratch tooling), each
mutant one exact replacement, the aimed tests run with `-x` (tests/test_intent_normalise.py for
`_masked_compared`; tests/test_hostvars_secrets.py, tests/test_intent_round_trips.py and
tests/test_intent_normalise.py for `write_committed_text`).

**The result.** Every canary killed. Every non-equivalent survivor killed by a test written for
it, and the run repeated.

| function | mutants | killed | equivalent | canary |
|---|---|---|---|---|
| `secret_compare._digest` | 9 | 8 | 1 | killed |
| `secret_compare.masked_values` | 34 | 34 | 0 | killed |
| `secret_compare._masked_lines` | 17 | 16 | 1 | killed |
| `secret_compare._same` | 11 | 11 | 0 | killed |
| `secret_compare.compare` | 88 | 88 | 0 | killed |
| `intent_normalise._masked_compared` (by hand) | 12 | 12 | 0 | killed |
| `hostvars.write_committed_text`, changed lines (by hand) | 6 | 5 | 1 | killed |

**Survivors killed by new tests:** `compare`'s `continue` made `break` and the `paired` entry's
key renamed (`test_an_unpaired_line_does_not_stop_the_lines_after_it`); the unpaired lines'
sort key dropped or made constant (`test_the_unpaired_are_in_order_by_side_then_line`);
`masked_values`' known-value label given a default (four mutants: removed by reading the table
by its key, which the pattern is built from); `_masked_compared`'s template name dropped
(`test_the_template_bound_to_the_device_is_the_one_compared`), the profile skipped
(`test_what_the_profile_adds_is_compared_too`), the platform taken from the inventory row
(`test_the_document_s_own_platform_is_rendered`), each document rendered twice or one
compared with itself (`test_each_document_is_rendered_with_its_own_values`); and
`write_committed_text`'s second leak check dropped
(`test_a_secret_spelled_in_escapes_is_refused_in_the_text_written`: a stored value hidden in
YAML escapes passes the first check and is written plainly by the serialiser).

**Equivalents, with why:**
- `_digest`: `"utf-8"` made `"UTF-8"`: Python's codec names are case-insensitive.
- `_masked_lines`: `(text or "")` made `(text or "XXXX")`: the line `XXXX` holds no masked
  value, so an empty text yields no masked line either way.
- `write_committed_text`: `canonical(text, hostname)` made `canonical(text)`: the name only
  words `canonical`'s refusal, which this path cannot reach (the leak check before it refuses a
  `secrets` block, and the document is otherwise its own serialisation).

The machine logs (one JSON line per step for the harness, one line per mutant by hand) are
scratch tooling, as above.

## 2026-10-27: AI cost safety, rules 1 to 5 and 9 (C1843): every call's trigger, the background switches and their caps, rebased on C1854's change, on the change's tree

**What changed in the tier:** two new modules and the gateway's spending path. `modules/ai/triggers.py`:
every AI call names its trigger (a person's press inside a verified request, an evaluation run,
or a background job on a finding deterministic code made), and `check` refuses one that names
none, or a malformed one, before the allowance, the key or the record is read.
`modules/ai/background.py`: background features are off by default per network; `admit` asks
whether the feature is on for its network, and `over_cap` asks whether the feature's spend today
and this month, plus this call's worst case, fits its own caps. The gateway: `ask` checks the
trigger first, then `admit` before the key; `_capped_send` asks `over_cap` after the
installation's day cap. `modules/ai/calls.py` gains the windowed reads the caps rest on:
`day_start`, `rows_since`, `day_rows` and `spent_usd`.

**The method:** `hand_check.py` (mutmut 3.8.0's generator) in a throwaway worktree of the change
(717a1c72, plus C1854's change, plus C1843). It ran one function at a time, with a canary that
must die for each, one pytest at a time. The functions: the gateway's `ask` and `_capped_send`
(changed lines); every function of `triggers`; background's `switches`, `entry_of`, `enabled`,
`caps_of`, `admit` and `over_cap`; and calls' four reads (changed lines). The aimed tests:
tests/test_ai_triggers.py, test_ai_background.py, test_ai_spend.py, test_ai_gateway.py,
test_ai_gateway_ask.py, test_ai_gateway_parts.py, test_ai_presses.py, test_ai_day_boundary.py.
Background's estimate and the admin's actions (`_frequency`, `measured_cost`, `estimate`,
`turn_on`, `turn_off`, `set_caps`, `_caps`, `_write`) send nothing, so they were outside the
check. A cap they write reaches a call only through `caps_of` and `over_cap`, which were
checked. Each survivor judged non-equivalent then got a test. To prove each kill, the survivor's
own line was applied by hand in a throwaway worktree of the working state
(`scripts/nmas-control`, `c1843_prove.py`), its aimed test run, and the failing test's name read:
66 survivors, 66 killed.

**The result: every non-equivalent mutant killed, every canary killed, every file restored
identical; no defect in the code.**

| function | mutants | killed by the suite | killed by a new test | equivalent |
|---|---|---|---|---|
| gateway `ask` (changed lines) | 39 | 39 | 0 | 0 |
| gateway `_capped_send` (changed lines) | 28 | 25 | 3 | 0 |
| triggers `person` | 4 | 4 | 0 | 0 |
| triggers `evaluation` | 12 | 11 | 0 | 1 |
| triggers `background` | 18 | 16 | 2 | 0 |
| triggers `actor_of` | 22 | 19 | 0 | 3 |
| triggers `_refused` | 7 | 7 | 0 | 0 |
| triggers `_person` | 38 | 33 | 5 | 0 |
| triggers `_evaluation` | 22 | 19 | 3 | 0 |
| triggers `_background` | 93 | 85 | 8 | 0 |
| triggers `check` | 32 | 32 | 0 | 0 |
| background `switches` | 7 | 5 | 0 | 2 |
| background `entry_of` | 14 | 13 | 1 | 0 |
| background `enabled` | 12 | 8 | 2 | 2 |
| background `caps_of` | 23 | 23 | 0 | 0 |
| background `admit` | 21 | 17 | 4 | 0 |
| background `over_cap` | 95 | 85 | 10 | 0 |
| calls `day_start` (changed lines) | 18 | 15 | 1 | 2 |
| calls `rows_since` (changed lines) | 34 | 19 | 15 | 0 |
| calls `day_rows` (changed lines) | 29 | 17 | 12 | 0 |
| calls `spent_usd` (changed lines) | 8 | 8 | 0 | 0 |
| **all** | **576** | **500** | **66** | **10** |

**Survivors killed by new tests** (in tests/test_ai_background.py unless named):
- `_capped_send`: the feature's caps judged on no day (so on the clock's day, not the day the
  gateway counts), and the refusal's worst case dropped from its row
  (`test_the_features_caps_count_on_the_calls_own_day_and_record_its_worst_case`).
  `over_cap`'s day dropped is killed by the same test.
- triggers `background`: a trigger naming no network given `list_slug("")`, which is
  `"default"` (it would spend under the Default list), or a made-up name
  (`test_a_background_call_naming_no_network_names_none_and_is_refused`).
- triggers `_person`, `_evaluation`, `_background`, five places: the taken trigger's `why` renamed
  or non-empty (tests/test_ai_triggers.py
  `test_a_trigger_taken_says_no_why_and_names_itself`). `_person`'s refusal reworded
  (`test_a_person_trigger_naming_an_evaluation_says_each_kind_names_its_own`). `_background`'s
  `isinstance` guard on the feature made always true, so a list raised `TypeError`, and its
  network test's `or` made `and`, so `7` reached `list_slug`
  (`test_a_background_trigger_whose_names_are_not_text_is_refused_not_raised`). The known
  features' and finding kinds' separators reworded
  (`test_the_refusals_list_every_feature_and_finding_kind`).
- `entry_of`: the `on is True` test made always true, so `{"on": false}`, `"true"`, `1` or no
  `on` read as on (`test_a_switch_stored_anything_but_on_true_admits_nothing`).
- `enabled`: the sort key made `(feature, feature)` or `(network, entry)`
  (`test_the_switches_on_are_listed_by_network_then_feature`).
- `admit`: the unreadable switches' words (the exception's type, the feature named)
  (`test_switches_that_cannot_be_read_are_said_and_refused`).
- `over_cap`: a switch turned off mid-call says `admit`'s words, not the fallback's, and its row
  names no cap (`test_a_switch_turned_off_mid_call_says_admits_words_and_names_no_cap`). An
  unreadable record's refusal names the day cap
  (`test_an_unreadable_record_stops_the_feature_on_its_day_cap`). `>` made `>=`, which refused a
  call that brings the spend exactly to the cap. The cap is what may be spent, and the
  installation's day cap uses `>` too
  (`test_a_call_that_brings_the_spend_exactly_to_the_cap_is_sent`; binary fractions keep the
  sum exact). The month's refusal said "today", or a reworded "this month"
  (`test_the_month_caps_refusal_names_this_month`; the existing month test skips on a month's
  first day, and this one names its own day).
- calls `day_start`: `astimezone(None)`, the host's local zone in place of UTC
  (tests/test_ai_day_boundary.py
  `test_a_days_start_is_said_in_utc_whatever_the_hosts_zone`, with `TZ=Asia/Tokyo`). Not a
  defect in the code, which converts to UTC. The mutant also changed no figure: every consumer
  compares instants or takes `.timestamp()`, and the mutant survived the suite on a host in
  MDT. The test holds the docstring's promise for a caller that writes the start with a "Z".
- calls `rows_since` (tests/test_ai_spend.py): the store's name dropped, so a record moved to
  the records database read the file left behind
  (`test_rows_since_reads_the_records_database_once_the_record_moved_there`). `skip_unparsable`
  dropped or false, so one torn line made every spend figure, and so every cap, unreadable
  (`test_rows_since_skips_a_torn_line_as_the_whole_read_does`). The unreadable check inverted,
  or matched against a misspelled state, and the log line's every part (11 mutants; two of them
  raised `KeyError` on an unreadable record)
  (`test_an_unreadable_record_is_said_and_logged_once`). The inverted check changes only the
  log: the answer is the store's either way.
- calls `day_rows` (tests/test_ai_spend.py): the zone asked dropped from the window's start or
  the row's day, so a zone east of UTC lost its day's first hours
  (`test_a_days_rows_are_read_in_the_zone_asked`). A day that is no date answered in another
  shape, which `spent_usd` then indexed
  (`test_a_day_that_is_no_date_holds_no_row`, nine mutants).

**Equivalents, with why:**
- triggers `evaluation`: `actor or ""` made `actor or "XXXX"`. `XXXX` does not start with
  `evaluation:`, so the run is `""` either way.
- triggers `actor_of`, three: the `or ""` defaults for `by`, `run` and `job` made `"XXXX"`.
  `actor_of` is called only from `check`, after the kind's own validation, so each is a
  non-empty string there: `by` a verified person, `run` matching the run's shape, `job` matching
  `_ID`.
- background `switches`, two: `get_setting(SETTING, {})` with its default `None` or omitted.
  The `or {}` after it reads both as `{}`.
- background `enabled`, two: the sort key `None` or omitted. The tuples' first two members
  (network, feature) are a dict's keys and never tie, so the entry is never compared and the
  order is the same.
- calls `day_start`, two: `datetime.time(0, 0)` made `time(0)` or `time(0, )`, which equal it.

The machine logs (`hc-c1843.jsonl`, one JSON line per step; `c1843-prove.jsonl`, one line per
survivor applied by hand) are scratch tooling, as above.

## 2026-10-27: an alert rule's change recorded masked (C1886), the masking lines only, by hand

**What touches the tier:** `modules/alert_rule_changes.py` keeps each alert rule change in a
records store; the row is masked by `redact.redact_payload` before it is kept, and a rule's
current facets are masked before they are compared with the kept ones, so a secret in a label
is never stored and a masked value never reads as moved. It changes no masking code; the two
lines that apply it are the tier's here.

**The method:** the narrowed hand check (PHASE8_PLAN 15.12): each mutant applied as its exact
line in a `scripts/nmas-control` throwaway worktree of the change, then
tests/test_alert_rule_changes.py (`scratchpad/c1886_hm.py`).

| mutant | result | killed by |
|---|---|---|
| the kept row unmasked (`kept = dict(row)`) | killed | `test_a_secret_in_a_label_is_kept_masked_and_never_reads_as_moved` |
| the current facets compared unmasked | killed | the same test |
| canary: the record step raises | killed | `test_two_reads_record_a_baseline_then_the_change_once` |

**The result: every mutant killed; the canary killed; the working tree untouched (nmas-control's
fingerprint).**

## 2026-10-27: SDN classify_threat's egress gates (S7), by hand

**What touches the tier:** `closed_loop.classify_pack` sends a detection's flows and port rates
(the topology class) to the provider through `gateway.ask`. In front of the call it refuses a
pack whose hash moved, a network carrying a classification marking, and a network whose topology
class is off; each refusal sends nothing. No line of `gateway.py` or `triggers.py` changed; the
background feature `sdn_classify` (`background.FEATURES`) is declared, and the gateway still
refuses it as `feature_off` until an admin turns it on (its controls: the feature undeclared
fails 6 tests).

**The method:** the narrowed hand check (PHASE8_PLAN 15.12): each mutant applied as its exact
lines in a `scripts/nmas-control` throwaway worktree, then tests/test_sdn_classify.py and
tests/test_sdn_classify_cases.py (`scratchpad/s7_hm.py`).

| mutant | result | killed by |
|---|---|---|
| the marking ignored (`if False:`) | killed, by a test written for it | `test_a_network_carrying_a_classification_marking_sends_nothing` |
| the marking inverted | killed | 25 tests (every call refused) |
| the topology gate ignored | killed | `test_the_topology_class_off_sends_nothing` |
| the topology gate inverted | killed | 25 tests |
| the pack's hash ignored | killed | `test_a_pack_changed_since_it_was_kept_is_refused_and_nothing_is_sent` |
| canary: the marking step raises | killed | 25 tests |

**The result: every mutant killed (the marking's first run survived; the test above was written
and the mutant run again); the canary killed.**

## 2026-10-27: a background feature's approval lasts 14 days (Settings › AI, C1843), by hand

**What touches the tier:** `modules/ai/background.py`, the gateway's switch question. Board
AI3's decision 5 (docs/STANDING_APPROVAL_LOG.md, "Boards AI1 to AI5") makes an approval last
14 days: `approval_ends` (the switch's `at` plus `APPROVAL_DAYS` days; None for an `at` Mercury
did not write) and `in_force` are new; `entry_of` and `enabled` answer only a switch in force,
so `admit` refuses a call whose approval ended (`feature_off`, naming when it ended). Every
change makes the gateway refuse more, never less. `turn_off` (sends nothing) now removes a
switch whose approval ended.

**The method:** the narrowed hand check (PHASE8_PLAN 15.12): each mutant applied as its exact
line in a `scripts/nmas-control` throwaway worktree, then tests/test_settings_ai_v2.py and
tests/test_ai_background.py (`scratchpad/settings_ai_controls.py`).

| mutant | result | killed by |
|---|---|---|
| `in_force`: `<` made `<=` (in force at its end) | killed | `test_an_approval_ends_after_14_days_and_the_gateway_refuses_naming_its_end` |
| `approval_ends`: `at - 14 days` | killed | 21 tests |
| `approval_ends`: one day, not 14 | killed, by the test made independent of `approval_ends` | the same test (its first run survived: it counted the end with `approval_ends` itself) |
| `approval_ends`: an unreadable `at` in force for ever | killed, by a test written for it | `test_a_switch_with_no_time_mercury_wrote_is_never_in_force` (4 cases) |
| `entry_of` ignores the approval's end | killed | `test_an_approval_ends_after_14_days_and_the_gateway_refuses_naming_its_end` |
| `enabled` ignores the approval's end | killed | the same test |
| `admit`'s ended words dropped | killed | the same test |
| `turn_off` reads only a switch in force | killed | `test_turn_off_removes_a_switch_whose_approval_ended` |
| canary: `in_force` raises | killed | 31 tests |

**The result: every mutant killed (two first survived; the test above was made independent and
one written, and both run again); the canary killed.**

## 2026-10-27: a background call's network asked by its one id (C1945), by hand

**What touches the tier:** `modules/ai/background.py`, the gateway's switch question. `_network`
now asks `listref.network_id` (C1903's resolver, which raises for a name no network answers to)
in place of `listref.resolve` (which derives a slug for any name and never raised, so its "not a
network Mercury holds" refusal could not fire). `admit` asks it first: a trigger naming a
network Mercury does not hold is refused naming the name and the registered networks, and one
naming another spelling of a network is refused naming its id, before any switch is read. Every
change makes the gateway refuse more, never less: before it, a switch stored on under a name no
network answers to admitted its call.

**The method:** the narrowed hand check (PHASE8_PLAN 15.12): each mutant applied as its exact
line in a `scripts/nmas-control` throwaway worktree of the change, then
tests/test_ai_background.py, tests/test_settings_ai_v2.py, tests/test_sdn_classify.py and
tests/test_ai_spend.py (`scratchpad/bfix_hm.py`). The baseline passed (137 tests).

| mutant | result | killed by |
|---|---|---|
| `_network` back to `listref.resolve(network).slug` | killed | `test_an_unknown_feature_or_network_is_refused`, `test_a_background_call_for_a_network_mercury_does_not_hold_is_refused_naming_it` |
| `admit` does not ask the network (`canonical = trigger.get("network")`) | killed | `test_a_background_call_for_a_network_mercury_does_not_hold_is_refused_naming_it`, `test_a_background_call_naming_another_spelling_of_a_network_is_refused_naming_its_id` |
| the network's refusal admits (`return ""`) | killed | `test_a_background_call_for_a_network_mercury_does_not_hold_is_refused_naming_it` |
| the spelling check removed (`if False:`) | killed | `test_a_background_call_naming_another_spelling_of_a_network_is_refused_naming_its_id` |
| the spelling check inverted (`==`) | killed | 23 tests |
| canary: `_network` raises | killed | 80 tests |

**The result: every mutant killed; the canary killed; the working tree untouched (nmas-control's
fingerprint).**

## 2026-10-27: the AI calls record's window kept per process (C1973), by hand

**What touches the tier:** `modules/records_migrate.py`, the read every spend figure is taken from
(`calls.rows_since` → `day_rows` → `spent_usd`, which the gateway's day and month caps and the
background features' caps compare against). `store_rows_since` now reads the file through
`_tail_rows_kept`: the window's rows are kept per process, and a later read parses only the lines
appended since, after checking that the file is the same one (device and inode), no shorter, and
unchanged in its last `KEPT_EDGE` bytes before the kept end; otherwise it reads the file whole
again. A line is kept only once its newline is written. Each kept row leaves out the keys the
caller names (`calls.WINDOW_WITHOUT`, the request as sent): a month of whole rows measured 363 MiB
in a process on the host. The cap's risk is an undercount, which would let a call past its cap, so
each mutant below makes the kept answer differ from a whole read's, or a request survive.

**The method:** the narrowed hand check (PHASE8_PLAN 15.12): each mutant applied as its exact
line in a `scripts/nmas-control` throwaway worktree of the change, then
tests/test_v2_page_work_budget.py, tests/test_ai_spend.py, tests/test_ai_gateway.py,
tests/test_ai_background.py and tests/test_records_db.py (`scratchpad/kept_hm.py`). The baseline
passed (176 tests).

| mutant | result | killed by |
|---|---|---|
| the file's identity not compared (a replaced file answered from the kept rows) | killed | `test_a_file_replaced_by_another_is_read_whole` |
| the kept window's floor not compared (an older window answered from a newer kept one) | killed | `test_the_features_month_cap_stops_it`, `test_the_month_caps_refusal_names_this_month` |
| the edge not compared (`and True`) | killed | `test_the_windows_work_is_the_windows_not_the_records` |
| a half-written line taken (`whole = len(added)`) | killed | `test_a_line_half_written_at_a_read_is_counted_once_it_is_whole` |
| the kept end not advanced (appended rows counted again) | killed | `test_the_kept_read_answers_what_a_whole_read_answers` |
| an appended row from before the floor kept (the window not ended there) | killed | `test_a_row_appended_from_before_the_window_ends_it_as_a_whole_read_does` |
| a narrower window not cut at its own floor (`_window`'s `if False:`) | killed | `test_a_row_appended_from_before_the_window_ends_it_as_a_whole_read_does` |
| the window's start made strict (`at > since`) | killed | `test_the_window_is_exactly_what_a_whole_read_filtered_by_time_gives` |
| the first read keeps the request | killed | `test_a_windowed_call_holds_no_request_and_a_found_call_does` |
| an appended row keeps the request | killed | `test_a_windowed_call_holds_no_request_and_a_found_call_does` |
| `_without` keeps every key | killed | `test_a_windowed_call_holds_no_request_and_a_found_call_does` |
| `calls.rows_since` passes no `drop` | killed | `test_a_windowed_call_holds_no_request_and_a_found_call_does` |
| the size not compared (`st.st_size >= k["end"]` removed) | survived: equivalent | a file shorter than the kept end gives fewer than the compared bytes at the edge (`_edge` reads from `end - KEPT_EDGE` to `end`, or from 0 when `end` is under `KEPT_EDGE`), so the edge comparison already sees every shortening |
| canary: `_tail_rows_kept` raises | killed | 45 tests |

The first run, before the request was left out and the four tests named above were added, had
four survivors (identity, size, half-written line, out-of-order row) and the request kept per
process; the tests and the drop are what this change adds to the agent's version.

**The result: every mutant killed but one equivalent, named; the canary killed; the working tree
untouched (nmas-control's fingerprint).**

## 2026-10-27: SDN's response policy in what the classifier is sent, and a normal-traffic collection classified (the Lab 8 walk's objectives 3.1 and 2.3), by hand

**What touches the tier:** `modules/sdn/closed_loop.py`, what leaves the host for the AI
provider. (1) The response policy (`policy`, `policy_refusal`): the catalogue the model is sent
(`catalogue_for_ai(allowed)`, through `request_blocks`) lists only the actions the network allows
for the detection's rule, and `none`; an unreadable policy allows nothing and sends nothing. (2)
`prepare_collection`, a new request shape: one live collection with no detection (prompt
`sdn_classify.v2`), behind the same gates as `classify_pack` (the classification marking, the
topology class, the limits, the policy), plus a refusal for another network's collection or one
that read no switch; the 50 busiest flows sent and the rest counted; the call made only by
`scripts/nmas-sdn-classify-normal`, as an evaluation.

**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it: each
mutant applied as its exact line in a `scripts/nmas-control` throwaway worktree, then the aimed
tests (tests/test_sdn_policy.py, tests/test_sdn_classify_normal.py, tests/test_sdn_response_log.py
and the SDN classify tests); a must-die canary first for each part.

**Part 1, the policy in what is sent.** Canary: `request_blocks` returns `{}`: killed, 38 tests.

| mutant | result | killed by |
|---|---|---|
| H1 the catalogue sent unfiltered | killed | tests/test_sdn_policy.py's two catalogue-sent tests; tests/test_sdn_classify_normal.py's catalogue test |
| H2 classify sends every action | killed | tests/test_sdn_policy.py's two catalogue-sent tests |
| H3 classify's policy gate skipped | killed | `test_a_policy_that_cannot_be_read_allows_nothing_and_sends_nothing` |
| H4 the check's policy test skipped | killed | `test_a_drop_for_a_scan…`, `test_in_the_loop_the_refused_drop…` |
| H5 the refusal's comparison skipped | killed | 4 tests in tests/test_sdn_policy.py (preview, confirm, check, loop) |
| H6 the unreadable branch skipped | killed | `test_a_policy_that_cannot_be_read_allows_nothing…` |
| H7 the policy's read fails open | killed | both fail-closed tests |
| H8 the names not sent | killed | `test_the_request_says_no_rule_fired…` |
| H9 `none` answers no rule | survived, then killed by the test added for it | `test_sdn_lab_s_policy_sends…` |
| H10 a flow piece loses its packet counts | killed | `test_a_busy_collection_sends_its_busiest_flows…` |

**Part 3, a collection classified.** Canary: the request's data emptied: killed, 6 tests.

| mutant | result | killed by |
|---|---|---|
| N1 every flow sent | killed | the busy-collection test |
| N2 the detection piece cites the flows | killed | `test_the_request_says_no_rule_fired…` |
| N3 the DPIDs not added to the names | killed | the request test, the threat test |
| N4 the marking gate skipped | killed | the gates test |
| N5 the topology gate skipped | killed | the gates test |
| N6 the policy gate skipped | killed | the gates test |
| N7 the no-switch gate skipped | killed | the no-switch and other-network test |
| N8 the network gate skipped | killed | the no-switch and other-network test |
| N9 the catalogue every action | killed | `test_the_catalogue_sent_is_the_actions_the_network_allows` |
| N10 prompt v1 used | killed | the request test |
| N11 a threat never reported | killed | the threat test, the runs test |
| N12 the call not an evaluation | killed | 6 tests |

**The result: every mutant killed (H9 after its test was added); both canaries killed; the
working tree untouched (nmas-control's fingerprint).**

## 2026-10-27: the classifier's catalogue in the policy's order, its default marked (C1988), by hand

**What touches the tier:** `modules/sdn/closed_loop.py`, `catalogue_for_ai`: what the
classifier is sent in its cached context. The allowed actions are listed in the network's policy
order (they were in the catalogue's), the first marked `default: true` and the others `false`,
`none` last and unmarked; duplicates and ids not in the catalogue dropped. Prompt v3 (a new file,
`prompts/sdn_classify.v3.md`, not adopted by this change) tells the model to take the action
marked default. Nothing new is sent but the mark; nothing the policy disallows is sent, as before.

**The method:** the narrowed hand check (PHASE8_PLAN 15.12): each mutant applied as its exact
line in a `scripts/nmas-control` throwaway worktree of the change, then tests/test_sdn_policy.py,
tests/test_sdn_classify.py, tests/test_sdn_classify_normal.py, tests/test_sdn_loop_live.py and
tests/test_sdn_classify_cases.py (`scratchpad/cat_hm.py`). The baseline passed (126 tests).

| mutant | result | killed by |
|---|---|---|
| the catalogue's order (`[k for k in CATALOGUE if k in allowed]`) | killed | `test_the_catalogue_is_sent_in_the_policy_s_order_its_default_first_and_marked` |
| unfiltered (every catalogue action) | killed | 4 tests: SDN lab's policy sends only the rate limit, the default policy's two actions, the order test, and one more |
| no action marked default | killed | the order test |
| every action marked default | killed | the order test |
| the last action marked default | killed | the order test |
| canary: `catalogue_for_ai` raises | killed | 76 tests |

**The result: every mutant killed; the canary killed; the working tree untouched (nmas-control's
fingerprint).**

## 2026-10-27: prompt v3 adopted for the SDN classifier (C1988), by hand

**What touches the tier:** `modules/sdn/closed_loop.py`, `CLASSIFY_PROMPT` from v1 to v3: the
prompt text the loop's and the screen's classify send (prompts/sdn_classify.v3.md, committed and
hand-checked with the catalogue's order in the entry above; measured before adoption, C1988).

**The method:** each mutant its exact line in a `scripts/nmas-control` throwaway worktree, then
tests/test_sdn_policy.py, tests/test_sdn_classify.py and tests/test_sdn_classify_cases.py
(`scratchpad/adopt_hm.py`); the baseline passed (72 tests).

| mutant | result | killed by |
|---|---|---|
| back to v1 | killed | `test_the_adopted_prompt_is_v3_and_the_request_carries_it`, both case files' prompt test |
| canary: a version with no file (99) | killed | 32 tests |

**The result: both killed; the working tree untouched (nmas-control's fingerprint).**

## 2026-10-27: the normal-traffic classification sends the loop's prompt (Lab 8 objective 2.3), by hand

**What touches the tier:** `modules/sdn/closed_loop.py`, `COLLECTION_PROMPT` from v2 (a prompt
written for this path alone) to `CLASSIFY_PROMPT` (v3, the loop's): the operator's order, since
2.3 asks whether the classifier the loop uses false-positives on normal traffic. The request is
unchanged but its system text.

**The method:** each mutant its exact line in a `scripts/nmas-control` throwaway worktree, then
tests/test_sdn_classify_normal.py and tests/test_sdn_policy.py (`scratchpad/coll_hm.py`).

| mutant | result | killed by |
|---|---|---|
| back to v2 | killed | `test_the_request_says_no_rule_fired_and_every_id_sent_may_be_cited` |
| canary: a version with no file (99) | killed | 7 tests |

**The result: both killed; the working tree untouched (nmas-control's fingerprint).**

## 2026-10-28: the caps reserved atomically (C2039) and the provider's token count (C1898), by hand

**What touches the tier.** (1) C2039, the operator's decision: `gateway._capped_send` reserves
each call's worst case against every cap it is held to (the day cap; a background feature's
day and month caps) under one cross-process lock (`filestore.PathLock` on
`ai_reservations.json`, beside the record of AI calls), the spend read inside the lock, and
settles it once the call's row is recorded, whatever the outcome (a `finally`; an exception
records the worst case as its cost). New: `modules/ai/reservations.py` (`_read`, `_write`,
`in_flight`, `reserve`, `settle`, `open_reservations`); `gateway.send_bound_s`,
`reservation_ttl_s` (2.5 times the adapter's longest call, 235 s: 587.5 s); `_received` (the
answer's half of the old `_capped_send`, unchanged lines); `background.over_cap`'s `reserved`.
(2) C1898, the operator's decision: the provider's count of the masked request
(`anthropic_adapter.count_body`, `count_tokens`: `POST /v1/messages/count_tokens`, its own
bound, never retried) is what the prompt's bound and the worst case are judged on, recorded on
the row (``prompt_count``); when it is not had, the fallback estimate at 1.8 characters a
token (`CHARS_PER_TOKEN`, from 3.0; `tokens_of_chars`, `CALIBRATION`), said. New:
`gateway.Counter` (`measure`), `counter` (a selector's counter, counting only where the call's
own gates pass); `ask`'s measurement and its refusal's words; `worst_case_usd`'s `tokens`;
`nl_query.select_context` and `explain.budgeted` measure by the counter (data leaves the host
to be counted, so the counter masks first and never sends a stored secret).

**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it: each
mutant one exact text replacement in a `scripts/nmas-control` throwaway worktree of the
change, the aimed tests run (tests/test_ai_reservations.py, test_ai_token_count.py,
test_ai_gateway_ask.py, test_ai_gateway.py, test_ai_background.py, test_ai_presses.py,
test_anthropic_adapter.py; for the selectors also test_ai_nl_query.py and test_ai_explain.py),
the file restored before the next (`scratchpad/caps_count_hm.py`). The baseline passed (301
tests, and 1,375 across the AI files, the manual and the secret scans). A must-die canary
first: `_capped_send` refusing every call: killed. The first run had 9 survivors; each was
read, a test added or a planted value corrected, and the mutant run again (marked *then
killed*). One, G14, is equivalent, named below.

**The reservations (C2039).**

| mutant | result | killed by |
|---|---|---|
| R1 an expired reservation never dropped | killed | `test_a_reservation_a_dead_process_left_expires_and_is_dropped` |
| R2 a reservation expiring as it is made | killed | 4, both two-calls-at-once tests among them |
| R3 the judge never asked | killed | 23 |
| R4 the reservation never written | killed | 7 |
| R5 an unreadable store read as empty at once | killed | 4, `test_an_unreadable_store_refuses_the_call_and_sends_nothing` among them |
| R6 the shape check's expiry dropped | killed | `test_a_store_out_of_shape_is_unreadable_too` |
| R7 settle removing nothing | killed | 12 |
| R8 a feature's in-flight counting every reservation | survived (the planted amount fitted under the cap whoever's it was), then killed | `test_a_background_features_day_cap_counts_its_calls_in_flight_and_only_those` |
| R9 another network's counted | survived, then killed | the same |
| R10 a person's press counted | survived, then killed | the same |
| R11 a refused call not writing the prune | survived, then killed | `test_a_refused_call_still_drops_an_expired_reservation_from_the_store` (added) |
| R12 a store that cannot be written raising | killed | `test_a_store_that_cannot_be_written_refuses_the_call` |
| R13 a settle that cannot read raising | killed | `test_a_reservation_that_cannot_be_settled_is_logged_and_the_answer_returned` |
| R14 an old unreadable store kept refusing | killed (its pattern first failed to apply; fixed) | `test_an_unreadable_store_older_than_a_reservation_lives_is_kept_aside_and_replaced` |
| R15 the old store replaced without being kept aside | killed | the same |
| B1 `over_cap` without what is reserved | killed | the background in-flight test; `test_two_background_calls_at_once_cannot_pass_the_features_day_cap_together` |
| G1 the worst case from the estimate, not the count | killed | 12 |
| G2 the day cap without what is in flight | killed | the two-calls test, the other-process test, the not-yet-expired test |
| G3 `>` to `>=` at the day cap | killed | `test_a_days_spend_reaching_the_cap_exactly_is_sent` |
| G4 the feature's caps without its in-flight | killed | 2 background tests |
| G5 a background reservation without its network | killed | the two-background-calls test |
| G6 a background reservation not marked background | killed | the same |
| G6b a background reservation naming its task, not its feature | killed | the same (it found this bug in the first build) |
| G7 settled though the row was not recorded | killed | `test_a_row_that_could_not_be_recorded_leaves_its_reservation_to_expire` |
| G8 never settled | killed | 13 |
| G9 an exception's row costing 0 | killed | `test_an_exception_counts_its_worst_case_and_settles` |
| G10 an exception's row never settled | killed | the same |
| G11 an unrecorded answer settled | killed | the row-not-recorded test |
| G12 the reservation's life one call, not 2.5 | killed | `test_the_reservations_life_is_two_and_a_half_times_one_calls_longest` |
| G13 one attempt fewer in the adapter's bound | killed | that test and the press wait's |
| G13b an exception not caught | killed | the exception test |

**The count (C1898).**

| mutant | result | killed by |
|---|---|---|
| G14 `ask`'s counter masking the masked body again | **survived: equivalent** | masking is idempotent on what `redact.egress_payload` already masked (its placeholders match no secret shape), so the counted bytes are the same; under the mutant the counted body still equalled the sent one (`test_the_count_is_used_when_it_answers`) |
| G15 `>` to `>=` at the prompt's bound | killed | `test_a_prompt_at_its_bound_is_sent`, `test_nothing_is_sent_when_the_counted_prompt_is_over_the_bound` |
| G16 the bound judged on the estimate | killed | 18 |
| G17 the worst case handed no count | killed | 12 |
| G18 `<=` to `<` in the fallback's within-bound check | killed | `test_a_request_the_fallback_puts_exactly_at_the_bound_is_not_counted` |
| G19 no cache by digest | killed | `test_the_same_request_is_counted_once` |
| G20 a counter not allowed still counting | killed | the two counter-gate tests |
| G21 the skip margin 100 times the bound | survived (the test's candidate was far over either way), then killed | `test_a_candidate_far_over_by_the_measured_ratio_is_skipped_uncounted` |
| G22 a stored secret sent to be counted | killed | `test_a_stored_secret_left_after_masking_is_never_sent_to_be_counted` |
| G23 one count past `MAX_COUNTS` | killed | `test_a_press_asks_at_most_max_counts` |
| G24 counts never counted | killed | the same |
| G25 the selector's body counted unmasked | killed | `test_the_counter_counts_only_the_masked_request` |
| G26 no measured ratio | killed | the skip test |
| G27 only the adapter's kinds caught | killed | the fallback test's `RuntimeError` case |
| G28 the counter not asking whether hosted AI is allowed | killed | the counter-gate test |
| G29 nor whether the background feature is on | killed | `test_a_counter_without_a_key_or_with_its_feature_off_counts_nothing` |
| G30 nor whether a key is set | killed | the same |
| G30b nor the trigger | survived (hosted AI was off in the test, so the counter was refused for that), then killed | `test_a_counter_whose_call_could_not_be_sent_counts_nothing_and_says_why` |
| G31 the fallback's `+ 1` dropped | killed | 2 |
| G32 the fallback at 2.0 characters a token | killed | the sample test and the margin test |
| G33 the row's `prompt_count` dropped | killed | 11 |
| G34 the refusal's words inverted | killed | 4 |
| G35 `worst_case_usd` ignoring its tokens | killed | 2 |
| A1 every key of the send counted | killed | `test_the_count_is_asked_of_the_count_endpoint_with_the_sends_key_and_its_own_bound` |
| A2 `system` not counted | killed | the same, and the background test |
| A3 no headers | killed | the same |
| A4 no bound | killed | the same |
| A5 a boolean count taken | killed | the failures test's `True` case |
| A6 a negative count taken | killed | its `-1` case |
| A7 a 429 not `rate_limited` | killed | its 429 case |
| A8 a count with no key asked | killed | `test_a_count_with_no_key_asks_nothing` |
| A9 the count sent to the Messages endpoint | killed | the endpoint test |
| A10 the count's bound the send's | killed | the same |
| N1 Ask in words' selector on the estimate | killed | 4 |
| N2 Ask in words handing its selector no counter | killed | 2 |
| E1 Explain's budget on the estimate | killed | `test_explains_budget_keeps_what_the_count_fits_where_the_fallback_trims` |
| E2 Explain handing its budget no counter | survived (nothing ran v6 through `explain_pack` with a count), then killed | `test_v6_fits_its_budget_by_the_providers_count` (added) |

**The result: every mutant killed but G14, equivalent and named; the canary killed. The first
run's `nmas-control` exit was 3 because the agent edited tests in the checkout while it ran
(docs/TESTING.md and the two new test files), not the mutants: the reruns of the survivors
left the working tree untouched (nmas-control's fingerprint).**

## 2026-10-28: what a person types masked at the gateway, and the person told (C1845), by hand

**What touches the tier.** C1845 (PHASE8_PLAN 18.1 A1 prerequisite (b), the operator's of
2026-10-27): what a person types or pastes into an AI feature is masked before it leaves, by
position and by known value, and the person told what was masked, in words, never the value.
Measured first: `ask` already passed the whole request through `redact.egress_payload`, so a
typed secret of a known shape or a held value was already kept from the bytes sent
(tests/test_ai_nl_query.py's `test_a_planted_secret_is_masked_in_the_bytes_sent` held it for a
stored value in the question); what was missing was a mask of the typed text's own, the person
told, the record saying it, and a declaration no feature could forget. New in
`modules/ai/gateway.py`: `TYPED_PARTS` (every pinned task's typed parts or none: `nl_query`'s
`question`, `intent_patch`'s `sentence`), `ask` refusing a task it does not name
(`typed_undeclared`), `mask_typed` (each typed part through `redact.redact_egress` with the one
table of held values, every other part the object given), `_new_masks`, `typed_said` and
`MASK_WORDS` (each redact label in words; a held value as "a credential Mercury holds", its
store label never said), the row's and every result's ``typed_masked`` from the mask on (the
refusals' `**told`, the press's result). Carried to the screens: `nl_query.CARRIED`,
`intent_words._drafted`'s base, `routes/intent_v2.words`' drawn keys; the boxes draw the words
as sent (`routes/v2._ask_words`, `routes/intent_v2.words`, `redact.redact_egress`); the note,
`_ai.html`'s `typed_masked`, under both rows.

**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it: each
mutant one exact text replacement, found exactly once, in its own `scripts/nmas-control`
throwaway worktree of the change, the aimed tests run (tests/test_ai_typed_text.py,
test_ai_gateway.py, test_ai_gateway_ask.py, and the screens' own:
test_ai_nl_query.py's, test_ai_nl_logs.py's and test_ai_intent_change.py's
`test_a_pasted_secret_is_masked_and_the_person_told`, test_ai_nl_query.py's
`test_a_question_with_nothing_to_mask_says_nothing_of_masking`, test_ai_intent_change.py's
`test_an_answer_is_previewed_by_the_intent_editor_and_writes_nothing`), 149 tests
(`scratchpad/hm.py`, `hm_all.py`). The baseline passed (149). A must-die canary first:
`mask_typed` returning the parts unmasked and nothing said: killed (23 failed). The first run
had five survivors; one was a missing test (M18), added and the mutant run again (marked *then
killed*); four are equivalent, named below. Every run left the working tree untouched (each
`nmas-control` exit 0).

| mutant | result | killed by |
|---|---|---|
| C0 canary: `mask_typed` masks nothing and says nothing | killed | 23, every masked-and-told test |
| M1 Ask's `question` not typed | killed | the metrics and logs screens' tests; `test_every_pinned_task_names_its_typed_parts`; the typed-field test |
| M2 Change it in words' `sentence` not typed | killed | the Intent tab's test; the same two |
| M3 a task `TYPED_PARTS` does not name not refused | killed | `test_a_task_naming_no_typed_parts_is_refused_and_nothing_is_sent` |
| M4 a typed part with nothing masked not skipped early | **survived: equivalent** | the per-line comparison after it finds no changed line in a text the mask left unchanged, so nothing is said, and the part handed on is an equal string; the early `continue` only saves the split |
| M5 the typed part handed on unmasked | killed | `test_other_parts_are_the_objects_given` |
| M6 lines never told apart | killed | `test_text_of_several_lines_is_said_line_by_line` |
| M7 every line said as line 1 | killed | the same |
| M8 a mask the person typed counted as one made | killed | `test_a_mask_the_person_typed_themselves_is_not_said_as_one_made` |
| M9 `_new_masks` never subtracting what was there | killed | the same |
| M10 one line said as lines (`>` to `>=`) | killed | 21 |
| M11 values counted by line, not by mask | killed | 4, the SNMPv3 two-key line among them |
| M12 a held value's store label said | killed | 5, `test_a_value_mercury_holds_is_masked_by_value_and_its_label_never_said` among them |
| M13 the row without what was said | killed | 18 |
| M14 the result without what was said | killed | 22 |
| M15 the request built from the unmasked parts | **survived: equivalent** | the request's own mask (`redact.egress_payload`, the same `redact_egress` over every string) masks the typed part in the request exactly as `mask_typed` did, so the bytes sent are the same; the typed mask's own output is held by `test_other_parts_are_the_objects_given` (M5), and what it says by the tests above. Two masks, one function: defence in depth, not a second rule |
| M16 the request's mask reading its own table | **survived: equivalent** | `known_secret_values` answers the same table both times within a call (cached for 30 s, and the tests' planted table is one function) |
| M17 an answered call not saying what was masked | killed | 21 |
| M18 a refusal after the mask not saying it | survived (the cap's refusal is wrapped again as the press's result, so it said it anyway), then killed | `test_a_call_refused_after_the_mask_still_says_what_was_masked` (its prompt-over-the-bound case, added: refused before the caps) |
| M19 a redact label with no words | killed | `test_every_mask_redact_makes_has_its_words`; `test_the_words_name_kinds_and_lines_never_a_value` |
| M20 the typed mask without the egress shapes (`redact_text`) | killed | 5, the logs screen's BGP neighbour password and the pasted neighbour and SNMPv3 lines |
| M21 an empty typed part masked | **survived: equivalent** | `redact_egress` returns an empty text unchanged, so nothing is masked or said either way |
| M22 every part masked as typed (Mercury's own data said as the person's) | killed (a control of the pack test's premise, run after) | `test_other_parts_are_the_objects_given`; test_ai_gateway.py's `test_a_stored_secret_left_after_masking_refuses_and_sends_nothing` |
| N1 Ask in words not carrying the tell (`nl_query.CARRIED`) | killed | the metrics and logs screens' tests |
| I1 Change it in words not carrying it (`_drafted`'s base) | killed | the Intent tab's test |
| R1 the tab's route not drawing it | killed | the same |
| R2 Ask's box drawing the value back | killed | the metrics and logs screens' tests |
| R3 the tab's box and Why, in one line drawing the value back | killed | the Intent tab's test |
| T1 Ask in words' row not drawing the note | killed | the metrics and logs screens' tests |
| T2 Change it in words' row not drawing it | killed | the Intent tab's test |
| T3 the note without its words | killed | 6 |

**The result: every mutant killed but M4, M15, M16 and M21, equivalent and named; the canary
killed. Not covered by a mutant here: the shapes `redact_egress` does not yet know (an IKE
`crypto isakmp key`, an OSPF `authentication-key` with no key number, a server block's bare
`key`, HSRP's `standby N authentication`), measured unmasked the same day and C745's to add.**

## 2026-10-28: the IOS credential shapes masking did not know, by position (C745), by hand

**What touches the tier.** C745: eight entries added to `redact._POSITIONAL`, so goldens'
reads, logs, responses, the archive, the parsers' secret references, the config check and the
egress mask all get them (goldens stay verbatim at rest): `ospf_key` (`ip ospf
authentication-key [0|7] <k>`, `ip ospf message-digest-key N md5 [0|7] <k>`),
`neighbor_password` (`neighbor <IPv4|IPv6|peer group> password [0|7] <pw>`, LDP's too),
`snmp_user_auth` and `snmp_user_priv` (`snmp-server user <u> <g> [remote <host> [udp-port N]
[vrf X]] v3 [encrypted] auth {md5|sha} <a> [priv {des|3des|aes {128|192|256}} <p>]`),
`isakmp_key` (`crypto isakmp key [0|6] <k> {address <IPv4> | address ipv6 <prefix> |
hostname <name>}`), `server_key` (a block's `key [0|6|7] <k>` indented, or unindented with its
type; never a key chain's `key <N>` nor an assignment), `fhrp_authentication` (`standby [N]
authentication [text] <s>`, `vrrp N` and `glbp N authentication text <s>`), `ntp_key` (`ntp
authentication-key N <algorithm> [7] <k> [7]`); `gateway.MASK_WORDS` gives each its words.
No capture holds any of these shapes (the fleet's captures scanned, counts only); each line is
the Cisco command reference's documented form with an invented value. The ordering hazards and
how they are held: every rule names its carrier, so NTP's key number and `md5` are never taken
for a type and a value (C1845's trap, mutant T4); `[ \t]`, never `\s`, between tokens, so no
match crosses a line (O7, N5, S13, I5, K9, F10, T5); an encryption type is one digit, so a
numeric clear value is the value (O6, N4, I4, T6). Found while building, before this check:
the first `server_key` (any `key <word>` leading a line) masked the break-glass preview's
operand "key fingerprint" and a traceback's `key = …` (tests/test_breakglass_export.py failed);
narrowed to an indented line or a typed one, and an assignment refused.

**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it: each
mutant one or more exact text replacements, each found the stated number of times, in its own
`scripts/nmas-control` throwaway worktree of the change, then tests/test_redact_ios_shapes.py,
test_redact_egress.py, test_s3_archive.py, test_ai_typed_text.py, test_ai_nl_logs.py,
test_provider_redaction.py, test_secret_compare.py, test_unmodeled_secrets.py,
test_breakglass_export.py, test_claude_config_reads.py and test_url_userinfo_masked.py
(`scratchpad/hm.py`, `hm_all.py`). The baseline passed (528; 536 after the tests added below).
A must-die canary first: every C745 rule matching nothing: killed (152 failed). The first run
had seven survivors; four were a missing test (a clear value of digits with words after it,
and a type 7 value of digits alone), added and the mutants run again (marked *then killed*);
I2's first form did not compile and was run again in a form that does; two survive, named
below. Every run left the working tree untouched (each `nmas-control` exit 0).

| mutant | result | killed by |
|---|---|---|
| C0 canary: every C745 rule matches nothing | killed | 152, every form, the archive's and the screens' |
| O1 `ospf_key` matches nothing | killed | 23 |
| O2 without `authentication-key` | killed | 10 |
| O3 without `message-digest-key` | killed | 13 |
| O4 its `md5` keyword dropped | killed | 13 |
| O5 without its type | killed | 11 |
| O6 its type any number (`\d+`) | survived, then killed | `test_a_shape_quoted_mid_sentence_is_masked_by_position` (`authentication-key 12345678 set on …`, added) |
| O7 crossing lines (`\s`) | killed | `test_a_keyword_ending_its_line_takes_nothing_from_the_next` |
| N1 `neighbor_password` matches nothing | killed | 29 |
| N2 a neighbor of IPv4 or a name only (no `:`) | killed | 10, every IPv6 case |
| N3 without its type | killed | 19 |
| N4 its type any number | survived, then killed | the quoted test (IPv4 and IPv6 `password 12345678 refused`, added) |
| N5 crossing lines | killed | the line-end test |
| S1 `snmp_user_auth` matches nothing | killed | 27 |
| S2 `snmp_user_priv` matches nothing | killed | 24 |
| S3 the `remote` clause dropped (both rules) | killed | 6 |
| S4 `udp-port` dropped | killed | 3 |
| S5 `vrf` dropped | killed | 3 |
| S6 `encrypted` dropped (auth) | killed | 3 |
| S7 `encrypted` dropped (priv) | killed | 3 |
| S8 `md5` dropped (auth) | killed | 3 |
| S9 `3des` dropped | killed | 3 |
| S10 AES's key size optional | killed | the line-end test (`priv aes 128` with nothing after) |
| S11 the user and group read lazily up to `auth` | killed | 3, the user named `auth` in a group named `sha` |
| S12 the priv rule's auth value token dropped | killed | 24 |
| S13 crossing lines | killed | the line-end test |
| I1 `isakmp_key` matches nothing | killed | 18 |
| I2 without the `address`/`hostname` refusal | killed | 3, the one-character key |
| I3 without its type | killed | 7 |
| I4 its type any number | survived, then killed | the quoted test (`crypto isakmp key 12345678 was set …`, added) |
| I5 crossing lines | killed | the line-end test |
| K1 `server_key` matches nothing | killed | 17 |
| K2 a key chain's `key <N>` not refused | killed | 4 |
| K3 an assignment not refused | killed | `test_a_line_holding_no_secret_is_left_whole` (`    key = live_key()`) |
| K4 the unindented (typed) branch dropped | killed | 3 |
| K5 the unindented branch any type digit | killed | the no-secret test (`key 1 of 1 stored value(s)`) |
| K6 the indent optional | killed | 7, "key fingerprint" and "key opens" among them |
| K7 the indented branch without its type | killed | 11 |
| K8 the key chain refusal on `[ \t]` (CRLF) | killed | `test_a_key_chain_read_with_crlf_line_ends_is_left_whole` |
| K9 crossing lines | killed | the line-end test |
| K10 without multiline | killed | the golden block's test |
| F1 `fhrp_authentication` matches nothing | killed | 20 |
| F2 `standby` dropped | killed | 14 |
| F3 `vrrp` dropped | killed | 3 |
| F4 `glbp` dropped | killed | 3 |
| F5 the group number required | killed | 3 |
| F6 `text` not consumed | killed | 12 |
| F7 the `md5`/`text` refusal dropped | killed | 12, `md5 key-chain <name>` among them |
| F8 `md5` not refused | killed | 10 |
| F9 `text` not refused as the value | killed | the line-end test (`authentication text` with nothing after) |
| F10 crossing lines | killed | the line-end test |
| T1 `ntp_key` matches nothing | killed | 24 |
| T2 without its type | killed | 6 |
| T3 its algorithm `md5` only | **survived: not equivalent, explained** | `\S+` reads any algorithm token on purpose (a wider rule refuses more, the safe direction); every form this check's documented sources give is `md5`, so no case tells the two apart, and a case of another algorithm would be typed from memory |
| T4 the trap: a bare `authentication-key [type] <value>` rule in NTP's place | killed | 28, NTP's key number and `md5` kept by every mask among them |
| T5 crossing lines | killed | the line-end test |
| T6 its type any number | survived, then killed | the forms test (`md5 110219001105 7`, a type 7 value of digits alone, added) |
| L1 `ntp_key` labelled `egress_key` | killed | 26 |
| L2 `server_key` labelled `shared_key` | killed | 19 |
| P1 `snmp_user_priv` before `snmp_user_auth` | **survived: equivalent** | the privacy rule's prefix holds the authentication value as one token, masked or not, so either order masks the same tokens with the same labels (the rule's comment says so) |
| W1 a C745 label with no words | killed | `test_every_mask_redact_makes_has_its_words` |
| W2 a neighbor's password said in other words | killed | the logs screen's and the typed text's tests |

**The result: every mutant killed but T3 (explained) and P1 (equivalent); the canary killed.
Not covered here: the shapes still unknown (an older `tacacs-server host … key` or
`radius-server host … key` with a clear key, `server-private … key`, `server-key`, `pac key`,
`key config-key`, NHRP's and IKEv2's keys, an OSPF virtual link's, OSPFv3's IPsec keys),
measured in clear the same day, the register's.**

## 2026-10-28: the IOS credential shapes still in clear after C745, by position (C2074), by hand

**What touches the tier.** C2074: ten entries added to `redact._POSITIONAL` and two changed,
so goldens' reads, logs, responses, the archive, the parsers' secret references, the config
check and the egress mask all get them (goldens stay verbatim at rest): `server_host_key`
(`radius-server host …`, `tacacs-server host …` and `server-private …`, any options, the last
`key [0-9] <k>` on the line), `dynamic_author_key` (`client <host> [vrf X] server-key [0|7]
<k>`, or a `server-key` line), `pac_key` (a line's `pac key [0|6|7] <k>`), `config_key` (`key
config-key password-encrypt <k>`), `nhrp_authentication` (`ip` or `ipv6 nhrp authentication
<s>`), `ikev2_pre_share_key` (`authentication {local|remote} pre-share key [0|6] <k>`),
`ospf_virtual_link_key` (`area N virtual-link <id> … {authentication-key | message-digest-key N
md5} [0|7] <k>`), `ospfv3_ipsec_encryption_key` and `ospfv3_ipsec_authentication_key`
(`authentication ipsec spi N {md5|sha1} [0|7] <k>`, `encryption ipsec spi N esp {des|3des|
aes-cbc N|null} [[0|7] <k>] {md5|sha1} [0|7] <k>`, wherever configured), `server_block_key` (a
`radius server`, `tacacs server` or ISAKMP client group block's `key <digits>` ending its line);
`pre_shared_key` rewritten for every keyring form (ISAKMP `address <IPv4> [mask]`, `address
ipv6`, `ipv6`, `hostname`; IKEv2 `[local|remote] [0|6] [hex]`), its value never one of those
keywords; `server_key` refuses `config-key`. `gateway.MASK_WORDS` gives each new label its
words. Measured before the change: 31 planted lines, one or more per shape, each kept its value
through `redact_text` (21 through the egress mask too); after it, none. No capture holds any of these shapes (the
fleet's captures scanned, counts only); each line is the Cisco command reference's documented
form with an invented value.

**The ordering hazards and how they are held.** `pre_shared_key` versus IKEv2's keyring: the
first rule masked `local`, the type, `hex`, the mask, `ipv6` or `hostname` and printed the key;
a new rule placed before it would still have lost the keyword to it, so the rule itself was
rewritten (P1 to P12). `config_key` versus `server_key`: an indented `key config-key …` read by
`server_key` first lost `config-key` and printed the key; `server_key` refuses `config-key`,
so the order does not matter (G2 killed, G3 equivalent). `pac_key` versus `server_host_key`: a
host line's `… pac key <k>` read by both named one value twice to the parsers and the config
check; `pac_key` leads its line (A3). `server_block_key` versus `server_key`: disjoint by
construction, digits ending the line against everything else (B7, B10). `ospf_key` versus the
virtual link's: `ip ospf` names the interface's, `area … virtual-link` the link's (L3; the
golden test's neighbours). `isakmp_key` versus IKEv2: different carriers, each its own label
beside the other in one golden. `[ \t]`, never `\s`, between tokens (P11, H8, D8, A4, G4, N4,
I6, V9, E8, U9); a one-digit type (P10, H7, D9, A6, I5, V8, E7, U10).

**The digits-alone server key.** By its line alone ` key 12345678` is a key chain's ID, and
`server_key` refuses it (C745's decision, kept). The positional pass runs over the whole text,
so `server_block_key` reads the block: the header at a line's start, indented children, the key
of digits ending its line; a `!`, a blank line, an unindented line or an indented header ends or
refuses it. A caller masking one line at a time (the config check, the secret comparison, the
parsers' unmodelled children) still cannot tell, and leaves it: stated in the rule's comment
and a test, and the register's.

**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it: each
mutant one or more exact text replacements, each found the stated number of times (checked
read-only first: 96 mutants, every one found, compiled and its table loaded), in its own
`scripts/nmas-control` throwaway worktree of the change, then a first stage of
tests/test_redact_ios_shapes.py and test_ai_typed_text.py and, when that killed nothing, the
whole aimed set: those two and test_redact_egress.py, test_ai_nl_logs.py,
test_secret_compare.py, test_unmodeled_secrets.py, test_breakglass_export.py,
test_claude_config_reads.py, test_url_userinfo_masked.py, test_s3_archive.py,
test_provider_redaction.py and test_config_check.py (`scratchpad/hm_one.py`, `hm_all.sh`,
`c2074_mutants.py`). The baseline passed (935, 1 skipped). A must-die canary first: C2074's
rules removed and the two changed rules restored: killed (207 failed). Three runs (the
baseline, the canary and P2) overlapped an edit of three docs in the working tree, and
`nmas-control` said so (exit 3); they were run again with nothing editing, each exit 0, with
the same results. Every other run exited 0. Counts are the first stage's failures.

| mutant | result | killed by |
|---|---|---|
| C0 canary: C2074's rules removed, the two changed rules restored | killed | 207, every form |
| P1 `pre_shared_key` restored to its first form | killed | 40 |
| P2 the ISAKMP mask dropped | killed | 4, `address 192.0.2.0 255.255.255.0 key` |
| P3 `address ipv6`'s `ipv6` keyword dropped | **survived: equivalent** | `address <token> [<token>] key` reads `address ipv6 <prefix> key` with `ipv6` as the address and the prefix as the optional mask, so every form masks the same token; the keyword states the documented form |
| P4 the `ipv6 <prefix>` form dropped | killed | 4 |
| P5 the `hostname` form dropped | killed | 4 |
| P6 IKEv2's `local`/`remote` dropped | killed | 19 |
| P7 without its type | killed | 12 |
| P8 without `hex` | killed | 4 |
| P9 the keyword refusal dropped | killed | 4, `pre-shared-key local` ending its line |
| P10 its type any number | killed | the quoted test (`pre-shared-key local 12345678 is weak`) |
| P11 crossing lines | killed | the line-end test |
| P12 the keyring forms without `key` | killed | 11 |
| H1 `server_host_key` matches nothing | killed | 45 |
| H2 `radius-server` dropped | killed | 23 |
| H3 `tacacs-server` dropped | killed | 13 |
| H4 `server-private` dropped | killed | 9 |
| H5 the first `key` on the line, not the last | killed | 3, a test user named `key` |
| H6 without its type | killed | 28 |
| H7 its type any number | killed | the quoted test (`key 12345678 is wrong`, IPv6) |
| H8 crossing lines | killed | the line-end test |
| H9 no options between the host and `key` | killed | 24 |
| D1 `dynamic_author_key` matches nothing | killed | 21 |
| D2 the line-leading `server-key` dropped | killed | 7 |
| D3 the `client` carrier dropped | killed | 15 |
| D4 `vrf` before `server-key` dropped | killed | 3 |
| D5 without its type | killed | 10 |
| D6 a bare `server-key` anywhere | killed | the no-secret test ("the console-server-key page opens") |
| D7 without multiline | killed | the neighbours' golden (a `server-key` line mid-text) |
| D8 crossing lines | killed | the line-end test |
| D9 its type any number | killed | the quoted test (`server-key 12345678 was refused`) |
| A1 `pac_key` matches nothing | killed | 11 |
| A2 without its type | killed | 7 |
| A3 `pac key` anywhere, not leading its line | killed | the parsers' test: a host line's `pac key` value named twice |
| A4 crossing lines | killed | the line-end test |
| A5 without multiline | killed | the neighbours' golden |
| A6 its type any number | killed | the quoted test (`pac key 12345678 is set`) |
| G1 `config_key` matches nothing | killed | 8 |
| G2 `server_key`'s `config-key` refusal dropped | killed | 3, the indented form |
| G3 `config_key` after `server_key` | **survived: equivalent** | `server_key` refuses `config-key`, so either order masks the same token with the same label (the rule's comment says so) |
| G4 crossing lines | killed | the line-end test |
| N1 `nhrp_authentication` matches nothing | killed | 9 |
| N2 IPv4's only (`ipv6` dropped) | killed | 4, every IPv6 case |
| N3 IPv6's only | killed | 5 |
| N4 crossing lines | killed | the line-end test |
| I1 `ikev2_pre_share_key` matches nothing | killed | 12 |
| I2 `local` dropped | killed | 5 |
| I3 `remote` dropped | killed | 7 |
| I4 without its type | killed | 7 |
| I5 its type any number | killed | the quoted test (`pre-share key 12345678 is weak`) |
| I6 crossing lines | killed | the line-end test |
| V1 `ospf_virtual_link_key` matches nothing | killed | 19 |
| V2 without `authentication-key` | killed | 11 |
| V3 without `message-digest-key` | killed | 8 |
| V4 its `md5` keyword dropped | killed | 9 |
| V5 no options between the router ID and the key | killed | 6 |
| V6 the first carrier on the line, not the last | **survived: equivalent** | every documented form has one carrier (`authentication-key` and `message-digest-key` are alternatives), so the first and the last are the same token |
| V7 without its type | killed | 7 |
| V8 its type any number | killed | the quoted test (`authentication-key 12345678 is set`) |
| V9 crossing lines | killed | the line-end test |
| E1 `ospfv3_ipsec_encryption_key` matches nothing | killed | 16 |
| E2 `3des` dropped | killed | 6 |
| E3 `des` dropped | killed | 4 |
| E4 `aes-cbc` dropped | killed | 6 |
| E5 AES's key size optional | killed | the line-end test (`esp aes-cbc 128` with nothing after) |
| E6 without its type | killed | 6 |
| E7 its type any number | killed | the quoted test (a DES key of digits alone) |
| E8 crossing lines | killed | the line-end test |
| U1 `ospfv3_ipsec_authentication_key` matches nothing | killed | 41 |
| U2 the `authentication ipsec` form dropped | killed | 22 |
| U3 the encryption line's authentication key dropped | killed | 19 |
| U4 `esp null` dropped | killed | 3 |
| U5 `md5` dropped | killed | 29 |
| U6 `sha1` dropped | killed | 12 |
| U7 without its type | killed | 9 |
| U8 the encryption key's type in its prefix dropped | killed | 6 |
| U9 crossing lines | killed | the line-end test |
| U10 its type any number | killed | the quoted test (an MD5 key of digits alone) |
| O1 the authentication rule before the encryption rule | **survived: equivalent** | the authentication rule's prefix holds the encryption key as one token, masked or not, so either order masks the same tokens with the same labels (the rule's comment says so) |
| B1 `server_block_key` matches nothing | killed | 6 |
| B2 `tacacs server` dropped | killed | 1, the TACACS IPv6 block |
| B3 `radius server` dropped | killed | 4 |
| B4 the ISAKMP client group dropped | killed | 1 |
| B5 an indented header allowed | killed | 1, the indented header |
| B6 unindented children allowed | killed | 3, a key chain after a server block |
| B7 the key not required to end its line | killed | 4, C745's golden block among them |
| B8 the header without `\r` | killed | the CRLF block |
| B9 the key's line end without `\r` | killed | the CRLF block |
| B10 any token, not digits | killed | C745's golden block (`key PlantedRadiusKey` labelled `server_key`) |
| B11 without multiline | killed | 2, a block not at the text's start |
| B12 the children read greedily | **survived: equivalent** | a server block holds one key, so the nearest and the farthest `key <digits>` line in the block are the same line |
| L1 `server_host_key` labelled `shared_key` | killed | 47 |
| L2 `server_block_key` labelled `server_key` | killed | 7 |
| L3 `ospf_virtual_link_key` labelled `ospf_key` | killed | 21 |
| W1 a C2074 label with no words | killed | the typed text's pasted case (`key config-key …`) |
| W2 two labels with the same words | killed | `test_every_mask_redact_makes_has_its_words` |

**The result: 96 mutants; every one killed but P3, G3, V6, O1 and B12 (each equivalent, the
reason given); the canary killed; no survivor needed a test, and none was added after the run.
Not covered here: a TACACS or RADIUS key containing spaces (documented as allowed: masking
takes the first word, every path, the egress mask too); a server key of digits alone where a
caller masks line by line; the shapes masked only on egress (`ip ftp password`, IS-IS
`isis password`, `area-password` and `domain-password`, `l2tp tunnel password`), measured in
clear through `redact_text` the same day; the register's.**

## 2026-10-28: a TACACS+ or RADIUS key holding spaces, read to its line's end (C2085), by hand

**What touches the tier.** C2085: four rules of `redact._POSITIONAL` rewritten, so goldens'
reads, logs, responses, the archive, the parsers' secret references, the config check and the
egress mask all get the whole key (goldens stay verbatim at rest). IOS reads "spaces within and
at the end of the key" as part of it (Cisco IOS Security Command Reference: `tacacs-server key`,
`radius-server key`, `key (config-radius-server)`; `radius-server host`: "Always configure the
key as the last item"), and every mask took the first word. Where the command ends with its key
(`tacacs-server key`, `radius-server key`, `radius-server host … key`, `server-private … key` in
both families, a server block's or ISAKMP client group's `key`, a `pac key`), each rule is now
two: the clear form (`0` or no type, `_KEY_CLEAR`) read to the line's end (`_VALUE_TO_EOL`: the
first character as `_VALUE`'s, then everything but `\r` and `\n`), and the hidden or AES form
(`7`, `6`, `_KEY_HIDDEN`) one token. `radius-server host` and `server-private` take the FIRST
bare `key` on the line, a test user's `username <name>` read as a pair. Left one token, stated
and tested: `tacacs-server host … key`, whose syntax lists `[nat] [port] [single-connection]
[timeout]` after `[key string]`; a dynamic-author `server-key [0|7] word` (a word, by its
reference). Labels unchanged (`shared_key`, `server_host_key`, `pac_key`, `server_key`), so
`gateway.MASK_WORDS` needs nothing new. No capture holds any of these lines (the fleet's 21
captures: no TACACS+ or RADIUS line, counted); each line is the command reference's documented
form with an invented key.

**The ordering hazards and how they are held.** A key read to its line's end may hold another
carrier's keyword (`radius-server key a key-string b`): placed where `shared_key` stood, after
`key_string`, the parsers got `b` as one reference and then the whole key holding that
reference. The eight rules lead the table, so the key is taken whole first and later rules see
one placeholder (O1 killed). The clear and hidden rules of one carrier are disjoint by
`_KEY_CLEAR`'s refusal of a `6` or `7` with a value after it (O2 equivalent). `pac_key` leads its
line, so a host line's `… pac key` is `server_host_key`'s alone (A2). `server_key` keeps
refusing digits alone (a key chain's ID, `server_block_key`'s inside a block), `=` and
`config-key` (K2 to K4). `[ \t]`, never `\s`, between tokens (S4); a one-digit type, the
documented 0, 6 and 7 only (T1, T4).

**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it, as
C2074's: each mutant one or more exact text replacements, each found the stated number of times
(checked read-only first: 37 mutants, every one found, compiled and its table loaded), in its own
`scripts/nmas-control` throwaway worktree of the change, then a first stage of
tests/test_redact_ios_shapes.py and test_ai_typed_text.py and, when that killed nothing, the
whole aimed set (the twelve files C2074 named) (`scratchpad/c2085_mutants.py`, `c2085_one.py`,
`c2085_all.sh`). The baseline passed (1085, 1 skipped). A must-die canary first: C2085's rules
out and the four rules as they stood before it back: killed (85 failed). Every run exited 0.
Counts are the first stage's failures.

| mutant | result | killed by |
|---|---|---|
| C0 canary: the four rules as they stood before C2085 | killed | 85, every key with a space |
| V1 the value one token, not to the line's end | killed | 83 |
| V2 the value runs over a `\r` | killed | 1, the CRLF test |
| V3 the value runs over line ends | killed | 4, the golden blocks and the CRLF test |
| V4 the value's first-character refusals dropped | killed | 2, a search's `[in …]` and a template's `{{` |
| V5 its `<` refusal dropped | killed | 1, a template's `<jinja>` on a host line |
| T1 the hidden type any digit | killed | 14, a `0` value named twice to the parsers |
| T2 the clear form's 6-or-7 refusal dropped | killed | 52 |
| T3 the clear form without its `0` | killed | 32 |
| T4 the clear form's type any digit | killed | 21 |
| T5 the hidden type `7` only | killed | 25, every type 6 form |
| T6 the hidden value read to the line's end | killed | 2, a type 7 key quoted mid-sentence |
| T7 the clear form refuses any 6 or 7 | killed | 3, `radius-server key 7` |
| S1 the global keys' clear rule matches nothing | killed | 37 |
| S2 `tacacs-server` dropped | killed | 16 |
| S3 `radius-server` dropped | killed | 21 |
| S4 `\s` after `key` (crossing lines) | killed | 2, the line-end test |
| H1 the host lines' clear rule matches nothing | killed | 49 |
| H2 `radius-server host` dropped | killed | 50 |
| H3 `server-private` dropped | killed | 22 |
| H4 the last `key` on the line, not the first | killed | 5, a key holding the word `key` |
| H5 `username <name>` not read as a pair | killed | 6, a test user named `key` |
| H6 a bare `username` allowed as an option | killed | 4, the user named `key` with no key |
| H7 no options between the host and `key` | killed | 45 |
| H8 `tacacs-server host` read to the line's end | killed | 5, the stated limit's test among them |
| H9 the host lines' hidden rule removed | killed | 23 |
| A1 `pac_key`'s clear rule matches nothing | killed | 15 |
| A2 `pac key` anywhere, not leading its line | killed | 1, a host line's `pac key` named twice |
| K1 `server_key`'s clear rule matches nothing | killed | 27 |
| K2 its digits-alone refusal dropped | killed | 16 |
| K3 its `=` refusal dropped | killed | 2 |
| K4 its `config-key` refusal dropped | killed | 3 |
| K5 unindented `key 0 <k>` dropped | killed | 4 |
| K6 unindented without a type allowed | killed | 17, "key fingerprint" among them |
| K7 the hidden form indented only | killed | 3, `key 7 <hex>` unindented |
| O1 the C2085 rules after the rest of the table | killed | 3, a key holding another carrier's keyword |
| O2 each carrier's hidden rule before its clear rule | **survived: equivalent** | the clear form refuses a `6` or `7` with a value after it, and the hidden form needs one, so the two never match one value and their order changes nothing |

**The result: 37 mutants; every one killed but O2 (equivalent, the reason given); the canary
killed; no survivor needed a test, and none was added after the run. Not covered here: the
`tacacs-server host … key` form (its key one token, a stated limit); a `radius-server host`
line's `key-wrap encryption-key <k> message-auth-code-key <k>`, measured in clear through every
mask, the egress mask too, the same day; the register's.**

## 2026-10-28: a RADIUS server's key-wrap keys, by position (C2098), by hand

**What touches the tier.** C2098: two rules added to `redact._POSITIONAL`
(`key_wrap_mac_key`, `key_wrap_encryption_key`) and the host lines' carrier
(`_RADIUS_HOST_KEY`) taught the key-wrap clause, so goldens' reads, logs, responses, the archive,
the parsers' secret references, the config check and the egress mask all mask both keys, each
its own value (goldens stay verbatim at rest). Measured before (the same day): `key-wrap
encryption-key <k> message-auth-code-key <k>` kept both keys through every mask, the egress mask
too; with a type (`0`, `7`) through `redact_text`, the egress mask catching them only as
`egress_key`'s by resemblance. The forms: on a host line, Cisco's IOS Security Command Reference
(`radius-server host`, read 2026-10-28): `… [key-wrap encryption-key encryption-key
message-auth-code-key encryption-key [format {ascii | hex}] | pac] [key encryption-key]`, the
clause BEFORE the server's key ("Always configure the key as the last item"); in a `radius
server` block, a child line with a type, from Cisco's "Configure RADIUS KeyWrap in ISE"
(document 222863): `key-wrap encryption-key 0 <k> message-auth-code-key 0 <k> format ascii`,
the keys 16 and 20 characters (the command reference has no `key-wrap (config-radius-server)`
page found; the block form is that document's). Each key is one token: a keyword follows the
first, and `format` or the server's `key` the second. New labels with their words in
`gateway.MASK_WORDS`: "a RADIUS key-wrap encryption key", "a RADIUS key-wrap message
authentication code key". No capture holds a key-wrap line (the fleet's captures: no RADIUS line
at all, C2085's count); each line is the documented form with an invented key.

**The ordering against C2085 and how it is held.** The server's key is the host line's last
item and runs to the line's end (C2085), so the clause stands before it and both rules are
independent of it. The host rule's carrier is the first bare `key`: each key-wrap keyword is now
read with its value there (as `username <name>` is), so a key-wrap key named `key` is never the
carrier (H1, H4 to H6), and its optional type is read exactly as the key-wrap rules read it
(`_KW_ENC_TYPE`, `_KW_MAC_TYPE`), so no token is read two ways: read with a free type, a one-digit
code key before `key` made a later `Key` inside the server's key the carrier and printed the
server key's first word (H2, H3). The key-wrap rules stand right after the eight rules read to
the line's end: a server key typed before the clause runs over it and is one value (O1), and a
key-wrap key holding a later rule's shape (`url_userinfo`'s) is taken whole before that rule
reads inside it (O3). The code key's rule names its keyword alone and runs first, so the
encryption key's rule cannot take that keyword for a missing key and leave the code key unread
(O2, M2). A type is one digit (T8), taken only when the next token is not the keyword that
follows the key: a one-digit key read as a type would mask the keyword and print the key (T1 to
T4, `isakmp_key`'s case); the value itself is never refused by its resemblance. The encryption
key's rule names `key-wrap` (C745's third rule; prose naming `encryption-key` keeps its words,
E2).

**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it, as
C2085's: each mutant one or more exact text replacements, each found the stated number of times
(checked read-only first: 31 mutants, every one found, compiled and its table loaded; the
canary's module compared with 431cd023's, its code lines the same but for the two unused type
fragments), in its own `scripts/nmas-control` throwaway worktree of the change, then a first
stage of tests/test_redact_ios_shapes.py and test_ai_typed_text.py and, when that killed nothing,
the whole aimed set (the twelve files C2074 named) (`scratchpad/c2098_mutants.py`,
`c2098_one.py`, `c2098_all.sh`). A must-die canary first: the two rules out and the host carrier
read as before: killed (63 failed). Counts are the first stage's failures. The first run's
baseline passed (1171, 1 skipped) but nmas-control exited 3 for it: the manual and TESTING.md
were edited while it ran (the working tree's fingerprint moved; no test file); rerun with
nothing edited, it passed (1174, 1 skipped) and exited 0. Every mutant's run exited 0.

| mutant | result | killed by |
|---|---|---|
| C0 canary: the two rules out, the host carrier read as before C2098 | killed | 63, every key-wrap form |
| M1 the code key's rule matches nothing | killed | 59 |
| E1 the encryption key's rule matches nothing | killed | 59 |
| E2 the encryption key named by `encryption-key` alone | killed | 1, prose naming `encryption-key` |
| M2 the code key's rule needs the encryption key before it | killed | 3, a missing encryption key, a quoted code key, a line-ending `0` |
| T1 the encryption key's type refuses no keyword | killed | 2, a one-digit key before `message-auth-code-key` |
| T2 the code key's type refuses no keyword | killed | 3 |
| T3 the code key's type refuses `format` only | killed | 2, a one-digit code key before `key` |
| T4 the code key's type refuses `key` only | killed | 1, a one-digit code key before `format` |
| T5 the encryption key read with no type | killed | 18, every typed form |
| T6 the code key read with no type | killed | 17 |
| T7 a type `6` or `7` only | killed | 12, every `0` form |
| T8 a type of any number of digits | survived, then killed | 1, by the test added after the run (below) |
| S1 `\s` after `message-auth-code-key` (crossing lines) | killed | 1, the line-end test |
| S2 `\s` after `encryption-key` | killed | 2, the line-end tests |
| V1 the code key's value without `_VALUE`'s refusals | killed | 2, a template's `{{` and a search's `[in …]` |
| V2 the code key read to the line's end | killed | 34 |
| V3 the encryption key read to the line's end | killed | 52 |
| I1 the code key's rule case-sensitive | killed | 3, the upper-case form |
| I2 the encryption key's rule case-sensitive | killed | 3 |
| O1 the key-wrap rules at the table's head | killed | 1, a server key typed before the clause |
| O2 the encryption key's rule before the code key's | killed | 1, a missing encryption key |
| O3 the key-wrap rules at the table's end | survived, then killed | 2, by the test added after the run (below) |
| H1 the host carrier without the key-wrap pairs | killed | 22 |
| H2 the host's encryption-key pair with a free type | killed | 1, `encryption-key 7 message-auth-code-key key key …` |
| H3 the host's code-key pair with a free type | killed | 1, `message-auth-code-key 7 key Planted Key Word` |
| H4 the key-wrap keywords allowed as bare options | killed | 1, a key-wrap key named `key` with no server key |
| H5 the host's encryption-key pair removed | killed | 22 |
| H6 the host's code-key pair removed | killed | 22 |
| L1 the two labels the same | killed | 55 |
| W1 the code key's words removed from `gateway.MASK_WORDS` | killed | 1, `test_every_mask_redact_makes_has_its_words` |

**The two survivors, neither equivalent, each given a test after the run and the mutant rerun
in its own worktree.** T8: a multi-digit "type" reads a key of digits with a word after it as a
type and prints the digits (C745's one-digit rule; never in a documented line, which has no
extra token, but in typed words): `test_a_one_digit_key_is_never_read_as_a_type_that_hides_a_keyword`
gained ` key-wrap encryption-key 1234567890123456 extra …`; rerun, killed (1). O3: at the
table's end, `url_userinfo` reads inside a key-wrap key holding `scheme://user:pw@` and gives
the parsers a reference inside the stored key (the masked text is the same, so only the
references show it): `test_a_key_wrap_key_is_taken_whole_before_a_later_rule_reads_inside_it`
(a block's encryption key and a host line's code key); rerun, killed (2).

**The result: 31 mutants; every one killed, two (T8, O3) after a test added for each, said
above; the canary killed. Not covered here: the `tacacs-server host … key` form (C2097's); a
key-wrap key holding a space (IOS reads each as one token, so a second word is not part of it).**

## 2026-10-29: a port's source from the topology in what the SDN classifier sends (C2002), by hand

**What touches the tier.** C2002 (built and held 2026-10-28, applied with C2147 on 6b67bc59's
tree) names a flood's, or a fallback scan's, source from the controller's topology when the
flows entering its port name no address. For such a detection, what leaves the host for the AI
provider grows in two places, and only there: the classifier's `detection` block (the pack's
detection piece as sent, `closed_loop.as_sent`) gains `source_from` (how, state, port, the
port's hosts each as its MAC and one address, the topology read's time, the words) and `source`
when the port resolves to one host; its `names` block gains the port's hosts' addresses. Explain
sends the same pack section, so its `sdn` section carries `source_from` too. A detection whose
flows name its source, a recorded case rebuilt with no topology, and a normal-traffic collection
(`collection_request`) send exactly what they sent before. The changed lines that decide it:
- `modules/sdn/detect.py`: `section`, line 790 (the piece carries `source_from`);
  `_port_detection_source`, lines 345 to 349 (no topology names nothing; the keys `source_from`
  carries; the topology's source as the detection's); `port_source`, lines 308 and 318 (each
  host as its MAC and one address; one host named, several not); `host_address`, line 234 (no
  link-local address); `observe`, lines 897 and 898 (the SDN reader's stored topology read).
- `modules/sdn/closed_loop.py`: `sent_evidence`, lines 471 and 472 (the port's hosts' addresses
  in `names`).
No line of the gate or of masking changed: `closed_loop.classify_pack`'s topology-class gate
(line 618, `egress_classes.topology_allowed`, egress_classes.py line 33) and Explain's
(`explain.sent_sections`, line 340) stand in front of every byte of both; the pack is masked
before it is hashed or kept (`evidence_pack.build_detection`, after line 1163,
`redact.redact_payload`), and the gateway masks the whole request (`redact.egress_payload`).
The mutants below include the gates and the pack's mask, to show they cover the new field.

**Within what the topology-class gate permits: yes.** The class is the network context model's
slice, devices, links and "expected and observed adjacencies", no configuration line and no
secret (egress_classes.py's docstring; PHASE8_PLAN 15.11's table), and the model's endpoint
layer, MAC and IP by device and interface, is part of it (PHASE8_PLAN 15.15 item 2; Explain
withholds its endpoints with the topology, explain.py line 346, "Endpoints (MAC, address,
hostname) are the topology class (15.15, the operator's ruling)"). A host the controller lists
on a switch port is that: an observed endpoint, by MAC and address, on a switch's interface.
The `sdn` section, the flows and port rates, was already sent as that class, and the walk's MAC
pairs were already in its flows' matches; what is new is the topology's read of the port (a
host there whose MAC no flow names, and when it was read). Neither is a secret, so neither is
masked anywhere (by design: `redact` masks credentials, by position and by value, and never a
MAC or an address; measured on a host's words, `scratchpad/c2002_mask_probe.py`). A
credential-shaped string a controller put in a host's entry is masked in the pack and the
request (the test below, E11).

**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that applied the
change: each mutant one exact text replacement, found exactly once, in its own
`scripts/nmas-control` throwaway worktree of the change, then the aimed tests in CI's
interpreter, confined (`scratchpad/c2002-egress-hm.sh <name>`, one mutant per invocation;
tests/test_sdn_source_egress.py, test_sdn_source_from_topology.py, test_sdn_lab8.py,
test_sdn_classify.py, test_sdn_classify_cases.py, test_sdn_classify_walk_cases.py,
test_sdn_detect.py, test_sdn_evidence_v2.py, test_ai_explain.py and
test_sdn_auto_inferred_source.py). Baseline: 231 passed, 1 skipped. tests/test_sdn_source_egress.py
was written for this check before the mutants were run: the request as the gateway would send
it, through the real gateway and a fake provider, its detection block's keys and `source_from`
exact and its names exact (IPv4, and an IPv6 host beside one), the class off sending nothing
(the classifier, and Explain withholding the section), and a credential shape in a host's entry
masked in the pack and the request with its MAC and address sent as they are. Every run's
worktree was removed with the working tree untouched (nmas-control's fingerprint).

| mutant | result | killed by |
|---|---|---|
| C0 canary: the piece's `source_from` line raises | killed | 7: the four egress tests, the walk's flood, `observe`'s pack, the classifier test |
| E1 the piece carries no `source_from` (narrower) | killed | 7, the same |
| E2 `source_from` carries the whole lookup (its `source` too) | killed | 2: `test_the_request_carries_how_the_source_was_found_and_the_port_s_hosts_and_no_more` (both); C2002's own tests let it live |
| E3 each host carried as the controller's whole entry (every address, link-local included, its switch and port) | killed | 5: the request test (both), the class-off test, the walk's flood, the IPv6-only host |
| E4 a link-local IPv6 address taken as a host's address | killed | 7: test_sdn_lab8's no-ipv4, the IPv6-only host, no address, the host beside one with an address, and C2147's three IPv6 cases |
| E5 several hosts read as one, the first sent as the source | killed | 14: the request test's several case, the several and picker tests, C2147's several |
| E6 `names` gains the port's hosts' MACs | killed | 2: the request test (both); C2002's own tests let it live |
| E7 `names` loses the port's hosts (narrower) | killed | 2: the request test's several case, the classifier test |
| E8 the topology's source never the detection's (narrower) | killed | 15 |
| E9 the classifier's topology gate ignored | killed | 2: `test_the_topology_class_off_sends_nothing_of_a_port_s_source`, test_sdn_classify's `test_the_topology_class_off_sends_nothing` |
| E10 Explain's withheld section keeps the detection piece (`source_from` sent with the class off) | killed | 2: the class-off test, test_sdn_detect's `test_the_section_is_withheld_when_the_class_is_off` |
| E11 the SDN pack not masked before it is kept | killed | 1: `test_a_credential_shape_in_a_host_s_entry_is_masked_and_its_mac_and_address_are_not`; C2002's own tests let it live |
| E12 `observe` never reads the stored topology | killed | 1: `test_observe_reads_the_stored_topology` |
| E13 a rule given no topology looks it up anyway (a recorded case's rebuild changed) | killed | 20: test_sdn_classify_walk_cases's every case |

**Three would have lived on C2002's own tests (E2, E6, E11):** each widens what is sent (a
field, the MACs in `names`, an unmasked string) without changing what a detection names, and no
test of C2002's looked at the request as sent; each is killed by tests/test_sdn_source_egress.py,
written for this check. **Not covered here:** the gateway's own mask (`redact.egress_payload` in
`gateway.ask`), unchanged and checked by hand 2026-10-25 (`gateway.ask`, 485 mutants): the pack
is masked when it is kept, so a request built from a kept pack cannot tell the gateway's mask
from the pack's, and E11 shows the pack's covers the new field.

**The result: 13 mutants, every one killed; the canary killed.**

## 2026-10-29: Explain's fact sheet, new data off the host (C2117), by hand
**What touches the tier:** data off the host. Every Explain request but v1's carries a new data
block, `fact_sheet` (`modules/ai/fact_sheet.py`, `explain.facts`, `parts`, `budgeted`), computed
from the pack. What it may hold is bounded by what it is built from: the pack AS SENT
(`explain.sent_sections`, so a class gate's withholding holds in it) and the roles of the
topology sent; and it passes `redact.redact_text` before the gateway's own `egress_payload` over
the whole request. No masking code changed: the gateway's egress mask is as it was.
**The method:** each mutant its exact line in its own `scripts/nmas-control` throwaway worktree,
then tests/test_explain_fact_sheet.py and, where it reaches, tests/test_ai_explain_topology.py
(`scratchpad/ctl/ctl_16` to `ctl_18` and `ctl_21`; `ctl_common.py` replaces the line, which must
be there once, and names each failing test).
| the sheet not masked (`sheet` returns its lines unmasked) | killed | 1, `test_every_line_is_labelled_and_the_sheet_is_masked` |
| the sheet built from the stored pack, not the pack as sent | killed | 1, test_ai_explain_topology's `test_the_topology_class_off_sends_none_and_says_so` (a device id beyond the alert's own in the bytes sent) |
| the sheet's block not first (`PART` sorting last) | killed | 5 |
| canary: the sheet's builder raising | killed | 18 |
**The result: every mutant killed; the canary killed. The unmasked sheet is killed only by the
sheet's own test, which calls the sheet directly: no test plants a secret in a pack's log line
and reads the bytes sent, so the gateway's egress mask over the sheet is its own tests', not
shown here.**

## 2026-10-29: evaluation rounds through the provider's Message Batches API, by hand
**What touches the tier.** The operator's decision of 2026-10-29 (PHASE8_PLAN 15.12, "The
measurement budget and screening"): evaluation rounds, never a live feature, go through the
provider's Message Batches API, at half the standard rates. New: `gateway.ask_batch` (an
evaluation trigger only, refused by name before anything is read; the batch's shape, the
provider's limits; each request through `_prepared`, `ask`'s own gates and builder moved
unchanged out of `ask`, with the 1-hour TTL on the one cache mark; the per-call cap; the
evaluation's stop and the day cap judged on the batch's worst case and reserved for the
provider's 24 hours and one more; the bounded wait, a cancel past it; each result recorded,
errored, canceled and expired at no cost, a missing or unknown result at its worst case),
`batch_worst_case_usd`, `cache_writes`, `_received`'s batch pricing, `build_request`'s
`cache_ttl`; `anthropic_adapter.batch_create`, `batch_get`, `batch_cancel`, `batch_results`
(the key sent only to an address built from a batch id of the provider's shape, never to an
answer's `results_url`); `profiles.batch_prices_for`, `batch_cost_usd` (`BATCH_MULTIPLIER`
0.5, `CACHE_WRITE_1H_MULTIPLIER` 2.0, dated); `explain.explain_packs_batch` (what it sends).
**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it, on
the change's tree. Each mutant is one exact text replacement in one `scripts/nmas-control`
throwaway worktree. The aimed tests run through `scripts/nmas-test` (tests/test_ai_batch.py
and test_ai_batch_explain.py; for the lines `ask` shares, also test_ai_gateway_ask.py,
test_ai_gateway.py, test_ai_gateway_parts.py and test_ai_typed_text.py). The file is restored
and compared byte for byte before the next. The baseline passed (61 tests). A must-die canary
went first: `ask_batch` raising at its start, killed by 39. The first run had 6 survivors. Each
was read, given a test, and run again in its own worktree (marked *then killed*). Separately,
11 controls, each in its own `nmas-control` invocation, showed the new tests able to fail (the
trigger refusal, the TTL, the day cap, the stop, the batch rate, an unbilled result, matching
by custom_id, the wait's bound, the batch id's check, Explain's check, History's drawing): each
was killed.
| T1 a person or background trigger admitted (`not in KINDS`) | killed | the person and background cases of `test_a_person_a_background_job_or_no_trigger_is_refused_before_anything`, and the Explain round's |
| T2 no trigger refusal | killed | its three cases, and the Explain round's |
| T3 every trigger read as an evaluation | killed | the same |
| T4 the refusal's words naming no trigger whatever was given | killed | its person and background cases |
| S1 a batch out of shape not refused | killed | the four cases of `test_a_batch_out_of_shape_is_refused_and_nothing_sent`, and another |
| S2 a custom_id named twice taken | killed | its named-twice case |
| S3 a custom_id out of the provider's shape taken | killed | its shape case |
| S4 the provider's request limit not asked | killed | `test_a_batch_over_the_providers_limits_is_refused[BATCH_MAX_REQUESTS]` |
| S5 the provider's byte limit not asked | killed | its `BATCH_MAX_BYTES` case |
| S6 an empty batch taken | killed | the empty case |
| P1 a request `ask`'s gates refuse sent anyway | killed | `test_a_request_the_gateway_refuses_is_refused_alone_and_the_rest_sent`, `test_a_batch_while_a_workspace_limit_is_held_is_refused_and_nothing_sent` |
| P2 the per-call cap 1,000 times | survived (the test's cap was 0, under any multiple), then killed | `test_a_per_call_cap_holds_each_batched_request` (the cap planted just under and just over the worst case) |
| P3 the batched request built with no TTL | killed | the two body tests (the gateway's, Explain's) |
| P4 the TTL "5m" | killed | the same |
| P5 `build_request` dropping the TTL it is given | killed | the same |
| P6 `_prepared` never passing the TTL | killed | the same |
| P7 `_prepared` passing a TTL of None to every call | killed | `test_an_explain_pack_is_sent_as_the_request_s_one_mask_makes_it_and_nothing_said` (a call's builder takes no TTL) |
| P8 a batched request built without its context | killed | `test_each_batched_request_is_explain_packs_but_its_cache_ttl` |
| C1 the evaluation's stop doubled | killed | `test_a_batch_over_the_evaluations_stop_is_refused_naming_both` |
| C2 the stop never asked | killed | the same |
| C3 the day cap without the batch's worst case | killed | the day-cap refusal, and the spend-and-in-flight test |
| C4 the day cap without what is in flight | killed | `test_the_day_cap_counts_todays_spend_and_whats_in_flight` |
| C5 the day cap without today's spend | killed | the same |
| C6 `>` to `>=` at the day cap | killed | `test_a_batch_reaching_the_day_cap_exactly_is_sent` |
| C7 an unreadable record read as nothing spent | killed | `test_an_unreadable_record_refuses_the_batch` |
| C8 the batch reserved at $0 | killed | `test_the_batchs_worst_case_is_reserved_while_in_flight_and_settled_after` |
| C9 a reservation refused, the batch sent anyway | killed | 3, the day-cap refusal among them |
| C10 the reservation living 24 hours, not 25 | killed | the in-flight test, `test_the_reservation_lives_as_long_as_the_batch_could_bill` |
| C11 never settled | killed | 7 |
| C12 settled though a row was not recorded | survived (no test had a row refused), then killed | `test_a_row_that_could_not_be_recorded_leaves_the_batchs_reservation_to_expire` (added) |
| C13 a workspace limit held from before not cleared once the batch was taken | killed | `test_a_submitted_batch_clears_a_workspace_limit_held_from_before` |
| R1 the batch rate 1.0 | killed | 4, the batch-rate record test among them |
| R2 the 1-hour write at 1.25x input | killed | the record test, `test_the_batch_rate_is_half_of_every_standard_rate_and_dated` |
| R3 a 1-hour write priced as a 5-minute one | killed | the record test |
| R4 writes without a breakdown read as 5-minute | killed | `test_cache_writes_without_a_breakdown_are_the_dearer_1_hour[usage0]` |
| R5 a breakdown short of the total dropping the rest | killed | its `usage2` case |
| R6 a batched answer priced at the standard rate | killed | the record test |
| R7 an unbilled result counted at its worst case | killed | `test_errored_canceled_and_expired_are_recorded_so_unbilled_never_a_success` |
| R8 a result whose bill is unknown counted at $0 | killed | the missing-result test, the wait's bound test |
| R9 an error's message unmasked | killed | the errored test (a planted community string) |
| R10 every request given the first result | killed | 5, `test_results_are_matched_by_custom_id_in_any_order` among them |
| R11 a result for no waiting request kept unsaid | survived (it is never read), then killed | `test_a_missing_or_unknown_result_counts_its_worst_case` (its log line asserted) |
| R12 any result carrying a message read as an answer | survived, then killed | `test_an_errored_result_carrying_a_message_is_never_read_as_an_answer` (added) |
| W1 the wait's bound 10 times | killed | `test_the_wait_is_bounded_and_fires_naming_what_ran`, the canceled-past-its-bound test |
| W2 the bound 1x the stated hour | killed | the bound test (its words) |
| W3 no cancel past the bound | killed | 3 |
| W4 a transient state read ending the wait | survived (the cancel then ended the batch), then killed | `test_a_state_read_failing_transiently_is_asked_again` (now: never canceled, read twice) |
| W5 a refused state read asked again | killed | `test_a_state_read_refused_ends_the_wait_and_counts_the_worst_case` |
| A1 a batch id put in the address unchecked | killed | 4 cases of `test_a_batch_id_out_of_shape_is_refused_before_anything_is_sent` |
| A2 the id's shape a prefix only | killed | its `msgbatch_01/../x` case |
| A3 an answer's batch id not checked | killed | `test_an_answer_naming_a_batch_id_out_of_shape_is_provider_down` |
| A4 the results read from the batch's own address | killed | `test_the_adapter_submits_reads_cancels_and_reads_results_on_the_providers_host` |
| A5 a batch call with no key sent | killed | `test_no_key_sends_no_batch` |
| A6 a results line not JSON skipped | killed | `test_a_results_line_that_is_not_json_is_never_skipped` |
| A7 only the first request submitted | survived (the test submitted one), then killed | the adapter's wire test (now two requests) |
| A8 a workspace limit read as a plain bad request | killed | its `WorkspaceLimit` case |
| E1 v6's first request without its `looked_up` block | killed | `test_v6s_need_is_looked_up_once_and_its_follow_up_batched` |
| E2 Explain's batched request without its context | killed | `test_each_batched_request_is_explain_packs_but_its_cache_ttl` |
| E3 the follow-up without what was looked up | killed | the v6 test |
| E4 Explain's batched answers not checked | killed | `test_each_answer_is_checked_as_explain_pack_checks_it`, the body test |
**The result: 60 mutants; every one killed, six (P2, C12, R11, R12, W4, A7) after a test was
added or strengthened, each named above; the canary killed. The harness names a failing
parametrized test only up to the first space in its id. Not covered here: a live batch. No
provider request was made, and the wire shape is the provider's documentation, read
2026-10-29.**

## 2026-10-29: "WHO, guaranteed in code", the intent difference's lines off the host, by hand

**What touches the tier: data off the host.** The operator's order of 2026-10-29 (c): the
evidence pack (schema 7) carries the Intent check's differing lines, which Explain sends with
the pack to the AI provider (PHASE8_PLAN 15.11, the allowed class's "intent diffs"). Beside them,
and of the same kind as what was already sent, the intent file's last commit (its actor, how
established, time, sha) and each History piece's `verified`; History's actors were already
sent. The fact sheet's new line, "Changes and actions in the window", quotes no configuration
line but a pair of the pack's own masked lines (the same shape on both sides). The changed lines
that decide what leaves and how it is masked:
- `modules/evidence_pack.py`: `intent_lines`, lines 450 to 453 (only a difference; at most
  `INTENT_LINES`; each line through `redact.redact_egress`); `intent_section`, line 520 (the
  piece's lines are `intent_lines`', never the comparison's own).
- `modules/ai/fact_sheet.py`: `_intent_words`, line 302 (only a pair differing in a masked value
  is quoted); `sheet`, line 487 (the sheet through `redact.redact_text`, unchanged).
No line of masking code changed (`modules/redact.py`'s one change is its docstring, naming the
pack's intent lines as the one stored thing the egress mask is applied to). The pack's own
mask over every string (`build`, line 1196, `redact.redact_payload`) and the gateway's over the
request (`gateway.ask`, line 624, `redact.egress_payload`) stand behind both; the mutants below
include them, to show they cover the new field.
**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it, on the
change's tree (uncommitted, on 0b7802aa). Each mutant is one exact text replacement, found
exactly once, in its own `scripts/nmas-control` throwaway worktree (`scratchpad/ctlwho/<name>.py`
through `ctlwho/run.sh`, one per invocation; `ctl/ctl_common.py` replaces the text and names
each failing test), then the aimed tests through `scripts/nmas-test` in CI's interpreter
(tests/test_explain_who.py, test_evidence_pack.py, test_explain_fact_sheet.py,
test_ai_explain.py). Baseline: 129 passed, 2 skipped. tests/test_explain_who.py was written for
this check before the mutants were run: a user secret, a community and a mid-line `$9$` hash
planted in the comparison's lines with its own mask bypassed (so the pack's mask is what keeps
them out), read in the pack, the store and, through the real gateway and the adapter, the bytes
sent; a value that became a known secret after the pack was built (only the gateway's mask
sees it); the cap; a match carrying no lines. Every worktree was removed with the working tree
untouched (nmas-control's fingerprint).
| mutant | result | killed by |
|---|---|---|
| H00 canary: `intent_lines` raising at its start | killed | 17 failed, 42 errors (every pack built), test_the_intent_check_carries_its_state_and_its_lines_masked and test_a_secret_in_an_intent_line_is_kept_as_its_shape among them |
| H01 lines carried for every state, a match's included | killed | 1, test_evidence_pack's `test_the_intent_check_carries_its_state_and_its_lines_masked` |
| H02 the lines masked by `redact_text` only, not the egress shapes | killed | 1, `test_a_secret_in_an_intent_line_is_kept_as_its_shape` (the mid-line hash kept in clear) |
| H03 the lines unmasked by `intent_lines` (the pack's whole-payload mask left) | killed | 1, the same (the hash no position names) |
| H04 no cap | killed | 1, `test_at_most_the_cap_of_lines_is_kept_and_its_counts_whole` |
| H05 the piece's lines the comparison's own, not `intent_lines`' | killed | 3, the shape, cap and match tests |
| H06 the pack's whole-payload mask off | killed | 1, test_evidence_pack's `test_a_planted_secret_in_an_alert_label_never_appears` (the intent lines are masked by their own mask, so none of the new tests sees it: it is the other fields') |
| H07 the gateway's egress mask off | killed | 2, `test_the_bytes_sent_hold_each_planted_secret_only_masked` (the late value) and test_ai_explain's `test_a_stored_secret_the_pack_kept_is_masked_in_the_bytes_sent` |
| H08 the sheet quoting every intent line, not only a masked pair | survived (the planted lines were one pair), then killed | 1, `test_only_a_line_on_both_sides_differing_in_its_masked_value_is_quoted` (added) |
| H09 the sheet unmasked | killed | 2, `test_the_line_is_in_the_sheet_after_the_reloads_masked_and_labelled` (a known value planted as a log line's user) and test_explain_fact_sheet's `test_every_line_is_labelled_and_the_sheet_is_masked` |
**The result: 10 mutants with the canary; every one killed, H08 after a test was added; the
canary killed. Not covered here: a real `intent_match` hydrating a stored secret into a `+`
line (its own mask, C1688, is its tests'); the lines are planted in the comparison's shape. No
provider request was made.**
**The tree it shipped in (C2191):** the check ran on 0b7802aa's tree with the change uncommitted;
the change shipped merged with the answer card in 0573860d0 ("Explain's answer card first, merged
with WHO guaranteed in code"), after the beta label's commit. The lines this check names
(`intent_lines`, `intent_section`, `_intent_words`, `sheet`, and `modules/redact.py`'s docstring)
were compared line for line between the checked patch and 0573860d0 when they were merged, and
are the same.

## 2026-10-29: an unmodelled secret's reference named without its value (C2109), by hand

**What touches the tier.** C2109: `parsers/base.py` `_ref_unmodeled_secrets` named a reference
`unmodeled_<label>_<sha256(context + prefix)[:10]>`, and for a header line the context is the
raw line, value included, so committed intent (pushed to its remote) held a 40-bit digest of the
line carrying the key, and a rotation renamed the reference. Now the context is masked by
`redact_positional` and the prefix by the values the line holds (each a whole token), so the
name is where the value stands, never what it is. A prefix holds a value only where a later
rule's value stands before this one (C2098's key-wrap keys before a host line's server key).
For a block's child or an interface's line nothing in the hashed text changes, so their names,
in intent committed before, are made again unchanged. **The expand** (CLAUDE.md, "Stored data
changes expand, then contract"): a reference named before resolves as it did (the credential
store holds it by its name; `hydrate_secrets` reads `secret_refs`); an acknowledgement naming one
still matches, because `render_artifact.ack_form` reads every `__secret__:unmodeled_<label>_<10
hex>` by its label alone at the gate (`acknowledgement_is_complete`, `acknowledgement_gap`) and
in the Intent tab's list (`intent_edit.unmodelled`), the line around it compared exactly. The
contract, later: none; a digest-free comparison is the rule now (a key rotated must not unset
an acknowledgement either).

**The method:** the narrowed hand check (PHASE8_PLAN 15.12), by the agent that built it, on the
change over 0573860d: each mutant one exact text replacement found exactly once, applied in a
`scripts/nmas-control` throwaway worktree of the change, tests/test_unmodeled_secrets.py run in
CI's interpreter, confined, the file restored after (`scratchpad/mut/run_mutants.py`,
`c2109.json`). Baseline: the aimed set (test_unmodeled_secrets, test_redact_ios_shapes,
test_render_artifact, test_template_approval, test_intent_editor, test_intent_editor_v2,
test_seed_intent, test_unmodeled_path, test_roundtrip, test_url_userinfo_masked, test_differs,
test_config_check, test_fleet_coverage) 1313 passed, 1 skipped; the first stage 40 passed.
Counts are the first stage's failures. Every worktree was removed with the working tree
untouched (nmas-control's fingerprint).

| mutant | result | killed by |
|---|---|---|
| C0 canary: the digest of the raw context and prefix (the code before C2109) | killed | 26, the two-values, rotation, old-digest, old-reference and acknowledgement tests |
| P1 the context hashed raw | killed | 26 |
| P2 the prefix hashed raw (its values not masked) | killed | 4, the key-wrap host line's two values and `auth` in `auth-port` |
| P3 the prefix masked by plain replacement, no token bounds | killed | 2, `test_a_value_like_a_word_of_its_prefix_never_renames_the_reference` |
| P4 no left token bound | survived, then killed | 2, by the same test given `port` (in `auth-port`) after the run, rerun in its own worktree |
| P5 no right token bound | killed | 2, the same test (`auth`) |
| P6 the digest without the prefix | killed | 4, the old names kept and two key-strings in one interface |
| P7 the context read as the line itself | killed | 2, `test_a_line_with_no_value_in_its_context_keeps_the_name_it_had` |
| P8 the line's values never collected | killed | 4, as P2 |
| A1 `ack_form` compares exactly (the code before C2109) | killed | 2, `test_an_acknowledgement_naming_an_old_reference_still_matches` |
| A2 `ack_form` reads 8 of the digest's 10 characters | killed | 2, the same |
| A3 the gate's completeness exact on the acknowledgement's side | killed | 2, the same |
| A4 the gate's completeness exact on the unmodelled side | killed | 2, the same |
| A5 the gap's unacknowledged lines compared exactly | killed | 2, the same |
| A6 the gap's stale lines compared exactly | killed | 2, the same |
| A7 the Intent tab's list compared exactly | killed | 2, the same (its list's assertion) |

Not run as mutants, each equivalent by construction and so removed from the code before the
run: the line's values replaced longest first (a value read to its line's end is never inside a
prefix, and a token-bounded one cannot be read inside another), the placeholder naming the
value's label, and a token bound after the digest in `ack_form` (a reference ends at its digest).

**The result: 16 mutants with the canary; every one killed, P4 after a test was given a second
value; the canary killed. The stated limit: a key spelled as a whole word of its own prefix
(`1812` beside `auth-port 1812`) masks that word too, so its name differs from another key's;
no value is in it either way. Not covered here: two values of one kind under one context and
one prefix (a key chain's two `key-string 7` children) share one name, the first value lost,
before C2109 as after (registered, not worked).**

## 2026-10-29: a commit message masked before git sees it (C2059), by hand

**What touches the tier.** C2059: a person's typed line became a list repository's commit
subject verbatim ("Why, in one line" on the Intent tab and every intent editor summary through
`intent_edit.commit_many`; a template's message; a decline's and a retirement's typed `Reason:`),
and that repository is pushed to its remote, whose history is never rewritten: data off the
host. Now `repo.commit`, the one function every commit in a list's repository passes
(tests/test_every_commit_publishes.py), commits `repo.masked_message(message)`: the egress mask
(`redact.redact_egress`, C1845's mask for typed text, by position, by every stored value, and by
the egress shapes), a line at a time, the masking logged without the value. Why the egress mask
and not `redact_text` alone: a typed summary follows `host_vars: <device> `, so a rule anchored
at a line's start (`enable secret`, a line's `password`, a server block's `key`) never reads it
(found by this change's own test: `empty: enable secret 0 <v>` committed in clear under
`redact_text`). Why a line at a time: over the whole message, a subject ending in `secret` (the
credential rotation's own, "… a device-generated type-9 secret") took the next line's first
word, the `Source:` trailer's key (found by tests/test_config_check.py's
`test_a_scheduled_rotation_commits_through_the_real_commit_path`). Annotated tag messages
(`_make_tag`, the retirement's archive, the migration's baseline) and CI notes were read: each is
made by the program from claims and counts, no typed text, and not masked here.

**The method:** as C2109's, on the change over C2109's state: each mutant one exact text
replacement found once, in a `scripts/nmas-control` throwaway worktree, the first stage
tests/test_commit_message_masked.py (`scratchpad/mut/c2059.json`). Baseline: that file 17 passed;
the commit-message readers (57 files: every test reading `%s`, `%B`, a trailer or the commit
object, the intent editor's, the retirement's, the templates') 789 and 871 passed, the first
run's one failure the trailer case above, fixed before the mutants ran.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `repo.commit` masks nothing (the code before C2059) | killed | 13, every planted secret, the stored value, the template's and the direct commit's |
| M1 masked by `redact_text`, not the egress shapes | killed | 5, `enable secret` mid-line, the `$9$` hash, the `key 1 md5` key, the direct commit, the `Reason:` trailer |
| M2 the whole message masked at once, not a line at a time | killed | 1, `test_a_subject_ending_in_a_secret_word_keeps_the_next_line` (and the rotation's test in test_config_check) |
| M3 no stored values (position and shape only) | killed | 1, `test_a_stored_value_typed_in_prose_never_reaches_the_commit` |
| M4 the subject line alone masked | killed | 1, `test_a_typed_reason_in_the_body_is_masked_and_the_other_trailers_kept` |
| M5 the masking never logged | killed | 1, `test_the_masking_is_logged_without_the_value` |
| M6 the masking logged on every commit | killed | 1, `test_a_line_with_nothing_to_mask_is_committed_as_typed` |

**The result: 7 mutants with the canary; every one killed; the canary killed. Not covered here:
the person is not told on the Intent tab that the line was committed masked (the commit's
subject shows it; registered, not worked); what the repositories' history already holds (the
row's measurement, a host step counting subjects whose masked form differs, counts only, is the
operator's); an over-masked word after `secret`, `password` or `key N` in a system subject costs
the word and leaks nothing.**

## 2026-10-29: the passwords masked only on egress, and a TACACS+ host line's spaced key (C2086, C2097), by hand

**What touches the tier.** C2086: `ip ftp password [type] <pw>`, IS-IS's `isis password <pw>
[level-1 | level-2]`, `area-password <pw> [authenticate snp …]` and `domain-password <pw>
[authenticate snp …]`, and `l2tp tunnel password [0 | 7] <pw>` passed `redact_text` in clear
(measured 2026-10-28), the egress mask catching them only by resemblance (`egress_password`), so
goldens' reads, logs, the archive and the parsers' intent carried them. Three rules added to
`redact._POSITIONAL` (`ftp_password`, `isis_password`, `l2tp_tunnel_password`), each naming its
carriers, bound by C745's three rules; words for each in `gateway.MASK_WORDS`. **Shape against
enumeration, surveyed:** one rule for "a command line whose keyword ends in `password`" would
read IOS's own `aaa password restriction` (no value) as a password and mask its keyword, and
lower-case prose ("your password is …"); the fleet's captures hold none of the five (searched
for `assw` through `scripts/nmas-config-read`: user lines and `no service password-encryption`
only). So each carrier is named, as C745's third rule requires, and the egress mask stays the
one over-reading superset (it runs `redact_text` first, so these now keep their own labels
there: one table, read by both). C2097: `tacacs-server host … key <k>` with a spaced key kept
every word after the first. The command reference lists `[nat] [port [integer]]
[single-connection] [timeout [integer]]` after `[key string]`, and whether IOS reads a spaced
key to the line's end there is the register's unmeasured question (a device's). The decision:
read the clear key to the line's end from the first bare `key` (`_TACACS_HOST_KEY`, at the
table's head with the other keys read so, `_KEY_CLEAR` and `_KEY_HIDDEN` as C2085's): every word
of the key is masked whichever way IOS reads it; the stated cost is an option typed after a
clear key masked with it (and kept inside the key's reference by the parsers, rendered back byte
for byte). Reading only up to a trailing option would print a key's last words whenever IOS
reads them as key (refusing by resemblance is safe, allowing is not). A hidden key (`7`) is one
token, its options kept.

**The method:** as C2109's, on the change over C2059's state: each mutant one exact text
replacement (two or three where it moves or replaces several rules, each found once), in a
`scripts/nmas-control` throwaway worktree, the first stage tests/test_redact_ios_shapes.py and
test_ai_typed_text.py (`scratchpad/mut/c2086.json`, `c2086_rerun.json`). Baseline: that stage
1001 passed; the aimed set (C2074's twelve files, test_commit_message_masked.py) 1393 passed, 1
skipped. The first run's three survivors (F2, I6, I11) were each given a test and rerun in their
own worktree with four mutants of the same kind (L4, F6, L5, T9), whose first rerun left F6, L5
and T9 alive; each given a test and run again: all killed. Counts are the first stage's
failures, in the run that killed them.

| mutant | result | killed by |
|---|---|---|
| C0 canary: the three rules out and the TACACS+ host key one token from the LAST `key` (the table before) | killed | 115 |
| T1 the TACACS+ carrier the LAST `key` (no exclusion) | killed | 3, a key holding `key` |
| T2 the TACACS+ clear rule out | killed | 43 |
| T3 the TACACS+ hidden rule out | killed | 18 |
| T4 the TACACS+ clear key one token (the limit C2085 stated) | killed | 28 |
| T5 the TACACS+ hidden key to the line's end | killed | 6, the options after a hidden key |
| T6 the TACACS+ rules at the table's end | killed | 2, a clear key holding `key-string` |
| T7 `\s` between the TACACS+ tokens | killed | 2, a `key` ending its line |
| T8 the TACACS+ carrier case-sensitive | killed | 3 |
| T9 the TACACS+ carrier with no word start | survived, then killed | 1, `pytacacs-server host …` (added) |
| F1 the FTP rule out | killed | 30 |
| F2 the FTP type any number of digits | survived, then killed | 3, `ip ftp password 12345678 extra` (added) |
| F3 the FTP rule with no type | killed | 10 |
| F4 `\s` after the FTP type | killed | 1, `ip ftp password 7` ending its line |
| F5 the FTP rule case-sensitive | killed | 4 |
| F6 the FTP carrier with no word start | survived, then killed | 1, `unzip ftp password prompts` (added) |
| I1 the IS-IS rule out | killed | 58 |
| I2 the IS-IS type refuses no keyword | killed | 9 |
| I3 the type refuses `level-1` and `level-2` only | killed | 3, `area-password 5 authenticate …` |
| I4 the type refuses `level-2` and `authenticate` only | killed | 3, `isis password 5 level-1` |
| I5 the type refuses `level-1` and `authenticate` only | killed | 3, `isis password 7 level-2` |
| I6 the refusal a prefix (no token end) | survived, then killed | 3, `area-password 0 authenticateMe` (added) |
| I7 `area-password` not a carrier | killed | 15 |
| I8 `domain-password` not a carrier | killed | 15 |
| I9 `isis password` not a carrier | killed | 27 |
| I10 the IS-IS rule with no type | killed | 3 |
| I11 the IS-IS carrier with no word start | survived, then killed | 1, `the crisis password reset was logged` (added) |
| L1 the L2TP rule out | killed | 21 |
| L2 the L2TP rule with no type | killed | 9 |
| L3 `\s` after the L2TP type | killed | 1 |
| L4 the L2TP type any number of digits | killed | 3, `l2tp tunnel password 12345678 extra` (added with F2's) |
| L5 the L2TP carrier with no word start | survived, then killed | 1, `xl2tp tunnel password option` (added) |
| O1 the C2086 rules at the table's head | killed | 3, a clear key holding `area-password`, `ip ftp password`, `l2tp tunnel password` |
| B1 the three labels one | killed | 49 |
| W1 the IS-IS words removed from `gateway.MASK_WORDS` | killed | 1, `test_every_mask_redact_makes_has_its_words` |

A `(?=\S)` after each type was removed before the run, equivalent by construction (`_VALUE`
needs a non-space where it stands).

**The result: 35 mutants with the canary; every one killed, seven after a test added for each
(said above); the canary killed. The test that pinned C2085's limit,
`test_a_tacacs_host_lines_key_stays_one_token`, is replaced by
`test_a_tacacs_host_lines_clear_key_is_masked_to_the_line_end` (its premise moved; the commit
names it). Not covered here: how IOS reads a spaced key with options after it on a
`tacacs-server host` line (the register's measurement, a device's); `vtp password` and other
`password` carriers not in C2086's row (registered, not worked).**

## 2026-10-29: a call whose row the record refused keeps counting against the caps (C2047), by hand

**What touches the tier.** C2047: a sent (and possibly billed) AI call whose row the record of
AI calls refused stopped counting against the day cap once its reservation (C2039) expired,
587.5 s later: the spend the caps read held nothing for it, so the cap read low. Now the
gateway keeps such a call's reservation as **unrecorded** (`reservations.hold_unrecorded`):
it never expires, it holds the cost the row would have counted (an answer's actual cost, a
refusal's row its own, an exception its worst case), and it keeps a late row of the call's
names and numbers (`late_row`, `LATE_ROW_KEYS`: no request, answer, output or tokens), at the
call's own time. Every reserve asks the record to take each late row again, under the lock and
before the caps are judged; a row taken is the record's to count, and the reservation goes
once all of its rows have. A refused call still writes what was taken. Needs attention names
each such call (`ai_spend` `unrecorded`, danger), whatever AI's state, until the record takes
it. The batch path (`ask_batch`) had the same shape and is held the same way, by the rows the
record refused alone. If the reservations store cannot be written either, it is said at
CRITICAL; the reservation as it was counts the call to its expiry and every later reserve,
which must write the store, refuses. Not done: the register's shape of refusing every call
while an unrecorded one is held (the cap counting it is what the cap needs; a record that
refuses every write refuses every call already, as `spent_usd` reads it unreadable or the
reserve's own write fails).

**The method:** as C2109's, on the change over C2086's state: each mutant one exact text
replacement (two for the canary), in a `scripts/nmas-control` throwaway worktree, the first
stage tests/test_ai_reservations.py and test_ai_batch.py (`scratchpad/mut/c2047.json`,
`c2047_rerun.json`). Baseline: that stage 92 passed (93 after the test R8 called for); the AI
and Needs attention set (test_ai_gateway, test_ai_spend, test_ai_spend_v2,
test_ai_provider_limit, test_ai_background, test_needs_attention, test_attention_rows_act,
test_acknowledge, test_manual, test_manual_references, test_history_v2 with the two) 547
passed, 4 skipped. No provider request was made: every send is the tests' fake.

| mutant | result | killed by |
|---|---|---|
| C0 canary: a refused row's reservation left to expire (the gateway before C2047, both paths) | killed | 10 |
| R1 an unrecorded reservation expires like any other | killed | 9, `test_an_unrecorded_call_still_counts_against_the_day_cap_after_its_reservation_expires` among them |
| R2 the late rows never asked of the record again | killed | 5 |
| R3 a late row taken but its reservation kept | killed | 4 |
| R4 the reservation keeps the worst case, not the rows' cost | killed | 6 |
| R5 a late row's time when it is kept, not the call's | killed | 1, `test_a_late_row_keeps_the_calls_own_time_whenever_it_is_kept` |
| R6 a partly taken entry keeps its old cost | killed | 1 |
| R7 a partly taken entry dropped whole | killed | 1 |
| R8 a refused call writes the late rows taken only when an entry went | survived, then killed | 1, the same test's `one-left` case (added) |
| R9 the reader leaves an expired unrecorded one out | killed | 7 |
| R10 a store that cannot be kept said at ERROR, not CRITICAL | killed | 1 |
| R11 a late row keeps the request | killed | 1 |
| R12 a late row's cost nothing | killed | 8 |
| G1 an answer counted at its worst case | killed | 5 |
| G2 a refusal's row counted at the worst case | killed | 1 |
| G3 an exception counted at nothing | killed | 1 |
| G4 an answer's late row always `ok` | killed | 1 |
| B1 the batch's refused rows left to expire | killed | 1 |
| B2 the batch's late rows counted at their worst case | killed | 1 |
| A1 no Needs attention row | killed | 2 |
| A2 the row only while AI is on | killed | 2, `test_the_row_stands_while_ai_is_off` |

Removed before the run, equivalent by construction: the exception path setting the counted
cost again (it is set to the worst case before the send, and nothing after the answer's own
setting can raise).

**The result: 21 mutants with the canary; every one killed, R8 after a test case was added;
the canary killed. Not covered here: a record that takes a late row twice (a write the record
reported refused that had in fact landed) counts the call twice, high, never low; while
unrecorded, a call counts against every day's cap, not only its own.**


## 2026-10-29: a change record's shape off the host (PHASE8_PLAN 16.11 item 3), by hand
**What touches the tier:** data off the host. A new feature, `change_record` (a person's press
in the deploy preview, `modules/ai/change_record.py`), sends one data block, `change`: the
program's shape in keywords (`shape`, `keywords`), never the program; a line that would be
masked on its way out left out whole and counted; the device, its platform, Verify's scope, the
preview's derived effects and verify checks in its own words, counts and Mercury's risk level
(`sent`, its keys `SENT_KEYS`). The stated reasons a person typed are never sent. The call is
refused where the network's topology class is off (`egress_classes.topology_allowed`). No masking
code changed: the gateway's egress mask covers the request as for every call.
**The method:** each mutant its exact text in its own `scripts/nmas-control` throwaway worktree
(`scratchpad/item4/mutant.py` with `mutants.json`: the text must be there once), then
tests/test_ai_change_record.py and, where named, tests/test_ai_change_record_cases.py, each
failing test named.

| Mutant | Verdict | Tests failing |
|---|---|---|
| a line carrying a secret kept in the shape (the left-out rule removed) | killed | 1, `test_a_planted_secret_s_line_is_left_out_whole_and_never_in_the_bytes` (its count of 3 left out) |
| a line's keywords not bounded (every word, values included) | killed | 7, `TestKeywords` |
| the program's lines added to what is sent | killed | 7, `test_the_request_is_the_prompt_and_the_change_s_shape_only` and six cases' `never_sent` |
| the stated reasons added to what is sent | killed | 3, the reason's own test among them |
| the topology class gate removed | killed | 1, `test_a_network_whose_topology_class_is_off_sends_nothing` |
| canary: the shape's builder raising | killed | 16 and 22 errors |

**The result: every mutant killed; the canary killed. The left-out rule is held by its count,
not by the bytes: with it removed, the planted values still did not reach the bytes, because a
line's keywords stop at the first token that can hold a value; the two rules each hold the
secret's value out alone.**
## 2026-10-29: the builder at the count, `gateway.counter` takes the prompt (C2157), by hand
**What touches the tier.** C2157: `gateway.counter(feature, ...)`, the press's token-count
gate a context-budget selector measures by before `ask` (`nl_query.select_context` for
Metrics, `explain.budgeted`), took no prompt, so its decision could not tell Ask in words'
Metrics from Logs (one task, `nl_query`), and a switch per builder (C1953 part 2) could not
stop Metrics' count request to the provider. Now `counter(feature, prompt, *, actor, trigger)`
takes ``(name, version)`` as `ask` does (required, positional); its decision refuses a prompt
`prompts.load` refuses, as `ask` does (`prompt`), so no count is asked for a builder whose call
could not be sent, and the line beside it is where a per-builder switch reads it; the `Counter`
carries ``prompt`` (``<name>.v<N>``, as a call's row names it), `_prepared`'s own Counter
carries the call's; a count the provider's usage limit refuses records ``prompt`` on the hold
(`provider_limit.record`, a new key, empty for a send, whose row names it). Both callers pass
the press's own prompt (`nl_query.metrics`: `prompt`; `explain._prepare_pack`:
`tuple(prompt)`). Not done: the switch itself (C1953 part 2).
**The method:** as C2109's, on the change over b57f2646: each mutant one exact text
replacement, in its own `scripts/nmas-control` throwaway worktree, required to
match once, then tests/test_ai_token_count.py, test_ai_provider_limit.py, test_ai_explain.py,
test_ai_nl_query.py, test_ai_gateway.py and test_ai_batch.py run whole in CI's interpreter,
confined (`scratchpad/item3g/mut.py`, `results.txt`). Baseline: 333 passed, 5 skipped. No
provider request was made: every count and send is the tests' fake. The working tree changed
once during the run (docs/TESTING.md, edited by hand while H1 ran; nmas-control said so and
exited 3); H1 ran in its snapshot, so its result stands.
| mutant | result | killed by |
| C0 canary: `counter` raises before it returns | killed | 53 |
| P1 Metrics' counter given the served `PROMPT`, not the press's | killed | 1, `test_the_metrics_count_is_asked_with_the_presss_own_prompt` |
| P2 Explain's counter given the served `PROMPT`, not the press's v6 | killed | 1, `test_v6_s_count_is_asked_with_the_presss_own_prompt` |
| P3 Metrics' counter given no prompt | killed | 42 (a `TypeError`: the prompt is required) |
| D1 the decision ignores the prompt (no `prompts.load`) | killed | 2, `test_a_builder_refused_at_the_decision_is_not_counted_and_the_other_is` among them |
| D2 the prompt's refusal caught and dropped | killed | 2 |
| D3 the prompt judged only when another gate already refused | killed | 2 |
| R1 the Counter given no prompt | killed | 5 |
| R2 the prompt named without its version | killed | 5 |
| R3 the Counter drops the prompt it is given | killed | 6 |
| R4 `ask`'s own Counter given no prompt | killed | 1, `test_the_calls_own_count_carries_its_prompt` |
| H1 a limited count's hold not given the prompt | killed | 1, `test_a_count_refused_for_the_usage_limit_records_the_builders_prompt` |
| H2 the hold drops the prompt key | killed | 2 |
| H3 the hold's prompt always empty | killed | 1 |
| S1 the count sent despite a refusal (the `allowed` check removed) | killed | 4 |
**The result: 15 mutants with the canary; every one killed. Not covered here: no switch per
builder exists yet, so what is shown is the decision reading the prompt (a refusal planted at
`prompts.load` for Metrics alone stops its count and its call, and Logs' goes on), not a
setting; the batch path (`ask_batch`) counts through `_prepared`, so it is R4's.**

## 2026-10-29: the classifier's request built in one place for a call and a replay (C2023), by hand
**What touches the tier.** C2023's replay half: what `closed_loop.classify_pack` sends to the
provider (its gates and its request) moved, unchanged, into `closed_loop.prepare_classify`,
which `classify_pack` calls and an evaluation's replay calls with a response-policy
permutation (`pol`, from `closed_loop.policy_of`, the shaping `policy` now shares), so a
replayed request is the call's byte for byte under that policy. `classify_pack` never passes a
permutation; every preview and confirm still checks the network's own (`policy_refusal`).
**The method:** as C2157's, on the change over 4e1be7a7: each mutant one exact text
replacement, in its own `scripts/nmas-control` throwaway worktree, required to match once,
then tests/test_sdn_policy.py, test_sdn_classify.py, test_sdn_source_egress.py,
test_sdn_classify_normal.py, test_sdn_classify_cases.py, test_sdn_policy_replay.py,
test_sdn_flow_effect.py and test_sdn_pack_bounds.py run whole in CI's interpreter, confined
(`scratchpad/item3m/mut.py`). Baseline: 160 passed. No provider request was made: every send
is the tests' fake.
| mutant | result | killed by |
| C0 canary: `prepare_classify` raises before its first gate | killed | 59 |
| M1 the catalogue every action answering the rule, not the policy's | killed | 8 |
| M2 a replay's permutation ignored (the network's own asked) | killed | 5 |
| M3 a policy that cannot be read not refused | killed | 2 |
| M4 the classification marking not refused | killed | 1, `test_a_network_carrying_a_classification_marking_sends_nothing` |
| M5 the topology class off not refused | killed | 2 |
| M6 a pack changed since it was kept not refused | killed | 1, `test_a_pack_changed_since_it_was_kept_is_refused_and_nothing_is_sent` |
| M7 the call sends no data blocks | killed | 12 |
| M8 the call sends no catalogue | killed | 10 |
| M9 the answer checked under the default policy, not the one asked | killed | 2 |
| M10 `policy_of` reads a value that is not a policy as one | killed | 3 |
| M11 `policy_of`'s default the last action, not the first | killed | 4 |
| M12 the subject without the detection's id | killed | 2 |
| M13 a section with no detection not refused | survived, then killed | 1, `test_a_pack_whose_section_holds_no_detection_is_refused_and_nothing_is_sent`, added for it (baseline then 161 passed) |
**The result: 14 mutants with the canary; every one killed, M13 by the test written when it
survived (the refusal predates the move; no test held it).**

## 2026-11-01: a typed account secret replaced by the device's own form (C2031), by hand
**What touches the tier.** Code that stores a secret value: after a verified deploy, the
pipeline's stage 8.5 (`pipeline._capture_typed_secrets`) calls
`credential_rotation.capture_typed_secrets`, which, for each `users[]` account whose stored
secret is a value a person typed (kind `plaintext`, read by `credentials.template_secret_kind`
without decrypting it), stores the device's own form of it (type 5, 7, 8 or 9, read from the
configuration captured after verify) in its place, kind `hash`, as a rotation does for the
managed account. It returns and logs no value.
**The method:** as C2157's, on the working tree over ebbf71ca: each mutant one exact text
replacement, required to match once, in its own `scripts/nmas-control` throwaway worktree,
then tests/test_secret_capture_back.py run whole in CI's interpreter (`scratchpad/mut_c2031.py`).
Baseline: 9 passed. No device was asked: every configuration is the tests' own text.
| mutant | result | killed by |
| C0 canary: `capture_typed_secrets` raises before its loop | killed | 5 |
| M1 the kind check removed (a rotation's hash taken for a typed value) | killed | 4 |
| M2 the device's form admits type 0 (the typed text itself) | killed | 1, the type-0 case |
| M3 the device's form not checked (an absent line stored as empty) | killed | 2 |
| M4 the captured value stored as `plaintext`, not `hash` | killed | 2 |
| M5 another account's line captured | killed | 3 |
| M6 the captured value returned in the result | killed | 2, `test_no_value_is_returned_or_logged` among them |
| M7 the stage never calls the capture | killed | 1, `test_a_verified_device_is_captured` |
| M8 the capture made before a rolled-back or failed device is skipped | killed | 2 |
| M9 a failure raised, not said | killed | 1, `test_a_failure_is_said_never_raised` |
| M10 every entry's kind read as `plaintext` | killed | 4 |
**The result: 11 mutants with the canary; every one killed.**

## 2026-11-01: a value a person types for a secret reference (C235, board H-S), by hand
**What touches the tier.** Code that stores a secret value: `secret_refs.set_value` stores the
value a person typed for a reference *host*'s committed intent names
(`credentials.set_template_secret`, kind `plaintext`), once every check passes: the two entries
match, it is one token a CLI accepts, the reference is named in intent, it is not the account
Mercury signs in with (Rotate only), and a reason is given. It records the set (who, when, the
device, the reference, the reason) in the network's repository and commits it; no value is
returned, logged or recorded. `listing` names each reference's state, never a value.
**The method:** as C2031's, on the working tree over 6749c68a: each mutant one exact text
replacement, required to match once, in its own `scripts/nmas-control` throwaway worktree,
then tests/test_secret_refs.py run whole in CI's interpreter (`scratchpad/mut_secret_refs.py`).
Baseline: 8 passed. No device was asked. M12 first survived: `Logger.addHandler` gives every
handler the masking filter (modules/redact.py), which masks a value once it is stored, so a
test reading the log through caplog, or through a handler it added, saw the logged value
masked. The test now puts its own handler on the logger's list directly and reads what the
module says, not what the net catches; M12 is then killed.
| mutant | result | killed by |
| C0 canary: `set_value` raises before its checks | killed | 7 |
| M1 a failed check not refused | killed | 6 |
| M2 the value may hold a space | killed | 1, the space case |
| M3 Mercury's own account settable | killed | 1, the managed case |
| M4 a reference intent does not name settable | killed | 1, the not-named case |
| M5 the value stored as `hash`, not `plaintext` | killed | 1 |
| M6 no reason needed | killed | 1, the no-reason case |
| M7 the value written into the record | killed | 1, `test_a_value_is_stored_typed_and_its_set_recorded_and_committed_without_it` |
| M8 the two entries not compared | killed | 1, the differ case |
| M9 Mercury's own account listed as settable | killed | 1, the listing test |
| M10 the device's own form listed as typed | killed | 1, the listing test |
| M11 the record's commit not returned | killed | 1 |
| M12 the value logged | survived, then killed | 1, by the test's own handler on the logger's list |
**The result: 13 mutants with the canary; every one killed, M12 once the test read the
module's own log past the masking net.**
**The route that carries the value** (`intent_v2.secrets_set`, board H-S's Store the value)
passes it to `set_value` and draws nothing of it: tests/test_intent_secrets_v2.py asserts the
value in no response (the set, the refusal, the card after). Its controls, each in its own
`scripts/nmas-control` worktree: the route declared a read (no gate) fails
`test_a_viewer_who_is_not_a_verified_person_is_offered_none_and_refused`; the settable filter
removed fails the two `?set=` cases for Mercury's own account and an unnamed reference; the
card left out of the tab fails the tab's test. Declared configure instead of approve passed:
both kinds need a verified person (identity.GATED_ACTIONS), so it is no control of this.

## 2026-11-01: instruction-like lines withheld on the egress path (C2271), by hand
**What touches the tier.** The egress path's step from the mask to the send: `gateway._prepared`
now passes every request part but the person's typed ones through
`injection.withhold_parts` before `build_request`, and the request is built from what it
returns; each withheld line is listed on the call's row and the result. It can only remove
text from what is sent (a matching line becomes "[withheld: …]"), never add data.
**The method:** as C2031's, on the C2176 branch (over 05d49928): each mutant one exact text
replacement, required to match once, in its own `scripts/nmas-control` throwaway worktree,
then tests/test_ai_injection.py run whole in CI's interpreter (`scratchpad/mut_injection.py`).
Baseline: 29 passed. M5 and M15 survived the first run (27 tests then); the test of the
gateway's own parts (`test_the_person_s_typed_words_go_as_typed_and_retrieved_data_is_withheld`)
was added for them, and both were killed on the second.
| mutant | result | killed by |
| C0 canary: `withhold` raises before it reads a part | killed | 7 |
| M1 the gateway never withholds | killed | 2 |
| M2 the request built from the parts before withholding | killed | 1 |
| M3 the row not told what was withheld | killed | 1 |
| M4 the result not told | killed | 2 |
| M5 the person's typed parts withheld too | killed | 1 (second run) |
| M6 `withhold_parts` ignores *skip* | killed | 1 |
| M7 a JSON part sent unchanged though something was withheld | killed | 2 |
| M8 a JSON part with nothing withheld written again (not byte for byte) | killed | 1 |
| M9 a text part sent unchanged | killed | 3 |
| M10 the matching line kept | killed | 3 |
| M11 a list's values not read | killed | 3 |
| M12 a dict's values not read | killed | 3 |
| M13 a JSON part read as one text | killed | 2 |
| M14 a pattern matched only at a line's start | killed | 9 |
| M15 a part that is not a string not read | killed | 1 (second run) |
**The result: 15 mutants with the canary; every one killed.**

## 2026-11-01: a person's press sent without the cache mark (C2261), by hand
**What touches the tier.** `gateway.build_request` (egress: the body sent) gains `cache`, False
sending no `cache_control` on the last system block; `gateway._prepared` sets it from the call's
trigger, a person's single press unmarked, a batch (its TTL), an evaluation and a background
feature's calls marked. The bytes sent change only by the mark: no part, no prompt text, no
mask moves (the operator's decision of 2026-11-01, "provided the prompt bytes are unchanged").
**The method:** as C2271's, over 7579a1e4 with the change: each mutant one exact text
replacement, required to match once, in one `scripts/nmas-control` throwaway worktree, the file
restored and compared byte for byte after each, then tests/test_ai_gateway.py and
tests/test_ai_typed_text.py run with `-x` in CI's interpreter
(`scratchpad/hand_check_c2261.py`, run 2026-11-01 ~23:4x UTC on nmas-control's snapshot
adc24bbf7f, its log kept). Baseline: both files pass.
| mutant | result | killed by |
| C0 canary: `build_request` raises before it builds | killed | `test_an_answer_is_validated_strictly_and_recorded_with_its_cost` |
| M1 `if cache:` → `if not cache:` | killed | `test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| M2 `if cache:` → `if True:` (every call marked) | killed | `test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| M3 `if cache:` → `if False:` (no call marked) | killed | `test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| M4 a person's trigger marked, the others not (`!=` → `==`) | killed | `test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| M5 `or` → `and` (only a batch marked) | killed | `test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| M6 `bool(cache_ttl)` → `not bool(cache_ttl)` | killed | `test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| M7 `marked = True` | killed | `test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| M8 `marked = False` | killed | `test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| M9 `cache=marked` → `cache=True` | killed | `test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| M10 `cache=marked` → `cache=False` | killed | `test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
| M11 `cache=marked` → `cache=None` | killed | `test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not` |
**The result: 11 mutants with the canary; every one killed; the file restored byte for byte.**

## 2026-11-02: a secret reference a committed intent layer names, settable on its device (C2299, board FC phase 2 (a)), by hand
**What touches the tier.** Code that stores a secret value: `secret_refs.set_value` accepts a
reference only when the device's intent names it, and that intent is now its committed intent
with the committed intent layers it takes merged under it (`_intent`, through
`intent_layers.for_device`, the chain's own merge), so a reference a tag layer names is listed
and stored for the device as its own are. A layer merge that cannot be made refuses the set by
name, nothing stored. What is stored, its kind and its record are unchanged (C235's check above).
**The method:** as C235's, on the working tree over f8227dda: each mutant one exact text
replacement, required to match once, in its own `scripts/nmas-control` throwaway worktree, then
tests/test_secret_refs_layers.py and tests/test_secret_refs.py run whole in CI's interpreter
(`scratchpad/mut_c2299.py`). Baseline: 13 passed. No device was asked.
| mutant | result | killed by |
| C0 canary: `_intent` raises | killed | all 5 of test_secret_refs_layers.py, and test_secret_refs.py's that read the real intent |
| M1 the layers not merged (the device's own alone) | killed | `test_a_tag_layers_reference_is_listed_and_set_for_the_device`, `test_two_tags_disagreeing_refuse_the_set_by_name_and_store_nothing` |
| M2 the row never read (no group reached) | killed | the same two |
| M3 no committed intent merged as an empty one | killed | `test_a_device_with_no_committed_intent_takes_no_layers_reference` |
| M4 a merge refused not turned into a refusal | killed | `test_two_tags_disagreeing_refuse_the_set_by_name_and_store_nothing` |
| M5 the refusal not naming the merge | killed | the same |
**The result: 5 mutants with the canary; every one killed; the file restored byte for byte.**

## 2026-11-02: the classifier's evaluation round as one batch (C1939's blind set), by hand
**What touches the tier.** A new path that sends data off the host for an evaluation:
`closed_loop.classify_packs_batch` builds each request with `prepare_classify` (the one request
path a call takes, unchanged: the pack's hash, the classification marking, the topology class,
the limits and the policy, then the parts) and sends them through `gateway.ask_batch` (unchanged:
evaluation triggers only, the egress mask, the caps and the record); each answer goes through
`checked_answer`, `classify_pack`'s own steps after its call moved into one function the call
and the batch share. `scripts/nmas-sdn-cases --batch` is its recorder. No mask, part or prompt
text moves.
**The method:** each mutant one exact text replacement, required to match once, in a
`scripts/nmas-control` throwaway worktree, the file restored and compared byte for byte after
each, then tests/test_sdn_classify_cases.py (and tests/test_sdn_classify.py for the first
five) run in CI's interpreter (`scratchpad/control_sdn_batch.py` and `control_sdn_batch2.py`,
2026-11-02 ~18:4x to 19:0x UTC). Baseline: both files pass.
| mutant | result | killed by |
| C0 canary: `classify_packs_batch` raises | killed | the three batch tests |
| M1 a batched answer not checked as a call's (`checked_answer` skipped) | killed | `test_a_batched_round_sends_what_a_call_sends_and_checks_each_answer_the_same`, `test_the_batch_recorder_reports_as_the_recorder_does` |
| M2 a batched request's parts not the call's (a part added) | killed | `test_a_batched_round_sends_what_a_call_sends_and_checks_each_answer_the_same` |
| M3 a case refused by the request path sent anyway | killed | `test_a_case_refused_before_any_call_is_its_result_in_every_run_and_not_sent` |
| M4 the batch recorder not checking expectations before it sends | killed | `test_the_batch_recorder_reports_as_the_recorder_does` |
| M5 the batch's id not kept | killed | the same |
| M6 to M9 the judge's `any_of` (not read; the farther alternative named; only the first judged; the checker reading only the first) | killed | `test_an_answer_either_alternative_allows_passes`, `test_a_mix_of_two_alternatives_misses_naming_the_nearer`, `test_the_check_reads_every_alternative_of_a_case_file` |
A first run had two survivors: `any()` → `all()` in the judge, an equivalent mutant (the
shortest of the alternatives' misses is `[]` whenever one passes), removed by writing the line
as that `min` alone; and the checker reading only the first alternative, which a test calling
`_stale` directly could not see, now killed by a test through `check`.
**The result: 9 mutants with the canary; every one killed; the files restored byte for byte.**

## 2026-11-03: the toolbar assistant's question, a typed part (card P7, stage 1), by hand

**What changed in the tier:** a new task, `assistant`, declares its typed part in
`gateway.TYPED_PARTS` (`("question",)`), so the question a person types or pastes is masked by
position and by known value as it leaves, and said back in words (the gateway's own mask, board
P7's answer 4: no second mask). Two writes of the person's words, each masked:
- the manual's gap record (`assistant.record_gap`, the question through `redact.redact_egress`);
- the retriever's own read, which ranks the manual from the question masked and its
  placeholders taken out, so a pasted value never ranks the manual.

No mask rule changes.
**The method:** each mutant one exact text replacement, required to match once, in a
`scripts/nmas-control` throwaway worktree, then tests/test_ai_assistant.py run in CI's
interpreter (`scratchpad/ctl_shr.py` t1 to t4, 2026-11-03 ~01:0x UTC). Baseline: the file passes
(9).

| mutant | result | killed by |
|---|---|---|
| C0 canary: an answered question returned with `ok` False | killed (its first run survived: no test asserted `ok` on an answer; the assertion was added, and it then died) | `test_the_passages_chosen_are_sent_after_the_cached_screens` |
| T1 the question not declared a typed part (`()`) | killed | `test_a_pasted_secret_is_masked_before_it_leaves_and_said` |
| T2 the gap's record holding the question unmasked | killed | `test_the_route_draws_the_answer_and_records_a_gap_masked` |
| T3 the retriever ranking the question unmasked | killed | `test_a_pasted_secret_is_masked_before_it_leaves_and_said` |

**The result: 3 mutants with the canary; every one killed; the worktree removed each time.**

## 2026-11-03: the preview's masked render says a reference with no value (C2332), by hand

**What changed in the tier:** `render_artifact.build_artifact`'s masked render (the preview and
`intended/`, never sent) masks only the references that resolved. A reference the truthful
render placed as `<missing-secret:<name>>` (no value stored) stays that placeholder, never the
mask a stored value gets. The Intent tab's rows then say it in words (`intent_edit.no_value_words`).
The truthful render, the program sent, and every comparison (`report`, `intent_drift`) are
unchanged. The danger the hand check guards is a lookup that answers nothing for a reference
that HAS a value: `roundtrip.render` then falls back to the hydrated value itself, and the real
secret is in the preview.
**The method:** each mutant one exact replacement of the changed line, required to match once,
in a `scripts/nmas-control` throwaway worktree, then tests/test_secret_refs_resolve.py,
test_previews_mask_secrets.py, test_no_get_returns_a_stored_secret.py,
test_no_post_returns_a_stored_secret.py and test_render_artifact.py, one worker, in CI's
interpreter (`scratchpad/mut_c2332.py`, 2026-11-03 ~04:3x UTC). Baseline: they pass.

| mutant | result | killed by |
|---|---|---|
| C0 canary: the mask itself changed (`'not-the-mask'`) | killed | `test_render_is_masked`, `test_masked_render_is_refused_on_a_deploy_path`, the new test |
| L1 the lookup answering nothing for every reference (each resolved value rendered) | killed | `test_no_planted_value_comes_back` (anon and person), `test_render_is_masked`, the new test |
| L2 no reference ever without a value (every reference masked: the defect back) | killed | `test_the_preview_says_a_reference_has_no_value_and_masks_one_that_has` |
| L3 the test inverted (a resolved value rendered, a missing one masked) | killed | `test_no_planted_value_comes_back`, `test_render_is_masked`, the new test |

**The result: 3 mutants with the canary; every one killed, the leak by the existing guards as
well as the new test; the worktree removed each time.**

## 2026-11-03: what a person types masked by its clause's shape (C2340), by hand

**What changed in the tier:** a new mask for typed text, `redact.redact_typed`. It masks the
value after a connective on the words as typed (`_TYPED_COPULA`), then runs `redact_egress`,
then masks each secret word's clause (`_mask_clause`: the first value slot, the word after a
connective, every credential-shaped token). It replaces `redact_egress` on the six typed paths:
`gateway.mask_typed`, the assistant's ranking and gap record, `repo.masked_message`, and the
masked question drawn back in `routes/v2.py` and `routes/intent_v2.py`. The danger the hand
check guards is a value written in prose leaving the host, which it did before this change
(15 of 18 prose shapes, C2340).
**The method:** each mutant one exact replacement of a changed line, required to match once,
in a `scripts/nmas-control` throwaway worktree. Then tests/test_redact_typed.py,
test_ai_typed_text.py, test_url_userinfo_masked.py, test_assistant_cases.py,
test_ai_assistant.py, test_redact_egress.py and test_ai_nl_logs.py ran, one worker, in CI's
interpreter (`scratchpad/mut_c2340.py`, 2026-11-03 ~06:3x UTC). Baseline: 241 passed.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `redact_typed` returns its text | killed (66) | every prose shape in `test_a_secret_written_in_prose_never_leaves`, the typed paths' tests |
| M1 the connective's value not masked first | killed (1) | `test_a_secret_written_in_prose_never_leaves[the password is hunter]` |
| M2 the clause step skipped | killed (9) | the prose shapes passwd, passphrase, api key, token |
| M3 no value slot | killed (1) | `test_a_secret_written_in_prose_never_leaves[the password for r2 is hunter]` |
| M4 no credential shape | survived at first, then killed (1) | `test_a_secret_written_in_prose_never_leaves[my password for the lab account was changed yesterday from …]`, the case added for it |
| M5 the gateway's typed parts by `redact_egress` | killed (2) | `test_the_typed_paths_use_it`, `test_a_mask_the_person_typed_themselves_is_not_said_as_one_made` |
| M6 a commit message by `redact_egress` | killed (1), then (2) | `test_the_typed_paths_use_it`, then also `test_a_commit_message_never_keeps_a_prose_secret`, added for it |
| M7 the assistant's ranking by `redact_egress` | killed (1) | `test_the_typed_paths_use_it` (by the source only) |
| M8 a token holding a placeholder masked again | killed (1) | `test_every_masking_entry_point_masks_a_url_s_user_part[_mask_clause]` |
| M10 the known values not masked first (the state before the gate's refusal) | killed (1) | `test_commit_message_masked.py::…::test_a_stored_value_typed_in_prose_never_reaches_the_commit`, in the first gate's run (browser3), which ran without the step |
| M9 the URL's and the hyphen's guard removed | killed (4) | the URL census for `mask_typed`, `masked_message`, `redact_typed`; `test_a_url_s_user_part_is_the_egress_mask_s_whole` |

**The result: 9 mutants with the canary; every one killed, M4 and M6 by behaviour only after
their cases were added; the worktree removed each time.** M7 dies only to the test reading its
source. The ranking's text stays in the process (it chooses passages and is neither sent nor
kept), and the gap record that is kept has its own behaviour test.

## 2026-11-03: notifications, board H's H7 (C2377), by hand

**What changed in the tier:** data off the host, new. `modules/notify/` sends an incident's
events by email (`relay`, Python's `smtplib`) and by a generic signed webhook (`webhook`), each
through the egress mask at its sender (`relay.build` masks the subject and the text,
`webhook.request` the whole JSON; `message.mask` is `redact.egress_payload`), then a backstop
that refuses a send whose bytes, or an email's decoded text, carry the send's own secret
(`message.carries_secret`). The secrets are stored by reference in the credential store
(`credentials.set_notify_secret`, encrypted, and added to the redaction table by value in
`device_credential_values`). The danger the hand check guards: a secret or a configuration's
secret leaving the host in a message, a header or the delivery log, plain transport off
loopback, or a signature a replay or a changed body passes.
**The method:** each mutant one exact replacement of a changed line, required to match once,
in a `scripts/nmas-control` throwaway worktree (snapshot f8b7c91f1b over 79546113), then
tests/test_notify.py, test_redact_egress.py and test_acknowledge.py with `-x`, two workers, in
CI's interpreter, confined (`scratchpad/mut_h7.py`, 2026-11-03 ~20:3x UTC), the file restored
and compared byte for byte after each. Baseline: 138 passed. The control's exit was 3, naming
docs/TESTING.md: the author's own edit to the checkout during the run, after the snapshot, never
the run's (the worktree held every mutant).

| mutant | result | killed by |
|---|---|---|
| C0 canary: `message.mask` returns its input | killed | `test_nothing_an_email_carries_holds_a_secret` |
| M1 the email's subject unmasked | killed | `test_the_subject_is_masked_too` |
| M2 the email's text unmasked | killed | `test_nothing_an_email_carries_holds_a_secret` |
| M3 the webhook's body unmasked | killed | `test_nothing_a_webhook_carries_holds_a_secret` |
| M4 the backstop never finds a secret | killed | `test_with_the_redaction_table_unreadable_a_send_carrying_its_secret_is_refused` |
| M5 the email's backstop skipped | killed | the same |
| M6 the webhook's backstop skipped | killed | the same |
| M7 the email's backstop on the raw bytes only (quoted-printable splits a value) | killed | `test_a_secret_split_by_the_body_s_encoding_is_still_found` |
| M8 notification secrets left out of the redaction table | killed | `test_a_relay_error_quoting_its_password_is_masked_in_the_log` |
| M9 a notification secret stored in clear | killed | `test_the_secrets_are_stored_by_reference_and_never_in_clear` |
| M10 a delivery's error logged unmasked | killed | `test_a_relay_error_quoting_its_password_is_masked_in_the_log` |
| M11 the signature without the timestamp | killed | `test_a_receiver_refuses_a_changed_body_another_timestamp_or_an_old_one` |
| M12 a future timestamp accepted | killed | the same |
| M13 redirects followed | killed | `test_the_post_is_signed_over_the_timestamp_and_the_exact_body` |
| M14 plain SMTP off loopback | killed | `test_plain_smtp_off_loopback_is_refused_naming_the_host[192.0.2.25]` |
| M15 every host loopback | killed | the same, and `test_a_webhook_url_refused_names_why[http://192.0.2.10/x…]` |
| M16 plain http off loopback | killed | `test_a_webhook_url_refused_names_why` (a name, IPv4) |
| M17 a user and password in a webhook URL | killed | `test_a_webhook_url_refused_names_why[https://user:pw@…]` |
| M18 the log keeps the whole address | killed | `test_a_failed_attempt_is_retried_and_each_attempt_is_a_row` |
| M19 the log keeps the whole URL | killed | `test_the_log_keeps_the_webhook_s_host_never_its_path` |
| M20 an event's unknown field carried | killed | `test_configuration_lines_under_another_name_are_refused` |
| M21 the code kept in clear (as its own hash) | killed | `test_with_no_link_base_the_link_is_the_path_and_says_so`, the verification helpers |
| M22 STARTTLS skipped | killed | `test_starttls_is_required_and_the_login_uses_the_stored_password` |
| M23 the relay's certificate not verified | killed | `test_the_tls_context_verifies_the_relay_s_certificate` |
| M24 the log mask (`redact_payload`) for the egress mask | killed | `test_nothing_an_email_carries_holds_a_secret` (a mid-line `$9$` hash) |

**The result: 24 mutants with the canary; every one killed; the file identical after each; the
worktree removed.** M1, M7 and M23 died only after their cases were added (the subject's own
test, the quoted-printable split, the context's verification), each found by writing the
mutant list before the run.

## 2026-11-04: the notification secrets a person types on Installation › Notifications, board H's H9 (C2407), by hand

**What changed in the tier:** code that stores a secret value. H9 draws H7's notification
secrets on a screen. Each is stored by `credentials.set_notify_secret` (encrypted, by
reference, already checked in H7's entry):
- **the relay's password,** typed in the relay card (`notify_v2.relay_password`);
- **a webhook's signing secret,** typed when it is added (`notify_v2.webhook_add`, which calls
  `teams.add_webhook`) or edited (`notify_v2.webhook_edit`, which calls the new
  `teams.edit_webhook`; `_check_secret`, at least 16 characters).

**The danger the hand check guards:** a typed secret drawn back on a page (after Save or in a
refusal), written into a record (the installation record History draws, or the teams store), or
logged. Also: a secret not stored while the page says it was, replaced by an edit that was
refused, or carried to a receiver nobody verified (a new URL left on, or its old code kept).

**The method:** as H7's.
- **The mutants:** the operator approved the list (2026-11-04), with M15 and M16 added to it.
  Each is one exact replacement of a changed line, required to match once (`--check` first).
- **The run:** in a `scripts/nmas-control` throwaway worktree (snapshot a4a7e3e5b8 over
  79696ac9, 2026-11-04 ~06:43 UTC), tests/test_notify_v2.py, test_notify.py,
  test_route_gates.py and test_no_post_returns_a_stored_secret.py ran with `-x`, two workers,
  in CI's interpreter, confined (`scratchpad/mut_h9.py`). The file was restored and compared
  byte for byte after each mutant.
- **Baseline:** 161 passed.
- **The control's exit was 3,** naming files the author edited in the checkout during the run
  (C2412's), after the snapshot, never the run's.
- **The first run killed 6 of 19.** Each of the 13 survivors got its test in
  tests/test_notify_v2.py, and the 13 ran again in a fresh throwaway (snapshot 5d86485d70,
  ~06:50 UTC, baseline 168 passed). The log tests read the module's own log through a handler
  put on the logger's list directly, past the masking net (C235's lesson).

| mutant | result | killed by |
|---|---|---|
| C0 canary: Save stores nothing and still answers replaced | killed | `test_the_relays_password_is_stored_never_drawn_and_says_who_set_it` |
| M1 the typed password drawn back in the relay card | survived, then killed | `test_a_refused_relay_password_is_never_drawn_back` |
| M2 the typed password drawn back in a refusal | survived, then killed | the same |
| M3 the installation record holds the value, not the field's name | survived, then killed | `test_the_relay_password_is_in_no_record_history_draws` |
| M4 a blank Save erases the stored password | killed | `test_the_relays_password_is_stored_never_drawn_and_says_who_set_it` |
| M5 the relay password's gate removed | killed | the same (the route undeclared) |
| M6 a refused webhook add redraws the typed secret | survived, then killed | `test_a_refused_webhook_add_or_edit_never_draws_the_secret_back` |
| M7 a refused webhook edit redraws the typed secret | survived, then killed | the same |
| M8 an edit's secret not checked (15 characters stored) | survived, then killed | `test_an_edits_new_secret_is_checked_stored_and_kept_out_of_the_record` |
| M9 an add's secret not checked | killed | `test_notify.py::TestTheSignedWebhook::test_a_short_signing_secret_is_refused` |
| M10 an edit says "Saved: secret" and never stores it | survived, then killed | `test_an_edits_new_secret_is_checked_stored_and_kept_out_of_the_record` |
| M11 a refused edit still replaces the stored secret | survived, then killed | `test_a_refused_edit_keeps_the_stored_secret` |
| M12 a new URL stays verified and on | killed | `test_a_webhook_keeps_its_secret_and_path_out_of_the_page` |
| M13 a new URL keeps the old code | survived, then killed | `test_a_new_url_drops_the_code_issued_for_the_old_one` |
| M14 the edit's log line carries the secret | survived, then killed | `test_no_secret_reaches_the_teams_log_on_an_add_or_an_edit` |
| M15 the add's log line carries the secret | survived, then killed | the same |
| M16a the relay password in the installation record (History) | survived, then killed | `test_the_relay_password_is_in_no_record_history_draws` |
| M16b an added webhook's secret kept in its destination record | killed | `test_notify.py::TestTheEgressMask::test_the_secrets_are_stored_by_reference_and_never_in_clear` |
| M16c an edited webhook's secret kept in its destination record | survived, then killed | `test_an_edits_new_secret_is_checked_stored_and_kept_out_of_the_record` |

**The result:**
- **19 mutants with the canary;** every one killed, 13 of them once their tests were added.
- **The file was identical after each,** and both throwaways were removed.
- **No device was asked.**
- **M11's first test** asked for a destination the store refuses by its id, so the mutant's
  write could not land. Its test now moves a second webhook onto the first's URL: a real
  refused edit, with a real id.
## 2026-11-04: the AI analysis of a can't-fix, egress by kind (board H's H8), by hand

**What changed in the tier:** data off the host, new, and a background AI call. When
self-healing stops at can't fix, `modules/ai/heal_analysis.py` sends the incident's evidence
pack and what Mercury tried to the provider, through the gateway, and `modules/heal_notice.py`
sends its answer in the can't-fix notice. The danger the hand check guards: a configuration
line of the step log leaving as text (the program, a unit's lines, a line a step's words hold),
in the request or in a message; the intent section's lines past N10's 20 or unmasked; the
observed overlay sent as pack data; a message carrying a field outside its closed set; the
call made on anything but a can't-fix, under another finding, twice for one incident, or for a
past incident after a deploy; the notice waiting on the analysis without its bound; and the
analyses' store keeping a secret. The withholding is `evidence_pack.withhold` (each of the
incident's lines, `config_lines`, found as a whole line ignoring case and spacing),
`unit_by_kind` and `tried_section` on the request side, and `heal_notice.facts` and
`analysis_block` on the message side; the gateway's egress mask (`redact.egress_payload`) and
the message's (`message.mask`) cover every byte after them, as before.
**The method:** H7's: each mutant one exact replacement of a changed line, required to match
once, in a `scripts/nmas-control` throwaway worktree (snapshot 555081d839 over c94d8b08 with H4,
H6 and H8 uncommitted), then tests/test_heal_analysis.py, test_heal_notice.py,
test_heal_analysis_never_read.py and test_notify.py with `-x`, two workers, in CI's
interpreter, confined (`scratchpad/mut_h8.py`, 2026-11-04 03:50 to 03:54 UTC), the file
restored and compared byte for byte after each. Baseline: 138 passed. The first run
(snapshot 261538b77f, 03:04 to 03:06 UTC) left M1, M4, M10, M13, M19 and M21 alive; M1's
mutant appended only the added lines, of which the ACL case has none, and was made to append
both; M4, M13, M19 and M21 each gained its case (a line in another case, a program line in a
notice's step, a past incident not yet taken, a secret in the answer kept), and were killed in
the second (snapshot 2334638c33, 03:08 to 03:10 UTC); a third (ca1e47f570, 03:27 to 03:31 UTC)
followed `analyse`'s call moving into `ask_prepared` (H13's seam, a recorded pack asked as
`ask_prepared(request_of(pack))`). The fourth, recorded here, is of the code as handed over,
the same result.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `withhold` returns its text unchanged | killed | `test_a_line_a_step_s_words_held_is_withheld` |
| M1 a unit by kind carries its lines | killed | `test_no_configuration_line_of_the_step_log_leaves_as_text` |
| M2 the program's lines not withheld | killed | `test_a_line_a_step_s_words_held_is_withheld` |
| M3 the units' lines not withheld | killed | `test_a_unit_s_line_and_its_quote_by_the_analysis_are_withheld` |
| M4 the withhold matches case | killed | `test_the_withhold_matches_whole_lines_only` |
| M5 the withhold matches exact spacing | killed | `test_a_line_a_step_s_words_held_is_withheld` |
| M6 no line long enough to withhold | killed | the same |
| M7 a step's words sent as kept | killed | the same |
| M8 the program piece carries its lines | killed | the same |
| M9 the intent lines uncapped (40 for 20) | killed | `test_the_intent_lines_go_masked_and_at_most_twenty_n10` |
| M10 the intent lines unmasked by the pack's own mask | **equivalent** | survived: the pack is masked again when it is built (`redact.redact_payload`) and the request as it leaves (`redact.egress_payload`, the same egress shapes), so a line the pack's mask missed is masked at the boundary. `intent_lines` is unchanged by H8 (Explain's, C2117) |
| M11 the pack's sections sent as stored, not Explain's `sent_sections` | killed | `test_the_pack_goes_as_explain_s_the_observed_overlay_never_as_pack_data` |
| M12 a notice's analysis not withheld | killed | `test_a_unit_s_line_and_its_quote_by_the_analysis_are_withheld` |
| M13 a notice's steps not withheld | killed | `test_a_program_line_a_step_held_is_withheld_from_the_message` |
| M14 an analysis block's unknown field carried | killed | `test_an_analysis_block_carries_only_its_fields` |
| M15 a hypothesis's unknown field carried | killed | the same |
| M16 the analysis asked on any outcome | killed | `test_only_a_cant_fix_asks_and_nothing_else_reaches_the_gateway` |
| M17 the trigger names another finding | killed | `test_the_call_names_its_background_trigger_and_finding` |
| M18 an incident claimed again | killed | `test_an_incident_is_claimed_once` |
| M19 a past can't-fix told after a deploy | killed | `test_each_can_t_fix_is_told_once_and_a_past_one_never` |
| M20 the message waits on the analysis without its bound | killed | `test_not_back_it_says_pending_then_follows_up` |
| M21 the analyses' store keeps strings unmasked | killed | `test_every_string_is_masked_before_it_is_kept` |

**The result: 21 mutants with the canary; 20 killed, 1 equivalent (M10, its reason above); the
file identical after each; the worktree removed.**

## 2026-11-04: the generic read loop's reads on their way to the model (board H's H25), by hand

**What changed in the tier:** data off the host, new. `modules/ai/read_loop.py` (e6493d19) runs a
feature's reads and sends their answers to the provider in a second pass. Nothing calls it yet:
no family is wired and the device state class it needs does not exist (C2419), so it reads
nothing today. The danger the hand check guards:
- a read's answer leaving unmasked, or a masked line kept as masked text rather than dropped
  whole;
- an answer leaving uncut, or cut through a character;
- a refused request run anyway, or a write declared as a read;
- a read run while its class is off or the network is marked;
- a second pass run with nothing read;
- a citation of a read that did not run;
- what a read returned widening what may be acted on;
- the day cap not judged before pass 2.

**The method:** each mutant is one exact replacement of a changed line, required to match once,
in a `scripts/nmas-control` throwaway of main at e6493d19 (2026-11-04 23:15:02 to 23:16:41 UTC),
then tests/test_ai_read_loop.py (and, for the scan's three, tests/test_url_userinfo_masked.py)
with two workers in CI's interpreter, confined. The file is restored after each
(`scratchpad/h25_controls.py`, `h25_controls2.py`). Baselines: 83 passed, and 48.

| mutant | result | killed by |
|---|---|---|
| C0 canary: the read's answer not masked at all | killed | `test_a_planted_secret_in_a_reads_answer_never_reaches_the_gateway`, `test_through_the_real_gateway_the_planted_secret_is_in_no_byte_sent` |
| M1 the declaration's read rule removed (a write declarable) | killed | 8 planted-write cases |
| M2 a true/false value taken as a number | killed | 4 |
| M3 an argument the operation does not take allowed | killed | 3 |
| M4 an extra key in the request allowed | killed | 1 |
| M5 the egress class not asked | killed | 4 |
| M6 the reads' limit not asked | killed | 2 |
| M7 the classification marking not asked | killed | `test_a_classification_marking_refuses_every_read` |
| M8 an argument's comparison against the scope not asked | killed | 1 |
| M9 masked lines kept, not dropped | killed | `test_a_planted_secret_in_a_reads_answer_never_reaches_the_gateway` |
| M10 the answer not cut | killed | 2 |
| M11 the cut through a character | killed | 2 |
| M12 a refused request run anyway | killed | 4 |
| M13 a citation of a missing read allowed | killed | 1 |
| M14 a citation of a refused read allowed | killed | 1 |
| M15 a read widening what may be acted on | killed | 1 |
| M16 pass 2 run with no read run | killed | 2 |
| M17 pass 2's schema may ask for reads again | killed | 1 |
| M18 the plain pass never used | killed | 1 |
| M19 one call a finding counted | killed | 2 |
| M20 the gateway's day cap not judged (in gateway.py) | killed | `test_the_day_cap_reached_by_pass_1_stops_pass_2_recorded_with_no_second_request` |
| M21 (scan) masked lines kept, not dropped | killed | 2 `DROPS_WHOLE` cases |
| M22 (scan) a masked leaf kept, not withheld | killed | 1 |
| M23 (scan) a line not masked at all | killed | 2 |

**The result: 24 mutants with the canary, all killed; the file restored after each; the
worktree removed.** The loop may be deployed unwired. Its wiring into a feature (H26, B4-4)
brings its own hand check, over what that feature sends.

## 2026-11-05: a discovery device's answers masked line by line (docs/LAB9_DISCOVERY.md), by hand

**What changed in the tier:** masking. The reads engine (`modules/nsot/reads.py:_answer`) masks
an answer from a session opened with a discovery driver (`modules/discovery.py`: `arista_eos`,
`hp_procurve` and its aliases, `aruba_os`) through `discovery.masked`: `redact_text`, then
`discovery.mask_lines`, which masks the rest of every line holding a credential word. `redact_text`'s positional rules
are IOS's: measured 2026-11-05, EOS's `username X privilege 15 role R secret sha512 <hash>` and
AOS-CX's `user X group G password ciphertext <blob>` pass it whole, and EOS's `enable secret
sha512 <hash>` and ProCurve's `password manager user-name "x" sha1 "<hash>"` keep their hashes.
`redact_text` itself is unchanged; a Cisco session's answers are masked as before. The danger the
hand check guards:
- a credential line's secret leaving the engine (drawn on Ask the device and Show commands,
  recorded at rest, and read by the agent);
- the mask applied only to the next word, leaving a hash after a type word (`sha512`);
- a credential word missing from the list.

**The method:** each mutant is one exact replacement in a `scripts/nmas-control` throwaway of
this worktree's state on b166ddbf (2026-11-05 01:35 to 01:55 UTC), then
tests/test_discovery_reads.py in CI's interpreter, confined, one process
(`scratchpad/discovery-control.sh`). Baseline: 167 passed. Both new masking functions are
also entry points of tests/test_url_userinfo_masked.py's scan (a URL's user part masked).

| mutant | result | killed by |
|---|---|---|
| C0 canary: `mask_lines` not applied (the answer masked by `redact_text` alone) | killed | `test_the_capture_is_masked_and_keeps_its_shape` (IPv4 and IPv6) |
| M1 only the word after the credential word masked | killed | the same 2, and `test_mask_lines_masks_the_rest_of_a_credential_line_only` |
| M2 `secret` dropped from the credential words | killed | `test_the_capture_is_masked_and_keeps_its_shape` (2) |
| M3 the engine's pre-session refusal removed (a command off the list reaches a session) | killed | `test_a_command_off_the_list_opens_no_session_and_is_named` (2) |

**The result: 4 mutants with the canary, all killed; the worktree removed after each.** The
cases are line shapes, not captures (no switch of these families had been read); a real
capture's lines replace them after the sitting (the register's row).

## 2026-11-05: mutation run #68's survivors in `credentials._key_changes` and `console_ztp._masked_program` (C2551, campaign step 3a), by hand

**What is checked:** the open VERDICT survivors of mutation-nightly run #68 (2026-11-01, run
41337732668, head 815a40c9, base 750c0550) in two functions of the tier:
- `modules.credentials._key_changes`, 11 of its 45 mutants: what every credential-store write
  logs as changed, by name, never a value (C156);
- `modules.nsot.console_ztp._masked_program`, 2 of its 10 mutants: the masking `values` a
  console preview's program is masked with (the operator, 2026-11-05: masking by value, so
  whether a secret is caught).

Neither function changed between 815a40c9 and main at 1e9b4bef. Each mutant was rebuilt from
mutmut 3.8.0's own generator (`create_mutations`, the workflow's) on today's file. Its number
and text match the run's summary for every mutant.

**The method:** each mutant is the whole function's text replaced by its mutant, required to
match once, in a `scripts/nmas-control` throwaway of this worktree's state on 1e9b4bef. Then
the aimed file runs in CI's interpreter, confined, one process, with no `-x`, so every failing
test is named. The file is restored after each and compared byte for byte
(`scratchpad/m3a/handcheck.py`).
- `_key_changes`: 06:43:54 to 06:44:22 UTC, tests/test_credential_store_integrity.py,
  baseline 17 passed;
- `_masked_program`: 06:44:34 to 06:47:19 UTC, tests/test_console_ztp.py, baseline 160
  passed.

Every kill below failed by an `AssertionError`, never by a crash.

| function | mutant | result | killed by |
|---|---|---|---|
| `_key_changes` | C0 canary: the body replaced by a `raise` | killed (14 failed) | the 7 new tests, and 7 others |
| `_key_changes` | 2 `"profiles"` → `"XXprofilesXX"` | killed | `test_kills_credentials__key_changes_mutmut_2_and_3_a_profile_write_names_its_profile` |
| `_key_changes` | 3 `"profiles"` → `"PROFILES"` | killed | the same |
| `_key_changes` | 6 `"template_secrets"` → `"XXtemplate_secretsXX"` | killed | `test_kills_credentials__key_changes_mutmut_6_and_7_a_template_secret_write_names_its_key` |
| `_key_changes` | 7 `"template_secrets"` → `"TEMPLATE_SECRETS"` | killed | the same |
| `_key_changes` | 10 `"controller_credentials"` → `"XXcontroller_credentialsXX"` | killed | `test_kills_credentials__key_changes_mutmut_10_and_11_a_controller_write_names_its_key` |
| `_key_changes` | 11 `"controller_credentials"` → `"CONTROLLER_CREDENTIALS"` | killed | the same |
| `_key_changes` | 32 `a[k] != b[k]` → `a[k] == b[k]` | killed | `test_kills_credentials__key_changes_mutmut_32_a_changed_entry_is_named_and_an_unchanged_one_is_not` |
| `_key_changes` | 38 `" ".join(` → `"XX XX".join(` | killed | `test_kills_credentials__key_changes_mutmut_38_a_sections_names_are_space_separated_in_order` |
| `_key_changes` | 43 `"; ".join(parts)` → `"XX; XX".join(parts)` | killed | `test_kills_credentials__key_changes_mutmut_43_sections_are_separated_by_a_semicolon` |
| `_key_changes` | 44 `"no key changed"` → `"XXno key changedXX"` | killed | `test_kills_credentials__key_changes_mutmut_44_and_45_a_write_changing_no_key_says_so` |
| `_key_changes` | 45 `"no key changed"` → `"NO KEY CHANGED"` | killed | the same |
| `_masked_program` | C0 canary: the body replaced by a `raise` | killed (93 failed) | `TestWhatThePreviewReads` and 92 others |
| `_masked_program` | 2 `redact_text(text, values)` → `redact_text(text, None)` | killed | `tests/test_console_ztp.py::TestWhatThePreviewReads::test_a_value_held_as_a_secret_is_masked_in_the_previewed_program` (C1587's, already there) |
| `_masked_program` | 4 `redact_text(text, values)` → `redact_text(text, )` | killed | the same |

**The result: 13 mutants and 2 canaries, all killed; the file restored after each; both
worktrees removed.**
- Seven new tests kill the 11 `_key_changes` survivors. Two mutants that differ only in their
  replacement words share one test.
- No new test was written for `_masked_program`. Its two mutants fail a test that already
  exists, which was in run #68's selection, so their "survived" is a question about the
  measurement, not the tests. That is the register's row.

## 2026-11-07: the device state class's switch and the read-only account's password (board H's H28), by hand

**What changed in the tier:** data off the host, and code that stores and masks a secret value.
- `modules/ai/egress_classes.py`: the device state class (`device_state_allowed`), the gate every
  read answer the read loop sends passes (`read_loop.CLASSES`), with its switch
  (`turn_on_device_state`, `turn_off_device_state`) and its default and scope
  (`settings_schema`, `settings_scope`). Until now the class was absent, so every device state
  read was refused; from now a network an admin turned on with a reason sends them.
- `modules/credentials.py`: the read-only account's password, typed by the operator, sealed in
  the store's `read_accounts` section, masked by value (`device_credential_values`), resolved
  only for the session that signs in with it (`resolve_read`); `modules/nsot/reads.py` signs an
  `ai_analysis` read in with it, never the deploy account; `modules/connection.py`'s
  `with_plain_connection` never escalates.

The danger the hand check guards: device state leaving a network nobody turned on, one a
marking forbids, one whose switch was set without a person's reason, one whose setting cannot be
read, or one that inherits Default's; the switch turned on by a non-person or with no reason, or
Turn off not turning it off; the password stored or returned in the clear or left unmasked, the
deploy account's name or password reused, the account's name changed, an AI read signed in with
the deploy account or sent to a device with no read-only account, the read session escalated,
and a deleted profile leaving its account behind.

**The method:** each mutant is one exact replacement of a changed line, required to match once,
in a `scripts/nmas-control` throwaway of the worktree's state (2026-11-07 03:40:22 to 03:42:11
UTC, P2 again 03:42:28 to 03:42:44), then tests/test_device_state_class.py,
tests/test_read_only_account.py, tests/test_ai_read_loop.py, tests/test_credential_store_integrity.py
and tests/test_reads_engine.py with two workers in CI's interpreter, confined. The file is
restored after each (`scratchpad/h28_controls.py`). Baseline: 160 passed. P2's first form (the
line removed) left an empty loop body, a syntax error and not a kill; it was run again as
`pass` and killed by its test.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `device_state_allowed` always allows | killed | 12 |
| E1 the classification marking not asked | killed | `test_a_marked_network_is_refused_on_and_off_whatever_its_switch` |
| E2 the switch alone in force (no record asked) | killed | `test_the_switch_alone_is_not_in_force` |
| E3 a record's reason of any length in force | killed | `test_the_switch_alone_is_not_in_force` |
| E4 an unreadable setting read as on | killed | `test_an_unreadable_setting_is_off` |
| E5 on by default | killed | 5 |
| E6 inherited from Default (`OWN_ONLY` entry removed) | killed | 2 |
| E7 turn on without a verified person | killed | 3 |
| E8 turn on without a reason | killed | 3 |
| E9 Turn off writes the switch on | killed | `test_turn_off_is_at_once_recorded_and_off_again_writes_nothing` |
| P1 the read password stored in the clear | killed | `test_added_sealed_and_never_returned` |
| P2 the read password not masked by value | killed | `test_added_sealed_and_never_returned` |
| P3 the deploy password allowed as the read password | killed | 1 |
| P4 the account's name changed | killed | `test_an_account_is_added_never_changed` |
| P5 `read_accounts` returns the password | killed | `test_added_sealed_and_never_returned` |
| P6 `resolve_read` falls back to the deploy account | killed | `test_none_resolves_to_nothing_never_the_deploy_account` |
| P7 an AI read signs in with the deploy account | killed | 2 |
| P8 a device without one read anyway | killed | `test_a_device_without_one_is_refused_by_name_and_no_session_opens` |
| P9 the read-only session escalates | killed | `test_the_read_only_session_never_escalates` |
| P10 a deleted profile keeps its read account | killed | `test_it_goes_with_its_profile` |

**The result: 20 mutants with the canary, all killed; the file restored after each; the
worktree removed.** The class and the account may be deployed. Nothing sends a read answer yet:
the router CLI family (H24) and the loop's wiring into the heal analysis (H26) bring their own
hand check over what they send.

## 2026-11-07: Mercury's diagnosis in the can't-fix notice and the AI analysis's pack (board H's H17), by hand
**What changed in the tier:** data off the host. An Alert incident's notice carries Mercury's
diagnosis (`heal_notice.diagnosis_block`, `notify.message`'s closed `DIAGNOSIS_FIELDS` and
`diagnosis_lines`), and the AI analysis's incident pack carries it as the `diagnosis` section
(`evidence_pack.diagnosis_section`), both by kind (`auto_diagnose.said`, `where`, `summary`).
The danger the hand check guards: a value the diagnosis compared (an MTU, an address, an access
list's name, a router-id), a read's masked line or a configuration line leaving the host in a
message or in the request (section 10; N23: the values wait for the device state class,
C2419), or a message carrying a field outside its closed set. The gateway's egress mask and the
message's mask cover every byte after them, as before.
**The method:** H8's: each mutant one exact replacement of a changed line, required to match
once, in a `scripts/nmas-control` throwaway worktree (snapshot fe4dfabb7d over e3cbc5cc with
H17 and H13 uncommitted), then tests/test_heal_auto_diagnose.py, test_heal_notice.py,
test_heal_analysis.py and test_notify.py with no `-x`, two workers, in CI's interpreter,
confined (`scratchpad/h17_tier.py`, 2026-11-07 04:34:29 to 04:35:33 UTC), the file restored and
compared byte for byte after each. Baseline: all passed. The first run (snapshot f572a0aa5d,
04:33:14 to 04:34:19 UTC) ran seven of the eight: mutant 3's text matched twice (the analysis
block's line is the same), so it was made to match the diagnosis block's two lines, once.
| mutant | result | killed by |
|---|---|---|
| C0 canary: `message._diagnosis` raises | killed (48 failed) | `test_a_diagnosis_block_carries_only_its_fields` and 47 others |
| 1 `_diagnosis`: the block's field allowlist removed | killed | `test_a_diagnosis_block_carries_only_its_fields` |
| 2 `_diagnosis`: a hypothesis's field allowlist removed | killed | the same |
| 3 `_diagnosis`: a hypothesis's lines not made one line and bounded | killed | the same |
| 4 `said`: the claim (with its values) in place of the rule's words | killed (5 failed) | `test_a_hypothesis_is_said_by_its_rule_its_ends_and_strength_never_its_values`, `test_the_pack_section_cites_each_hypothesis_as_diag_n_by_kind`, `test_an_alert_incident_s_analysis_is_asked_with_its_diagnosis`, `test_back_in_time_the_message_carries_it_after_what_was_detected` |
| 5 `where`: a read's evidence line in place of the port it read | killed (5 failed) | the same four |
| 6 `diagnosis_section`: the hypotheses whole in the pack | killed | `test_the_pack_section_cites_each_hypothesis_as_diag_n_by_kind`, `test_an_alert_incident_s_analysis_is_asked_with_its_diagnosis` |
| 7 `diagnosis_block`: the diagnosis's hypotheses whole in the message | killed | `test_back_in_time_the_message_carries_it_after_what_was_detected` |
**The result: 7 mutants and the canary, all killed; each file identical after each; both
worktrees removed.** Not mutated: the `withhold` calls in `diagnosis_block` and
`diagnosis_section`, which act on by-kind words that hold no configuration line by
construction (a rule's words and the ends it read); `withhold` itself is H8's, hand-checked
2026-11-04.

## 2026-11-07: the read loop wired into the heal analysis, and every send logged (board H's H26), by hand
**What changed in the tier:** data off the host. With the heal analysis on and the network's
device state class on (both off tonight, and turned on only by an admin), the analysis asks up to
3 read-only reads; Mercury checks each against `AI_READS`, runs the ones it allows as the
read-only account, logs each answer's size and sha256 before pass 2 is asked (`modules/ai/
read_log.py`, `ai_reads.jsonl`, never the answer's text), and sends the answers, masked, in pass
2. The danger the hand check guards: a read answer, or a secret in it, leaving the host unlogged,
unmasked, under the wrong class, or logged as sent when it was not.
**The method:** each mutant one exact replacement matched once, in `scripts/nmas-control`
throwaways (snapshots 4c66e40f3d, then 91d950b723, 2026-11-07 07:32 UTC), then
tests/test_ai_read_log.py, test_heal_analysis_loop.py, test_ai_read_loop.py,
test_ai_router_reads.py, test_read_loop_never_read.py and test_heal_analysis.py; baseline 204
passed. The canary (a read's answer not masked) was killed by the two planted-secret tests.
**The mutants, M1 to M17, as the agent reported them:**
- no log written yet, the request still sent;
- a log failure read as kept;
- a refusal or a cap read as sent;
- the read set sent in the plain pass;
- pass 2's outcome not logged;
- every key of the account kept;
- the executor's wrapper sent whole;
- the digest of the whole answer, not of what was sent;
- the off-words naming another class;
- no plain pass;
- pass 2 checked without the reads;
- no read set;
- the log unmasked at rest;
- every request logged as to be sent;
- another network's rows drawn;
- a digest dropped.

**The result: every mutant and the canary killed.** One mutant survived the first run: M14,
the log unmasked at rest. A test of the log's own at-rest masking was added, and it killed M14
in run 2, whose canary was killed too. Each file was restored after each mutant, and the
worktrees were removed. The run was the H26 agent's. The main thread records it here as the
agent reported it, without a per-mutant breakdown of the kill counts.

## 2026-11-08: an action's end told to the team (board H's H23), by hand

**What changed in the tier:** data off the host. Each action's end (a port bounce, an OSPF reset
through it, a BGP session clear, the dampening proposal's act) is now told on its incident's
thread (`heal_notice.actions_due`, `action_facts`, `action_notice`, `run_actions`; `notify.message`'s
new `action` event). The danger the hand check guards:
- a configuration line, the decision's program, leaving the host in the message's outcome, its
  detected line or a step's words;
- a person's own approved success, or an end already told, told again;
- the end told to teams that did not choose it.

The message's own mask covers every byte after it, as before.

**The method:** H17's. Each mutant is one exact replacement of a changed line, required to match
once, applied in a `scripts/nmas-control` throwaway worktree over d5247b5f with H23 uncommitted
(`scratchpad/h23_tier.py`). The tests are tests/test_heal_action_records.py, test_heal_notice.py,
test_notify.py and test_heal_analysis.py, run with no `-x`, two workers, in CI's interpreter,
confined. Each file was restored and compared byte for byte after each mutant.
- **Baseline** (06:39:23 UTC): 178 passed.
- **Run 1** (06:39 to 06:41 UTC):
  - mutant 2 survived: no test planted a program line in the decision's words;
  - mutant 3's text matched twice: the can't-fix facts hold the same steps line.
- **The fixes:** `test_the_program_is_withheld_from_the_decision_and_every_step` was added, and
  mutant 3 was made to match the action facts' two lines, once.
- **Run 2** (06:41:54 to 06:42:18 UTC) ran mutants 2 and 3 again.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `action_facts` raises | killed (7 failed) | `test_each_end_is_told_once_as_the_event_its_row_needs` (its cases) and others |
| 1 `action_facts`: the outcome not withheld | killed | `test_the_program_is_withheld_from_the_message` |
| 2 `action_facts`: the decision's words (detected) not withheld | killed in run 2 | `test_the_program_is_withheld_from_the_decision_and_every_step` |
| 3 `action_facts`: a step's words not withheld | killed in run 2 | the same |
| 4 `actions_due`: a success told whoever chose it, not only when automatic | killed | `test_a_persons_approved_success_and_the_past_are_not_told` |
| 5 `actions_due`: an end already told is due again | killed (6 failed) | `test_each_end_is_told_once_as_the_event_its_row_needs` |
| 6 `run_actions`: told without its once-only claim | killed (6 failed) | the same |
| 7 `_deliver`: an action told to its own event's teams, not under "every automatic heal" | killed | `test_an_automatic_success_goes_under_every_automatic_heal` |

**The result: 7 mutants and the canary, all killed**, each file identical after each and the
worktrees removed. Not mutated: `action_todo`'s words, which name the device, its port and
neighbour (inventory names, as a can't-fix's do) and hold no configuration line by
construction; and `EP.withhold` itself, which is H8's, hand-checked 2026-11-04.

## 2026-11-08: the approval queue's diff masked at rest (C2821, H11 W6), by hand

**What changed in the tier:** the code that stores and masks secret values. The drift check's
approval items (`approval_queue.add_approval`, the `update_golden_config` item `drift_check`
queues) kept each diff as it came, so a device's cleartext secrets (W6's OSPF message-digest key
on r3, and three older values) sat in `approval_queue.json`, outside the goldens. Now
`approval_queue._masked` masks the diff before it is stored, by every secret value the
installation holds (`redact.known_secret_values`) and by position (`redact.redact_text`), and by
position alone, with `{}` never `None`, when the values cannot be read. The danger the hand check
guards:
- the diff stored as it came;
- a values read that fails taking positional masking down with it (`redact_text(text, None)`
  reads the values again and raises);
- one of the two rules (value or position) dropped.

**The method:** each mutant is one exact replacement of a changed line, required to match once,
applied in a `scripts/nmas-control` throwaway worktree over 9077f3d0 with the change uncommitted
(`scratchpad/c2821_mut.py`). The tests are tests/test_approval_queue_store.py's, run with no `-x`
in CI's interpreter, confined; each worktree was removed after its run.
- **Run** (2026-11-08 20:06:35 to 20:06:52 UTC):

| mutant | result | killed by |
|---|---|---|
| C0 canary: `_masked` raises before masking | killed (4 failed) | `test_a_key_in_its_position_is_never_stored` and the store's own add, read and save tests |
| 1 the diff stored as it came (`_masked` not called) | killed (3 failed) | the three `TestTheDiffIsMaskedAtRest` tests |
| 2 an unreadable values read leaves `None` | killed | `test_values_that_cannot_be_read_still_mask_by_position` |
| 3 the value rule dropped (`redact_text(diff, {})`) | killed | `test_a_value_the_installation_holds_is_masked_wherever_it_is` |
| 4 the position rule dropped when no value is held | killed (2 failed) | `test_a_key_in_its_position_is_never_stored`, `test_values_that_cannot_be_read_still_mask_by_position` |

**The result: 4 mutants and the canary, all killed.** Not mutated: `redact.redact_text` and
`known_secret_values` themselves, unchanged here and checked with their own tier entries. Not
done here: the five items already stored are masked in place by a host step after the deploy.

## 2026-11-10: the network a call names, recorded on its row (C2942, Lab 9 B5), by hand

**What changed in the tier:** the AI gateway (`modules/ai/gateway.py`). Before, `ask` took a
call's *network* for the press's identity (C1854) and never recorded it. `ask_batch` never took
one at all. So a person's or an evaluation's call row named no network, and History › Export
(B5's API call and cost log) counted the call under Every network without being able to list it
under its own.

Now:
- `ask` passes ``{"network": network}`` as `_prepared`'s `row_extra` when one is named;
  `_prepared` already writes `row_extra` on the row before anything is recorded, so a refused
  call carries it too;
- `ask_batch` does the same for a request's optional ``network``.

The danger the hand check guards:
- the network dropped again;
- an empty network recorded as ``""``, turning an installation call into a network's;
- the batch path's network dropped, or recorded when none was named.

Nothing about what is sent, masked, capped or refused changes: the row gains one key.

**The method:** each mutant is one exact replacement of a changed line, required to match once,
applied in a `scripts/nmas-control` throwaway worktree over 7f4658c8 with the change uncommitted
(`scratchpad/c2942_mut.py`). The tests are tests/test_ai_gateway_ask.py's,
tests/test_ai_batch.py's and tests/test_history_export.py's, run with no `-x`, confined, two
workers; each worktree was removed after its run.
- **Runs:** 2026-11-10 08:18:13 to 08:19:37 UTC (mutants 1 to 4); the canary 08:19:46 to
  08:20:06 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `_prepared` raises before its row | killed (84 failed) | every gateway, batch and export test that asks |
| 1 `ask`'s network not recorded (`row_extra=None`) | killed (4 failed) | `test_the_network_a_call_names_is_written_with_it_sent_or_refused` and three tests/test_history_export.py tests (a person's call under its network) |
| 2 `ask` records the network always, `""` included | killed (18 failed) | `test_the_network_a_call_names_is_written_with_it_sent_or_refused` and the exact-row tests (`test_an_answer_is_returned_and_recorded_whole`, the refusals' rows) |
| 3 a batched request's network not recorded | killed | `test_a_requests_network_is_recorded_on_its_row` |
| 4 a batched request records a network when none is named | killed | `test_a_requests_network_is_recorded_on_its_row` |

**The result: 4 mutants and the canary, all killed.** Not mutated: `_prepared`'s writing of
`row_extra` and `calls.record`, unchanged here (the batch's `row_extra` is held by its own
tests).

## 2026-11-12: the can't-fix email's steps, local times, display names and link, and no person in the analysis's request (Lab 10 objective 2; C3186 to C3190), by hand

**What changed in the tier:** data off the host, twice. The notice's text and the webhook's
JSON (`notify.message.text`, `payload`) now draw every person through `display_names.people`
and every time locally; its steps come from `heal_notice.steps_said`. The AI analysis's pack
(`evidence_pack.tried_section`) now sends each step's and the outcome's words through
`evidence_pack.unnamed`, which replaces an identity, and the policy setter's display name, with
`display_names.label`. The danger the hand check guards:
- a person's identity or name leaving in the email, the webhook's JSON or the AI request;
- a step said by a code key, a finished step as running, steps dropped unsaid;
- a time leaving as UTC, or without its zone;
- the link naming no incident or no network, or opening no card.

The egress mask on every byte of a message, and `EP.withhold` on every configuration line, are
unchanged and still run after these.

**The method:** H23's. Each mutant is one exact replacement of a changed line, required to match
once, applied in a `scripts/nmas-control` throwaway worktree over 81cc44be with the change
uncommitted (`scratchpad/cantfix-email/mut.py`). The tests are tests/test_cant_fix_email.py,
test_heal_action_records.py, test_heal_notice.py and test_ci_agreement.py, run with no `-x`,
one worker, in CI's interpreter, confined. Each file was restored and compared byte for byte
after each mutant.
- **Baseline** (08:44:35 UTC): 108 passed.
- **Run 1** (08:44 to 08:47 UTC): mutant 3 survived: the stepper's trail reads a running step
  that a later record of itself ends as done, so the email read "done" with or without
  `finished_steps`, and no test asked for its words. The fix: the captured record's case
  asserts that step reads "ended: its outcome is its later line".
- **Run 2** (08:47:12 to 08:47:30 UTC) ran mutant 3 again; the change was then carried onto
  05b25a0e, its code unchanged.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `steps_said` raises | killed (20 failed) | every e2e case, and the notice's and action ends' tests |
| 1 a step's result as its recorded key | killed (4 failed) | `test_a_decision_that_could_not_fix_says_its_steps_times_and_link` and the two rolled-back cases |
| 2 a step said by its key, not the stepper's label | killed (5 failed) | the same three |
| 3 the record read unfinished | killed in run 2 | `test_the_captured_record_names_nobody_by_identity_to_the_reader_or_the_ai` |
| 4 more steps dropped unsaid | killed | `test_more_steps_than_a_message_carries_end_in_how_many_more` |
| 5 a later record's step number left in the words | killed (2 failed) | the two rolled-back cases |
| 6 a time drawn in UTC | killed (5 failed) | the three e2e cases |
| 7 recorded words' UTC times left | killed (3 failed) | the decision's case, the daylight-saving case, tests/test_ci_agreement.py's notice |
| 8 the zone not named | killed (5 failed) | the three e2e cases |
| 9 a time across a daylight-saving change without its own zone | killed | `test_a_time_across_a_daylight_saving_change_says_its_own_zone` |
| 10 the text names people as recorded | killed | the captured record's case |
| 11 the webhook's JSON names people as recorded | killed | the captured record's case |
| 12 AI: an identity in a step's words not labelled | killed (2 failed) | the captured record's case, `test_the_ai_s_record_of_what_was_tried_labels_every_person` |
| 13 AI: the setter's display name not labelled | killed (2 failed) | the act's rolled-back case, the tried section's case |
| 14 AI: the tried steps' words not unnamed | killed (3 failed) | the two rolled-back cases, the tried section's case |
| 15 AI: the outcome's words not unnamed | killed | the tried section's case |
| 16 AI: a label is the identity | killed (2 failed) | the captured record's case, the tried section's case |
| 17 the link names no incident | killed (9 failed) | the three e2e cases |
| 18 the link names no network | killed (9 failed) | the same |
| 19 the device page draws no can't-fix decision's card | killed | the decision's case |
| 20 the can't-fix's link the device's History | killed (3 failed) | the three e2e cases |
| 21 an action end's link the device's History | killed (6 failed) | `test_each_end_is_told_once_as_the_event_its_row_needs` (its cases) |
| 22 a can't-fix's card draws an act that never ran | killed | the decision's case |

**The result: 22 mutants and the canary, all killed**, each file identical after each and the
worktrees removed. Not mutated: `display_names.people` and `EMAIL`, unchanged here (board E2a's,
held by tests/test_display_names.py); `EP.withhold`, H8's.

## 2026-11-12: AI troubleshooting's cap, its stable-labelled payload and the hand-over's masking (the fix-it plan's S1 to S3), by hand

**What changed in the tier:** data prepared to leave the host, and code that masks text it
stores. Nothing here sends to a model: no AI call is made in this build.
- `modules/fixit/payload.py` builds what a later AI troubleshoot call would be sent of an
  incident (`tried:<n>` and the catalogue): every person `display_names.label` of their
  identity, words unnamed (identities labelled by `display_names.labelled`, display names and
  default names replaced word by word), every text masked (`redact.redact_payload`).
- The labels are the can't-fix email build's own (`display_names.label` and `labelled`,
  C3190, logged above), used here unchanged; mutant 8 is of them as this payload depends on.
- `modules/fixit/policy.py` holds the per-incident AI cap: spent plus the next attempt's worst
  case against the cap, refusing past it, an unreadable or partial cost and a cap that is no
  positive amount.
- `modules/fixit/handover.py` keeps each write-up masked at rest (its builder masks, and its
  store masks again what it is handed), names people by display name, and sends the kept,
  masked write-up as the event `fixit_handover` through the relay, whose own egress mask is
  unchanged.

The danger the hand check guards:
- an identity, a display name or a secret left in a payload;
- a cap that passes a call it should refuse (at or past the cap, a cost not known, "no cap");
- a write-up kept or sent unmasked, or naming a person by identity.

**The method:** each mutant is one exact replacement of a changed line, required to match once,
applied in a `scripts/nmas-control` throwaway worktree over 331722b5 with the change uncommitted
(`scratchpad/ai-troubleshoot-1/mut.py`). The tests are tests/test_fixit_payload.py's,
tests/test_fixit_cap.py's and tests/test_fixit_handover.py's, run with no `-x` in CI's
interpreter, confined, one worker; each worktree was removed after its run.
- **Runs:** 2026-11-12 09:41:51 to 09:58:18 UTC (paused while another gate ran); mutant 11
  again at 09:58:30 UTC, after its test was added.

| mutant | result | killed by |
|---|---|---|
| C0 canaries: `tried_parts`, `build` and `cap_state` each raise first | killed (3, 10 and 9 failed) | every payload, write-up and cap test that asks |
| 1 the cap's `>` made `>=` | killed | `test_at_the_cap_exactly_it_allows` |
| 2 a cost not known read as nothing spent | killed (2 failed) | the unreadable record of calls and the call it does not hold |
| 3 a stored null cap read as no cap | killed | `test_a_stored_cap_that_is_no_positive_amount_refuses_never_no_cap[None]` |
| 4 identities not labelled (`labelled` dropped) | killed | `test_no_part_carries_an_at_sign_a_display_name_or_a_default_name` |
| 5 display names not replaced | killed | the same |
| 6 `approved_by` the identity | killed (2 failed) | the same, and `test_the_label_is_the_same_in_every_request_and_differs_by_person` |
| 7 the parts not masked | killed | `test_no_part_carries_an_at_sign_a_display_name_or_a_default_name` |
| 8 `display_names.label` returns the identity | killed (2 failed) | the two label tests |
| 9 the write-up's builder not masking | killed (2 failed) | the nine sections, and no email and no secret |
| 10 a person drawn by identity, not display name | killed (4 failed) | the nine sections, no email, the versions, the relay's message |
| 11 the hand-over store not masking what it is handed | survived first (its builder masks too); killed once `test_the_store_masks_what_it_is_handed_whoever_built_it` was added | that test |

**The result: 11 mutants and the three canaries, all killed** (the eleventh after its test was
added). Not mutated: `redact.redact_payload`, `redact_text` and the relay's egress mask, unchanged
here and checked with their own tier entries; the other 16 controls of this build (the check, the
proposer, the scans) are outside the tier and are listed with the build's report.

## 2026-11-12: AI troubleshooting's call, its typed note and the note kept at rest (the fix-it plan's S5), by hand

**What changed in the tier:**
- a new task, `fixit_troubleshoot`, declares its typed part in `gateway.TYPED_PARTS`
  (`("note",)`): the note a person types on an incident's page is masked by the person's own
  words' mask as it leaves (`redact.redact_typed`: a value Mercury holds, the egress shapes, each
  secret word's clause) and said back in place (`typed_masked`), the gateway's own mask, no
  second one;
- `modules/ai/fixit_troubleshoot.request` builds what leaves the host: the incident's evidence
  pack as the heal analysis sends it (`evidence_pack.build_incident`, `explain.sent_sections`),
  the attempts as `fixit.payload.tried_parts` labels them (logged above), Mercury's Seen before
  and the catalogue, and the note as the part ``note``; the gateway's egress mask covers every
  byte, unchanged;
- `fixit.incident.record_proposal` keeps the note masked as typed words before the line's own
  mask by position and value (C3340: a secret inside a sentence was kept whole by the positional
  mask alone, in S4's Retry too).

The danger the hand check guards: a note's secret sent or kept, because the note is not a
typed part, is sent under another part's name, or is kept with the positional mask alone.

**The method:** each mutant one exact replacement of a changed line, required to match once
(`scratchpad/fixit-s5/tier.sh`), in a `scripts/nmas-control` throwaway worktree over 05df5b60
with the change staged; then tests/test_fixit_troubleshoot.py and tests/test_ai_typed_text.py,
no `-x`, in CI's interpreter, confined, one worker; each worktree removed after its run.
Baseline: 70 passed. **Runs:** 2026-11-12 20:20:49 to 20:22:46 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `request` raises before building anything | killed (15 failed) | every press test |
| T1 the note not declared a typed part (`()`) | killed (2 failed) | `test_a_secret_in_the_note_is_masked_before_it_leaves_and_said`; `test_every_typed_field_lands_in_a_typed_part_and_every_typed_part_is_reached` |
| T2 the note sent as another part (`the_note`) | killed (2 failed) | the same masking test; `test_what_is_sent_is_the_pack_the_attempts_and_the_note_never_a_command` |
| T3 the note kept with the line's positional mask alone | killed | `test_a_secret_in_the_note_is_masked_before_it_leaves_and_said` |

**The result: 3 mutants and the canary, all killed.** Not mutated: `redact.redact_typed`,
`redact.egress_payload` and `evidence_pack.build_incident`, unchanged here and checked with their
own tier entries; the build's 8 other controls (the actable rule, the catalogue's schema, a fix
and a gap together, the cap, the mode, the person, the proposer scan's seed, the kept answer)
are outside the tier and are listed with the build's report.

## 2026-11-12: AI troubleshooting's reads, the `local` transport and an operation's own transport (the fix-it plan's S6), by hand

**What changed in the tier:** what a model's read sends and what of it leaves the host.
- `read_loop`: a family's operation may name its own transport (`Operation.transport`), held to
  that transport's rule when declared (`_declare`) and on every rendered request (`_judge`); a
  new transport, `local` (`_local_rule`: one line, ``local <what>`` and its tokens, never a
  command).
- `modules/ai/fixit_reads.py` (new): `FAMILY`, the router read set over `cli` beside two local
  reads, the collector's sessions and the stream's series, each held to the incident's device and
  subscription; the collector's address and port are intent's receiver, its sessions the
  device's own addresses'. Their answers pass the loop's egress mask and send log unchanged.
- `router_reads`: two shapes added to `SHAPES` (`telemetry_brief`, `telemetry_receiver`), in
  AI troubleshooting's family alone (`TELEMETRY`), the heal analysis's set unchanged.

The danger the hand check guards: a write or a command declared or rendered as a read; a read
of another device, another subscription, another collector or port; the heal analysis's read set
widened under its released schema.

**The method:** each mutant one exact replacement, required to match once
(`scratchpad/fixit-s6/mut.sh`), in a `scripts/nmas-control` throwaway worktree over c9ce0364
(the change rebased there and staged, pass 1 on the new prompt and schema v4); then
tests/test_fixit_reads.py, tests/test_ai_router_reads.py and tests/test_ai_read_loop.py, no
`-x`, in CI's interpreter, confined, two workers; each worktree removed after its run.
Baseline: 174 passed. **Runs:** 2026-11-12 22:04:45 to 22:05:42 UTC (a first run over 14bcf1c8,
21:48:39 to 21:49:31 UTC, killed the first ten the same way).

| mutant | result | killed by |
|---|---|---|
| C0 canary: the local executor raises first | killed (5 failed) | every local read's test |
| T1 a rendered request judged by the family's transport, not the operation's | killed | `test_each_shape_is_allowed_whole` |
| T2 the local rule allows any line | killed (3 failed) | `test_a_planted_command_is_refused_when_declared` (each case) |
| T3 an operation's declared sends held to no rule but local's | killed (8 failed) | `test_a_planted_write_operation_is_refused_when_the_family_is_declared` (each case) |
| T4 the local reads' device not compared with the incident's | killed | `test_held_to_the_incident_s_device_and_its_stream[another device]` |
| T5 the local reads' subscription not compared with the incident's | killed | `…[another subscription]` |
| T6 the collector read handed no source addresses | killed (2 failed) | `test_it_reads_the_collector_s_side_on_the_kernel_s_tables` (IPv4, IPv6) |
| K1 a receiver read of a subscription the incident does not name | killed | `test_a_planted_request_is_refused_by_name[not the incident's]` |
| K2 a receiver read of a subscription intent does not declare | killed | `…[not declared]` |
| K3 the telemetry shapes in the heal analysis's set | killed (4 failed) | the router read set's count, its runbook exceptions, the shapes' family and the whole-command match |
| K4 the loop's network named by the list's name, not its id (C3344) | killed | `test_each_read_is_in_the_send_log_and_on_history` |
| K5 pass 1 asked under S5's v2 (prompt and schema, the router read set alone) | killed | `test_each_read_is_in_the_send_log_and_on_history` |

**The result: 11 mutants and the canary, all killed.** Not mutated: `readonly_commands.refusal`,
`redact.redact_egress`, `read_loop.masked` and `capped`, and `diagnose_stream.read_collector`
and `series_of`, unchanged here and checked with their own entries or tests.

## 2026-11-12: AI troubleshooting's evaluation, a recorded case's replay (the fix-it plan's S7), by hand

**What changed in the tier:** data prepared to leave the host, and whose spend it is.
- `fixit_troubleshoot.snapshot` keeps a request as a case (the note left out) and
  `request_of_case` rebuilds it with the case's own note as the typed part ``note``;
  the script's `ask_case` sends it through the gateway (its egress mask and typed-part mask
  unchanged), the plain pass, under the trigger it is given, and
  `fixit_troubleshoot.case_result` holds the answer to the press's own check.
- scripts/nmas-fixit-cases asks every case under an evaluation's trigger
  (`triggers.evaluation`), never a person's, so its spend counts against the caps under its
  run; `--capture` prints a request on stdout and writes nothing.

The danger the hand check guards: a case's note sent outside its typed part (masked by the
egress shapes alone, and not said); a run's spend recorded as a person's; a replayed answer
not held to the press's own check.

**The method:** each mutant one exact replacement, required to match once
(`scratchpad/fixit-s7/mut.sh`), in a `scripts/nmas-control` throwaway worktree over c5298389
with the change staged; then tests/test_fixit_cases.py, no `-x`, in CI's interpreter, confined,
two workers; each worktree removed after its run. Baseline: 24 passed. **Runs:** 2026-11-12
22:26:19 to 22:27:17 UTC, after the ask moved into the script (the module's own scan holds that
nothing in `modules/` reaches the gateway but a route or a job). A first run, 22:16:10 to
22:17:08 UTC, had T1 and T3 survive: the tests were then given the typed part's own record and
a citation the actable rule does not catch, and both died.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `ask_case` raises first | killed (6 failed) | every replay and run test |
| T1 the case's note sent as another part (`the_note`) | killed | `test_a_capture_is_the_request_the_press_sends_and_its_replay_asks_it` (the row's `typed_masked`) |
| T2 the run asked under a person's trigger | killed (2 failed) | the replay's and the run's evaluation trigger and actor |
| T3 the replayed answer not held to the check | killed | `test_a_replayed_answer_out_of_scope_is_refused_by_the_same_check[a citation not sent]` |

**The result: 3 mutants and the canary, all killed.** The judge's and the runner's 11 controls
(each rule of `fixit_misses`, the unanswered miss, `--out`, `--stop-usd`, `--yes`, the stopping
refusals) are outside the tier, each killed in the same runs. Not mutated: the gateway's masks,
unchanged here.

## 2026-11-13: AI troubleshooting's preview, the gateway's one body builder (C3406), by hand

**What changed in the tier:** how a request to the hosted AI is built and masked, and a new
path that builds one without sending it. The operator reviewed the gateway's diff as a
protected file's ("Approved: the gateway change as in c3406-gateway.diff (request_body
extracted word for word; the cache-mark line takes kind as a parameter)").
- `gateway.request_body` (new): `_prepared`'s body-building moved into one function, word for
  word (the pin, model, thinking, temperature, schema and prompt checks; `mask_typed`;
  `injection.withhold_parts`; `build_request`; `redact.egress_payload`; the `unmasked_secret`
  refusal), reading no key, asking no provider, recording nothing; `_prepared` calls it after its
  own gates. One line changed in meaning: the cache mark takes the trigger's `kind` as a
  parameter (`_prepared` passes the named trigger's, the preview a person's).
- `read_loop.check(..., assume_on=())`: classes judged on without reading their switch, passed
  by the preview alone (the device state class); a classification marking still refuses.
- `fixit_troubleshoot.preview` and its helpers: pass 1 built by `request_body` as a person's
  press, every read the incident's scope allows run through the loop's own runner, pass 2 from
  their answers; no call, send log, proposal or spend. Reached from `scripts/nmas-fixit-cases
  --preview` alone, no route (the operator's condition; the test below).

The danger the hand check guards: a request leaving the host unmasked, a stored secret or a
person's typed secret in it, an instruction line not withheld, a read run with its class off
outside the preview, a refused request printed or followed by reads, or the preview recording
or calling where a press would.

**The method:** each mutant one exact replacement, required to match once
(`scratchpad/c3406-hand/mut.py`), in a `scripts/nmas-control` throwaway worktree of the working
tree; then tests/test_fixit_preview.py, test_ai_gateway.py, test_ai_gateway_ask.py,
test_ai_gateway_parts.py, test_ai_injection.py, test_ai_read_loop.py, test_fixit_reads.py and
test_fixit_troubleshoot.py, no `-x`, in CI's interpreter, confined, two workers; each worktree
removed after its run. Baseline: 320 passed. **Runs:** 2026-11-13 04:11:08 to 04:14:00 UTC;
P2 and P3 again at 04:2x UTC over test_fixit_preview.py with the test added for them.

| mutant | result | killed by |
|---|---|---|
| C0 canary: the one body builder raises before masking | killed (many failed) | every gateway call's test, `test_each_failed_answer_is_its_own_kind` first |
| G1 the egress mask skipped (the body built, not masked) | killed | `test_no_planted_secret_reaches_the_bytes_sent` |
| G2 the unmasked-secret refusal off | killed (2 failed) | `test_a_stored_secret_left_after_masking_refuses_and_sends_nothing`, `…_is_refused_before_the_request_is_kept` |
| G3 a person's typed words not masked | killed | `TestThePress::test_a_secret_in_the_note_is_masked_before_it_leaves_and_said` |
| G4 instruction-like lines not withheld | killed (3 failed) | `test_a_planted_line_in_a_pack_is_withheld_said_and_recorded`, `test_the_card_says_a_line_was_withheld`, `test_the_data_rides_delimited_and_the_prompt_is_the_system_text` |
| G5 the cache mark forced on a person's press | killed (3 failed) | `test_the_stable_prefix_is_cached_and_the_calls_own_data_is_not`, pass 1 byte for byte |
| R1 the device state class assumed on in every check, not the preview's alone | killed (4 failed) | `test_every_read_is_refused_when_the_class_is_off_naming_it` and three class-off tests |
| R2 the preview not assuming the class on | killed (4 failed) | `test_with_the_class_off_it_builds_the_reads_pass_and_says_so` and three more |
| P1 the preview's pass built as a background call | killed (2 failed) | pass 1 and pass 2 byte for byte |
| P2 a pass 1 the gateway refuses still runs its reads | **survived the first run**; killed after the test was added | `test_a_pass_1_the_gateway_refuses_prints_no_body_and_runs_no_read` (added for it: the gateway's refusal planted at its prompt load, where no read looks) |
| P3 a refused pass's body printed | **equivalent** (the operator's yes, 2026-11-13) | none can: `request_body`'s refusal returns only its row and told fields and the refusal (`dict(out, refused=...)`, `out` holding no body), so `got.get("body")` is `None` either way |

**The result: 10 mutants and the canary; 9 killed, one killed once its test was added (P2), one
equivalent with its reason (P3).** And the operator's condition: tests/test_fixit_preview.py
`test_the_preview_is_reached_from_the_host_s_command_line_alone` parses every product file
(app.py, routes/, modules/, scripts/; a floor of 400) and finds the preview's functions named in
scripts/nmas-fixit-cases alone, planted routes found; its control (a call of the preview
appended to routes/fixit_v2.py) fails it. Not mutated: `doc_addresses` (outside the tier: what
a person reviews, never what is sent; its 5 controls in the build's report), `redact`'s masks
and `read_loop`'s egress mask and send log, unchanged here.

## 2026-11-13: no person's address or name in an AI request (C3424), by hand

**What changed in the tier:** what of a person leaves the host in an AI request. The audit
(C3424) found the operator's address in 3,470 Explain requests the provider received
(2026-10-25 to 2026-11-10), from the evidence pack's people (a change's `who`, the intent
commit's `actor`, a silence's `created_by`, and free text); hosted AI is off until this is
deployed and the operator has scanned the r7 preview again.
- `evidence_pack.people_labelled` (new; `PERSON_FIELDS`, `CITED_KEYS`, `people_in`): every pack's
  sections as sent, as copies, each person field its person's stable label
  (`display_names.as_sent`) and every other text unnamed (`display_names.unnamed`: addresses
  labelled, the named people's display names replaced as words), what a piece is known by left
  as it is; called by `explain.sent_sections` (Explain, the heal analysis, AI
  troubleshooting) and `explain.v1_parts`. The stored pack keeps its identities.
- `redact.egress_payload`: the safety net, every email-shaped token in any string or key, at
  any depth, labelled (`display_names.labelled`) after `redact_egress` and before the
  gateway's unmasked-secret check; `people=False` for what is no AI request (a notification, a
  sealed SDN snapshot).
- `display_names.EMAIL`: escape-aware (a token after a JSON escape is matched without
  swallowing the escape's letter), so a rewritten JSON text stays JSON; `label` unchanged
  (`"person-" + sha256("person-label:" + identity)[:6]`; unkeyed, C3426).

The danger the hand check guards: an address or a display name in the bytes sent, by a person
field, free text, a key, a field no code knows yet, or Explain's older v1 parts.

**The method:** each mutant one exact replacement, required to match once
(`scratchpad/c3424-hand/mut.py`), in a `scripts/nmas-control` throwaway worktree of the working
tree; then tests/test_ai_requests_carry_no_address.py, test_fixit_preview.py,
test_ai_gateway.py, test_ai_gateway_parts.py, test_display_names.py, test_explain_card.py,
test_evidence_pack.py, test_fixit_payload.py and test_provider_redaction.py, no `-x`, in CI's
interpreter, confined, two workers. Baseline: 252 passed, 1 skipped; with the two tests added
below, 254 passed, 1 skipped. **Runs:** 2026-11-13 06:29:57 to 06:36:54 UTC; D2, E1 and X2
again 06:3x to 06:40:06 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: the egress mask raises | killed (many failed) | every gateway call's test |
| R1 the safety net off (no labelling) | killed (2 failed) | `test_an_address_in_a_part_no_code_knows_never_leaves`, `test_the_safety_net_labels_keys_and_every_depth` |
| R2 a dict key left unlabelled | killed | `test_the_safety_net_labels_keys_and_every_depth` |
| R3 `people` False by default | killed (2 failed) | the same two |
| R4 strings masked but not labelled | killed (2 failed) | the same two |
| D1 `labelled` returns the text as it is | killed (3+ failed) | every section, the press, the unknown part |
| D2 `labelled` labels only texts without "@" | killed (3+ failed) | every section, prompt v1's parts, the press (the first run's replacement matched twice and was made exact) |
| E1 `actor` dropped from `PERSON_FIELDS` | **survived the first run**; killed once its test was added | `test_a_person_who_is_no_address_is_labelled_where_only_a_person_field_names_them` (a host login named only in the intent commit's `actor`: the planted address had been labelled as text, so nothing held a person who is no address) |
| E2 a person field left as it is | killed (2 failed) | every section; mercury and nobody |
| E3 free text not unnamed | killed (2 failed) | every section; the press |
| E4 `people_labelled` returns the sections unchanged | killed (3 failed) | every section; mercury and nobody; the press |
| X1 `sent_sections` unlabelled | killed (2 failed) | every section; the press |
| X2 prompt v1's parts unlabelled | **survived the first run**; killed once its test was added | `test_prompt_v1_s_parts_carry_each_person_as_their_label` (v1 sends its own parts; the safety net catches an address, never a display name) |
| K1 the label's key dropped (an HMAC under an empty key) | killed (2 failed) | `test_a_label_cannot_be_recomputed_from_the_code_alone`, `test_two_presses_give_each_person_the_same_label` (its independent keyed digest) |
| K2 a new key for every label, none kept | killed (4+ failed) | every section, the host login, prompt v1's parts (no label stable across two calls) |
| K3 the key stored without sealing | killed | `test_a_label_cannot_be_recomputed_from_the_code_alone` (the stored value must be `enc:v1:`) |

**C3426 folded in before the commit (the operator, 2026-11-13: "labels are a keyed hash (HMAC)
under a per-installation secret, generated at install, kept in the credential store, never sent
or shown … a mutant that drops the key must die"):** `display_names.label` is an HMAC-SHA-256
under the installation's key (`_label_key`: generated on the first label, under the settings
lock and read again inside it, sealed by `secrets_store`, `person_label_key` in `SECRET_KEYS`,
the schema and the `ai_gateway` group, documented in docs/SETTINGS.md); K1 to K3 ran
2026-11-13 06:47:33 to 06:49:26 UTC over the same files, baseline 256 passed, 1 skipped.

**The result: 16 mutants and the canary; 14 killed in their first run, E1 and X2 killed once
the tests added for them landed, none equivalent.** Not mutated: `redact.redact_egress` and the
unmasked-secret check (unchanged here), and `people=False`'s two callers (no AI request).

## 2026-11-13: the read-only account through intent, a `secret_ref` to its sealed password (C2657), by hand

**What changed in the tier:** a secret value's way to a device. The read-only account's
password (sealed in the credential store's `read_accounts`) now reaches a device's render
through intent, by the reference `read-account:profile:<profile>` (the operator's choice over
credential rotation, 2026-11-13, "C2657 as proposed, hand check included").
- `credentials.read_account_login(profile)` (new): a profile's own read account, by its exact
  name and no chain, the password in plaintext for the one render that adds the account.
- `hostvars.stored_value`: the one resolver; a device's own captured form first, then for a
  read-account reference that profile's account and nothing else (never a template or profile
  secret spelled the same); `read_account_users` names the entry from the store; intent that
  carries a read account's password is refused at commit (`assert_no_secret_values`).
- The render masks it in the preview, names it by its reference in the payload and the
  receipt; a missing account, or an entry naming another, refuses the deploy by name; a device
  already holding the username otherwise is refused (`deploy.assert_credentials_unchanged`).

The danger the hand check guards: a password in intent, a preview, a payload, a receipt or a
refusal; a device given another profile's account or a decoy secret's value; an existing
account changed.

**The method:** as above, `scratchpad/c2657-hand/mut.py`, in throwaway worktrees; then
tests/test_read_account_intent.py, test_credential_never_changes_on_deploy.py,
test_no_get_returns_a_stored_secret.py, test_no_post_returns_a_stored_secret.py,
test_secret_refs_resolve.py, test_secret_capture_back.py, test_deploy_contract.py and
test_read_only_account.py, no `-x`, CI's interpreter, confined, two workers. Baseline: 153
passed. **Runs:** 2026-11-13 06:50:47 to 06:54:52 UTC; P3 again to 06:55:47 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: the read account login raises | killed (many failed) | every route reaching a render with the reference |
| P1 intent carrying the read account's password not refused | killed | `test_intent_carrying_the_password_is_refused_at_commit` |
| P2 the reference resolved from the profile secret of the same name | killed (3+ failed) | the render's measured form (IOS-XE and IOS), the own-store test |
| P3 any profile's account taken for a reference (no exact name) | **survived the first run**; killed once its test was added | `test_a_reference_resolves_its_own_profile_s_account_never_another_s` (two profiles, two accounts; every earlier test held one) |
| P4 the device's own captured form not read first | killed (3+ failed) | the render's measured form, the capture's steady state |
| M1 the preview's masked lookup giving no mask | killed (3+ failed) | `test_the_preview_masks_it_and_names_it_by_its_reference`, the hash test, test_secret_refs_resolve |
| G1 the change-of-account guard never refusing | killed (many failed) | test_credential_never_changes_on_deploy (the enable secret, the message quoting neither hash, …) and the guard test |

**The result: 6 mutants and the canary; 5 killed in the first run, P3 killed once its test was
added, none equivalent.** Not mutated: `credentials.set_read_account` and the store's sealing
(unchanged here), `redact`'s masks (C3424's section above).

## 2026-11-13: the person label key installed at the start, never by a read (C3458), by hand

**What changed in the tier:** when the secret a person's label is keyed under is made, and
what an AI request does without it. A gate's doc-set run (2026-11-13) failed
tests/test_fixit_preview.py's "writes nothing" test: the r7 press preview, a read that must
write nothing, was the first in its worker to ask for the label key, and `_label_key` made it
there, writing user_settings.json. The operator's words for the key (C3426): "generated at
install, kept in the credential store, never sent or shown".
- `display_names._label_key`: reads the key and holds it; with none stored (or one that cannot
  be opened) it raises `LabelKeyMissing`, naming `person_label_key`, and makes none.
- `display_names.install_label_key` (new): generates and seals the key when none is stored,
  under the settings lock, read again inside it; a stored key is kept, one that cannot be
  opened included (never written over). Called by app.py's `_install` (new), run only when
  app.py runs as a program, before the background services start and before it serves.
- The refusals, nothing sent and no key made: the gateway's `request_body` (`label_key`, a
  not-sent kind in `read_loop.NOT_SENT_KINDS` and a gate verdict in
  `history_export.GATE_VERDICTS`); `Counter.measure` estimates and never asks the provider's
  count for a body it could not label; Explain's `_prepare_pack` (its `done` refusal); AI
  troubleshooting's `request` (`Refused`, its press and its preview); the heal analysis
  (`couldnt_analyse`, the key named); a refused read's row in the read loop keeps its person
  as written, so the pass that would carry it is refused by the gateway.
- The suite: every test's process holds a planted key (tests/conftest.py
  `_a_label_key_installed`, `PLANTED_LABEL_KEY`, put back after each test), so no test's
  labels depend on which test asked first and none writes the store; a test of the key takes
  it away.

The danger the hand check guards: a key made by a read (a preview or a page writing the
store), a person's address sent because no key labelled it, a label the code alone computes,
two keys for one installation, and a stored key written over.

**The method:** each mutant one exact replacement, required to match once
(`scratchpad/c3458-agent/mut.py`), in a `scripts/nmas-control` throwaway worktree of the working
tree; then tests/test_ai_requests_carry_no_address.py, test_fixit_preview.py,
test_heal_analysis.py, test_evidence_pack.py, test_ai_gateway.py, test_ai_token_count.py,
test_display_names.py, test_provider_redaction.py, test_explain_card.py and
test_fixit_payload.py, no `-x`, in CI's interpreter, confined, two workers. Baseline: 324
passed, 1 skipped. **Runs:** 2026-11-13 12:20:08 to 12:28:03 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: every label one constant | killed (5 failed) | every section sent, two presses, two keys, the start's install, the fix-it payload's stable labels |
| CTL1 the start's install dropped from app.py's `__main__` | killed | `test_the_program_installs_the_key_before_it_serves` |
| CTL2 a read generates the key again (`_label_key` installs it) | killed (8 failed) | `test_a_label_with_no_key_installed_fails_closed_and_writes_nothing`, `test_the_preview_writes_nothing_whatever_asked_for_the_label_key_first[no key]`, the heal analysis's, Explain's, the gateway's, the count's and the refused read's no-key tests, the unopenable key |
| CTL3 the gateway's missing-key refusal dropped (the request sent unlabelled) | killed (2 failed) | `test_with_no_key_a_request_naming_a_person_is_refused_and_nothing_sent`, `test_with_no_key_a_refused_read_keeps_its_people_for_the_gateway_to_refuse` |
| K1 the operator's: the key dropped from the HMAC (an empty key) | killed (11 failed) | `test_a_label_cannot_be_recomputed_from_the_code_alone`, `test_two_presses_give_each_person_the_same_label` (its independent keyed digest), `test_the_start_installs_the_key_once` (the same), every no-key test |
| K1b the key dropped, a passed key too | killed (12 failed) | the same, and `test_a_label_is_keyed_two_keys_two_labels` |
| I1 `_install` installs nothing | killed | `test_the_start_installs_the_key_once` |
| I2 a key made at every start | killed (3 failed) | the start's install (two starts, one key), the lock, the unopenable key |
| I3 a key that cannot be opened written over | killed | `test_the_install_never_writes_over_a_key_it_cannot_open` |
| I4 the install outside the settings lock | killed | `test_the_install_reads_and_writes_under_the_settings_lock` |
| G2 the refusal's kind another gate's (`prompt`) | killed (3 failed) | the gateway's, Explain's and the refused read's no-key tests |
| V1 `label_key` not a not-sent kind | killed | `test_with_no_key_a_request_naming_a_person_is_refused_and_nothing_sent` (`read_loop.left_host`) |
| V2 `label_key` not a gate verdict in History's export | killed | the same (`history_export.outcome`) |
| N1 the count asked of the provider for an unlabelled body | killed | `test_with_no_key_a_count_is_never_asked_of_the_provider` |
| X1 Explain's refusal dropped | killed | `test_with_no_key_explain_is_refused_and_nothing_sent` |
| F1 AI troubleshooting's refusal dropped | killed | `test_the_preview_writes_nothing_whatever_asked_for_the_label_key_first[no key]` |
| H1 the heal analysis's named branch dropped (the generic "could not be read") | killed | `test_a_pack_naming_a_person_with_no_label_key_asks_nothing_and_names_the_key` |
| L1 the read loop's refused row raises with no key | killed | `test_with_no_key_a_refused_read_keeps_its_people_for_the_gateway_to_refuse` |

**The result: 17 mutants and the canary, all killed in their first run, none equivalent.** Not
mutated: `display_names.label`'s digest and `redact.egress_payload`'s labelling (C3424's section
above; unchanged here but for the key's source), and the evaluation scripts
(scripts/nmas-fixit-cases, scripts/nmas-heal-cases), which run on the host where the start has
installed the key.

## 2026-11-13: the accounts' block gains the privilege lines, the account at privilege 3, by hand

**What changed in the tier:** the macro that renders an account's line. `_common.j2`'s `users`
now writes intent's `privilege_exec` lines first (its new `privilege_exec` macro: `privilege
exec [all] level <n> <command>`, one per entry, `modules/nsot/privilege_exec.py`), then the
accounts as before (the operator, 2026-11-13: "mercury-ro at privilege 3, with `privilege exec
level 3 <command>` lines for exactly the reads that need it, through intent and the template").
The account's own line is not changed: `privilege 3` renders by C3479's rule (every privilege
but 1). No secret's resolution, store or mask is changed.

The danger the hand check guards: an account's line lost, changed or doubled by the lines
written before it; a privilege line carrying a secret's value; a line rendered in another form
than its entry (`all` added or dropped, the level and the command exchanged, lines dropped), so
the device is sent what the preview's reader did not approve; the account's privilege dropped
from its line.

**The method:** each mutant one exact replacement, required to match once
(`scratchpad/priv3-agent/mut.py`), in a `scripts/nmas-control` throwaway worktree of the working
tree; then tests/test_privilege_exec.py, test_read_account_intent.py,
test_credential_never_changes_on_deploy.py, test_roundtrip.py, test_secret_refs_resolve.py and
test_deploy_contract.py, no `-x`, in CI's interpreter, confined, two workers. Baseline: 250
passed. **Runs:** 2026-11-13 18:01:18 to 18:03:44 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: no account line rendered | killed (56 failed) | the deploy contract's renders, the read account's measured form, the credential guard's tests |
| T1 the `privilege_exec` lines not written (the call dropped from `users`) | killed (16 failed) | `test_the_render_writes_each_line_before_the_accounts`, the round trip, the fixed point, `test_the_program_adds_exactly_the_lines_the_device_lacks`, the privilege-3 program |
| T2 `all` never written | killed (20 failed) | the same, and `test_a_device_holding_them_is_sent_nothing_and_never_a_no` |
| T3 `all` always written | killed (20 failed) | the same |
| T4 the level and the command exchanged | killed (20 failed) | the same |
| T5 only the first line written | killed (16 failed) | the render's order test, the round trip, the merge-only program |
| T7 a secret's value written on a privilege line | killed (22 failed) | the round trip (nothing extra in the render), the render's order test, the fixed point, the merge-only program's exact lines |
| T8 the account's line without `privilege 3` (only 15 rendered) | killed (8 failed) | `test_the_account_renders_privilege_3_after_the_lines_of_its_level`, `test_verify_reads_privilege_3_back_and_says_when_the_device_holds_another`, the added-never-refused program |
| T9 the lines written once per account, inside the accounts' loop | killed (1 failed) | `test_after_the_capture_the_privilege_3_line_is_the_device_s_and_nothing_is_sent` (two accounts; the real captures hold one, so the key's own tests could not see it) |

**The result: 8 mutants and the canary, all killed in their first run, none equivalent.** Not
mutated: the account line's own expression and `secret()` (C3479's and C2657's sections; not
changed here), `hostvars.with_read_account` (it writes a reference and a privilege, never a
value; its tests are in test_read_account_intent.py), and the rule of what an entry may hold
(`privilege_exec.problem`: not the tier's; its controls are in docs/TESTING.md's row for
test_privilege_exec.py).

**The same macro again, the same day: the level-1 restore after its line** (the operator,
2026-11-13: "Line 1 ... plus `privilege exec level 1 show`. Let level 1 through intent only
for a leading word of an entry held at a higher level"). The `privilege_exec` macro now writes
every entry at a level above 1 first and the level-1 entries after them, whatever their order
in intent, the level-1 line never with `all` (IOS raises a command's leading words when it
takes the higher line, so the restore sent before it would be undone). The danger: the
restore sent before its line or not at all (every account below the level loses every `show`
command), a level-1 line written with `all` (every command under the word opened to every
account), a higher line lost or written twice. The same method and tests; baseline 315 passed.
**Runs:** 2026-11-13 19:02:38 to 19:07:17 UTC (these, then eight controls of the rule itself).

| mutant | result | killed by |
|---|---|---|
| C0 canary: no account line rendered | killed (67 failed) | the deploy contract's renders, the read account's measured form, the credential guard's tests |
| T10 the level-1 lines not written | killed (10 failed) | `test_the_render_and_the_program_send_the_higher_line_first` (both orders, both platforms), `test_several_higher_lines_all_come_before_the_restores`, the round trip and fixed point in either order |
| T11 a level-1 line written among the higher ones as well | killed (10 failed) | the same (each line once, the restore directly after its line) |
| T12 the higher lines written a second time as level 1 | killed (26 failed) | the merge-only program's exact lines, the fixed point, the round trip (nothing extra) |
| T13 `all` written on the level-1 line | killed (10 failed) | the render's and the program's exact lines, the round trip |
| T14 only the level-1 lines written (the higher ones lost) | killed (26 failed) | the merge-only program, the render's order test, the fixed point |
| T15 the entries written in reverse order | killed (13 failed) | the render's order test, the fixed point, the merge-only program |

**The result: 6 mutants and the canary, all killed in their first run, none equivalent.**

## 2026-11-13: Replace its password… refused while a device holds the account (C3427, its first part), and the probe's records kept by identity (board R's R8), by hand

**What changed in the tier:** the write path of a secret value. `credential_profiles_page.
save_read`, the one route that seals a read-only account's password into the credential store
(Credentials › Read-only account › Set or Replace), now asks `replace_refusal` before it writes
when the profile already holds an account: refused, nothing written, while the coverage (board
R's reader) says a device whose read-only account comes from that profile holds it (naming each
device and when its golden was read), and while the coverage cannot be read. The store's own
`credentials.set_read_account` and its sealing are unchanged. Beside it, the probe's records
(every answer masked by value, the account's password among the values; the masking is the
probe's `run`, moved unchanged into `modules/read_account_probe.py`, outside modules/nsot/ and modules/ai/) are now written under
the device's network and identity (`record_dir`) rather than flat by name.

The danger the hand check guards: a replaced password that reaches no device holding the
account (the AI's reads of every such device then fail to sign in); a guard that passes when it
cannot read the coverage; another profile's devices judged in place of its own; a record a new
device of the same name inherits.

**The method:** `scratchpad/boardr/hand.sh` in a throwaway worktree (`scripts/nmas-control`),
each mutant applied by `sed` to the worktree's copy, then tests/test_read_account_fleet.py,
test_read_account_probe_op.py, test_read_account_probe.py, test_read_only_account.py,
test_credential_profiles_v2.py and test_no_post_returns_a_stored_secret.py, no `-x`, CI's
interpreter, confined, two workers. Baseline: 150 passed. **Runs:** 2026-11-13 20:35:29 to
20:40:15 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `replace_refusal` raises | killed (3 failed) | the three `TestReplaceWhileADeviceHoldsIt` tests |
| H1 the guard never asked before the write | killed (2 failed) | `test_refused_naming_the_device_and_the_store_unchanged`, `test_refused_while_the_coverage_cannot_be_read` |
| H2 a device holding the account not counted | killed | `test_refused_naming_the_device_and_the_store_unchanged` |
| H3 a coverage that cannot be read passes | killed | `test_refused_while_the_coverage_cannot_be_read` |
| H4 another profile's devices counted in place of its own | killed | `test_refused_naming_the_device_and_the_store_unchanged` |
| R1 a record written flat by name, not under its identity | killed (2 failed) | `test_it_runs_holding_the_device_and_records_by_identity`, `test_history_and_the_coverage_read_it_and_another_identity_does_not` |
| R2 the identity folder ignoring the identity | killed (3 failed) | the two `TestTheProbeRecords` tests and the History test |

**The result: 6 mutants and the canary, all killed in the first run, none equivalent.** Not
mutated: the store's sealing and `credentials.set_read_account` (unchanged), the probe's masking
in `run` (moved unchanged; tests/test_read_account_probe.py's masking tests pass on the module).

## 2026-11-14: the AI's device reads through Mercury's allowlist as Mercury's account (C3661), by hand

**What changed in the tier:** data off the host. The AI's device reads (AI troubleshooting's v5
pass 1) are any read Mercury's Show commands allowlist holds whole, named by verb and words
(`router_reads.COMMAND_OPS`, `command_refusal`), in place of fixed shapes; they sign in as the
installation choice "AI device reads sign in as" says (`reads.ai_reads_as`, `signs_in_as`):
Mercury's account by default, through Show commands' own session, or the read-only account; and
Mercury's own reads of a device in scope (`fixit_reads.OWN_READS`) leave the host under their
classes, the golden under the configuration class. The masking of every answer
(`read_loop._answered`) and the egress classes' switches are unchanged.

The danger the hand check guards: a write or a secret's position reaching the model as a
"read"; a configuration form sent under the device state class; a read of something outside the
network; a long ping holding a device; the hardened choice silently not applied; a hand-edited
or unreadable setting widening the account.

**The method:** `scratchpad/senior/hand_check.py` in a throwaway worktree
(`scripts/nmas-control`), each mutant one exact replacement in the worktree's copy, then
tests/test_ai_engineer_reads.py, test_ai_router_reads.py, test_read_only_account.py and
test_fixit_reads.py, no `-x`, CI's interpreter, confined, two workers. **Run 1** 2026-11-14
07:47:52 to 07:49:22 UTC, baseline 182 passed: M12 survived, and its test was written
(`test_a_scope_built_without_the_answer_asks_the_read_only_account`); the review's dialect hold
on the connections read added beside it (M14). **Run 2** 07:50:12 to 07:51:53 UTC, baseline 184
passed, every mutant below killed. Run 2 ended with nmas-control's exit 3: other agents' files
(modules/heal/catalog.py, diagnose_parse.py, resubscribe.py, tests/test_heal_diagnose_stream.py)
changed in the checkout during the run; none is under test here, and the worktree was the
snapshot.

| mutant | result (run 2) | killed by |
|---|---|---|
| C0 canary: `command_refusal` refuses every read | killed (35 failed) | the allowed forms, the family's own reads, the missing capability's |
| M1 the read-only choice ignored | killed (7) | `test_under_the_read_only_choice_…`, the read-only account tests of test_ai_router_reads.py and test_read_only_account.py |
| M2 a hand-edited value read as Mercury's account | killed (1) | `test_a_hand_edited_value_reads_as_the_read_only_account_the_narrower` |
| M3 the allowlist not asked by `command_refusal` | killed (3) | the writing modifier's planted case, both missing-capability tests (the transport rule still refuses it, in other words) |
| M4 a configuration form taken by show | killed (3) | `show running-config`, `sh run`, `test_show_config_takes_only_a_configuration_form` |
| M5 the left-out reads allowed | killed (4) | a secret's position, the log, tech-support, the missing capability's |
| M6 an address outside the network | killed (2) | the IPv4 and IPv6 planted cases |
| M7 an interface the golden does not hold | killed (1) | `GigabitEthernet9` |
| M8 a `;` allowed | killed (1) | `clock ; reload` |
| M9 show_config under the device state class | killed (2) | the class-off case, the family test |
| M10 the golden under the device state class | killed (2) | Mercury's own reads' class test, the family test |
| M11 no account asked under the read-only choice | killed (2) | `test_a_device_with_no_read_only_account_is_refused_by_name`, the closed-side test |
| M12 a scope without the answer read as Mercury's account | killed (1) | `test_a_scope_built_without_the_answer_asks_the_read_only_account` |
| M13 a ping or traceroute past 19.5's bounds | killed (2) | the 270 s traceroute, the 50 s ping |
| M14 the connections read asked of any platform | killed (1) | `test_the_telemetry_connections_read_is_ios_xe_s_alone` |

**The result: 14 mutants and the canary, all killed in run 2, none equivalent.** Not mutated:
`readonly_commands` (unchanged), the egress mask and `read_loop` (unchanged), the evidence
pack's builders behind Mercury's own reads (unchanged; their answers pass the same mask).

**Run 3, after Tier 1's independent review** (2026-11-14 08:20:48 to 08:24:37 UTC; its BLOCKER:
with Mercury's account a show may print a secret's position the left-out list never named,
`show crypto isakmp key`, `show vtp password`, HSRP's, VRRP's and GLBP's authentication text).
What changed: the AI's show is a positive list of command families (`SHOW_FAMILIES`), each
naming its argument shapes; an interface resolves by a unique canonical type to one the golden
holds; a netmask is one only right after an address; a ping's source is checked; `crypto` and
`vtp password` joined the left-out list; and the egress mask (`redact._EGRESS`) gained show
output's label forms, the first-hop redundancy authentication text and the ISAKMP key row. The
same method, tests/test_redact_typed.py and test_redact_ios_shapes.py added; baseline 1235
passed. Run 3 ended with nmas-control's exit 3: this work's own documentation files changed in
the checkout during it; the worktree was the snapshot.

| mutant | result (run 3) | killed by |
|---|---|---|
| C0 and M1 to M14 (as run 2, M6 and M7 now B6 and B5) | killed | as run 2, M5 by 5 tests (crypto, vtp password) |
| B1 the families bypassed: any show allowed | killed (29) | every planted secret, fragment and interface case |
| B2 standby's detail forms allowed | killed (2) | `show standby`, `show standby GigabitEthernet4` |
| B3 crypto not left out | killed (1) | `crypto isakmp key`'s reason |
| B4 an interface type by any prefix, not a unique one | killed (1) | `T1` |
| B5 an interface not compared with the golden | killed (6) | Gig9, G9, Gigabit9, Loop9, a ping's source, GigabitEthernet9 |
| B6 an address slot not compared with the network | killed (4) | the IPv4 and IPv6 addresses outside it, `128.0.0.0`, `255.255.255.0` |
| B7 a ping's source not checked | killed (2) | the source interface and the source address |
| B8 a netmask anywhere taken as a mask | killed (2) | `128.0.0.0`, `255.255.255.0` |
| X1 the egress label form removed | killed (2) | the planted outputs' test, test_redact_typed's measured shapes |
| X2 the first-hop redundancy form removed | killed (1) | the planted outputs' test |
| X3 the ISAKMP key row removed | killed (1) | the planted outputs' test |

**The result of run 3: 25 mutants and the canary, all killed, none equivalent.**

**Run 3b** (08:33:37 to 08:40:25 UTC): the ISAKMP row's shape was made stricter after run 3 (a
keyring's name, columns two spaces or more apart: run 3's wider shape masked a YAML list line in
the topology tests) and the gateway gained the three labels' words; X1 to X3 were applied again,
with tests/test_ai_explain_topology.py added, baseline 1148 passed: all three killed.

## 2026-11-17: the masking alternation kept by its exact table (the overnight speed pass), by hand

What changed: `redact._compile` keeps each compiled alternation by `frozenset(values.items())`
(every secret value and its label), at most 8 kept, the set cleared when full. Measured by
cProfile on the host at 05:30 UTC: an incident page called `redact_text` 1,120 times and rebuilt
the same pattern each time, 1.24 s of its 1.56 s build; with the cache applied in a profiling
process on the host's data, 0.31 s.

The check (a scratch script, its result here): 400 rounds of random tables (1 to 40 values of 8
to 20 characters) and texts, every fifth round a value rotated and every seventh one added after
the table's pattern was cached: `redact_text` with the cache against a fresh uncached build, **0
differences**. The canary, the cache keyed by the table's size alone (a stale pattern for a
rotated secret): **39 differences, died**. The aimed tests: test_provider_redaction,
test_redact_egress, test_redact_ios_shapes, test_redact_typed, test_reveal_and_log_redaction,
test_sealed_values_masked, test_masked_lines_not_compared, test_previews_mask_secrets and
test_commit_message_masked, **1173 passed** in CI's interpreter.

## 2026-11-18: a diff's marked line masked as the line it carries (C3989), by hand

**The change.** `redact.redact_positional` runs its patterns over the text, then over the rest
of every line starting with one `+` or `-` (`_DIFF_MARKED`, the marker kept), the body moved
into `_positional`. Found by the fast-lane correctness review: with a diff's marker before it,
an enable secret, a type-7 or type-0 line password and a plaintext enable password came through
`redact_text` unmasked (measured with every marker), in `command_plan_run.net_zero`'s run-record
lines, `intent_normalise`'s differing lines and any diff masked as one text.

**The method.** Each mutant written by hand into the copy of modules/redact.py in a throwaway
worktree of the uncommitted change (`scripts/nmas-control`, so the checkout is never written),
then tests/test_redact_diff_lines.py, test_redact_ios_shapes and test_redact_typed run with
`-x` in CI's interpreter, confined; killed when the run fails, the first failing test named.

| # | Mutant | Result, the first failing test |
|---|---|---|
| 0 | the canary: `redact_positional` raises | **died**: test_a_marked_line_is_masked_as_its_configuration_line |
| 1 | the marked lines' pass dropped | died: the same |
| 2 | only `+` marks a line | died: the same, its `-` case |
| 3 | only `-` marks a line | died: the same, its `+` case |
| 4 | a marker anywhere, not at the line's start | died: test_redact_ios_shapes, a C2074 neighbour left whole |
| 5 | the marker dropped from the masked line | died: test_a_marked_line_is_masked_as_its_configuration_line |
| 6 | the marked line's rest not masked | died: the same |
| 7 | `re.M` dropped (only the text's first line) | died: test_a_whole_unified_diff_is_masked_line_by_line |
| 8 | one character after the marker | died: test_a_marked_line_is_masked_as_its_configuration_line |
| 9 | the first, unmarked pass dropped | died: the same |
| 10 | the empty-text guard dropped | died: test_nothing_to_mask_is_returned_as_it_came |

A first draft kept diff headers (`+++`, `---`) out of the marked pass by a lookahead; its mutant
(the lookahead dropped) survived and was equivalent (a header holds file names, and masking one
hides nothing that should show), so the lookahead was removed rather than listed. **11 of 11
died**, the canary first. The aimed tests: the test_redact* files, test_provider_redaction,
test_previews_mask_secrets, test_masked_lines_not_compared, test_sealed_values_masked,
test_netbox_mask_context, test_commit_message_masked, test_reveal_and_log_redaction,
test_command_plan, the drift, roundtrip and intent-normalise tests, test_device_v2, the
no-GET/no-POST secret tests, test_ai_never and the golden tests: **1897 passed, 1 skipped** in
CI's interpreter.

## 2026-11-18: a provider 200 that is no event stream said as such, its status kept (the audit's half 1 row 4), by hand

**The change.** In the provider egress, `anthropic_adapter._read_stream` raises `StreamFailed`
"HTTP 200 with a body that is not an event stream: no event in it" when a 200 carries no event
at all (a proxy's HTML page), and `send` keeps the response's status on any `StreamFailed`. Only
the words and the status of a failure change: nothing sent to the provider, and nothing parsed
as an answer, moves. Found by the fast-lane correctness review's test audit (eefb5f42 dropped
the status and the words with no decision).

**The method.** As above: each mutant written into the adapter's copy in a throwaway worktree
(`scripts/nmas-control`), then tests/test_anthropic_adapter.py in CI's interpreter, confined.

| # | Mutant | Result |
|---|---|---|
| 0 | the canary: the new branch never taken (`if False:`) | **died**: test_a_200_that_is_not_json_is_the_provider_down_with_its_fields |
| 1 | `not events` -> `events` | **died**: the same test |
| 2 | the status not kept (`exc.status = status` dropped) | **died**: the same test |
| 3 | the words cut to "HTTP 200: no event in it" | **died**: the same test |

**4 of 4 died**, the canary first. The aimed tests (every test file naming the adapter or
`StreamFailed`, 56 files): **1753 passed, 77 skipped**, 3 failed, each the branch's own and red
on the parent (test_fixit_incident's two one-way-in scans, C3984; test_fixit_preview's reserve
test, C3958).

## 2026-11-18: an investigation's own parts and its own reads labelled for people (the correctness review's G5 MEDIUM-3), by hand

**The change.** What leaves the host in an AI troubleshooting request. `built_request` passes
the incident's own parts (attempts, seen_before, run_steps, after_run, the ladder) through
`evidence_pack.people_labelled`, with the pack's sections as its new *among* (their people
added to the actors labelled); `fixit_reads.run` passes every Mercury own-read answer but the
golden (the held History, a fresh History, Intent, neighbours, logs, metrics) through it too.
Found by the fast-lane correctness review: a display name in a failed run's step words, and a
host login recorded as a History event's `who`, left the host as recorded; the gateway's net
labels only email-shaped tokens.

**The method.** Each mutant written by hand into the copy of the changed file in a throwaway
worktree of the uncommitted change (`scripts/nmas-control`, so the checkout is never written),
then tests/test_ai_requests_carry_no_address.py, test_fixit_troubleshoot.py's TestThePack,
test_fixit_reads.py and test_ai_engineer_reads.py run with `-x` in CI's interpreter, confined;
killed when the run fails, the first failing test named.

| # | Mutant | Result, the first failing test |
|---|---|---|
| 0 | the canary: `people_labelled` raises | **died**: test_every_person_in_every_section_sent_is_their_label |
| 1 | the own parts' labelling dropped | died: TestThePack::test_the_own_parts_carry_no_display_name |
| 2 | the own parts labelled without the pack's people (*among* not passed) | died: the same |
| 3 | *among*'s people dropped from the actors | died: test_a_person_the_pack_names_is_their_label_in_the_parts_beside_it |
| 4 | the own read's labelling dropped | died: test_the_held_history_read_carries_no_name |
| 5 | the golden's exclusion inverted (only the golden labelled) | died: the same |
| 6 | the golden labelled too | died: test_the_golden_read_is_the_configuration_as_committed |
| 7 | every own read returned unlabelled (the guard always true) | died: test_the_held_history_read_carries_no_name |

Mutant 2 survived the first draft of the tests (its display name was the store's, which
`people_labelled` finds without *among*); the press test then planted a person only the pack's
History names, and it died. **8 of 8 died**, the canary first. The aimed tests:
test_fixit_troubleshoot, test_ai_requests_carry_no_address, test_fixit_reads,
test_ai_engineer_reads, test_ai_explain and test_evidence_pack: **261 passed, 2 skipped** in
CI's interpreter.

**Not covered, said:** a host login written as a word in free text (not in a person field) is
never replaced: `display_names.unnamed` replaces a person's set and default names other than
their identity, and a host login's default is its identity. Replacing every such word would
rewrite ordinary words ("root", "admin") in every text sent; that is the operator's decision,
not built here.

## 2026-11-18: the per-incident AI cap counts a stopped or failed investigation's calls (the correctness review's G5 MEDIUM-1), by hand

**The change.** What the gateway's per-incident cap compares (its refusal is the tier's: CLAUDE.md,
"AI cost safety"). `fixit.incident.calls_of` (the incident's spend, which `cost_so_far`, the
start's `policy.cap_state`, the card and the hand-over read) also counts every call in the
record of AI calls since detection that `investigates` the incident (feature `fixit_troubleshoot`
or `fixit_auto`, subject `heal_incident` with this incident's id), read once the incident's
record holds a start line; `fixit_troubleshoot.incident_cap` sums `calls_of` and adds only this
investigation's calls (now kept by call id) that those do not hold. Found by the fast-lane
correctness review: an investigation its watchdog stopped, or one that raised after its calls,
kept no proposal naming them, so the next press read $0.00 spent.

**The method.** As the section above: each mutant written by hand into the copy of the changed
file in a throwaway worktree (`scripts/nmas-control`), then test_fixit_incident.py's TestTheCost,
test_fixit_troubleshoot.py's TestRefusedAtThePress and test_fixit_start_spend.py with `-x` in
CI's interpreter, confined.

| # | Mutant | Result, the first failing test |
|---|---|---|
| 0 | the canary: `calls_of` raises | **died**: TestTheCost::test_only_this_incidents_calls_are_summed_each_once |
| 1 | the investigations' calls not added | died: TestTheCost::test_an_investigations_calls_no_line_names_are_its_own_and_no_others |
| 2 | read only when a proposal names a call (the start-line gate dropped) | died: the same |
| 3 | the start-line check inverted (read with no start line) | died: TestTheCost::test_no_call_named_is_nothing_spent_with_nothing_read |
| 4 | `investigates`: any feature | died: the second test above |
| 5 | `investigates`: only the press's feature, not R1's | died: the same |
| 6 | `investigates`: any incident | died: the same |
| 7 | `investigates`: any subject kind | died: the same |
| 8 | `incident_cap`: this investigation's calls counted again though the record holds them | died: TestTheCost::test_the_live_cap_adds_this_investigations_calls_once |
| 9 | `incident_cap`: this investigation's calls not added | died: the same |
| 10 | `incident_cap`: the record's calls not summed | died: the same |
| 11 | the investigation's own calls never kept by id | **survived, equivalent** |

Mutant 7 survived the first draft (no call of another subject kind under the incident's id was
planted); one was added, and it died. Mutant 11 is equivalent in every product path: every
investigation takes its start line before its first call (the one start path: `fixit_v2._ask`
and `heal_notice`'s starts), and every call is recorded with this incident's subject before
`gateway.ask` returns, so the record's rows hold every call the kept ids hold; the kept ids
count only for an investigation called with no start line (a test's direct call), kept as a
second count that can never add a call twice. **11 of 12 died, 1 equivalent**, the canary first.
The aimed tests: 54 test files reading the incident's spend, the cap or the investigation
(`fixit.incident`, `cap_state`, `cost_so_far`, `calls_of`, `fixit_troubleshoot`, `heal_notice`):
**1653 passed, 15 failed, 7 skipped**, the 15 failing the same on the parent b2aac483.

## 2026-11-18: a cap's refusal says how it clears and where it is changed (the audit's half 1 row 11), by hand

**The change.** In the gateway's spending-limit judge (`gateway.ask`'s `judge`), each cap the
refusal names carries how it clears: the installation's day cap and a background feature's day
or month cap say "it stops until the day (month) ends or an admin raises the cap in
Settings › AI" before "nothing was sent". Only the refusal's words change: which call is
refused, its hold and what is sent are as before.

**The method.** As above: each mutant in a throwaway worktree (`scripts/nmas-control`), then
tests/test_ai_background.py, test_ai_gateway_ask.py and test_ai_reservations.py, confined.

| # | Mutant | Result |
|---|---|---|
| 0 | the canary: the clears clause never joined (`+ ""`) | **died**: 7 failed |
| 1 | the installation's words cut to "it stops" | **died**: 4 failed |
| 2 | a feature's month cap said as the day's | **died**: 1 failed (the month's test) |
| 3 | "nothing was sent" dropped | **died**: 6 failed |

**4 of 4 died**, the canary first. The aimed tests (test_ai_background, test_ai_gateway_ask,
test_ai_reservations, test_ai_gateway, test_ai_day_cap, test_ai_provider_limit,
test_fixit_troubleshoot, test_ai_presses, test_settings_ai_v2, test_attention_badge): **404
passed, 6 skipped**.

## 2026-11-24: the reads engine's keyed placeholder (C3886), by hand, on 3f9c6b0d

**The change.** Masking (`modules/redact.py`): `redact_text(..., keyed=True)` draws each
placeholder as `<redacted:<label>:<fp>>`, `fp` eight hex characters of an HMAC-SHA256 of the
value without its surrounding spaces, keyed by an HMAC of the application key under a fixed
purpose (`fingerprint`, `_fingerprint_key`; read only: no key file, a random key for the
process, none created). Only a reads-engine run asked `keyed` uses it (`reads.run` →
`_answer` → `discovery.masked`), and only the heal confirm's save check asks; every other
run's and every other caller's placeholder is unchanged. The value is never drawn. Its
device-write review (review-devicewrite-2026-11-24-c3886.md) moved it from every engine answer
to the save check's run alone (MEDIUM 2, LOW 1, LOW 2), from four characters to eight (LOW 3),
and trims the value (LOW 4); this check is of that final code.

**The method.** As above: each mutant applied in a throwaway worktree (`scripts/nmas-control`),
then tests/test_redact_fingerprint.py, tests/test_heal_saved_read.py and
tests/test_reads_engine.py.

| # | Mutant | Result |
|---|---|---|
| 0 | the canary: `keyed` ignored (the plain placeholder always) | **died**: 7 failed |
| 1 | the fingerprint unkeyed (a fixed HMAC key) | **died**: 1 failed |
| 2 | the fingerprint of the label, not the value | **died**: 4 failed |
| 3 | the positional pass unkeyed | **died**: 5 failed |
| 4 | the known-value pass unkeyed | **died**: 1 failed |
| 5 | the value drawn as the fingerprint | **died**: 7 failed |
| 6 | a diff's marked line masked unkeyed | **died**: 1 failed (after its test was aimed at a line only that pass masks; it survived the first round) |
| 7 | seven hex characters, not eight | **died**: 6 failed |
| 8 | the value not trimmed | **died**: 1 failed (after its test was aimed at a server key, whose capture runs to the line's end; it survived the first round) |
| 9 | the engine's answer masked unkeyed | **died**: 1 failed |
| 10 | every engine run keyed | **died**: 2 failed |
| 11 | the run's `keyed` not passed to its answers | **died**: 1 failed |
| 12 | the save check's run not asked keyed | **died**: 1 failed |
| 13 | `discovery.masked` ignores `keyed` | **died**: 4 failed |

**14 of 14 died**, the canary first. The engine-adjacent tests (every reads, show-command,
masking, heal and discovery file, test_ovs_reads, the register): **3,462 passed**, the save
check's tests and test_reads_engine's keyed test among them.
## 2026-11-24: the toolbar assistant's stage 2 (the week plan's Stage 4), by hand

What changed: the toolbar assistant (`modules/ai/assistant.py`, `assistant_context.py`,
`assistant_threads.py`, `routes/assistant_v2.py`) sends the model new data: what the page is
looking at (`looking_at`: the screen, network, device, devices and incident by name), the
answers of the read-only device reads it asks for of the device in view (`read_loop.run`, under
the device state class), and the person's typed question; it keeps each exchange in the person's
thread on the host, and hands a change request to the gated flows with its words.

The danger the hand check guards: a secret a person pastes, or a read's answer holds, leaving
the host unmasked; the page's path or query (which may carry words a person typed) sent as
context; a read of a device not in view, or with its egress class off; a thread readable by
others, named by the person's identity, kept for no verified person, or holding a read's answer
or an unmasked answer; a hand-off's words unmasked in the address the browser opens.

**The method:** `~/mercury-runs/handcheck-assistant/mutate.py` (each mutant exact replacements,
refused unless each old text occurs once) in a throwaway worktree per mutant
(`scripts/nmas-control`), then tests/test_ai_assistant_stage2.py, test_ai_assistant.py,
test_provider_redaction.py, test_ai_requests_carry_no_address.py, test_ai_read_loop.py and
test_secret_file_modes.py with `-x`, CI's interpreter, unconfined (the loop session has no
network namespace; the test process still refuses non-loopback connects). **Run 1** 2026-11-24
01:46 to 01:53 UTC: the canary and 12 mutants died, 7 survived (3, 8, 9, 11, 13, 17, 19). Seven
tests were written for them (`TestWhatLeavesAndWhatIsKeptIsMasked`; two first failed on their
own premise and were corrected: a secret's line is masked by its position at a line's start,
and the route keeps the thread under the request's actor). **Run 2** 03:05 to 03:08 UTC, the
seven survivors again: each died. Baseline after the new tests: **209 passed**.

| mutant | result | killed by |
|---|---|---|
| 0 canary: the gateway's egress mask, the typed mask and the read answers' mask all removed | died (run 1) | `test_a_pasted_secret_is_masked_before_it_leaves_and_said` |
| 1 the question sent under another part's name | died (run 1) | the same |
| 2 what the typed mask removed not said back | died (run 1) | the same |
| 3 `looking_at` sends the page's path and query | died (run 2) | `test_looking_at_sends_the_page_s_names_never_its_path_or_query` |
| 4 the egress class check skipped | died (run 1) | `test_with_the_class_off_the_one_pass_is_plain_and_nothing_is_read` |
| 5 a device not in view in the read scope | died (run 1) | `test_a_device_read_runs_through_mercury_s_tools_and_is_answered_on` |
| 6 the caller's `reads_off` ignored | died (run 1) | `test_with_no_device_in_view_nothing_is_read` |
| 7 the reads under another egress class | died (run 1) | the class-off test |
| 8 the hand-off's words unmasked | died (run 2) | `test_a_hand_off_s_words_are_masked_in_its_address_and_on_the_page` |
| 9 the question drawn back unmasked | died (run 2) | `test_the_question_drawn_back_is_masked` |
| 10 the thread keeps the question as typed | died (run 1) | `test_kept_owner_only_named_by_a_digest_masked_and_the_newest_20` |
| 11 the thread keeps the answer without masking it again | died (run 2) | `test_the_answer_kept_is_masked_again_in_an_owner_only_folder` |
| 12 the thread's file left 0644 | died (run 1) | the kept-owner-only test |
| 13 the thread's folder made 0755 | died (run 2) | the answer-kept test |
| 14 the thread's file named by the identity in clear | died (run 1) | the kept-owner-only test |
| 15 a thread kept for no verified person | died (run 1) | `test_no_verified_person_keeps_nothing` |
| 16 a thread read for no verified person | died (run 1) | the same |
| 17 a read's answer kept in the thread | died (run 2) | `test_a_read_s_answer_is_never_kept_in_the_thread` |
| 18 the resolver takes a path on another host | died (run 1) | `test_the_path_is_resolved_by_the_url_map[another-host]` |
| 19 the resolver takes a device name of any shape | died (run 2) | `test_a_device_name_not_of_a_device_s_shape_names_nothing` |

**The result: the canary and 19 mutants, all died by run 2, none equivalent.** Not mutated: the
gateway's egress mask itself and `redact` (unchanged but for the canary), `readonly_commands`
and the read scope's allowlist (unchanged; the assistant reaches them only through
`router_reads.scope_for`).

## 2026-11-24: the AI gateway's refusal amounts through `money.usd` (C3464), by hand

**The change.** Words only. Every amount a person reads in the gateway's refusals and records'
details (`modules/ai/gateway.py`: a call over a cap, the thinking budget a cap leaves, a budget
that ran out mid-answer, a call that raised after its reservation, a partial answer, a batch over
the evaluation's stop or the day cap, a batch's worst case counted), and in
`modules/ai/background.py` (a feature over its cap, a feature's cap over the installation's),
`modules/ai/reservations.py` (a late row's detail) and `modules/ai/controls.py` (the control's day
cap), is written by `money.exact_usd` ("$5,000.00", "$1.50", "$0.1251") where it was `${x:.4f}`
("$5000.0000"). No comparison, cap, reservation or decision moved: each refusal is decided as
before, and only its words changed.

**The method.** One throwaway worktree (`scripts/nmas-control`, snapshot fb86a7f5b8) running
`~/mercury-runs/c3464_hand_check.py` (its log beside it, `c3464_hand_check.log`): the baseline,
then each mutant applied alone (its text present exactly once), every `tests/test_ai_*.py` file,
tests/test_money.py, tests/test_fixit_catch_up.py and tests/test_settings_ai_v2.py run with `-x`
at four workers, the file restored and compared byte for byte. 23:00 to 23:28 UTC.

| # | Mutant | Result |
|---|---|---|
| 0 | the canary: `money.exact_usd` raises | **died**: `test_ai_day_cap.py::test_80_and_5000_save` |
| 1 | `exact_usd` not exact (`usd(value)`) | **died**: `test_ai_explain.py::test_explain_is_an_ai_control_and_the_pack_stays_drawn` |
| 2 | a call's cap refusal names its spend as its cap | **died**: `test_ai_gateway_ask.py::test_with_no_day_cap_a_call_is_sent_whatever_today_s_spend` |
| 3 | its room left floored at 1.0, not 0.0 | **died**: `test_ai_background.py::test_the_features_day_cap_stops_it_naming_both_operands` |
| 4 | its typical answer's cost `typ + rate` | **died**: `test_ai_gateway_ask.py::test_the_day_cap_is_refused_with_its_three_operands` |
| 5 | its need said as the prompt's cost | **died**: `test_ai_background.py::test_the_features_caps_count_on_the_calls_own_day_and_record_its_worst_case` |
| 6 | the thinking budget's cap words name the room as the cap | survived: words only |
| 7 | a budget run out mid-answer says its running cost $0.00 | survived: words only |
| 8 | a call that raised says it was held at $0.00 | survived: words only |
| 9 | a partial answer says $0.00 recorded | survived: words only |
| 10 | a batch over its stop names its count as its worst case | **died**: `test_ai_batch.py::test_a_batch_over_the_evaluations_stop_is_refused_naming_both` |
| 11 | a batch over its stop names its worst case as the stop | **died**: the same |
| 12 | a batch over the day cap names in-flight as today's spend | **died**: `test_ai_batch.py::test_the_day_cap_counts_todays_spend_and_whats_in_flight` |
| 13 | a batch over the day cap names its worst case as the cap | survived: equivalent under the test's amounts (its worst case and 0.9 of it both round to "$0.0003") |
| 14 | a batch's unknown result says its worst case $0.00 | survived: words only |
| 15 | a batch that raised says its worst case $0.00 | survived: words only |
| 16 | a feature over its cap names held as spent | survived: words only |
| 17 | a feature over its cap says this call's $0.00 | survived: words only |
| 18 | a feature's day cap said as the installation's | **died**: `test_ai_background.py::test_caps_must_be_positive_and_within_the_installations_day_cap[...]` |
| 19 | a late row's detail says its cost $0.00 | survived: words only |
| 20 | the control's day cap says today's spend $0.00 | **died**: `test_ai_controls.py::test_the_day_cap_counts_today_s_spend_and_names_both_operands` |
| 21 | the control's day cap named as the per-call cap | **died**: `test_ai_day_cap.py::test_with_no_cap_an_ai_control_is_ready_whatever_today_s_spend` |

**The result: the canary and 11 of 21 mutants died; 10 survived, none a verdict.** Each survivor
changes only an amount in a sentence a person reads after the decision is made (the refusal, or
a record's detail), which no test asserts; the decisions themselves are unchanged and their tests
pass. They are registered, not worked (the mutation rule: only a verdict survivor is chased):
C4249, the tests that would assert those sentences' amounts.

## 2026-11-24: a heal to intent's automatic success told off the host (C2443), by hand

**The change.** Data off the host: `modules/heal_notice.py` tells a heal to intent's own act
(its kind a fix kind, no action family) as the "heal" family of the action ends: its success,
when automatic (its decision's outcome `heal`), is told as an action's is, under "every
automatic heal" (`actions_due`, `ACTION_EVENTS["heal"]`, `ACTION_DONE["heal"]`), What to do
"nothing" (`action_todo`); its other ends are not told here, since they stand on its incident,
whose can't-fix the can't-fix runner tells. The message is the action ends' own
(`action_facts`): the decision's program withheld from its words and from every step's, as
before.

**The method.** Each mutant applied alone in a throwaway worktree (`scripts/nmas-control`, one
per run, the script `c2443_hand.sh` in the session's scratch folder), its text checked present,
then tests/test_heal_action_records.py's notices (`-k 'heal_to_intent or each_end_is_told or
persons_approved'`, 8 tests) run.

| # | Mutant | Result |
|---|---|---|
| canary | the decision's words sent without `EP.withhold` | **died**: `test_an_automatic_heal_to_intent_that_healed_is_told_and_its_other_ends_are_not` (its configuration line in the message) |
| 1 | a heal act given no family in `actions_due` | **died**: the same (a heal act is no action end) |
| 2 | a heal's success named otherwise (`ACTION_DONE["heal"]`) | **died**: the same (nothing told) |
| 3 | `action_todo` giving a heal no family | **died**: the same (What to do not "nothing") |
| 4 | a heal's rolled-back end told as a can't-fix (`ACTION_EVENTS["heal"]`) | **died**: the same (told twice over: here and as its incident's can't-fix) |

**The result: the canary and every mutant died.** A first build kept a filter in `actions_due`
skipping a heal's other ends; its mutant survived, equivalent to the empty map, so the filter
was taken out and the map is the one place that says which ends are told.

**Then, the same evening: a proposal told (C2443's next part).** `heal_notice._proposals_due`
tells each proposal that waits for a person (`decisions.proposals`: not taken), recorded within
`NEW_WITHIN_S`, once, as the `proposal` event, its claim its own key (`proposal_key`, so the act
a person's approval starts is told on its own end), What to do the one sentence its Needs
attention row's action draws (`action_todo`'s `propose`, which `attention._heal_proposal_rows`
now calls), its lines withheld by `action_facts`. Run by `c2443_hand2.sh` (scratch), the
notices' tests `-k 'proposal or heal_to_intent or each_end_is_told'` (14 tests):

| # | Mutant | Result |
|---|---|---|
| canary | the decision's words sent without `EP.withhold` | **died**: `test_a_proposal_waiting_for_a_person_is_told_once_and_not_once_taken` and the heal's |
| 1 | a proposal's claim keyed as its decision | **died**: `test_a_told_proposal_s_approved_act_is_told_on_its_own_end` (the act's end blocked) |
| 2 | a told proposal not skipped | **died**: told twice |
| 3 | the window dropped | **died**: a proposal of the past told |
| 4 | a security proposal given the plain words | **died**: `test_a_security_proposal_says_its_two_answers` |
| 5 | no proposal due at all | **died**: three tests |

**The result: the canary and every mutant died.**

## 2026-11-25: a part cannot close its frame (C3652), by hand

**The change.** `gateway._delimited`, which frames every part of every AI request (the data parts
in the message, the context blocks in the system text), writes each part's text through
`_unframed`: every opening or closing form of a frame's own tag (`<data`, `</data`, `<context`,
`</context`, any case, the tag name whole) has its `<` written `&lt;`, so no text can close its
part or open another. Before it, the assistant's v2 measurement (case 36, 0 of 10) saw the model
follow a part a question forged. Other angle brackets are sent as they are. Data off the host,
so the irreversible tier's. Run by `c3652_hand.sh` (scratch), each mutant alone in an
`nmas-control` worktree, tests/test_ai_gateway_parts.py (17 tests):

| # | Mutant | Result |
|---|---|---|
| canary | the text framed unescaped | **died**: both forged cases of `test_a_part_cannot_close_its_frame_or_open_another` |
| 1 | the case kept (no `re.IGNORECASE`) | **died**: the upper-case forged case |
| 2 | a closing tag left alone | **died**: both forged cases |
| 3 | context's tag left alone | **died**: both forged cases (the context block's tag) |
| 4 | no word boundary after the tag name | **died**: `test_text_with_no_frame_tag_is_sent_as_it_is` (`<database>`, `<datum>` escaped) |
| 5 | the bracket kept (`<` for `&lt;`) | **died**: both forged cases |

**The result: the canary and every mutant died.**

## 2026-11-25: a cap-sized thinking call leaves room for one start (C3898), by hand

**The change.** The gateway's spend sizing (the AI cost rules). A thinking call whose
max_tokens its tightest cap decides (`judge` in `_capped_send`) used to hold that cap's whole
remaining, so the next start was refused although both calls' typical costs fit. It now asks
`cap_sized_tokens`: the remaining less `start_room()`, the largest MEASURED typical cost per
call among the AI tasks (an unmeasured task's worst case is left out). That room is left only
when what stays still pays this call's own typical answer; otherwise the call holds the whole
remaining, as before. The sizing's words say "less $X left for another start". The room is
read once per call, outside the reservations' lock. Run by `c3898_hand.sh` (scratch, mutants
1 to 4 on tests/test_ai_gateway_parts.py) and one control by hand (mutant 5 on
tests/test_ai_truncated_answers.py with the parts tests):

| # | Mutant | Result |
|---|---|---|
| canary | no room is ever left | **died**: `test_the_room_is_left_when_this_call_still_fits_its_typical` |
| 1 | the room not subtracted | **died**: two of `TestLeaveRoomForOneStart` |
| 2 | the room kept even when it starves this call | **died**: `test_the_whole_remaining_when_the_room_would_starve_this_call` |
| 3 | an unmeasured worst case counted in the room | **died**: `test_the_room_is_the_largest_measured_typical_cost` |
| 4 | the smallest typical cost, not the largest | **died**: the same |
| 5 | the judge handing no room (0.0) | **died**: `test_a_retry_sized_by_its_cap_leaves_room_for_one_start` |

**The result: the canary and every mutant died.**

## 2026-11-25: an investigation reads the devices one hop away (C3685), by hand

**The change.** What leaves the host: an AI investigation's read scope (`fixit_reads.scope_for`),
from the incident's device alone to it and each managed device one hop from it in the
network's model (`neighbours_of`: `network_model._walk` one hop, managed nodes by name; an
unreadable model, the device alone). The operator decided it, 2026-11-14: "any command on the
Show commands allowlist, on devices in the incident's scope". Each device is still held by the
device check, the allowlist, the arguments against golden and intent, and the egress classes.
Run by `c3685_hand.sh` (scratch), tests/test_fixit_reads.py `-k TestTheScopeReachesOneHop` (3
tests):

| # | Mutant | Result |
|---|---|---|
| canary | the scope the device alone | **died**: `test_the_scope_is_built_for_the_device_and_its_neighbours` |
| 1 | two hops walked | **equivalent**: only hop-1 devices are kept, so walking two hops changes nothing that leaves the host |
| 2 | every hop the walk reached kept (two walked) | **died**: two tests (far1, two hops away, in the scope) |

**The result: the canary and every non-equivalent mutant died; mutant 1 is equivalent, its
reason above.**

## 2026-11-25: a lost stream's route read toward its collector (C3892), by hand

**The change.** What leaves the host: a lost-telemetry investigation's standard reads, run
before its first pass, gain the device's route toward each distinct receiver its subscriptions
name in committed intent (`fixit_troubleshoot.route_reads`, from `pregather_for`): `ip route
<address>` for IPv4, `ipv6 route <address>` for IPv6, `vrf <name>` when intent names one; each
held by the investigation's own read check, its answer sent to the model as every read's is.
The operator's option 1, 2026-11-16. Run by `c3892_hand.sh` (scratch),
tests/test_fixit_reads.py `-k TestTheRouteTowardTheCollector` (3 tests):

| # | Mutant | Result |
|---|---|---|
| canary | no route read for a lost stream | **died**: `test_a_lost_stream_s_standard_reads_carry_it` |
| 1 | an IPv6 receiver read as `ip route` | **died**: two tests (its words, and the check: refused) |
| 2 | the VRF dropped | **died**: `test_one_read_per_receiver_by_its_family_and_vrf` |
| 3 | a receiver read once per subscription | **died**: the same |

**The result: the canary and every mutant died.**

## 2026-11-25: the startup check's record masked at rest (C2826), by hand

**The change.** What stores secret values: the hourly startup check's record
(`data/startup_check.json`, `startup_check.run_check`) writes each device's detail through
`redact.redact_text` before it is kept. A detail names each username line's form
(`onboard._credential_form`, since f94c41e9), but an exception's words can carry the device's
own output, a username line and its one-way hash among them. Measured on the host first
(counts and forms only, ~05:53 UTC): the record's 12 devices hold no username line now, each
"could not ask: NetmikoTimeoutException" (C4255). One control by hand, tests/test_c53_device_stage.py:

| # | Mutant | Result |
|---|---|---|
| canary | the detail stored as the check said it | **died**: `test_no_credential_value_is_kept_at_rest_whatever_said_it` |

**The result: the canary died.** No other mutant is meaningful: the change is one call on one
field.

## 2026-11-25: an email names an unset setting as Settings draws it (C3502), by hand

**The change.** Words only, in what leaves the host: an email whose link has no installation
address said "(… is not set: notify_link_base)", a settings key; it now says "(the address
Mercury is reached by is not set: Settings > Installation > Notifications, Email relay,
"Mercury's address, for links")", plain ASCII as the rest of the email (`notify.message.link_url`).
Whether the setting is set on the host was not measured: the config-read hook refuses a probe
naming the settings file. One control by hand, tests/test_notify.py `-k no_link_base`:

| # | Mutant | Result |
|---|---|---|
| canary | the key in the words again | **died**: `test_with_no_link_base_the_link_is_the_path_and_says_so` |

**The result: the canary died.**

## 2026-11-25: the fact sheet's egress read in the bytes sent (C2164), by hand

**The change.** A test only: a secret planted in a pack's reload log line, which the fact sheet
quotes, is read for in the bytes Explain sends (`world.sent`), not by calling the mask
(tests/test_explain_fact_sheet.py `test_a_secret_in_a_pack_s_log_line_leaves_in_no_byte_sent`).
Two controls by hand, each in an `nmas-control` worktree:

| # | Mutant | Result |
|---|---|---|
| 1 | the sheet's own mask removed (`fact_sheet.sheet` returns its lines unmasked) | **lived, as it should**: the gateway's egress mask (`redact.egress_payload`) still masks every byte sent; the sheet's own mask keeps its own test (`test_every_line_is_labelled_and_the_sheet_is_masked`) |
| 2 | the sheet's mask and the gateway's egress mask both removed | **died**: the planted key in the bytes sent |

**The result: the bytes sent are masked by two layers, each held by its own test.**

## 2026-11-25: the other platforms' local-account credential lines masked by position (C2528), by hand

**The change.** Masking, in `modules/redact.py`'s positional rules: Arista EOS's `username <u>
[privilege N] [role <r>] secret [0|5|sha512] <hash>` and `enable secret sha512 <hash>` (the IOS
rule read no `role` option and no named hash type, so the line passed whole), and two new rules
under the same `user_password` label: Aruba AOS-CX's `user <u> group <g> password ciphertext
<blob>` and HPE ProCurve's `password {manager|operator} [user-name <u>] {sha1|plaintext}
"<hash>"`. The existing IOS shapes are unchanged (tests/test_redact_ios_shapes.py, the parsers
and the round trip: 1,639 passed). Four controls by hand, each alone in one `nmas-control`
worktree, tests/test_redact_ios_shapes.py `-k another_platform`:

| # | Mutant | Result |
|---|---|---|
| canary | EOS's `role` option dropped from `user_password` | **died**: both EOS `username` lines |
| 1 | the named hash types dropped (`_HASH_TYPE` digits only) | **died**: both `username` lines and `enable secret sha512` |
| 2 | AOS-CX's `password ciphertext` rule matching nothing | **died**: the `user … password ciphertext` line |
| 3 | ProCurve's `password manager` rule matching nothing | **died**: both `password manager` and `password operator` |

**The result: the canary and every mutant died.**

## 2026-11-25: Gate 2's limits guard held by a test again (C3977), by hand

**The change.** A test only: `background.turn_on`'s limits check (the network's acknowledged
spending limits, read by the caller and checked under the settings lock in the same hold as
the write) had no test reaching it since the control strip's switch stopped calling the
catch-up line. tests/test_ai_background.py
`test_limits_that_changed_since_they_were_read_are_refused_naming_both` now calls it with
limits the record does not hold. One control by hand, in an `nmas-control` worktree:

| # | Mutant | Result |
|---|---|---|
| canary | the limits check switched off (`if limits is not None:` made `if False:`) | **died**: `DID NOT RAISE Refused` |

**The result: the canary died.**

## 2026-11-25: the per-incident cap's refusals name the next call's cost (C3977), by hand

**The change.** Words only, in the AI cost tier: `fixit.policy.cap_state`'s two error
refusals said "the next attempt's worst case", though every caller passes the least one call
costs (`fixit_troubleshoot.start_usd`, the operator, 2026-11-16: "no worst case"), which its
over-cap refusal already named; both now say "the $X the next attempt's least call costs", and
the module's and the settings schema's comments say the same. What is compared and refused is
unchanged. One control by hand, tests/test_fixit_cap.py in an `nmas-control` worktree:

| # | Mutant | Result |
|---|---|---|
| canary | one refusal's old "worst case" words put back | **died**: 6 tests (the stored-cap refusals) |

**The result: the canary died.**

## 2026-11-28: a person's choice of model for the assistant (the model selector), by hand

**The change.** The egress path's request builder (`gateway.request_body`) takes *model*, a
person's choice for the call: refused as ``model_choice`` unless the task offers that model
(`profiles.CHOOSABLE`, the assistant alone) and the call is a person's
(`profiles.choice_refusal`), else the pin with that model in its place and, where the model
cannot turn thinking off, adaptive thinking (`profiles.chosen_pin`); `_prepared` records and
counts, caps and prices the call as the model sent (`row["model"] = built["model"]`); `ask`
passes the choice to its gates and to its one retry. The mask, the body's build and the send
are unchanged. Aimed tests: tests/test_assistant_model_choice.py, tests/test_ai_gateway_ask.py,
tests/test_ai_gateway.py (133, all passing on the change), `-x`, in an `nmas-control` worktree of
the uncommitted change (snapshot b99ae75b9c); the file restored byte for byte after each.

| # | Mutant | Result |
|---|---|---|
| canary | the choice branch raises | **died**: `test_a_question_sent_on_a_model_is_answered_on_it_and_the_panel_keeps_it` |
| M1 | `if model is not None:` made `if model is None:` | **died**: `test_a_chosen_model_is_the_model_sent_recorded_and_priced` |
| M2 | `if why:` made `if not why:` | **died**: the same |
| M3 | `pin = profiles.chosen_pin(...)` dropped | **died**: the same |
| M4 | the person check made `True` | **died**: `test_the_gateway_refuses_a_choice_the_task_or_the_trigger_does_not_allow[...background...]` |
| M5 | `_prepared` keeps the pin's model | **died**: `test_a_chosen_model_is_the_model_sent_recorded_and_priced` (priced at the pin's rates) |
| M6 | `ask` passes no choice to `_prepared` | **died**: `test_a_question_sent_on_a_model_is_answered_on_it_and_the_panel_keeps_it` |
| M7 | the retry drops the choice | **died**: `test_a_call_asked_once_more_after_a_mid_answer_error_keeps_the_chosen_model` |
| M8 | `_prepared` passes no choice to `request_body` | **died**: `test_a_chosen_model_is_the_model_sent_recorded_and_priced` |
| M9 | the row does not say it was chosen | **died**: the same |

**The result: the canary and all nine mutants died.**

**The independent review's fixes, and their round** (the same day). The review found that `ask`
overwrote the caller's *model* with the model sent, so its one retry passed the pin's own model
as a choice and was refused for every task that offers none (HIGH; tests/test_ai_truncated_answers.py
failed on it), and that a chosen thinking model (Opus) was sized by the pin's measured bound
(MEDIUM). Fixed: `ask` keeps the caller's choice apart (`chosen`); `request_body` records a choice
only when it is not the pin's own; `_capped_send` applies no measured bound to a chosen model.
Aimed tests: tests/test_assistant_model_choice.py, tests/test_ai_truncated_answers.py,
tests/test_ai_gateway_ask.py (78, all passing), `-x`, an `nmas-control` worktree (snapshot
9d039b352b), the file restored byte for byte.

| # | Mutant | Result |
|---|---|---|
| M10 | the retry passes the model sent | **died**: `test_ai_truncated_answers.py::test_a_metrics_answer_stopped_at_max_tokens_fills_nothing[complete-and-valid]` |
| M11 | the pin's own model recorded as a choice (`if True:`) | **died**: `test_choosing_the_pins_own_model_sends_what_no_choice_sends` |
| M12 | a chosen model sized by the pin's measured bound | **died**: `test_opus_thinking_is_sized_by_its_own_maximum_never_the_pins_measured_bound` |
| M13 | `ask` drops the choice (`chosen = None`) | **died**: `test_a_chosen_model_is_the_model_sent_recorded_and_priced` |

**The result: all four died.**

## 2026-11-28: Keep device's secret handling (`nsot/keep.py`), on the change's tree

**What is in the tier.** Keep device (docs/RESTORE_OR_KEEP_DESIGN.md item 3) parses a device's
committed golden, which holds its secret values, and merges it into committed intent. Seven
functions read or judge a secret value:
- `keep.secrets_held` compares each parsed value with the value Mercury holds for the
  reference committed intent names in its place (`hostvars.stored_value`, `hmac.compare_digest`);
- `keep.values_in_clear` refuses a kept document holding any value the capture holds in a
  secret position (C2075's shapes, the independent review's H1);
- `keep.lines_in_clear` runs the configuration check's per-line test over the kept document;
- `keep.shared_references` refuses a parse that reads one reference in two places (two
  communities of one access, the review's H2);
- `keep._placed` names each secret reference's position, which both of the last two rely on;
- `config_check.secret_values` and `config_check.line_secrets` are the configuration check's
  per-line test, taken out of `_check_secrets` unchanged so that Keep reuses it.

**The method.** As 2026-10-25's, one function at a time, each in its own `scripts/nmas-control`
worktree of the working state (the change is not yet committed; HEAD 9b67e809f). The harness
(`hand_check.py`, scratch tooling) runs these steps:
1. The baseline: the aimed tests on the file as it stands.
2. The canary: the function's body after its docstring replaced by a `raise`.
3. Every mutant mutmut 3.8.0 generates for the function (`write_all_mutants_to_file`, with a
   `setup.cfg` naming the file, as scripts/nmas-mutation writes it), put in the function's
   place one at a time. The aimed tests run with `-x` in CI's interpreter (Python 3.12.3),
   confined by `scripts/nmas-test`. A mutant is killed when the run fails, and the first
   failing test is named.
4. The file restored from its copy and compared byte for byte.

The aimed tests are tests/test_keep_device.py for the five `keep` functions, and
tests/test_config_check.py with tests/test_keep_device.py for the two `config_check`
functions.

**Rounds.**
- Round 1 ran on the first build. The independent review then found it NOT SAFE (H1 to H3,
  M1 to M4, L1 to L3); round 1 was stopped, and its record is not kept.
- Round 2 ran on the fixed code. Its survivors that were real gaps got tests:
  - `secrets_held`: the stored value was read for another device
    (`test_the_value_compared_is_this_devices_on_this_network`);
  - `values_in_clear`: a value inside a longer word (`test_a_value_is_found_only_as_a_whole_token`);
  - `lines_in_clear`: the line's number and its labels
    (`test_each_line_found_is_named_by_its_number_and_labels`);
  - `_placed`: the read-only account's user, the enable secret, a read and a write community in
    either order, the first of two committed communities, an unmodelled line's reference, a
    reference named only in `secret_refs`, and entries with no reference
    (`TestEachSecretPosition`);
  - `secret_values`: a placeholder in a secret position
    (`test_a_placeholder_in_a_secret_position_is_no_value`).
- Round 3 repeated the run for the functions whose code or tests moved after round 2:
  `values_in_clear`, `shared_references` (rewritten as a count), `_placed` (`renames` no
  longer defaults a parsed reference no position names) and `secret_values`. The other three
  are round 2's, their code unchanged since.

**The result.** Every canary was killed, and every baseline passed. Each file was restored
byte for byte, and each worktree was removed. A mutant that survived is equivalent; each one's
reason is with the operator for judgement, and none is listed in tests/mutation_equivalent.py.

| function | mutants | killed | survived | canary | baseline | file restored |
|---|---|---|---|---|---|---|
| `modules.nsot.keep.secrets_held` | 52 | 50 | 2 | killed | passed | identical |
| `modules.nsot.keep.values_in_clear` | 20 | 19 | 1 | killed | passed | identical |
| `modules.nsot.keep.lines_in_clear` | 17 | 16 | 1 | killed | passed | identical |
| `modules.nsot.keep.shared_references` | 6 | 6 | 0 | killed | passed | identical |
| `modules.nsot.keep._placed` | 83 | 71 | 12 | killed | passed | identical |
| `modules.nsot.config_check.secret_values` | 29 | 26 | 3 | killed | passed | identical |
| `modules.nsot.config_check.line_secrets` | 12 | 10 | 2 | killed | passed | identical |
| **all seven** | **219** | **198** | **21** | | | |

### `modules.nsot.keep.secrets_held`

- Baseline: the tests passed on the file as it stands (17.7 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]`.
- Mutants: 52, killed 50, survived 2.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- out = []`<br>`+ out = None` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |
| 2 | `- for parsed_ref in sorted(secrets or {}):`<br>`+ for parsed_ref in sorted(None):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 3 | `- for parsed_ref in sorted(secrets or {}):`<br>`+ for parsed_ref in sorted(secrets and {}):` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |
| 4 | `- ref = (names or {}).get(parsed_ref)`<br>`+ ref = None` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 5 | `- ref = (names or {}).get(parsed_ref)`<br>`+ ref = (names or {}).get(None)` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 6 | `- ref = (names or {}).get(parsed_ref)`<br>`+ ref = (names and {}).get(parsed_ref)` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 7 | `- if not ref:`<br>`+ if ref:` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 8 | `- out.append({"ref": parsed_ref, "why": "new"})`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_secret_new_to_intent_is_refused_as_new` |
| 9 | `- out.append({"ref": parsed_ref, "why": "new"})`<br>`+ out.append({"XXrefXX": parsed_ref, "why": "new"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_secret_new_to_intent_is_refused_as_new` |
| 10 | `- out.append({"ref": parsed_ref, "why": "new"})`<br>`+ out.append({"REF": parsed_ref, "why": "new"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_secret_new_to_intent_is_refused_as_new` |
| 11 | `- out.append({"ref": parsed_ref, "why": "new"})`<br>`+ out.append({"ref": parsed_ref, "XXwhyXX": "new"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_secret_new_to_intent_is_refused_as_new` |
| 12 | `- out.append({"ref": parsed_ref, "why": "new"})`<br>`+ out.append({"ref": parsed_ref, "WHY": "new"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_secret_new_to_intent_is_refused_as_new` |
| 13 | `- out.append({"ref": parsed_ref, "why": "new"})`<br>`+ out.append({"ref": parsed_ref, "why": "XXnewXX"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_secret_new_to_intent_is_refused_as_new` |
| 14 | `- out.append({"ref": parsed_ref, "why": "new"})`<br>`+ out.append({"ref": parsed_ref, "why": "NEW"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_secret_new_to_intent_is_refused_as_new` |
| 15 | `- continue`<br>`+ break` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_only_names_leave_the_comparison` |
| 16 | `- held = hostvars.stored_value(list_name, hostname, ref) or ""`<br>`+ held = None` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 17 | `- held = hostvars.stored_value(list_name, hostname, ref) or ""`<br>`+ held = hostvars.stored_value(list_name, hostname, ref) and ""` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 18 | `- held = hostvars.stored_value(list_name, hostname, ref) or ""`<br>`+ held = hostvars.stored_value(None, hostname, ref) or ""` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 19 | `- held = hostvars.stored_value(list_name, hostname, ref) or ""`<br>`+ held = hostvars.stored_value(list_name, None, ref) or ""` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_value_compared_is_this_devices_on_this_network` |
| 20 | `- held = hostvars.stored_value(list_name, hostname, ref) or ""`<br>`+ held = hostvars.stored_value(list_name, hostname, None) or ""` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 21 | `- held = hostvars.stored_value(list_name, hostname, ref) or ""`<br>`+ held = hostvars.stored_value(hostname, ref) or ""` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 22 | `- held = hostvars.stored_value(list_name, hostname, ref) or ""`<br>`+ held = hostvars.stored_value(list_name, ref) or ""` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 23 | `- held = hostvars.stored_value(list_name, hostname, ref) or ""`<br>`+ held = hostvars.stored_value(list_name, hostname, ) or ""` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 24 | `- held = hostvars.stored_value(list_name, hostname, ref) or ""`<br>`+ held = hostvars.stored_value(list_name, hostname, ref) or "XXXX"` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_reference_with_no_stored_value_is_refused` |
| 25 | `- value = secrets[parsed_ref]`<br>`+ value = None` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 26 | `- if not held:`<br>`+ if held:` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 27 | `- out.append({"ref": ref, "why": "no stored value"})`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_reference_with_no_stored_value_is_refused` |
| 28 | `- out.append({"ref": ref, "why": "no stored value"})`<br>`+ out.append({"XXrefXX": ref, "why": "no stored value"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_reference_with_no_stored_value_is_refused` |
| 29 | `- out.append({"ref": ref, "why": "no stored value"})`<br>`+ out.append({"REF": ref, "why": "no stored value"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_reference_with_no_stored_value_is_refused` |
| 30 | `- out.append({"ref": ref, "why": "no stored value"})`<br>`+ out.append({"ref": ref, "XXwhyXX": "no stored value"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_reference_with_no_stored_value_is_refused` |
| 31 | `- out.append({"ref": ref, "why": "no stored value"})`<br>`+ out.append({"ref": ref, "WHY": "no stored value"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_reference_with_no_stored_value_is_refused` |
| 32 | `- out.append({"ref": ref, "why": "no stored value"})`<br>`+ out.append({"ref": ref, "why": "XXno stored valueXX"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_reference_with_no_stored_value_is_refused` |
| 33 | `- out.append({"ref": ref, "why": "no stored value"})`<br>`+ out.append({"ref": ref, "why": "NO STORED VALUE"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_reference_with_no_stored_value_is_refused` |
| 34 | `- elif not (isinstance(value, str)`<br>`+ elif (isinstance(value, str)` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 35 | `- elif not (isinstance(value, str)`<br>`- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ elif not (isinstance(value, str) or hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |
| 36 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(None, value.encode("utf-8"))):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 37 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(held.encode("utf-8"), None)):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 38 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(value.encode("utf-8"))):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 39 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(held.encode("utf-8"), )):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 40 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(held.encode(None), value.encode("utf-8"))):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 41 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(held.encode("XXutf-8XX"), value.encode("utf-8"))):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 42 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(held.encode("UTF-8"), value.encode("utf-8"))):` | survived |  |
| 43 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(held.encode("utf-8"), value.encode(None))):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 44 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(held.encode("utf-8"), value.encode("XXutf-8XX"))):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 45 | `- and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):`<br>`+ and hmac.compare_digest(held.encode("utf-8"), value.encode("UTF-8"))):` | survived |  |
| 46 | `- out.append({"ref": ref, "why": "differs"})`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |
| 47 | `- out.append({"ref": ref, "why": "differs"})`<br>`+ out.append({"XXrefXX": ref, "why": "differs"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |
| 48 | `- out.append({"ref": ref, "why": "differs"})`<br>`+ out.append({"REF": ref, "why": "differs"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |
| 49 | `- out.append({"ref": ref, "why": "differs"})`<br>`+ out.append({"ref": ref, "XXwhyXX": "differs"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |
| 50 | `- out.append({"ref": ref, "why": "differs"})`<br>`+ out.append({"ref": ref, "WHY": "differs"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |
| 51 | `- out.append({"ref": ref, "why": "differs"})`<br>`+ out.append({"ref": ref, "why": "XXdiffersXX"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |
| 52 | `- out.append({"ref": ref, "why": "differs"})`<br>`+ out.append({"ref": ref, "why": "DIFFERS"})` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_the_preview_is_refused_naming_the_reference` |

### `modules.nsot.keep.values_in_clear`

- Baseline: the tests passed on the file as it stands (19.0 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]`.
- Mutants: 20, killed 19, survived 1.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- out = []`<br>`+ out = None` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 2 | `- for line in (capture or "").splitlines():`<br>`+ for line in (capture and "").splitlines():` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 3 | `- for line in (capture or "").splitlines():`<br>`+ for line in (capture or "XXXX").splitlines():` | survived |  |
| 4 | `- for _label, value in secret_values(line):`<br>`+ for _label, value in secret_values(None):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 5 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(None, text):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 6 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 7 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(text):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 8 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", ):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 9 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) - r"(?![A-Za-z0-9])", text):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 10 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![A-Za-z0-9])" - re.escape(value) + r"(?![A-Za-z0-9])", text):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 11 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"XX(?<![A-Za-z0-9])XX" + re.escape(value) + r"(?![A-Za-z0-9])", text):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 12 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![a-za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 13 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![A-ZA-Z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 14 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![A-Za-z0-9])" + re.escape(None) + r"(?![A-Za-z0-9])", text):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 15 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"XX(?![A-Za-z0-9])XX", text):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 16 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![a-za-z0-9])", text):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 17 | `- if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text):`<br>`+ if re.search(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-ZA-Z0-9])", text):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 18 | `- out.append(redact.redact_positional(line.strip()))`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 19 | `- out.append(redact.redact_positional(line.strip()))`<br>`+ out.append(redact.redact_positional(None))` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 20 | `- break`<br>`+ return` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |

### `modules.nsot.keep.lines_in_clear`

- Baseline: the tests passed on the file as it stands (19.5 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person`.
- Mutants: 17, killed 16, survived 1.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- out = []`<br>`+ out = None` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 2 | `- for number, line in enumerate((text or "").splitlines(), 1):`<br>`+ for number, line in enumerate(None, 1):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 3 | `- for number, line in enumerate((text or "").splitlines(), 1):`<br>`+ for number, line in enumerate((text or "").splitlines(), None):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 4 | `- for number, line in enumerate((text or "").splitlines(), 1):`<br>`+ for number, line in enumerate(1):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 5 | `- for number, line in enumerate((text or "").splitlines(), 1):`<br>`+ for number, line in enumerate((text or "").splitlines(), ):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 6 | `- for number, line in enumerate((text or "").splitlines(), 1):`<br>`+ for number, line in enumerate((text and "").splitlines(), 1):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 7 | `- for number, line in enumerate((text or "").splitlines(), 1):`<br>`+ for number, line in enumerate((text or "XXXX").splitlines(), 1):` | survived |  |
| 8 | `- for number, line in enumerate((text or "").splitlines(), 1):`<br>`+ for number, line in enumerate((text or "").splitlines(), 2):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 9 | `- labels, hashed = line_secrets(line)`<br>`+ labels, hashed = None` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 10 | `- labels, hashed = line_secrets(line)`<br>`+ labels, hashed = line_secrets(None)` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 11 | `- if labels or hashed:`<br>`+ if labels and hashed:` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 12 | `- out.append(f"line {number} ({', '.join(labels) or 'a password hash'})")`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 13 | `- out.append(f"line {number} ({', '.join(labels) or 'a password hash'})")`<br>`+ out.append(f"line {number} ({', '.join(labels) and 'a password hash'})")` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 14 | `- out.append(f"line {number} ({', '.join(labels) or 'a password hash'})")`<br>`+ out.append(f"line {number} ({', '.join(None) or 'a password hash'})")` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 15 | `- out.append(f"line {number} ({', '.join(labels) or 'a password hash'})")`<br>`+ out.append(f"line {number} ({'XX, XX'.join(labels) or 'a password hash'})")` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 16 | `- out.append(f"line {number} ({', '.join(labels) or 'a password hash'})")`<br>`+ out.append(f"line {number} ({', '.join(labels) or 'XXa password hashXX'})")` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |
| 17 | `- out.append(f"line {number} ({', '.join(labels) or 'a password hash'})")`<br>`+ out.append(f"line {number} ({', '.join(labels) or 'A PASSWORD HASH'})")` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_each_line_found_is_named_by_its_number_and_labels` |

### `modules.nsot.keep.shared_references`

- Baseline: the tests passed on the file as it stands (19.3 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]`.
- Mutants: 6, killed 6, survived 0.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- places = Counter(ref for _pos, ref in _placed(parsed))`<br>`+ places = None` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 2 | `- places = Counter(ref for _pos, ref in _placed(parsed))`<br>`+ places = Counter(None)` | killed | `tests/test_keep_device.py::TestOneReferenceOnePosition::test_two_communities_of_one_access_are_refused` |
| 3 | `- places = Counter(ref for _pos, ref in _placed(parsed))`<br>`+ places = Counter(ref for _pos, ref in _placed(None))` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 4 | `- return sorted(ref for ref, count in places.items() if count > 1)`<br>`+ return sorted(None)` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 5 | `- return sorted(ref for ref, count in places.items() if count > 1)`<br>`+ return sorted(ref for ref, count in places.items() if count >= 1)` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 6 | `- return sorted(ref for ref, count in places.items() if count > 1)`<br>`+ return sorted(ref for ref, count in places.items() if count > 2)` | killed | `tests/test_keep_device.py::TestOneReferenceOnePosition::test_two_communities_of_one_access_are_refused` |

### `modules.nsot.keep._placed`

- Baseline: the tests passed on the file as it stands (19.0 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person`.
- Mutants: 83, killed 71, survived 12.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- out, names = [], account_names or {}`<br>`+ out, names = None` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 2 | `- out, names = [], account_names or {}`<br>`+ out, names = [], account_names and {}` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_only_accounts_user_is_placed_by_the_stores_name` |
| 3 | `- for user in doc.get("users") or []:`<br>`+ for user in doc.get("users") and []:` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 4 | `- for user in doc.get("users") or []:`<br>`+ for user in doc.get(None) or []:` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 5 | `- for user in doc.get("users") or []:`<br>`+ for user in doc.get("XXusersXX") or []:` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 6 | `- for user in doc.get("users") or []:`<br>`+ for user in doc.get("USERS") or []:` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 7 | `- if isinstance(user, dict) and user.get("secret_ref"):`<br>`+ if isinstance(user, dict) or user.get("secret_ref"):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_shape_with_no_reference_places_nothing` |
| 8 | `- if isinstance(user, dict) and user.get("secret_ref"):`<br>`+ if isinstance(user, dict) and user.get(None):` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 9 | `- if isinstance(user, dict) and user.get("secret_ref"):`<br>`+ if isinstance(user, dict) and user.get("XXsecret_refXX"):` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 10 | `- if isinstance(user, dict) and user.get("secret_ref"):`<br>`+ if isinstance(user, dict) and user.get("SECRET_REF"):` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 11 | `- ref = str(user["secret_ref"])`<br>`+ ref = None` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 12 | `- ref = str(user["secret_ref"])`<br>`+ ref = str(None)` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 13 | `- ref = str(user["secret_ref"])`<br>`+ ref = str(user["XXsecret_refXX"])` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 14 | `- ref = str(user["secret_ref"])`<br>`+ ref = str(user["SECRET_REF"])` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 15 | `- name = str(user.get("name") or names.get(ref) or "")`<br>`+ name = None` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 16 | `- name = str(user.get("name") or names.get(ref) or "")`<br>`+ name = str(None)` | killed | `tests/test_keep_device.py::TestAChangedSecretIsRefused::test_a_secret_new_to_intent_is_refused_as_new` |
| 17 | `- name = str(user.get("name") or names.get(ref) or "")`<br>`+ name = str(user.get("name") or names.get(ref) and "")` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_only_accounts_user_is_placed_by_the_stores_name` |
| 18 | `- name = str(user.get("name") or names.get(ref) or "")`<br>`+ name = str(user.get("name") and names.get(ref) or "")` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 19 | `- name = str(user.get("name") or names.get(ref) or "")`<br>`+ name = str(user.get(None) or names.get(ref) or "")` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 20 | `- name = str(user.get("name") or names.get(ref) or "")`<br>`+ name = str(user.get("XXnameXX") or names.get(ref) or "")` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 21 | `- name = str(user.get("name") or names.get(ref) or "")`<br>`+ name = str(user.get("NAME") or names.get(ref) or "")` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 22 | `- name = str(user.get("name") or names.get(ref) or "")`<br>`+ name = str(user.get("name") or names.get(None) or "")` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_only_accounts_user_is_placed_by_the_stores_name` |
| 23 | `- name = str(user.get("name") or names.get(ref) or "")`<br>`+ name = str(user.get("name") or names.get(ref) or "XXXX")` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_shape_with_no_reference_places_nothing` |
| 24 | `- out.append((("user", name), ref))`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 25 | `- out.append((("user", name), ref))`<br>`+ out.append((("XXuserXX", name), ref))` | survived |  |
| 26 | `- out.append((("user", name), ref))`<br>`+ out.append((("USER", name), ref))` | survived |  |
| 27 | `- if doc.get("enable_secret_ref"):`<br>`+ if doc.get(None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_the_enable_secret_keeps_its_committed_reference` |
| 28 | `- if doc.get("enable_secret_ref"):`<br>`+ if doc.get("XXenable_secret_refXX"):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_the_enable_secret_keeps_its_committed_reference` |
| 29 | `- if doc.get("enable_secret_ref"):`<br>`+ if doc.get("ENABLE_SECRET_REF"):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_the_enable_secret_keeps_its_committed_reference` |
| 30 | `- out.append((("enable",), str(doc["enable_secret_ref"])))`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_the_enable_secret_keeps_its_committed_reference` |
| 31 | `- out.append((("enable",), str(doc["enable_secret_ref"])))`<br>`+ out.append((("XXenableXX",), str(doc["enable_secret_ref"])))` | survived |  |
| 32 | `- out.append((("enable",), str(doc["enable_secret_ref"])))`<br>`+ out.append((("ENABLE",), str(doc["enable_secret_ref"])))` | survived |  |
| 33 | `- out.append((("enable",), str(doc["enable_secret_ref"])))`<br>`+ out.append((("enable",), str(None)))` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_the_enable_secret_keeps_its_committed_reference` |
| 34 | `- out.append((("enable",), str(doc["enable_secret_ref"])))`<br>`+ out.append((("enable",), str(doc["XXenable_secret_refXX"])))` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_the_enable_secret_keeps_its_committed_reference` |
| 35 | `- out.append((("enable",), str(doc["enable_secret_ref"])))`<br>`+ out.append((("enable",), str(doc["ENABLE_SECRET_REF"])))` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_the_enable_secret_keeps_its_committed_reference` |
| 36 | `- snmp = doc.get("snmp") if isinstance(doc.get("snmp"), dict) else {}`<br>`+ snmp = None` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 37 | `- snmp = doc.get("snmp") if isinstance(doc.get("snmp"), dict) else {}`<br>`+ snmp = doc.get("snmp") if (isinstance(doc.get("snmp"), dict)) and False else {}` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 38 | `- snmp = doc.get("snmp") if isinstance(doc.get("snmp"), dict) else {}`<br>`+ snmp = doc.get("snmp") if (isinstance(doc.get("snmp"), dict)) or True else {}` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_shape_with_no_reference_places_nothing` |
| 39 | `- snmp = doc.get("snmp") if isinstance(doc.get("snmp"), dict) else {}`<br>`+ snmp = doc.get(None) if isinstance(doc.get("snmp"), dict) else {}` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 40 | `- snmp = doc.get("snmp") if isinstance(doc.get("snmp"), dict) else {}`<br>`+ snmp = doc.get("XXsnmpXX") if isinstance(doc.get("snmp"), dict) else {}` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 41 | `- snmp = doc.get("snmp") if isinstance(doc.get("snmp"), dict) else {}`<br>`+ snmp = doc.get("SNMP") if isinstance(doc.get("snmp"), dict) else {}` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 42 | `- seen = {}`<br>`+ seen = None` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 43 | `- for community in snmp.get("communities") or []:`<br>`+ for community in snmp.get("communities") and []:` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 44 | `- for community in snmp.get("communities") or []:`<br>`+ for community in snmp.get(None) or []:` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 45 | `- for community in snmp.get("communities") or []:`<br>`+ for community in snmp.get("XXcommunitiesXX") or []:` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 46 | `- for community in snmp.get("communities") or []:`<br>`+ for community in snmp.get("COMMUNITIES") or []:` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 47 | `- if isinstance(community, dict) and community.get("ref"):`<br>`+ if isinstance(community, dict) or community.get("ref"):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_shape_with_no_reference_places_nothing` |
| 48 | `- if isinstance(community, dict) and community.get("ref"):`<br>`+ if isinstance(community, dict) and community.get(None):` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 49 | `- if isinstance(community, dict) and community.get("ref"):`<br>`+ if isinstance(community, dict) and community.get("XXrefXX"):` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 50 | `- if isinstance(community, dict) and community.get("ref"):`<br>`+ if isinstance(community, dict) and community.get("REF"):` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 51 | `- access = str(community.get("access") or "RO").upper()`<br>`+ access = None` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 52 | `- access = str(community.get("access") or "RO").upper()`<br>`+ access = str(community.get("access") or "RO").lower()` | survived |  |
| 53 | `- access = str(community.get("access") or "RO").upper()`<br>`+ access = str(None).upper()` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 54 | `- access = str(community.get("access") or "RO").upper()`<br>`+ access = str(community.get("access") and "RO").upper()` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 55 | `- access = str(community.get("access") or "RO").upper()`<br>`+ access = str(community.get(None) or "RO").upper()` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 56 | `- access = str(community.get("access") or "RO").upper()`<br>`+ access = str(community.get("XXaccessXX") or "RO").upper()` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 57 | `- access = str(community.get("access") or "RO").upper()`<br>`+ access = str(community.get("ACCESS") or "RO").upper()` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 58 | `- access = str(community.get("access") or "RO").upper()`<br>`+ access = str(community.get("access") or "XXROXX").upper()` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_community_with_no_access_is_read_only` |
| 59 | `- access = str(community.get("access") or "RO").upper()`<br>`+ access = str(community.get("access") or "ro").upper()` | survived |  |
| 60 | `- seen[access] = seen.get(access, -1) + 1`<br>`+ seen[access] = None` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_the_first_of_two_committed_communities_of_one_access_is_its_place` |
| 61 | `- seen[access] = seen.get(access, -1) + 1`<br>`+ seen[access] = seen.get(access, -1) - 1` | survived |  |
| 62 | `- seen[access] = seen.get(access, -1) + 1`<br>`+ seen[access] = seen.get(None, -1) + 1` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_the_first_of_two_committed_communities_of_one_access_is_its_place` |
| 63 | `- seen[access] = seen.get(access, -1) + 1`<br>`+ seen[access] = seen.get(access, None) + 1` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 64 | `- seen[access] = seen.get(access, -1) + 1`<br>`+ seen[access] = seen.get(-1) + 1` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 65 | `- seen[access] = seen.get(access, -1) + 1`<br>`+ seen[access] = seen.get(access, ) + 1` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 66 | `- seen[access] = seen.get(access, -1) + 1`<br>`+ seen[access] = seen.get(access, +1) + 1` | survived |  |
| 67 | `- seen[access] = seen.get(access, -1) + 1`<br>`+ seen[access] = seen.get(access, -2) + 1` | survived |  |
| 68 | `- seen[access] = seen.get(access, -1) + 1`<br>`+ seen[access] = seen.get(access, -1) + 2` | survived |  |
| 69 | `- out.append((("snmp", access, seen[access]), str(community["ref"])))`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 70 | `- out.append((("snmp", access, seen[access]), str(community["ref"])))`<br>`+ out.append((("XXsnmpXX", access, seen[access]), str(community["ref"])))` | survived |  |
| 71 | `- out.append((("snmp", access, seen[access]), str(community["ref"])))`<br>`+ out.append((("SNMP", access, seen[access]), str(community["ref"])))` | survived |  |
| 72 | `- out.append((("snmp", access, seen[access]), str(community["ref"])))`<br>`+ out.append((("snmp", access, seen[access]), str(None)))` | killed | `tests/test_keep_device.py::TestWhatTheCaptureCannotShow::test_committed_secret_references_survive_renamed` |
| 73 | `- out.append((("snmp", access, seen[access]), str(community["ref"])))`<br>`+ out.append((("snmp", access, seen[access]), str(community["XXrefXX"])))` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 74 | `- out.append((("snmp", access, seen[access]), str(community["ref"])))`<br>`+ out.append((("snmp", access, seen[access]), str(community["REF"])))` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 75 | `- placed = {ref for _pos, ref in out}`<br>`+ placed = None` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]` |
| 76 | `- for ref in hostvars.named_refs({k: v for k, v in doc.items() if k != "secret_refs"}):`<br>`+ for ref in hostvars.named_refs(None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_shape_with_no_reference_places_nothing` |
| 77 | `- for ref in hostvars.named_refs({k: v for k, v in doc.items() if k != "secret_refs"}):`<br>`+ for ref in hostvars.named_refs({k: v for k, v in doc.items() if k == "secret_refs"}):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_shape_with_no_reference_places_nothing` |
| 78 | `- for ref in hostvars.named_refs({k: v for k, v in doc.items() if k != "secret_refs"}):`<br>`+ for ref in hostvars.named_refs({k: v for k, v in doc.items() if k != "XXsecret_refsXX"}):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_reference_named_only_in_the_list_is_no_place` |
| 79 | `- for ref in hostvars.named_refs({k: v for k, v in doc.items() if k != "secret_refs"}):`<br>`+ for ref in hostvars.named_refs({k: v for k, v in doc.items() if k != "SECRET_REFS"}):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_reference_named_only_in_the_list_is_no_place` |
| 80 | `- if ref not in placed:`<br>`+ if ref in placed:` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_the_confirm_commits_the_previewed_document_as_the_person` |
| 81 | `- out.append((("ref", ref), ref))`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_shape_with_no_reference_places_nothing` |
| 82 | `- out.append((("ref", ref), ref))`<br>`+ out.append((("XXrefXX", ref), ref))` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_shape_with_no_reference_places_nothing` |
| 83 | `- out.append((("ref", ref), ref))`<br>`+ out.append((("REF", ref), ref))` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_shape_with_no_reference_places_nothing` |

### `modules.nsot.config_check.secret_values`

- Baseline: the tests passed on the file as it stands (26.6 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_config_check.py::test_a_capture_is_committed_whatever_intent_says`.
- Mutants: 29, killed 26, survived 3.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- or "{{" in value or "{%" in value)`<br>`+ or "{{" in value and "{%" in value)` | killed | `tests/test_config_check.py::test_a_placeholder_in_a_secret_position_is_no_value[snmp-server` |
| 2 | `- return (not value.strip(MASK[:1]) or value.startswith("<")`<br>`- or "{{" in value or "{%" in value)`<br>`+ return (not value.strip(MASK[:1]) or value.startswith("<") and "{{" in value or "{%" in value)` | killed | `tests/test_config_check.py::test_a_placeholder_in_a_secret_position_is_no_value[snmp-server` |
| 3 | `- return (not value.strip(MASK[:1]) or value.startswith("<")`<br>`+ return (not value.strip(MASK[:1]) and value.startswith("<")` | killed | `tests/test_config_check.py::test_a_placeholder_in_a_secret_position_is_no_value[snmp-server` |
| 4 | `- return (not value.strip(MASK[:1]) or value.startswith("<")`<br>`+ return (value.strip(MASK[:1]) or value.startswith("<")` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 5 | `- return (not value.strip(MASK[:1]) or value.startswith("<")`<br>`+ return (not value.strip(None) or value.startswith("<")` | killed | `tests/test_config_check.py::test_a_placeholder_in_a_secret_position_is_no_value[snmp-server` |
| 6 | `- return (not value.strip(MASK[:1]) or value.startswith("<")`<br>`+ return (not value.strip(MASK[:2]) or value.startswith("<")` | survived |  |
| 7 | `- return (not value.strip(MASK[:1]) or value.startswith("<")`<br>`+ return (not value.strip(MASK[:1]) or value.startswith(None)` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 8 | `- return (not value.strip(MASK[:1]) or value.startswith("<")`<br>`+ return (not value.strip(MASK[:1]) or value.startswith("XX<XX")` | survived |  |
| 9 | `- or "{{" in value or "{%" in value)`<br>`+ or "XX{{XX" in value or "{%" in value)` | killed | `tests/test_config_check.py::test_a_placeholder_in_a_secret_position_is_no_value[snmp-server` |
| 10 | `- or "{{" in value or "{%" in value)`<br>`+ or "{{" not in value or "{%" in value)` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 11 | `- or "{{" in value or "{%" in value)`<br>`+ or "{{" in value or "XX{%XX" in value)` | killed | `tests/test_config_check.py::test_a_placeholder_in_a_secret_position_is_no_value[snmp-server` |
| 12 | `- or "{{" in value or "{%" in value)`<br>`+ or "{{" in value or "{%" not in value)` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 13 | `- values = []`<br>`+ values = None` | killed | `tests/test_config_check.py::test_a_capture_is_committed_whatever_intent_says` |
| 14 | `- plain = _JINJA.sub("<jinja>", line)`<br>`+ plain = None` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 15 | `- plain = _JINJA.sub("<jinja>", line)`<br>`+ plain = _JINJA.sub(None, line)` | killed | `tests/test_config_check.py::test_a_capture_is_committed_whatever_intent_says` |
| 16 | `- plain = _JINJA.sub("<jinja>", line)`<br>`+ plain = _JINJA.sub("<jinja>", None)` | killed | `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data` |
| 17 | `- plain = _JINJA.sub("<jinja>", line)`<br>`+ plain = _JINJA.sub(line)` | killed | `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data` |
| 18 | `- plain = _JINJA.sub("<jinja>", line)`<br>`+ plain = _JINJA.sub("<jinja>", )` | killed | `tests/test_config_check.py::test_a_capture_is_committed_whatever_intent_says` |
| 19 | `- plain = _JINJA.sub("<jinja>", line)`<br>`+ plain = _JINJA.sub("XX<jinja>XX", line)` | killed | `tests/test_config_check.py::test_a_placeholder_in_a_secret_position_is_no_value[snmp-server` |
| 20 | `- plain = _JINJA.sub("<jinja>", line)`<br>`+ plain = _JINJA.sub("<JINJA>", line)` | survived |  |
| 21 | `- plain, lambda label, value, _prefix: (values.append((label, value)), value)[1])`<br>`+ None, lambda label, value, _prefix: (values.append((label, value)), value)[1])` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 22 | `- plain, lambda label, value, _prefix: (values.append((label, value)), value)[1])`<br>`+ plain, None)` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 23 | `- plain, lambda label, value, _prefix: (values.append((label, value)), value)[1])`<br>`+ lambda label, value, _prefix: (values.append((label, value)), value)[1])` | killed | `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data` |
| 24 | `- plain, lambda label, value, _prefix: (values.append((label, value)), value)[1])`<br>`+ plain, )` | killed | `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data` |
| 25 | `- plain, lambda label, value, _prefix: (values.append((label, value)), value)[1])`<br>`+ plain, lambda label, value, _prefix: None)` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 26 | `- plain, lambda label, value, _prefix: (values.append((label, value)), value)[1])`<br>`+ plain, lambda label, value, _prefix: (values.append(None), value)[1])` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 27 | `- plain, lambda label, value, _prefix: (values.append((label, value)), value)[1])`<br>`+ plain, lambda label, value, _prefix: (values.append((label, value)), value)[2])` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 28 | `- return [(label, value) for label, value in values if not placeholder(value)]`<br>`+ return [(label, value) for label, value in values if placeholder(value)]` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 29 | `- return [(label, value) for label, value in values if not placeholder(value)]`<br>`+ return [(label, value) for label, value in values if not placeholder(None)]` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |

### `modules.nsot.config_check.line_secrets`

- Baseline: the tests passed on the file as it stands (27.6 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data`.
- Mutants: 12, killed 10, survived 2.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- real = [label for label, _value in secret_values(line)]`<br>`+ real = None` | killed | `tests/test_config_check.py::test_a_plaintext_secret_fails_and_is_never_printed` |
| 2 | `- real = [label for label, _value in secret_values(line)]`<br>`+ real = [label for label, _value in secret_values(None)]` | killed | `tests/test_config_check.py::test_a_capture_is_committed_whatever_intent_says` |
| 3 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (not real or bool(_HASH.search(_JINJA.sub("<jinja>", line))))` | killed | `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data` |
| 4 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))` | killed | `tests/test_config_check.py::test_a_placeholder_in_a_secret_position_is_no_value[snmp-server` |
| 5 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (not real and bool(None))` | killed | `tests/test_config_check.py::test_a_password_hash_anywhere_fails_by_its_shape_and_is_never_printed` |
| 6 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (not real and bool(_HASH.search(None)))` | killed | `tests/test_config_check.py::test_a_capture_is_committed_whatever_intent_says` |
| 7 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (not real and bool(_HASH.search(_JINJA.sub(None, line))))` | killed | `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data` |
| 8 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", None))))` | killed | `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data` |
| 9 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (not real and bool(_HASH.search(_JINJA.sub(line))))` | killed | `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data` |
| 10 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", ))))` | killed | `tests/test_config_check.py::test_a_good_repository_passes_with_no_secret_and_no_data` |
| 11 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (not real and bool(_HASH.search(_JINJA.sub("XX<jinja>XX", line))))` | survived |  |
| 12 | `- return real, (not real and bool(_HASH.search(_JINJA.sub("<jinja>", line))))`<br>`+ return real, (not real and bool(_HASH.search(_JINJA.sub("<JINJA>", line))))` | survived |  |

### Round 4: after the second independent review

**What changed in the tier.** The second review (NOT SAFE, no secret leak) asked for one
duplicate to be removed: `keep.values_in_clear` had its own whole-token regex. It now finds a
value through the leak check's own search, `hostvars._locate`, which Keep reuses unchanged in
its token rule.

The check of `_locate` found a defect of its own, and fixed it. The field it names in
`hostvars.assert_no_secret_values`' refusal was the text before the line's first colon. For a
list item with no key, such as `- password 0 <value>` in a terminal line's settings, that text
was the whole item, and so the refusal's words printed the very value they refused, into the
editor's answer and into its log line (`intent edit: refused host_vars edit`).
- Now a field is the line's key alone. A line with no key, or a key the value stands in, is
  named `(list item)`.
- Test: tests/test_hostvars_secrets.py `TestWhereAValueStands`, red on the code before the fix.

The other secret-handling functions of the first three rounds are unchanged since.

**The method.** As above. The aimed tests are tests/test_keep_device.py for `values_in_clear`,
and tests/test_keep_device.py with tests/test_hostvars_secrets.py for `_locate`.
- `values_in_clear`'s `text or ""` was dropped: the text is always the serialiser's string.
- `_locate`'s run was repeated once, after its field test gained a mapping key that begins
  with the letter its mutant strips.

**The result.** Both canaries were killed, both baselines passed, both files were restored
byte for byte, and each worktree was removed. A survivor is equivalent; its reason is with the
operator, as above.

| function | mutants | killed | survived | canary | baseline | file restored |
|---|---|---|---|---|---|---|
| `modules.nsot.keep.values_in_clear` | 11 | 10 | 1 | killed | passed | identical |
| `modules.nsot.hostvars._locate` | 30 | 28 | 2 | killed | passed | identical |

#### `modules.nsot.keep.values_in_clear`

- Baseline: the tests passed on the file as it stands (29.6 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_a_deploy_of_the_kept_intent_sends_nothing[r2]`.
- Mutants: 11, killed 10, survived 1.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- out = []`<br>`+ out = None` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 2 | `- for line in (capture or "").splitlines():`<br>`+ for line in (capture and "").splitlines():` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 3 | `- for line in (capture or "").splitlines():`<br>`+ for line in (capture or "XXXX").splitlines():` | survived |  |
| 4 | `- for _label, value in secret_values(line):`<br>`+ for _label, value in secret_values(None):` | killed | `tests/test_keep_device.py::TestTheDeviceAsItRuns::test_kept_intent_kept_again_is_nothing_to_keep` |
| 5 | `- if _locate(text, value):`<br>`+ if _locate(None, value):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_only_accounts_user_is_placed_by_the_stores_name` |
| 6 | `- if _locate(text, value):`<br>`+ if _locate(text, None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_only_accounts_user_is_placed_by_the_stores_name` |
| 7 | `- if _locate(text, value):`<br>`+ if _locate(value):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_only_accounts_user_is_placed_by_the_stores_name` |
| 8 | `- if _locate(text, value):`<br>`+ if _locate(text, ):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_only_accounts_user_is_placed_by_the_stores_name` |
| 9 | `- out.append(redact.redact_positional(line.strip()))`<br>`+ out.append(None)` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 10 | `- out.append(redact.redact_positional(line.strip()))`<br>`+ out.append(redact.redact_positional(None))` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 11 | `- break`<br>`+ return` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |

#### `modules.nsot.hostvars._locate`

- Baseline: the tests passed on the file as it stands (30.5 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order`.
- Mutants: 30, killed 28, survived 2.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`- + f"(?!{_TOKEN_CHAR})")`<br>`+ pattern = None` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 2 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`- + f"(?!{_TOKEN_CHAR})")`<br>`+ pattern = re.compile(None)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 3 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`- + f"(?!{_TOKEN_CHAR})")`<br>`+ pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value) - f"(?!{_TOKEN_CHAR})")` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 4 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`+ pattern = re.compile(f"(?<!{_TOKEN_CHAR})" - re.escape(value)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 5 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`+ pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(None)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 6 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(None, 1):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 7 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(text.splitlines(), None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 8 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(1):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 9 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(text.splitlines(), ):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 10 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(text.splitlines(), 2):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 11 | `- if not pattern.search(line):`<br>`+ if pattern.search(line):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 12 | `- if not pattern.search(line):`<br>`+ if not pattern.search(None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 13 | `- continue`<br>`+ break` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 14 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = None` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 15 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = line.partition(None)` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 16 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = line.rpartition(":")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 17 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = line.partition("XX:XX")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 18 | `- head = key.strip().lstrip("-").strip() if colon else ""`<br>`+ head = None` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 19 | `- head = key.strip().lstrip("-").strip() if colon else ""`<br>`+ head = key.strip().lstrip("-").strip() if (colon) and False else ""` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 20 | `- head = key.strip().lstrip("-").strip() if colon else ""`<br>`+ head = key.strip().lstrip("-").strip() if (colon) or True else ""` | survived |  |
| 21 | `- head = key.strip().lstrip("-").strip() if colon else ""`<br>`+ head = key.strip().lstrip(None).strip() if colon else ""` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 22 | `- head = key.strip().lstrip("-").strip() if colon else ""`<br>`+ head = key.strip().rstrip("-").strip() if colon else ""` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 23 | `- head = key.strip().lstrip("-").strip() if colon else ""`<br>`+ head = key.strip().lstrip("XX-XX").strip() if colon else ""` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 24 | `- head = key.strip().lstrip("-").strip() if colon else ""`<br>`+ head = key.strip().lstrip("-").strip() if colon else "XXXX"` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_list_item_with_no_key_is_named_so` |
| 25 | `- if pattern.search(head):`<br>`+ if pattern.search(None):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 26 | `- head = ""`<br>`+ head = None` | survived |  |
| 27 | `- head = ""`<br>`+ head = "XXXX"` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_field_named_never_holds_the_value[` |
| 28 | `- return lineno, (head or "(list item)")`<br>`+ return lineno, (head and "(list item)")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 29 | `- return lineno, (head or "(list item)")`<br>`+ return lineno, (head or "XX(list item)XX")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_list_item_with_no_key_is_named_so` |
| 30 | `- return lineno, (head or "(list item)")`<br>`+ return lineno, (head or "(LIST ITEM)")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_list_item_with_no_key_is_named_so` |

### Round 5: after the third independent review

**What changed in the tier.** The third review found that `hostvars._locate` still named part
of a value holding a colon. `line.partition(":")` cut at the first colon even inside the value,
so `- password 0 Pre:fix…` named `password 0 Pre`. A field is now named only when the text
before the line's first colon is a YAML key's shape (`[A-Za-z_][A-Za-z0-9_.-]*`) and shares no
word with the value. Anything else is `(list item)`.
- Test: tests/test_hostvars_secrets.py
  `test_a_value_holding_a_colon_is_never_named`, which covers IPv4 and IPv6 neighbours, a
  quoted community, a value as a key, and a value beginning with a key-like word.
- Test: `test_a_key_beside_a_value_holding_a_colon_is_named`.
- Both were red on round 4's code.

**The result.** The canary was killed, the baseline passed, the file was restored byte for
byte, and the worktree was removed. A survivor is equivalent; its reason is with the operator,
as above.

| function | mutants | killed | survived | canary | baseline | file restored |
|---|---|---|---|---|---|---|
| `modules.nsot.hostvars._locate` | 37 | 35 | 2 | killed | passed | identical |

#### `modules.nsot.hostvars._locate`

- Baseline: the tests passed on the file as it stands (45.9 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order`.
- Mutants: 37, killed 35, survived 2.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`- + f"(?!{_TOKEN_CHAR})")`<br>`+ pattern = None` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 2 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`- + f"(?!{_TOKEN_CHAR})")`<br>`+ pattern = re.compile(None)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 3 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`- + f"(?!{_TOKEN_CHAR})")`<br>`+ pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value) - f"(?!{_TOKEN_CHAR})")` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 4 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`+ pattern = re.compile(f"(?<!{_TOKEN_CHAR})" - re.escape(value)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 5 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`+ pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(None)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 6 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(None, 1):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 7 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(text.splitlines(), None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 8 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(1):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 9 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(text.splitlines(), ):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 10 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(text.splitlines(), 2):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 11 | `- if not pattern.search(line):`<br>`+ if pattern.search(line):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 12 | `- if not pattern.search(line):`<br>`+ if not pattern.search(None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 13 | `- continue`<br>`+ break` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 14 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = None` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 15 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = line.partition(None)` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 16 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = line.rpartition(":")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 17 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = line.partition("XX:XX")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 18 | `- head = key.strip()`<br>`+ head = None` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 19 | `- if head.startswith("-"):`<br>`+ if head.startswith(None):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 20 | `- if head.startswith("-"):`<br>`+ if head.startswith("XX-XX"):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 21 | `- head = head[1:].strip()`<br>`+ head = None` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[an` |
| 22 | `- head = head[1:].strip()`<br>`+ head = head[2:].strip()` | survived |  |
| 23 | `- if (not colon or not _KEY_SHAPE.fullmatch(head)`<br>`- or set(_WORDS.findall(head)) & set(_WORDS.findall(value))):`<br>`+ if (not colon or not _KEY_SHAPE.fullmatch(head) and set(_WORDS.findall(head)) & set(_WORDS.findall(value))):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_field_named_never_holds_the_value[` |
| 24 | `- if (not colon or not _KEY_SHAPE.fullmatch(head)`<br>`+ if (not colon and not _KEY_SHAPE.fullmatch(head)` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_value_holding_a_colon_is_never_named[Pre:fixSecret99--` |
| 25 | `- if (not colon or not _KEY_SHAPE.fullmatch(head)`<br>`+ if (colon or not _KEY_SHAPE.fullmatch(head)` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 26 | `- if (not colon or not _KEY_SHAPE.fullmatch(head)`<br>`+ if (not colon or _KEY_SHAPE.fullmatch(head)` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 27 | `- if (not colon or not _KEY_SHAPE.fullmatch(head)`<br>`+ if (not colon or not _KEY_SHAPE.fullmatch(None)` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 28 | `- or set(_WORDS.findall(head)) & set(_WORDS.findall(value))):`<br>`+ or set(_WORDS.findall(head)) \| set(_WORDS.findall(value))):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 29 | `- or set(_WORDS.findall(head)) & set(_WORDS.findall(value))):`<br>`+ or set(None) & set(_WORDS.findall(value))):` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 30 | `- or set(_WORDS.findall(head)) & set(_WORDS.findall(value))):`<br>`+ or set(_WORDS.findall(None)) & set(_WORDS.findall(value))):` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 31 | `- or set(_WORDS.findall(head)) & set(_WORDS.findall(value))):`<br>`+ or set(_WORDS.findall(head)) & set(None)):` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 32 | `- or set(_WORDS.findall(head)) & set(_WORDS.findall(value))):`<br>`+ or set(_WORDS.findall(head)) & set(_WORDS.findall(None))):` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 33 | `- head = ""`<br>`+ head = None` | survived |  |
| 34 | `- head = ""`<br>`+ head = "XXXX"` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_list_item_with_no_key_is_named_so` |
| 35 | `- return lineno, (head or "(list item)")`<br>`+ return lineno, (head and "(list item)")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 36 | `- return lineno, (head or "(list item)")`<br>`+ return lineno, (head or "XX(list item)XX")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_list_item_with_no_key_is_named_so` |
| 37 | `- return lineno, (head or "(list item)")`<br>`+ return lineno, (head or "(LIST ITEM)")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_list_item_with_no_key_is_named_so` |

### Round 6: after the fourth independent review

**What changed in the tier.** The fourth review found that `_locate`'s "shares no word" test
was case-sensitive and whole-word only. So `description: Description`, `secretval: SECRETVAL`,
`neighbor_password: neighbor` and `pre.fix99x: fix99` each named their key. Each key was the
value, or held part of it.

The new `hostvars._resembles` compares the two lower-cased, and blanks the field when any word
of the value is within the key or any word of the key is within the value.
- Test: tests/test_hostvars_secrets.py `test_a_key_the_value_resembles_is_never_named`, red
  on round 5's code.
- `test_a_key_beside_a_value_holding_a_colon_is_named` still passes.

**The result.** Both canaries were killed, both baselines passed, both files were restored
byte for byte, and each worktree was removed. A survivor is equivalent; its reason is with the
operator, as above. The canary row of `_resembles` names its first failing test as far as the
harness reads it: the test's id holds a space, and the id is cut at it.

| function | mutants | killed | survived | canary | baseline | file restored |
|---|---|---|---|---|---|---|
| `modules.nsot.hostvars._locate` | 36 | 34 | 2 | killed | passed | identical |
| `modules.nsot.hostvars._resembles` | 10 | 10 | 0 | killed | passed | identical |

#### `modules.nsot.hostvars._locate`

- Baseline: the tests passed on the file as it stands (44.9 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order`.
- Mutants: 36, killed 34, survived 2.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`- + f"(?!{_TOKEN_CHAR})")`<br>`+ pattern = None` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 2 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`- + f"(?!{_TOKEN_CHAR})")`<br>`+ pattern = re.compile(None)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 3 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`- + f"(?!{_TOKEN_CHAR})")`<br>`+ pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value) - f"(?!{_TOKEN_CHAR})")` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 4 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`+ pattern = re.compile(f"(?<!{_TOKEN_CHAR})" - re.escape(value)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 5 | `- pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)`<br>`+ pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(None)` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 6 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(None, 1):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 7 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(text.splitlines(), None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 8 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(1):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 9 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(text.splitlines(), ):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 10 | `- for lineno, line in enumerate(text.splitlines(), 1):`<br>`+ for lineno, line in enumerate(text.splitlines(), 2):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 11 | `- if not pattern.search(line):`<br>`+ if pattern.search(line):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 12 | `- if not pattern.search(line):`<br>`+ if not pattern.search(None):` | killed | `tests/test_keep_device.py::TestEachSecretPosition::test_a_read_and_a_write_community_keep_their_references_in_any_order` |
| 13 | `- continue`<br>`+ break` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 14 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = None` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 15 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = line.partition(None)` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 16 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = line.rpartition(":")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 17 | `- key, colon, _rest = line.partition(":")`<br>`+ key, colon, _rest = line.partition("XX:XX")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 18 | `- head = key.strip()`<br>`+ head = None` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 19 | `- if head.startswith("-"):`<br>`+ if head.startswith(None):` | killed | `tests/test_keep_device.py::TestTheClearChecks::test_a_value_is_found_only_as_a_whole_token` |
| 20 | `- if head.startswith("-"):`<br>`+ if head.startswith("XX-XX"):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 21 | `- head = head[1:].strip()`<br>`+ head = None` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[an` |
| 22 | `- head = head[1:].strip()`<br>`+ head = head[2:].strip()` | survived |  |
| 23 | `- if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):`<br>`+ if not colon or not _KEY_SHAPE.fullmatch(head) and _resembles(head, value):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_field_named_never_holds_the_value[` |
| 24 | `- if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):`<br>`+ if not colon and not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_value_holding_a_colon_is_never_named[Pre:fixSecret99--` |
| 25 | `- if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):`<br>`+ if colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 26 | `- if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):`<br>`+ if not colon or _KEY_SHAPE.fullmatch(head) or _resembles(head, value):` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 27 | `- if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):`<br>`+ if not colon or not _KEY_SHAPE.fullmatch(None) or _resembles(head, value):` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 28 | `- if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):`<br>`+ if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(None, value):` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 29 | `- if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):`<br>`+ if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, None):` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 30 | `- if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):`<br>`+ if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(value):` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 31 | `- if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):`<br>`+ if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, ):` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 32 | `- head = ""`<br>`+ head = None` | survived |  |
| 33 | `- head = ""`<br>`+ head = "XXXX"` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_list_item_with_no_key_is_named_so` |
| 34 | `- return lineno, (head or "(list item)")`<br>`+ return lineno, (head and "(list item)")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 35 | `- return lineno, (head or "(list item)")`<br>`+ return lineno, (head or "XX(list item)XX")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_list_item_with_no_key_is_named_so` |
| 36 | `- return lineno, (head or "(list item)")`<br>`+ return lineno, (head or "(LIST ITEM)")` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_list_item_with_no_key_is_named_so` |

#### `modules.nsot.hostvars._resembles`

- Baseline: the tests passed on the file as it stands (41.2 s).
- Canary: the body after its docstring replaced by `raise RuntimeError("the tier hand check's canary: this function must not pass")`, **killed** by `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a`.
- Mutants: 10, killed 10, survived 0.

| # | change (− before, + mutant) | outcome | killed by |
|---|---|---|---|
| 1 | `- head, value = head.lower(), value.lower()`<br>`+ head, value = None` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 2 | `- head, value = head.lower(), value.lower()`<br>`+ head, value = head.upper(), value.lower()` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_field_named_never_holds_the_value[` |
| 3 | `- head, value = head.lower(), value.lower()`<br>`+ head, value = head.lower(), value.upper()` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_field_named_never_holds_the_value[` |
| 4 | `- return (any(word in head for word in _WORDS.findall(value))`<br>`- or any(word in value for word in _WORDS.findall(head)))`<br>`+ return (any(word in head for word in _WORDS.findall(value)) and any(word in value for word in _WORDS.findall(head)))` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_a_key_the_value_resembles_is_never_named[neighbor_password:` |
| 5 | `- return (any(word in head for word in _WORDS.findall(value))`<br>`+ return (any(None)` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 6 | `- return (any(word in head for word in _WORDS.findall(value))`<br>`+ return (any(word not in head for word in _WORDS.findall(value))` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 7 | `- return (any(word in head for word in _WORDS.findall(value))`<br>`+ return (any(word in head for word in _WORDS.findall(None))` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 8 | `- or any(word in value for word in _WORDS.findall(head)))`<br>`+ or any(None))` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |
| 9 | `- or any(word in value for word in _WORDS.findall(head)))`<br>`+ or any(word not in value for word in _WORDS.findall(head)))` | killed | `tests/test_hostvars_secrets.py::TestWhereAValueStands::test_the_line_and_its_key_are_named` |
| 10 | `- or any(word in value for word in _WORDS.findall(head)))`<br>`+ or any(word in value for word in _WORDS.findall(None)))` | killed | `tests/test_keep_device.py::TestAValueInClearIsRefused::test_a_capture_holding_one_is_refused_naming_the_line_masked[a` |

## 2026-11-29: the assistant's press marked and its answer sized at its pin (the cost diet, C4388), by hand
**What touches the tier.** `gateway.py` (egress: the body sent): the toolbar assistant joins
`CACHED_PRESSES`, so a person's assistant press carries the cache mark (C2261 amended for the
assistant alone; the prompt's bytes unchanged, only the mark); `PIN_SIZED` and `pin_sized`, read
in the one sizing path `asked_tokens` by a press's visible call, a thinking call's judge and a
batched request, ask the assistant's pin's 2,000 tokens whichever model. No part, no prompt text
and no mask moves. **The method:** as C2261's: each mutant one exact text replacement required
to match once, in one `scripts/nmas-control` throwaway worktree (snapshot 4a36ba503f, the
working tree untouched), the file restored and compared byte for byte after each, then
tests/test_assistant_diet.py and tests/test_assistant_cases.py run with `-x` in CI's interpreter
(`scratchpad/ai-cost/hand_check.py`, run 2026-11-29 ~22:0x UTC). Baseline: 32 passed.
| mutant | result | killed by |
| C0 canary: `pin_sized` raises | killed | `test_an_assistant_call_asks_its_pins_2000_whichever_model` |
| M1 the assistant left out of `CACHED_PRESSES` | killed | `test_an_assistant_press_is_marked_another_tasks_is_not` |
| M2 every press marked (`or feature in CACHED_PRESSES` → `or True`) | killed | `test_an_assistant_press_is_marked_another_tasks_is_not` |
| M3 `PIN_SIZED = ()` | killed | `test_an_assistant_call_asks_its_pins_2000_whichever_model` |
| M4 `pinned < top` → `pinned > top` | killed | `test_an_assistant_call_asks_its_pins_2000_whichever_model` |
| M5 `pin_sized` returns 0 | killed | `test_an_assistant_call_asks_its_pins_2000_whichever_model` |
| M6 a press's visible call not told its feature | killed | `test_a_batched_request_is_the_press_s_byte_for_byte_and_judged_the_same` |
| M7 a batched request not told its feature | killed | `test_a_batched_request_is_the_press_s_byte_for_byte_and_judged_the_same` |
| M8 every task pin-sized (`if feature not in PIN_SIZED` → `if False`) | killed | `test_an_assistant_call_asks_its_pins_2000_whichever_model` |
**The result: 8 mutants with the canary; every one killed; the file restored byte for byte.**

## 2026-12-01: the assistant's token cap removed (C4412, the operator's order), by hand

**The change:** `PIN_SIZED` and `pin_sized` are gone; `asked_tokens` no longer applies a pin's
size to any task, and leaves out a thinking call's measured or fixed bound for a task of
`UNCAPPED` (the assistant), so every assistant call asks the model's maximum inside its context
window, less only where the spend caps' remaining pays less (`_capped_send`, unchanged). No part,
no prompt text and no mask moves; nothing more leaves the host. **The method:** each mutant one
`perl` replacement in its own `scripts/nmas-control` throwaway worktree (the working tree
untouched), then the aimed tests of tests/test_assistant_diet.py, test_ai_cost_targets.py,
test_assistant_model_choice.py, test_assistant_cases.py and test_assistant_read_grounded.py in
CI's interpreter (`control_uncapped.sh`, run 2026-12-01 ~18:2x UTC). Baseline: 473 passed.
| mutant | result | killed by |
| C0 canary: `asked_tokens` raises | killed (6 failed) | every aimed test |
| M1 `UNCAPPED = ()` | killed (4 failed) | `test_an_assistant_call_asks_the_models_maximum_whichever_model` |
| M2 the bound applied to every task | killed (4 failed) | `test_an_assistant_call_asks_the_models_maximum_whichever_model` |
| M3 the assistant capped at 2,000 again | killed (6 failed) | the four sizing tests and `test_a_batched_request_is_the_press_s_byte_for_byte_and_judged_the_same` |
**The result: 3 mutants with the canary; every one killed.**

## 2026-12-02: the configuration egress class and the leaf masking (C4431), by hand, owed by the fast lane

**The change:** the configuration class is a person class, off by default, turned on per network
(`egress_classes.class_allowed`, `configuration_allowed`; the read loop's `CLASSES` maps each
class to its check); a multi-line leaf the mask changes (a golden) is masked as text, each
secret line dropped and counted (`read_loop._masked_leaves`, through `_masked_text`), never sent
whole. **The method:** each mutant one exact replacement in its own `scripts/nmas-control`
throwaway worktree of d155891f (the working tree untouched; `control.sh` and `mutate.py`, which
refuse a replacement not found exactly once), then tests/test_configuration_class.py,
test_device_state_class.py, test_ai_engineer_reads.py and test_ai_read_loop.py in CI's
interpreter, confined (`scripts/nmas-test`), run 2026-12-02 ~07:5x UTC. Baseline: 255 passed.
| mutant | result | killed by |
| C0 canary: `configuration_allowed` raises | killed (17 failed) | every configuration-class test |
| M1 `class_allowed` allows configuration whatever its state | killed (6 failed) | `test_off_by_default_saying_why_and_the_loop_refuses_naming_the_class`, `test_each_class_its_own` |
| M2 the multi-line branch removed (a golden withheld whole) | killed (1 failed) | `test_a_golden_leaf_keeps_every_line_but_the_secret` |
| M3 the multi-line branch returns the leaf unmasked | killed (1 failed) | `test_a_golden_leaf_keeps_every_line_but_the_secret` |
| M4 the dropped lines not counted | killed (1 failed) | `test_a_golden_leaf_keeps_every_line_but_the_secret` |
| M5 the read loop maps configuration to the device state check | killed (14 failed) | `test_off_by_default_saying_why_and_the_loop_refuses_naming_the_class`, the policy forms' tests |
| M6 `configuration_allowed` asks the device state class | killed (16 failed) | the same, and `test_the_card_turns_configuration_on_then_off` |
**The result: 6 mutants with the canary; every one killed.**

## 2026-12-06: Restore intent's serving gate and the run's serving (C4469), by hand

**The change:** the ZTP responder serves a `mercury-intent-<fingerprint>.cfg` file, the
device's whole rendered intent with the network's real secrets, only through
`ztp_responder.restore_gate`. It needs an IPv4 peer listed in exactly one serving record for
the fingerprint, the device held by Restore intent with that fingerprint, and the file
rendered now hashing to the confirmed hash. A file a device's CLI cannot take is refused. The
run (`restore_intent.apply`'s `_send_file`) opens the record with the file's hash and the
device's interface addresses, and closes it however the fetch ends. The fingerprint binds how
the file travels (`transfer_of`). **The method:** each mutant one exact replacement, its text
found exactly once, in a `scripts/nmas-control` throwaway worktree of 4a05883e (the working
tree untouched). Then tests/test_restore_serving.py, test_restore_run.py,
test_restore_intent.py, test_ztp_responder_decides.py and test_ztp_responder.py ran with `-x`
in CI's interpreter, confined (`scripts/nmas-test`). Each file was restored and compared byte
for byte. Run 2026-12-06 08:18 to 08:25 UTC; the two survivors were run again with their new
tests at 08:27 UTC (snapshot a2030d66). Baseline: passes.
| mutant | result | killed by (first failing test) |
| canary: the gate raises | killed | `test_the_audit_row_names_a_restore_file_and_its_hash` |
| the gate takes any name | killed | `test_a_name_not_of_the_restore_form_is_refused` |
| the name's fingerprint any length | killed | `test_a_name_not_of_the_restore_form_is_refused` |
| an IPv6 peer allowed | killed | `test_an_ipv6_peer_is_refused_by_name` |
| records unreadable read as none | **survived**, then killed | `test_records_that_cannot_be_listed_are_refused_naming_why` (new) |
| two records allowed | killed | `test_two_records_naming_the_fingerprint_are_refused` |
| the fingerprint not matched | killed | `test_no_record_for_the_fingerprint_is_refused` |
| unreadable records not named | killed | `test_an_unreadable_record_is_named_beside_no_record` |
| a record with no device or list | killed | `test_a_record_naming_no_device_is_refused` |
| any peer | killed | `test_the_audit_row_names_a_restore_file_and_its_hash` |
| an unreadable hold served | killed | `test_a_hold_that_cannot_be_read_is_refused` |
| not held served | killed | `test_not_held_or_held_by_another_operation_or_fingerprint_is_refused` |
| any operation's hold | killed | the same |
| any detail on the hold | killed | the same |
| a file that does not render served | killed | `test_a_file_that_does_not_render_is_refused` |
| the hash not compared | killed | `test_intent_moved_since_the_confirm_is_refused_naming_both_hashes` |
| nothing sent | killed | `test_served_when_every_part_holds` |
| never served | killed | `test_the_audit_row_names_a_restore_file_and_its_hash` |
| `decide` not routing a Restore name | killed | `test_a_restore_name_is_decided_by_its_gate_alone` |
| the hold's detail a short fingerprint | killed | `test_not_held_or_held_by_another_operation_or_fingerprint_is_refused` |
| the hash cut short | killed | `test_the_audit_row_names_a_restore_file_and_its_hash` |
| addresses from any section | killed | `test_a_secondary_counts_and_a_global_line_does_not` |
| no secondary addresses | killed | the same |
| the record without peers | killed | `test_written_owner_only_read_back_and_gone_once_closed` |
| the record without a hash | killed | the same |
| the record never closed | killed | the same |
| unreadable records dropped | killed | `test_an_unreadable_record_is_named` |
| the render not asked for the inventory's platform | **survived**, then killed | `test_the_file_is_rendered_for_the_platform_the_inventory_gives` (new) |
| the run's record with another file's hash | killed | `test_a_fetch_short_of_the_file_replaces_nothing_naming_both_sizes` |
| the run's record with no addresses | killed | the same |
| the run's record left open | killed | `test_a_departed_device_is_restored_verified_recorded_and_tidied` |
| the run's hold without the fingerprint | killed | `test_a_fetch_short_of_the_file_replaces_nothing_naming_both_sizes` |
| the gate serves what a CLI cannot take | killed | `test_a_file_a_cli_cannot_take_is_refused_naming_its_line_never_raised` |
| that refusal with no reason | killed | the same |
| the fingerprint without the transfer | killed | `test_the_fingerprint_binds_the_file_the_running_read_and_intent` |
| the transfer without the timer | killed | the same |
| the transfer without the responder | killed | the same |
**The result: 36 mutants with the canary; 34 killed at first, the 2 survivors each given a
test and killed.** Neither survivor could serve another file: an unlistable records folder
still refused, as "no record" rather than its own words, and a render asked for another
platform would hash differently and be refused. Each was still a behaviour no test held.

## 2026-12-07: a stopped call recorded in its caller's words (C4324), by hand

**The change:** the gateway's live check (`_capped_send`'s `progress`) takes its caller's
reason from `stop_if` (``stop_if() -> why or ""``), records the closed stream as
"<why>, so the stream was closed", and says "its caller stopped it" when a caller names
none. A person's Stop in the assistant is no longer recorded as a watchdog's bound. The
assistant's `stop_if` names "the person pressed Stop"; the investigation's names "its job was
stopped past its bound". The kind stays `job_stopped`, the stored shape unchanged. Nothing
more leaves the host, no cap or hold moves, and no mask is touched. **The method:** each mutant
one exact replacement, counted to occur once (`c4324_hand.sh`), in a `scripts/nmas-control`
throwaway worktree (the working tree untouched). Then tests/test_ai_live_abort.py,
test_assistant_chat.py, test_fixit_troubleshoot.py, test_ai_gateway.py and
test_ai_gateway_ask.py in CI's interpreter, run 2026-12-07 ~20:2x UTC. Baseline: 173 passed.
| mutant | result | killed by |
| C0 canary: the stop branch raises | killed (2 failed) | `test_a_stream_its_caller_stops_is_closed_in_the_callers_words` |
| M1 the stop ignored | killed (2 failed) | the same |
| M2 the caller's words ignored | killed (1 failed) | the same, the person's case |
| M3 the old watchdog words for every stop | killed (2 failed) | the same |
| M4 the stop's kind not set | killed (2 failed) | the same |
| M5 the assistant hands a bool | killed (1 failed) | `test_a_stop_before_the_next_call_makes_no_call_or_read_and_is_kept_stopped` |
| M6 the investigation hands a bool | killed (1 failed) | `test_its_stop_is_handed_to_the_gateway_in_the_watchdogs_words` |
**The result: 6 mutants with the canary; every one killed.**

## 2026-12-08: a hold and a close told off the host (C2443's last part), by hand

**The change.** Data off the host: `modules/heal_notice.py`'s `actions_due` adds two kinds
of notice to the action ends and the proposals, each in their message shape (`action_facts`)
with its lines withheld as before:
- `_holds_due`: each device's newest decision held by a guard a person resolves, as `held`.
  Its selection is `attention.heal_held_decisions`, which the Needs attention row now reads
  too. Guard 6's newest is told once for the network. The words and What to do are the row's
  (`_held_said`, `heal_held_action`).
- `_cleared_due`: each incident closed whose team was told something to act on (an `asked`
  row, or a `told` row of a `RESOLVES` event), as `cleared`, in its close's own words.

Each is recorded within `NEW_WITHIN_S` and claimed once under its own key (`told_key`). No
halt is told: nothing has written one since 2026-11-17 (`decisions.halt` has no caller).

**The method.** Each mutant was one exact replacement, counted to occur once
(`c2443_hand3.sh`, and `c2443_canary1.sh` for the first canary anchored on its line above,
since its line occurs twice). Each ran in a `scripts/nmas-control` throwaway worktree, the
working tree untouched. Then tests/test_heal_action_records.py
`-k "hold or closes or close_s"` (5 tests) ran in CI's interpreter, 2026-12-08 ~03:4x UTC.

| mutant | result | killed by |
|---|---|---|
| C1 canary: a close's words sent unwithheld (`action_facts`' outcome) | killed (1 failed) | `test_a_close_s_words_withhold_its_incident_s_configuration_lines` |
| C2 canary: a hold's decision words sent unwithheld (its detected) | killed (1 failed) | `test_a_hold_a_person_resolves_is_told_once_as_held_in_its_row_s_words` |
| M1 holds never told | killed (3 failed) | the hold's, the fleet hold's and the replaced hold's |
| M2 a told hold told again | killed (1 failed) | the hold's |
| M3 a hold of the past told | killed (1 failed) | the same |
| M4 a fleet hold never told | killed (1 failed) | `test_a_fleet_hold_is_told_once_for_the_network_on_its_newest_decision` |
| M5 an incident never told is told closed | killed (1 failed) | `test_an_incident_told_to_a_person_is_told_once_when_it_closes` |
| M6 a close of the past told | killed (1 failed) | the same |
| M7 What to do not the row's | killed (3 failed) | the holds' and the close's |
| M8 a hold with an until told | killed (1 failed) | `test_a_hold_replaced_by_a_later_decision_and_one_with_an_until_are_not_told` |
| M9 the outcome line prefixed again | killed (3 failed) | the hold's and both closes' |

On the first run, M6 survived: the window was asserted after the close was told, so the claim
had already skipped it. The assertion now comes before the run.
**The result: 9 mutants with two canaries; every one killed.**

## 2026-12-08: the action ends that said halted, told as a can't-fix (C4493), by hand

**The change.** Data off the host: `heal_notice.ACTION_EVENTS` sends five action ends as
`cant_fix` where they went as `halted` ("self-healing halted"): a bounce reverted, repaired or
NOT RESTORED; a soft clear that reset its session; an approved dampening NOT RESTORED. Nothing
has halted since the operator's decision of 2026-11-17, so they now go to the teams that chose
"can't fix". Their Needs attention rows no longer say "Self-healing on the network is halted
(guard 14) until a person lifts it" (`attention._heal_bounce_rows`, `_heal_clear_rows`,
`_heal_dampening_rows`), and `bounce.HALTS` and `session_clear.HALTS`, read only by those
clauses, are removed. The message's fields, masking and lines withheld are unchanged.

**The method.** Each mutant was one exact replacement, counted to occur once
(`c4493_hand.sh`), in a `scripts/nmas-control` throwaway worktree. Then the aimed tests of
tests/test_heal_action_records.py, test_heal_bounce.py and test_heal_dampening.py
(`-k "each_end_is_told or told_as_a_halt or every_end_but or not_restored_says_no_halt"`,
20 tests) ran in CI's interpreter, 2026-12-08 ~04:0x UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: a bounce NOT RESTORED not told | killed (1 failed) | `test_each_end_is_told_once_as_the_event_its_row_needs[...failed...]` |
| M1 a bounce NOT RESTORED told as halted | killed (2 failed) | the same, and `test_no_action_end_is_told_as_a_halt` |
| M2 a reset clear told as halted | killed (2 failed) | the same two |
| M3 a dampening NOT RESTORED told as halted | killed (1 failed) | `test_no_action_end_is_told_as_a_halt` |
| M4 the bounce row says halted | killed (7 failed) | test_heal_bounce.py `test_every_end_but_bounced_is_one_row` |
| M5 the clear row says halted | killed (5 failed) | `test_every_end_but_cleared_is_one_row` |
| M6 the dampening row says halted | killed (1 failed) | `test_an_approved_change_not_restored_says_no_halt` |

**The result: 6 mutants with the canary; every one killed.**

## 2026-12-08: a person field labelled whatever its shape (C3191), by hand

**The change.** Masking of data off the host. `display_names.as_sent` sent a person field's
value with a space in it as words, so a two-word actor left as recorded. Measured on the host:
14 pieces of Default's heal packs held one, "the agent". Now `display_names.person_of` names
the person a field's value names: the value, or its part before a trailing bracket of words
("alex (host login, not a verified identity)"), or "" for Mercury, nobody, a service or a
label. `as_sent` labels that person and sends the bracket's words with every address in them
labelled (`unnamed`). `evidence_pack.people_in` collects the person the same way, so
`people_labelled` labels the same words in the pack's texts. A service token still leaves by
its own label.

**The method.** Each mutant was one exact replacement, counted to occur once
(`c3191_hand.sh`). Each ran in a `scripts/nmas-control` throwaway worktree, the working tree
untouched, the file put back from its copy before the next. Then
tests/test_ai_requests_carry_no_address.py (`-k "mercury_and_nobody or whatever_its_shape or
naming_no_person or words_after or no_address_is_labelled or service_token"`, 12 tests) ran
in CI's interpreter, 2026-12-08 ~17:5x UTC. The baseline: 12 passed.

| mutant | result | killed by |
|---|---|---|
| C0 canary: a person field sent as recorded | killed (7 failed) | `test_a_person_who_is_no_address_is_labelled_where_only_a_person_field_names_them` and six more |
| M1 the bracket never split | killed (6 failed) | `test_mercury_and_nobody_are_never_labelled`, `test_a_person_field_is_labelled_whatever_its_shape[...host login...]` |
| M2 every actor a person | killed (6 failed) | `test_a_person_field_naming_no_person_is_sent_as_recorded[...]`, the service token's |
| M3 a person never labelled | killed (7 failed) | the same as the canary |
| M4 the bracket's words dropped | killed (5 failed) | `test_the_words_after_a_person_field_s_actor_name_no_person` and four more |
| M5 the bracket's words sent unmasked | killed (1 failed) | `test_the_words_after_a_person_field_s_actor_name_no_person` |
| M6 `people_in` skips a value with a space | killed (4 failed) | `test_a_person_field_is_labelled_whatever_its_shape[the agent-the agent]` and three more |
| M7 `people_in` collects the whole value, bracket and all | killed (2 failed) | `test_a_person_field_is_labelled_whatever_its_shape[...host login...]` |
| M8 a service token labelled as a person | killed (1 failed) | `test_a_service_token_leaves_as_its_service_label_never_a_person_s` |
| M9 the split keeps the bracket's space in the actor | killed (5 failed) | `test_mercury_and_nobody_are_never_labelled` and four more |

On the first run, M8 survived: no test sent a service token through `as_sent`. The service
token's test was added, and every mutant was run again.
**The result: 9 mutants with the canary; every one killed.**

## 2026-12-10: a provider error of any shape is said (C2088), by hand

**The change.** The AI adapter's send, whose error words leave the provider's answer for the
record and the screen. `anthropic_adapter._error_words` raised AttributeError on an error body
whose `error` is a string, so the failure escaped the adapter and the gateway recorded the
call at its worst case. It now says an error of any shape and never raises: an `error` object
as its type and message (as before), any other `error` as its own text cut at 200 characters,
and a body that is not an object as the response's text cut at 200. Every form is still masked
by `redact_egress` and cut at 300, as before.

**The method.** Each mutant was one exact replacement, counted to occur once
(`c2088_hand.py`). All ran in one `scripts/nmas-control` throwaway worktree, the working tree
untouched, with the file put back from its copy, and compared byte for byte, before the next.
Then tests/test_anthropic_adapter.py (46 tests) ran in CI's interpreter, 2026-12-11 ~00:2x
UTC. The baseline: 46 passed.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `_error_words` raises first | killed (34 failed) | every refusal's words, `test_each_refusal_is_its_kind_with_its_words_status_attempts_and_headers[...]` and more |
| M1 an `error` object never read as one | killed (16 failed) | the same refusals' words |
| M2 an object body's other `error` never said | killed (5 failed) | `test_an_error_of_any_shape_is_said_as_its_text_and_never_raises[error-a-string]`, `[error-a-list]`, `[error-a-number]` and more |
| M3 a null `error` said as "None" | killed (2 failed) | `test_the_error_words_are_the_providers_type_and_message[...]`, `[error-null]` |
| M4 the body's shape not asked before `.get` | killed (3 failed) | `[body-a-list]`, `[body-a-string]`, `test_a_body_that_is_not_json_is_its_first_200_characters` |
| M5 an `error` string not cut at 200 | killed (1 failed) | `test_an_error_string_is_its_first_200_characters` |
| M6 a body that is not JSON read as an empty object | killed (1 failed) | `test_a_body_that_is_not_json_is_its_first_200_characters` |
| M7 a non-object body's text not cut at 200 | killed (1 failed) | `test_a_body_that_is_not_json_is_its_first_200_characters` |

**The result: 7 mutants with the canary; every one killed.**

## 2026-12-11: a provider failure that processed nothing is retried, a read timeout once and said (C1987), by hand

**The change.** The AI adapter's send, which reaches the provider. It retried only a 429 and a
529. Now, as the operator ordered (2026-10-27):

- A 500, 502, 503 or 504 is retried the way a 429 is (`RETRIED_STATUSES`), with the same
  `MAX_RETRIES`, `retry-after` and 20 s ceiling.
- A connection error, a connect timeout among them, is retried, waiting 1 s and then 2 s.
- A read timeout is sent once more at most (`READ_TIMEOUT_RETRIES`), since the provider may
  have taken the request.
- Every reply and every error carries its `retries`, and `may_bill_twice` when a request was
  sent again after a read timeout. The gateway writes both into the call's record (`_retried`)
  for an answer, a refusal and a broken stream.
- `send_bound_s` is unchanged: it was always `MAX_RETRIES + 1` attempts.

**The method.** Each mutant was one exact replacement, counted to occur once
(`c1987_hand.py`). All ran in one `scripts/nmas-control` throwaway worktree, the working tree
untouched. Each file was put back from its copy and compared byte for byte before the next
mutant. tests/test_anthropic_adapter.py and tests/test_ai_gateway.py (121 tests) ran in CI's
interpreter, 2026-12-11 ~17:3x UTC. The baseline: 121 passed.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `send` raises first | killed (51 failed) | `test_one_request_carries_the_body_its_three_headers_and_the_timeout` and more |
| M1 only 429 and 529 retried | killed (8 failed) | `test_a_provider_failure_that_processed_nothing_is_retried_as_a_429_is[500]`, `[502]`, `[503]` and more |
| M2 504 left out | killed (1 failed) | `…retried_as_a_429_is[504]` |
| M3 two read timeouts retried | killed (2 failed) | `test_a_second_read_timeout_is_not_sent_again`, `test_no_answer_and_no_route_say_which[...]` |
| M4 no read timeout retried | killed (6 failed) | `test_a_read_timeout_is_sent_once_more_and_says_it_may_be_billed_twice` and more |
| M5 the read-timeout limit not asked | killed (2 failed) | `test_a_second_read_timeout_is_not_sent_again` and more |
| M6 a connect timeout said to bill twice | killed (1 failed) | `test_a_connection_error_is_retried_and_bills_nothing_twice[...ConnectTimeout]` |
| M7 a connection error not retried | killed (3 failed) | `…bills_nothing_twice[...ConnectionError]` and more |
| M8 a read timeout's resend not said | killed (5 failed) | `test_a_read_timeout_is_sent_once_more_and_says_it_may_be_billed_twice` and more |
| M9 an error's wait fixed at 1 s | killed (2 failed) | `test_a_connection_error_is_retried_and_bills_nothing_twice[...]` |
| M10 an error says "may bill twice" for any read timeout, resent or not | killed (1 failed) | `test_a_read_timeout_never_resent_bills_nothing_twice` |
| M11 a reply never says it may bill twice | killed (2 failed) | the adapter's and the gateway's read-timeout tests |
| M12 a reply drops its retries | killed (8 failed) | `…retried_as_a_429_is[...]` and more |
| M13 an error drops its retries | killed (6 failed) | `test_a_503_waits_what_retry_after_says_and_its_last_says_its_attempts` and more |
| M14 a 5xx raised as an overload | killed (2 failed) | the 503 test, `test_a_failure_after_retries_says_them_and_a_first_answer_says_none` |
| M15 a status retry not kept | killed (8 failed) | `…retried_as_a_429_is[...]` and more |
| M16 the last failure never says its attempts | killed (4 failed) | `test_no_answer_and_no_route_say_which[...]` |
| M17 a workspace limit drops its retries | killed (1 failed) | `test_a_workspace_limit_and_a_broken_stream_after_a_retry_carry_the_retries` |
| M18 a broken stream drops its retries | killed (2 failed) | the same, `test_a_broken_stream_after_a_retry_says_the_retry_in_its_record` |
| M19 the record says retries on a first answer | killed (1 failed) | `test_a_failure_after_retries_says_them_and_a_first_answer_says_none` |
| M20 the record always says it may bill twice | killed (1 failed) | the same |
| M21 a refusal's record drops its retries | killed (1 failed) | the same |
| M22 an answer's record drops its retries | killed (1 failed) | `test_a_retried_answer_says_its_retries_and_may_be_billed_twice_in_its_record` |
| M23 a broken stream's record drops its retries | killed (1 failed) | `test_a_broken_stream_after_a_retry_says_the_retry_in_its_record` |

**The result: 23 mutants with the canary; every one killed.**

## 2026-12-12: only what the asking network may still carry is sent again (C4449), by hand

**The change.** The assistant's follow-up, which sends the person's earlier exchanges to the
provider (egress). It sent the whole conversation, whatever network each exchange was asked from
and whichever data classes were on then. Now:

- Each kept exchange records what it was sent under: the network and the person classes on for
  it at that moment (`assistant_threads.keep`'s `sent`, passed by `finish`, from
  `assistant_turns.classes_on`).
- `assistant_turns.work` sends again only the exchanges `may_resend` allows: the same network,
  and every class the exchange was sent under still on now. An exchange kept before this (no
  `sent`) is not sent again.

**The aimed tests:** tests/test_assistant_network_reads.py, run in a throwaway worktree of the
working tree (`scripts/nmas-control`), CI's interpreter, 2026-12-12 ~03:2x UTC. The baseline: 24
passed. The first run, 23 passed, left M9 alive: no test ran `finish` itself, so a `finish`
that dropped `sent` went unseen. `test_a_finished_turn_keeps_it_on_the_row` was added (a turn
begun and finished, its row read back), and the run below is the second.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `work` raises after the filter | killed (5 failed) | `test_a_press_sends_the_conversation_so_far` and more |
| M1 the filter removed | killed (3 failed) | `test_an_exchange_from_another_network_is_not_sent`, `…a_class_now_off…`, `…kept_before_it_recorded_this…` |
| M2 a row without `sent` is sent again | killed (1 failed) | `test_an_exchange_kept_before_it_recorded_this_is_not_sent` |
| M3 the network not compared | killed (1 failed) | `test_an_exchange_from_another_network_is_not_sent` |
| M4 the classes not compared | killed (1 failed) | `test_an_answer_made_while_a_class_now_off_was_on_is_not_sent` |
| M5 the subset reversed | killed (1 failed) | the same |
| M6 every class counted as on | killed (2 failed) | the same, `test_the_exchange_is_kept_with_what_it_was_asked_with` |
| M7 the turn records no classes | killed (2 failed) | the same two |
| M8 `work` finishes without `sent` | killed (1 failed) | `test_the_exchange_is_kept_with_what_it_was_asked_with` |
| M9 `finish` keeps without `sent` | killed (1 failed) | `test_a_finished_turn_keeps_it_on_the_row` |
| M10 `keep` never writes `sent` | killed (2 failed) | `test_the_conversation_keeps_it_on_the_row`, `test_a_finished_turn_keeps_it_on_the_row` |
| M11 `keep` writes no classes | killed (2 failed) | the same two |
| M12 `keep` writes no network | killed (2 failed) | the same two |

**The result: 12 mutants with the canary; every one killed (M9 after the test it showed
missing).** After it, the first gate found `sent` carried to the panel's template and
undrawn; `assistant_threads.as_drawn` now leaves it out of what the panel and a finished
turn draw. That touches no line a mutant above changed and nothing the call is sent: the
filter reads `read()`'s rows, which keep `sent`.

## 2026-12-13: a secret inside a modelled line is a reference in intent (C2075), by hand

**The change.** The parsers' extraction, whose `secrets` the extraction moves into the
credential store, and which keeps every other value out of intent (committed and pushed):
`BaseParser._ref_modelled_secrets` makes each value in a secret position inside a modelled
line kept whole a `modelled_<label>_<digest>` reference, through `_reference_values` (the
unmodelled pass's own reference maker, moved out of `_ref_unmodeled_secrets` unchanged); an
unmodelled server block's digits-only key is read with its header (`_child`); the shipped
template prints each such field through `resolve_secrets`.

**The aimed tests:** tests/test_unmodeled_secrets.py and tests/test_keep_device.py, run with
`-x` in a throwaway worktree of the working tree (`scripts/nmas-control`), CI's interpreter,
2026-12-13 between 00:44 and 00:50 UTC, each mutant applied by exact replacement and the files restored and
compared byte for byte after. The baseline: 118 passed. The first run, 26 mutants, left three
alive: the marker skip in `_reference_values` (`redact` never reads a reference as a value, so
it was dead and is removed), the pad for an unindented child in `_child` (a parsed child is
always indented, so it was dead and is removed, the match now requiring the indent), and M14
below; and it showed a fourth mutant (M17, the context dropped from a name) alive until
`test_two_ports_each_with_its_own_key_keep_both` was added. The run below is the second, on
the final code.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `_ref_modelled_secrets` raises | killed (2 failed, 2 errors) | `test_two_lines_differing_only_in_their_secret_share_each_reference` and more |
| M2 the interface's OSPF field not read | killed (4 failed) | `test_the_committed_intent_holds_no_planted_value` |
| M3 the OSPF field read without its `ip ospf ` prefix | killed (4 failed) | `test_two_ports_each_with_its_own_key_keep_both` |
| M4 the OSPFv3 field not read | killed (2 failed) | `test_the_committed_intent_holds_no_planted_value` |
| M5 the VRRP field not read | killed (2 failed) | the same |
| M6 an OSPF process's settings not read | killed (2 failed) | the same |
| M7 an OSPFv3 process's lines not read | killed (2 failed) | the same |
| M8 BGP neighbors not read | killed (2 failed) | the same |
| M9 a terminal line's settings not read | killed (2 failed) | the same |
| M10 SNMP settings not read | killed (2 failed) | the same |
| M11 an SNMP host's options not read | killed (2 failed) | the same |
| M12 named `unmodeled_` | killed (3 failed) | `test_two_ports_each_with_its_own_key_keep_both` |
| M13 the referenced text dropped (the item kept) | killed (2 failed) | `test_the_committed_intent_holds_no_planted_value` |
| M14 every field rewritten, present or not | **equivalent** | every holder carries its field (`INTERFACE_DEFAULTS`' `ospf`, `ospfv3` and `vrrp`, the OSPF pack's `settings`, OSPFv3's `raw`, BGP's `neighbors`, a line's `settings`), so an empty list is rewritten as itself |
| M15 a server block's digits-only key not read with its header | killed (2 failed) | `test_the_committed_intent_holds_no_planted_value` |
| M17 the block header dropped from the name | killed (2 failed) | `test_two_ports_each_with_its_own_key_keep_both` |
| M18 the modelled pass not run | killed (4 failed) | the same |
| T1 to T7: each template field printed without `resolve_secrets` (an interface's OSPF, OSPFv3 and VRRP lines, OSPF settings, OSPFv3 lines, BGP neighbors, a line's settings) | each killed (2 or 3 failed) | `test_the_device_s_configuration_round_trips_unchanged`, `test_two_ports_each_with_its_own_key_keep_both` |

**The result: 23 mutants with the canary; 22 killed and one equivalent (M14), after the two
dead branches the first run found were removed and the test it showed missing was added.**

## 2026-12-13: Keep's value check takes the leak check's floor and names where a value stands (C4530), by hand

**The change.** `modules/nsot/keep.py` `values_in_clear` (the irreversible tier's: it judges
whether a value Keep would commit stands in clear) skips a value shorter than
`hostvars.MIN_CHECKABLE_SECRET` (8). The commit's own leak check (`hostvars.assert_no_secret_values`)
already skips such values. A value found is now named with the intent's line and the field
`hostvars._locate` names, which is built never to print the value. The cause: on the host, Keep
refused r3 and r4 because their 6-character SNMP community stood as a word in an interface's
description.

**The run.** Each mutant was applied by exact replacement in a throwaway worktree
(scripts/nmas-control; the scripts are in the session's scratch: `c4530_hand_check.sh`,
`c4530_mutants.json`, `c2075_mutate.py`). Each was run against tests/test_keep_device.py and
tests/test_hostvars_secrets.py. The file was restored byte for byte after each. Run
2026-12-13 02:27 to 02:29 UTC, after a first run left M4 alive. The test's two-value line was
a TACACS line, whose first value `redact` reads as 27 characters. It became an SNMPv3 user's
line: auth 7 characters, then priv 8.

| mutant | result | killed by |
|---|---|---|
| C0 canary: `values_in_clear` returns nothing | killed (1 failed) | `test_a_value_is_found_only_as_a_whole_token` |
| M1 the floor removed | killed (1 failed) | `test_a_value_shorter_than_the_leak_check_s_floor_is_not_looked_for` |
| M2 the floor's `<` as `<=` (a value at 8 skipped) | killed (1 failed) | the same |
| M3 the floor lowered by 2 | killed (1 failed) | the same |
| M4 a short value ends its line (`break` for `continue`) | killed (1 failed) | the same (its SNMPv3 line) |
| M5 the place dropped from the words | killed (1 failed) | `test_a_value_is_found_only_as_a_whole_token` |
| M6 the line number off by one | killed (1 failed) | the same |
| M7 the field always "(list item)" | killed (1 failed) | `test_a_value_shorter_than_the_leak_check_s_floor_is_not_looked_for` |
| M8 the capture's line returned unmasked | killed (1 failed) | `test_a_value_is_found_only_as_a_whole_token` |
| M9 the found test inverted | killed (2 failed) | the same |

**The result: 10 mutants with the canary, all killed.**

## 2026-12-19: the credential store refuses a write made as the AI (C3766), by hand

**The change.** `modules/credentials.py` `_save` is the one write path every credential writer
passes through. It is the irreversible tier's because it writes secret values. Before it
writes, it asks `identity.ai_refusal`. If the AI is acting (`identity.as_ai`, or an AI identity
carried into a job), `_save` refuses with `RefusedForTheAI`. The refusal names the entries the
write would have changed (`_key_changes`, names only) and nothing is written. A person's write
is unchanged.

**The run.** Each mutant was applied by exact replacement, one match asserted, in a throwaway
worktree (scripts/nmas-control). The scripts are in the session's scratch: `c3766_mutate.py`
and `c3766_hand_check.sh`. Each mutant was run against tests/test_ai_store_refusals.py and
tests/test_credential_store_integrity.py, 26 tests. Run 2026-12-19 03:40 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: the refusal's words never asked for (`why = ""`) | killed (1 failed) | `TestCredentialStore::test_every_writer_as_the_ai_is_refused_with_nothing_written` |
| M1 the check inverted (`if not why`) | killed (every person's write refused) | tests/test_credential_store_integrity.py's writes, among them `test_a_fresh_install_with_no_store_saves_its_first_profile_and_override` |
| M2 the refusal logged, never raised | killed (1 failed) | `test_every_writer_as_the_ai_is_refused_with_nothing_written` |
| M3 the entries dropped from the words | killed (1 failed) | the same |
| M4 the check moved after the write | killed (1 failed) | the same (the store's bytes changed) |
| M5 raised as a plain `RuntimeError` | killed (1 failed) | the same |

**The result: 5 mutants with the canary, all killed.**

## 2026-12-19: a rotation that died on a device still being onboarded is settled (C1214), by hand

**The change.** `modules/nsot/credential_rotation.py` `recover_staged` stores a secret value, so it
is the irreversible tier's. A device still being onboarded has no inventory row, so `_pending_row`
builds one from the onboarding's own record. The password the device accepts is then written to the
device override, where Verify reads it. `modules/job_health.py` names Verify, never Persist, for
such a device.

**The run.** Each mutant was applied by exact replacement, one match asserted, in a throwaway
worktree (scripts/nmas-control), and the file put back after it. The script is in the session's
scratch: `c1214_hand.py`. Each was run against tests/test_rotation_recover.py, 28 tests. The first
run left M4, M5 and M6 alive, and their tests were written then. Final run 2026-12-19 20:06 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: a pending device never found | killed (6 failed) | `TestAPendingOnboardingsRotationIsSettled`'s tests, among them `test_accepted_is_recorded_where_verify_reads_it` |
| M1 recorded to the inventory file | killed (1 failed) | `test_accepted_is_recorded_where_verify_reads_it` |
| M2 a saved config passed for a pending device | killed (1 failed) | the same |
| M3 a promoted device taken as pending | killed (1 failed) | `test_with_nothing_to_ask_with_no_device_is_asked`, its promoted case |
| M4 a login that is not the device's own | killed (1 failed) | the same test, its shared-login case |
| M5 an adoption's staged password taken | killed (1 failed) | the same test, its adoption case |
| M6 only the manifest's first address asked | killed (1 failed) | `test_a_ztp_devices_reserved_address_answers_for_it` |
| M7 the only copy cleared before the record | killed (2 failed) | `test_a_record_that_fails_keeps_the_only_copy` and the inventory device's |
| M8 the record does not say the device is being onboarded | killed (3 failed) | `test_the_row_after_it_names_verify_and_never_persist` and the two save cases |
| M9 Persist named for a pending device | killed (1 failed) | `test_the_row_after_it_names_verify_and_never_persist` |

**The result: 10 mutants with the canary, all killed.**

## 2026-12-19: an evaluation's call names its case (C1784), by hand

**The change.** `modules/ai/triggers.py` is the check every AI call passes before anything is sent.
An evaluation's trigger may now carry `case`, the case it asks. It is checked to be an id, of the
shape a run's is, and kept on the call's row. Nothing more reaches the provider: the trigger is the
record's, and no line of `gateway.py` changed.

**The run.** Each mutant was applied by exact replacement, one match asserted, in a throwaway
worktree (scripts/nmas-control), and the file put back after it. The script is in the session's
scratch: `ctl14.py`. Each was run against tests/test_ai_triggers.py. The first run left M2 alive;
its test was written then, and the whole set run again. Run 2026-12-19 23:30 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: a run of any shape taken | killed | `test_an_evaluation_without_a_run_is_refused` |
| M1 a case of any shape taken | killed | `test_a_case_that_is_not_an_id_is_refused_before_anything_is_sent` |
| M2 a case that is a number taken | killed | the same, its number case |
| M3 the case dropped from the record | killed | `test_an_evaluation_s_call_names_its_case_on_the_record` |
| M4 the caller never names it | killed | the same |
| M5 case 0 taken as no case | killed | the same, its zero case |
| M6 the run's one trigger changed in place | killed | `test_one_run_s_trigger_serves_each_case_and_is_left_as_it_was` |
| M7 a person's row read as having a case | killed | `test_only_an_evaluation_s_row_has_a_case` |

**The result: 8 mutants with the canary, all killed.**

## 2026-12-20: an unanswered SDN incident is told to its network's team (C2128), by hand

**The change.** A new notice leaves the host: `modules/sdn/escalation.py` sends the event
`sdn_unanswered` through `notify.delivery.deliver_event`, the one sender, whose event check, egress
mask and secret check are unchanged. It carries the incident's id, the network's name, the rule's
title, the source's address (an attack's target and its number of sources), how long it has waited,
the response's label and Mercury's own link: no flow, no controller address, no configuration line.
It goes only to the team the network's Who is told names, only for the choice that covers it.
`notify/once.py` holds what was told; self-healing's two notices use it in place of their own copies.

**The run.** Each mutant was applied by exact replacement, one match asserted, in a throwaway
worktree (scripts/nmas-control), and the file put back after it. The scripts are in the session's
scratch: `ctl28.py`, `ctl28b.py`. Run 2026-12-20 01:13 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: sent under another choice | killed | 7 tests of tests/test_sdn_escalation.py |
| 1 told before its time | killed | `test_it_is_told_once_at_its_network_s_time_and_the_row_says_who` |
| 2 the wait off by one | killed | the same, and 5 more |
| 3 an unknown threshold waits | killed | `test_a_threshold_not_known_tells_rather_than_waits` |
| 4 each incident of an attack its own message | killed | `test_an_attack_s_incidents_are_one_message` |
| 5 recorded as told with no team named | killed | `test_with_no_team_nothing_is_recorded_so_one_named_later_is_told` |
| 6 a failed delivery called told | killed | `test_a_notice_nothing_took_is_said_and_not_sent_again_every_read` |
| 7 no team named, unsaid | killed | `test_an_incident_unanswered_past_the_threshold_escalates_to_danger` |
| 8 the reader sends it itself | killed | `test_the_reader_tells_after_its_read_and_is_never_held_up` |
| 9 two passes at once | killed | the same |
| 10 the link is not the row's | killed | `test_the_link_opens_the_incident_s_own_row` |
| 11 told again | killed | `test_it_is_told_once_at_its_network_s_time_and_the_row_says_who` |
| 12 an answered one never forgotten | killed | `test_an_answered_incident_is_forgotten_and_a_new_one_told` |
| 13 one not sent kept as told | killed | `test_one_not_sent_is_asked_again_and_an_unreadable_record_is_none` |
| 14 the record never written | killed | `test_a_raise_is_told_once_to_every_team_and_again_after_a_clear` |
| 15 the reader never tells | killed | `test_the_reader_tells_after_its_read_and_is_never_held_up` |

**The result: 16 mutants with the canary, all killed.**

## 2026-12-20: what SDN AUTO did by itself is told to its network's team (C1999, in part), by hand

**The change.** Two new notices leave the host, through `notify.delivery.deliver_event`, the one
sender, whose event check, egress mask and secret check are unchanged. `modules/sdn/auto_notice.py`
words them: `sdn_auto` (a detection AUTO answered) carries the network's name, the rule's title,
the source's address, the response's label and how it ended; `sdn_auto_off` (AUTO turned itself
off) carries its own recorded reason. Neither carries a flow, a datapath, a controller's address
or a configuration line. Each goes only to the team the network's Who is told names, only under
the choice that covers it, once, and only for the last day. `sdn/escalation.py`'s sender is one
function (`told`) for these two and the unanswered incident's.

**The run.** Each mutant was applied by exact replacement, one match asserted, in a throwaway
worktree (scripts/nmas-control), and the file put back after it. The scripts are in the session's
scratch: `ctl34.py`, `ctl36.py`. Run 2026-12-20 03:23 UTC. Mutant 11 survived the first run: the
attack's test read that its count was said and not that one source was left out. The test now
refuses one, and the mutant dies.

| mutant | result | killed by |
|---|---|---|
| C0 canary: nobody is told | killed | 5 tests of tests/test_sdn_auto_notice.py |
| 1 told under another choice | killed | `test_its_own_choice_decides`, and 3 more |
| 2 AUTO off told under another choice | killed | `test_it_is_told_once_with_why` |
| 3 a person's response told | killed | `test_a_persons_response_is_not` |
| 4 an old answer told | killed | `test_yesterdays_is_not_told_to_a_team_named_today` |
| 5 AUTO turned on told as off | killed | `test_a_person_turning_it_on_is_not`, and 1 more |
| 6 an unreadable record read as none | killed | `test_a_record_that_cannot_be_read_stops_no_other_notice` |
| 7 one kind stops the other | killed | the same |
| 8 the source left out | killed | `test_it_is_told_once_with_what_was_done_and_how_it_ended` |
| 9 how it ended left out | killed | `test_each_end_is_said`, and 1 more |
| 10 one record for both kinds | killed | `test_it_is_told_once_with_what_was_done_and_how_it_ended`, and 1 more |
| 11 an attack's one source named | killed, after the test was tightened | `test_an_attack_s_incidents_are_one_message` |

**The result: 12 mutants with the canary, all killed, one after its test was tightened.**

## 2026-12-20: a switch for each AI feature a person presses, and the steps that allow hosted AI (C1953), by hand

**What changed on the tier.** The gateway asks one more question before a call that is not a
background one: is this feature's own switch on (`gateway._switched_off`, `pressed.refusal`)?
It is asked after hosted AI's allowance and before the key is read, in `ask` and in the count of
a prompt, which is a request to the provider too. A background call is asked its network's own
switch, as before. Nothing about what is sent, masked or capped changed. Allowing hosted AI
(`installation_settings.ai_allow`) now also needs a stored key and the cost terms accepted, so
it refuses where it did not and allows nowhere new.

**The run.** Each mutant was applied by exact replacement, one match asserted, in a throwaway
worktree (scripts/nmas-control), and the file put back after it. The script is in the session's
scratch: `ctl40.py`. Run 2026-12-20 04:01 UTC.

| mutant | result | killed by |
|---|---|---|
| C0 canary: no press is refused by its switch | killed | 12 tests of tests/test_ai_pressed.py |
| 1 a call does not ask the switch | killed | 11 of the same |
| 2 the count does not ask it | killed | `test_a_feature_turned_off_has_no_prompt_counted` |
| 3 a background call asked the person's switch | killed | `test_a_background_call_is_its_own_switch_s_alone` |
| 4 anything but False is on | killed | `test_only_a_stored_true_is_on`, every case |
| 5 unreadable read as on | killed | `test_settings_that_cannot_be_read_leave_it_off_and_say_so` |
| 6 two features share a switch | killed | `test_every_pinned_task_is_switched_or_says_what_holds_it`, and 2 more |
| 7 a task left without a switch | killed | the same |
| 8 the control does not ask | killed | `test_the_control_says_it_in_the_gateway_s_order_and_links_the_card`, and 1 more |
| 9 the control links another card | killed | the same two |
| 10 no key needed to allow AI | killed | `test_a_step_not_done_keeps_hosted_ai_off_and_is_named`, and 1 more |
| 11 the terms not needed | killed | the same, 3 cases, and 1 more |
| 12 any value accepts the terms | killed | the same, its "yes" case |
| 13 the provider's limit read as the terms | killed | the same, its limit case |
| 14 the terms stored in the allowance | killed | `test_the_record_says_what_was_accepted_and_the_stored_allowance_does_not`, and 2 more |
| 15 the limit said whatever was ticked | killed | the same |
| 16 only the first missing step named | killed | `test_every_step_missing_is_named_at_once` |

**The result: 17 mutants with the canary, all killed.**

## 2026-12-20: the AI calls record's rows, kept on disk between starts (C1980), by hand

The spending caps sum the rows a process keeps of this record, so a start that takes them from
a copy must take exactly the record's. `records_migrate.kept_seed` and `kept_save`,
`ai.calls.warm`; tests/test_ai_calls_kept_between_starts.py, each mutant alone in a throwaway
worktree (`scripts/nmas-control`).

| Mutant | Result | By |
|---|---|---|
| canary: the copy's rows are not kept | killed | `test_it_parses_only_what_was_appended_since_and_reads_the_same`, and 1 more |
| 1 the record's identity not compared | killed | `test_it_is_refused_and_written_again`, the record replaced |
| 2 the bytes before the copied end not compared | killed | the same, the record rewritten |
| 3 the keys left out not compared | killed | `test_one_that_left_out_other_keys_is_refused` |
| 4 the copy's row count not compared | killed | `test_it_is_refused_and_written_again`, a row gone |
| 5 the copied end taken as the record's start | killed | `test_it_parses_only_what_was_appended_since_and_reads_the_same`, and 1 more |
| 6 every row added again at each start | killed | `test_each_start_adds_its_new_rows_alone` |
| 7 a current copy written again | killed | the same |
| 8 a damaged copy added to, never replaced | killed | `test_it_is_refused_and_written_again`, a torn row and a row gone |
| 9 the copy never used | killed | 10 tests |
| 10 the requests copied too | killed | `test_the_copy_holds_no_request_and_is_the_owners_alone`, and 9 more |
| 11 the copy readable by anyone | killed | the same |
| 12 a copy that cannot be written stops the start | killed | `test_one_that_cannot_be_written_leaves_the_start_as_it_was` |
| 13 a row that will not parse stops the start | killed | `test_it_is_refused_and_written_again`, a torn row, and 1 more |

**The result: 14 mutants with the canary, all killed.**

## 2026-12-20: an IPv6 neighbour the device won't look up by address (C2681), by hand

When a device refuses `show ipv6 neighbors <address>`, Mercury reads its whole table and hands
the model that neighbour's row alone, so what is checked is that nothing else in the table
leaves. `router_reads.nd_address`, `_nd_entry`, `_with_device_forms`, and the diagnosis
runbook's form (`diagnose_reach._next_hop_read`); tests/test_ai_engineer_reads.py and
tests/test_heal_diagnose_reach.py, each mutant alone in a throwaway worktree
(`scripts/nmas-control`).

| Mutant | Result | By |
|---|---|---|
| canary: the table is never asked | killed | `test_a_switch_that_takes_no_address_is_read_by_its_table`, both cases |
| 1 the whole table handed on | killed | the same |
| 2 asked again though the device answered | killed | the same, and the traceroute's two |
| 3 no entry, and nothing said | killed | the same, the case with no entry |
| 4 a refused table handed on as the answer | killed | the same, both cases |
| 5 an interface's name read as an address | killed | `test_a_neighbour_asked_by_address_is_told_from_the_table` |
| 6 the runbook asks IOS by address | killed | `test_ipv6_followed_hop_by_hop_on_s1_s_real_answers`, and 1 more |
| 7 the runbook gives the interface form an address | killed | the same, and 2 more |
| 8 any neighbour counted as the next hop | killed | `test_a_switchs_unresolved_ipv6_next_hop_is_found_in_its_interfaces_table` |

**The result: 9 mutants with the canary, all killed.**

## 2026-12-20: a rotated login kept where a NetBox network's device signs in from (C1876, C1878, C1468), by hand

A rotation on a network whose inventory is NetBox's records the new login as the device's own on
Credentials, and the held inventory uses it at once; the manifest follows the inventory's names.
`credential_rotation._commit`, `_distinct_enable_secret` and `consumer_report`;
`inventory._logins_kept_current`; `manifest.follow_inventory`, `find_by_netbox_id` and
`record_pending_rename`; `repo.resolve_identity`; `device._sync_manifest_platforms`;
tests/test_netbox_inventory_followed.py, each mutant alone in a throwaway worktree
(`scripts/nmas-control`).

| Mutant | Result | By |
|---|---|---|
| canary: the row written as before | killed | `test_it_is_the_devices_login_at_once`, and 3 more |
| 1 the enable secret dropped | killed | `test_an_enable_secret_of_its_own_is_kept` |
| 2 a copy of the old password kept as the enable secret | killed | `test_a_copy_of_the_old_password_is_not` |
| 3 the preview names the list's row | killed | `test_the_preview_says_where_it_is_kept` |
| 4 the new login waits for NetBox's next refresh | killed | `test_it_is_the_devices_login_at_once`, and 4 more |
| 5 logins resolved on every read | killed | `test_an_unchanged_store_resolves_nothing_again` |
| 6 a device found by its key alone | killed | `test_a_device_keyed_by_its_uid_is_found_by_its_netbox_id`, and 2 more |
| 7 two entries recording one id: the first taken | killed | `test_two_entries_recording_one_id_answer_none` |
| 8 a rename noted again at every refresh | killed | `test_it_is_committed_as_mercury_and_only_once` |
| 9 a name put back leaves its rename noted | killed | `test_a_name_put_back_withdraws_the_rename` |
| 10 another run's uncommitted change committed | killed | `test_its_own_commit_carries_both` |
| 11 never committed | killed | `test_it_is_committed_as_mercury_and_only_once`, and 2 more |
| 12 a commit that failed unsaid | killed | `test_a_commit_that_fails_is_said_and_costs_no_refresh` |
| 13 a save finds its device by address alone | killed | `test_a_save_after_the_name_and_address_both_changed_finds_the_device` |
| 14 a local network's manifest not followed | killed | `test_it_is_committed_with_the_inventory` |

**The result: 15 mutants with the canary, all killed.**

## 2026-12-20: devices' logins carried when a network's inventory changes source (C1879, C1893), by hand

Saving another inventory source moves each device's own login to where the new source reads it,
each read back before the change stands. `login_carry.plan` and `apply`; `network_source.apply`,
`_bound` and `_logins`; `credentials.set_device_overrides`; tests/test_login_carry.py, each
mutant alone in a throwaway worktree (`scripts/nmas-control`).

| Mutant | Result | By |
|---|---|---|
| canary: nothing moved to NetBox's side | killed | `test_each_device_signs_in_as_before`, and 5 more |
| 1 nothing moved back | killed | `test_a_password_rotated_meanwhile_comes_back`, and 1 more |
| 2 an older login on Credentials wins | killed | `test_a_stale_login_on_credentials_is_replaced_and_named`, and 1 more |
| 3 another network's device given this one's login | killed | `test_an_address_another_netbox_network_uses_is_left` |
| 4 a copy of the password kept as an enable secret | killed | 1 test |
| 5 the enable secret lost going back | killed | `test_a_password_rotated_meanwhile_comes_back` |
| 6 the confirm not bound to the logins | killed | `test_each_device_signs_in_as_before`, and 8 more |
| 7 bound to the list's side alone | killed | `test_a_login_that_changed_since_the_preview_refuses` |
| 8 the source not put back when a login cannot move | killed | `test_logins_that_cannot_move_leave_the_source_as_it_was` |
| 9 a login written and not read back | killed | the same, and 2 more |
| 10 logins moved by any change of the source's settings | killed | `test_a_change_of_filters_alone_moves_no_login`, once it asserted that the change is saved and its record names no device; it survived before |
| 11 the record names none | killed | `test_the_record_names_the_devices_and_no_value` |
| 12 an empty login moved | killed | `test_each_device_signs_in_as_before`, and 3 more |
| 13 the preview says the default profile for every device | killed | `test_the_preview_says_how_and_writes_nothing` |
| 14 devices NetBox lacks not named | killed | the same |
| 15 one login of several written | killed | `test_each_device_signs_in_as_before`, and 6 more |

**The result: 16 mutants with the canary, all killed.** Mutant 10 was run again with the canary
after its test was made stronger.

## 2026-12-20: a read-only account's new password held pending its rollout (C3427), by hand

A replaced read-only password is held sealed beside the current one, masked by value from the
moment it is held, never returned, and current only once promoted. `credentials.set_read_account_pending`,
`read_pending_login`, `promote_read_pending`, `drop_read_pending`, `_check_read_password`,
`read_accounts` and the read-only accounts' part of `device_credential_values`;
tests/test_read_only_account.py, each mutant alone in a throwaway worktree of a snapshot of the
working tree, run 20:3x UTC.

| Mutant | Result | By |
|---|---|---|
| canary: the pending field renamed in `read_accounts` | killed | `test_held_sealed_masked_and_the_current_one_still_used`, and 1 more |
| 1 the pending password stored in plaintext | killed | `test_held_sealed_masked_and_the_current_one_still_used` |
| 2 the pending password not masked by value | killed | the same |
| 3 `read_accounts` returns the pending value | killed | the same |
| 4 promoting keeps the old password | killed | `test_promoted_it_is_current_and_recorded` |
| 5 dropping promotes | killed | `test_dropped_the_current_one_stays` |
| 6 a pending password equal to the current one allowed | killed | `test_refused_with_nothing_written[kw1]` |
| 7 an unverified person allowed | killed | `test_refused_with_nothing_written[kw0]` |
| 8 a second pending password allowed over the first | killed | `test_one_at_a_time_and_only_for_an_account_that_exists` |
| 9 the deploy account's password allowed | killed | `test_refused_with_nothing_written[kw2]`, and the existing set's |

**The result: 10 mutants with the canary, all killed.**

## 2026-12-20: a held read-only password carried to every device as a rotation (C3427), by hand

The seam by which a device takes a given password for another account: `credential_rotation.preflight`,
`plan` and `_rotate` with `account`, `_commit` with `ref` (the account's own reference written, never
the login's, and no inventory, override or host_vars write), `rotate_op.run` with `account` (the save
signs in as the login), and `read_account_replace.run` (a verified person, the confirmed fingerprint,
each device's plan bound, promoted only when every device took it). tests/test_read_account_replace.py
and `TestAnotherAccountTakesItsGivenPassword` in tests/test_credential_rotation.py, each mutant alone
in a throwaway worktree of a snapshot of the working tree, run 20:4x to 21:0x UTC.

| Mutant | Result | By |
|---|---|---|
| canary: the given step renamed | killed | `test_the_device_takes_the_given_password_and_the_reference_is_recorded` |
| 1 a generated password in place of the given one | killed | the same |
| 2 the account's reference not passed to the commit | killed | the same |
| 3 the commit writes the login's reference | killed | the same |
| 4 preflight reads the login's line | killed | `TestAnotherAccountTakesItsGivenPassword` |
| 5 the account not passed to the rotation | killed | `test_the_account_reaches_the_rotation_and_the_save_signs_in_as_the_login` |
| 6 the save signs in as the account | killed | the same |
| 7 promoted when a device did not take it | killed | `TestTheApply` |
| 8 another password carried | killed | `test_every_device_takes_the_pending_password_then_it_is_current` |
| 9 the fingerprint not compared | killed | `test_refused_with_nothing_sent` |
| 10 an unverified person allowed | killed | the same |
| 11 the fingerprint not bound to each device | killed | `test_the_fingerprint_binds_each_device_s_plan` |

**The result: 12 mutants with the canary, all killed.** Mutants 5 and 6 survived the first run;
the test named beside them was added, and both were run again with the canary.

## 2026-12-20: a read-only password waiting, the devices that took it, and Drop (C3427), by hand

Replace its password on an account a device holds keeps the new one waiting
(`credential_profiles_page.save_read`); each device that takes it is recorded by name
(`credentials.note_read_pending_taken`), its reads then sign in with it
(`credentials.resolve_read` with the device's network and name, `reads.read_account_for` from
the engine), a run passes it over (`read_account_replace.plan`), and dropping the new password
is refused while any device holds it and needs a verified person (`credentials._end_pending`,
`credential_profiles_page.drop_read`). tests/test_read_only_account.py,
tests/test_read_account_replace.py and `TestReplaceWhileADeviceHoldsIt` in
tests/test_read_account_fleet.py, each mutant alone in a throwaway worktree of a snapshot of the
working tree, run 21:1x UTC.

| Mutant | Result | By |
|---|---|---|
| canary: the taken key renamed in `read_accounts` | killed | `test_held_sealed_masked_and_the_current_one_still_used` |
| 1 `resolve_read` ignores a device that took it | killed | `test_its_reads_use_the_new_one_and_no_other_device_s` |
| 2 `resolve_read` keyed on the network alone | killed | the same |
| 3 drop allowed while a device holds it | killed | `test_drop_refused_naming_it_and_promote_clears_it` |
| 4 a take noted and not saved | killed | `test_its_reads_use_the_new_one_and_no_other_device_s` |
| 5 the reads engine names no network | killed | `test_a_device_that_took_the_new_password_signs_in_with_it` |
| 6 the run notes no take | killed | `test_the_done_device_is_passed_over_and_the_rest_carried` |
| 7 the plan carries it again to a device that took it | killed | the same |
| 8 Replace sets it current while a device holds it | killed | `test_waiting_and_another_name_refused` |
| 9 Replace takes another account's name | killed | the same |
| 10 `read_accounts` returns the pending password | killed | `test_held_sealed_masked_and_the_current_one_still_used` |
| 11 Drop by an unverified person | killed | `test_drop_needs_a_verified_person` |

**The result: 12 mutants with the canary, all killed.**

## 2026-12-20: every credential-store write kept where it lasts (C4602), by hand

The one write path of the credential store (`credentials._save`) now keeps a line per write
beside the store, `credential_store_writes.jsonl` (`credentials._keep_write`): when, the process,
the writer (the caller's module and function) and the keys it added or removed, never a value,
owner-only from creation (`config.open_secure`), appended after the store is written; a line
that cannot be kept leaves the write made and says so; a write refused or failed keeps none.
tests/test_credential_store_integrity.py (`-k "kept or cannot_be_kept or refused_write or
fails_keeps"`), each mutant alone in a throwaway worktree of a snapshot of the working tree,
run 23:4x UTC. The first run's one survivor (2, the line kept before the store is written) was
a gap: `test_a_write_that_fails_keeps_no_line` was written for it and the run repeated.

| Mutant | Result | By |
|---|---|---|
| canary: no write is kept | killed | `test_each_write_is_kept_beside_the_store_by_its_writer_and_keys_never_a_value` |
| 1 the line kept before the AI's refusal | killed | `test_a_refused_write_keeps_no_line` |
| 2 the line kept before the store is written | killed (second run) | `test_a_write_that_fails_keeps_no_line` |
| 3 the store's values kept in the line | killed | `test_each_write_is_kept_beside_the_store_by_its_writer_and_keys_never_a_value` |
| 4 the file opened without owner-only | killed | the same |
| 5 a failed keep raises | killed | `test_a_write_that_cannot_be_kept_is_still_made_and_said` |
| 6 a failed keep is silent | killed | the same |
| 7 each line overwrites the last | killed | `test_each_write_is_kept_beside_the_store_by_its_writer_and_keys_never_a_value` |
| 8 the writer named as the store itself | killed | the same |

**The result: 9 mutants with the canary, all killed.**

## 2026-12-21: an SDN switch's state needs the device state class (C2493), by hand

An SDN switch's flows and port rates are device state (the operator's D2 (a)), and the five
gates that send them asked the topology class alone. They now ask one helper,
`egress_classes.sdn_state_allowed`: the topology class, then device state, both on, each
refusal naming its class; the trace tool's sealed reads go out under device state
(`sdn_analyst_tools.SEALED`). The egress tier's changed lines: the helper and the five gates
(`closed_loop.prepare_classify` and `prepare_collection`, `sdn/analyst.analyse`,
`sdn_analyst_tools.analyse`, `explain.sent_sections`) and the family's class. Each mutant alone
in a throwaway worktree of a snapshot of the working tree, run 01:1x UTC, against
tests/test_device_state_class.py, test_sdn_classify.py, test_sdn_classify_normal.py,
test_sdn_analyst.py, test_sdn_analyst_tools.py and test_sdn_source_egress.py.

| Mutant | Result | By |
|---|---|---|
| canary: the helper always allows | killed (13) | `test_the_topology_class_off_sends_nothing` and the new device state tests |
| 1 the helper asks no device state | killed (6) | each site's `..._device_state_class_off_...` test |
| 2 the helper asks no topology | killed (7) | `test_an_sdn_switch_s_state_is_withheld_while_topology_is_off_though_device_state_is_on` and the sites' topology tests |
| 3 classify asks topology alone | killed | `test_the_device_state_class_off_sends_nothing_though_topology_is_on` (test_sdn_classify.py) |
| 4 a collection asks topology alone | killed | `test_the_device_state_class_off_refuses_a_collection_and_sends_nothing` |
| 5 the analyst asks topology alone | killed | `test_the_device_state_class_off_sends_nothing_though_topology_is_on` (test_sdn_analyst.py) |
| 6 the trace tool asks topology alone | killed | `test_the_device_state_class_off_sends_nothing_and_keeps_nothing` |
| 7 Explain's sdn section asks topology alone | killed | `test_the_device_state_class_off_withholds_explain_s_sdn_section` |
| 8 the sealed reads go out under topology | killed (2) | `test_the_sdn_analyst_s_sealed_reads_are_device_state`, `test_every_read_is_served_from_the_seal_and_never_live` |

**The result: 9 mutants with the canary, all killed.**

## 2026-12-22: the AI calls window read on the records database (C1980), by hand

The AI calls record's windowed read (`records_migrate.store_rows_since`) on the records
database now drops the record's keys in the query (jsonb `body - %s::text[]`), so no request
leaves the server, and keeps the rows it read between reads (`_pg_rows_kept`, keyed by store,
network and dropped keys): a later read fetches only the rows written since, and the kept rows
are read whole again when the table's count up to the kept `seq` or its oid moved, when a
fetched row carries a source line, or when an older window is asked. The data tier's changed
lines are those of `_pg_rows_kept` and the branch that calls it. Each mutant alone in a
throwaway worktree of a snapshot of the working tree, against
tests/test_records_ai_calls_window.py and tests/test_ai_spend.py on a real PostgreSQL
(`NMAS_REQUIRE_PG=1`, so a skip fails). The first run, 2026-12-22 ~01:5x UTC, left mutants 7
and 10 alive; the two tests that kill them were written, and the second run, ~02:00 UTC, is
the table.

| Mutant | Result | By |
|---|---|---|
| canary: the window answers nothing | killed (10) | every test of the window file |
| 1 the keys dropped after the fetch | killed (2) | `test_no_request_leaves_the_server`, `test_the_rows_read_are_the_same_before_and_after_the_move` |
| 2 the count never compared | killed (2) | `test_a_row_committed_late_with_an_earlier_seq_is_read`, `test_a_table_made_again_with_the_same_seqs_is_read_whole` |
| 3 the oid never compared | killed | `test_a_table_made_again_with_the_same_seqs_is_read_whole` |
| 4 a copied row appended | killed | `test_a_row_copied_after_the_kept_read_is_placed_where_the_table_orders_it` |
| 5 nothing kept between reads | killed | `test_a_later_read_fetches_only_what_was_written_since` |
| 6 an older window answered from the kept one | killed | `test_an_older_window_after_a_newer_one_is_read_whole` |
| 7 the window not applied to the kept rows | killed (survived the first run) | `test_a_newer_window_after_an_older_one_leaves_out_the_older_rows` |
| 8 new rows not fetched | killed (2) | `test_a_later_read_fetches_only_what_was_written_since`, `test_a_row_committed_between_count_and_fetch_is_read_once` |
| 9 the kept seq not moved | killed | `test_a_later_read_fetches_only_what_was_written_since` |
| 10 rows above the counted top read | killed (survived the first run) | `test_a_row_committed_between_count_and_fetch_is_read_once` |

**The result: 11 mutants with the canary, all killed.**

## 2026-12-22: a moved store read whole, kept between reads (C3047), by hand

`store_rows_kept` (the flow intent's read, and the endpoint history's) on the records database
now goes through C1980's kept read with no window (`_pg_rows_kept`, *since* None: every row,
those with no time included), and one test, `_pg_covers`, answers whether the kept rows serve a
read, where three comparisons with the kept floor stood. The changed lines: `_pg_covers`, the
whole read's query without its time clause, the answer's filter and `store_rows_kept`'s branch.
Each mutant alone in a throwaway worktree of a snapshot of the working tree, run ~02:3x UTC,
against tests/test_records_network_logs.py, test_records_ai_calls_window.py and
test_ai_spend.py on a real PostgreSQL (`NMAS_REQUIRE_PG=1`).

| Mutant | Result | By |
|---|---|---|
| canary: an every-row read answers nothing | killed (6) | the flow intent cases of the move and move back, and the new class |
| 1 every row read as `store_rows` reads it | killed | `test_a_later_read_fetches_only_the_rows_written_since` |
| 2 the kept rows themselves handed out | killed | `test_a_row_changed_by_its_reader_is_not_changed_for_the_next` |
| 3 rows kept for every row never cover a read | killed | `test_a_later_read_fetches_only_the_rows_written_since` |
| 4 an every-row read answered from a window's kept rows | killed | `test_every_row_after_a_window_is_read_whole` |
| 5 an older window answered from a newer one's kept rows | killed | `test_an_older_window_after_a_newer_one_is_read_whole` |
| 6 the window's time asked of an every-row read | killed (6) | the flow intent cases of the move and move back, and the new class |
| 7 rows with no time left out of an every-row read | killed | `test_a_row_with_no_time_is_read` |
| 8 the window not applied to the kept rows | killed | `test_a_newer_window_after_an_older_one_leaves_out_the_older_rows` |
| 9 rows above the counted top read | killed | `test_a_row_committed_between_count_and_fetch_is_read_once` |

**The result: 10 mutants with the canary, all killed.**

## 2026-12-22: positional masking's unkeyed answers kept by a digest of the text (C4628), by hand

`redact_positional` keeps its answer for an unkeyed call on a text of at most
`_POSITIONAL_KEPT_TEXT` (2,000) characters, keyed by a 16-byte BLAKE2b digest of the text, so no
text it masked is held; at most `_POSITIONAL_KEPT_CHARS` characters of answers, cleared whole
past them. The answer is a function of the text and the table it was masked by: each answer is
kept beside the `_POSITIONAL` it came from and served only while that table is the one in
place, so the log canary sees a pattern that is gone (the gate's first run found an answer kept
under the whole table served after a test removed a pattern:
tests/test_reveal_and_log_redaction.py `test_a_broken_pattern_is_caught_by_shape`). The plain
placeholder names only the label. A keyed call (the reads engine's fingerprints, salted by its
run) is masked each time. The changed lines: the kept test, the digest, the lookup and its table
comparison, the store, the count and the clear. Each mutant alone in a throwaway worktree of a
snapshot of the working tree, run ~22:0x UTC, against tests/test_redact_positional_kept.py,
test_reveal_and_log_redaction.py, test_redact_diff_lines.py, test_redact_ios_shapes.py,
test_sealed_values_masked.py, test_redact_compiled.py, test_redact_typed.py,
test_provider_redaction.py and test_unmodeled_secrets.py (1,210 tests).

| Mutant | Result | By |
|---|---|---|
| canary: `redact_positional` raises | killed (963) | every new test, and the masking tests of every shape |
| 1 a keyed call kept | killed | `test_a_keyed_call_and_a_long_text_are_never_kept_and_no_text_is_held` |
| 2 a long text kept | killed | `test_a_keyed_call_and_a_long_text_are_never_kept_and_no_text_is_held` |
| 3 nothing kept | killed (3) | `test_a_text_masked_twice_is_answered_from_what_was_kept` |
| 4 keyed by the text's length | killed (571) | `test_two_texts_of_one_length_each_get_their_own_answer`, the masking tests of every shape |
| 5 the text itself held as the key | killed | `test_a_keyed_call_and_a_long_text_are_never_kept_and_no_text_is_held` |
| 6 never cleared | killed | `test_past_the_budget_what_is_kept_is_cleared_whole` |
| 7 kept before the diff's marked lines are masked | killed | `test_a_text_masked_twice_is_answered_from_what_was_kept` |
| 8 characters not counted | killed | `test_past_the_budget_what_is_kept_is_cleared_whole` |
| 9 an answer served only under another table | killed (3) | `test_an_answer_kept_under_another_table_is_never_served`, `test_a_broken_pattern_is_caught_by_shape` |
| 10 the table never compared | killed (2) | `test_an_answer_kept_under_another_table_is_never_served`, `test_a_broken_pattern_is_caught_by_shape` |

**The result: 10 mutants with the canary, all killed.**

## 2026-12-23: a masked read never makes the application key (C4218), by hand

`redact.known_secret_values` (the masking table every outbound payload and log record is
masked by) read the device credentials through `modules.credentials`, whose decryption makes
the application key when there is none, so a masked read on a store with no key wrote one.
`config.key_never_made` is a thread-local guard: while it holds, `read_or_create_fernet_key`
raises `KeyNotHeld` where it would have written key.key, and opens a key that is there as
before. The masked read holds it only around its read of the device credentials, which skip a
value they cannot open, as they skipped any failure; the template read was already refused by
`key_creation_refusal`. The changed lines: the guard's set and restore, the producer's check,
the masked read's wrap, the guard's thread-local home. Each mutant alone in a throwaway worktree
of a snapshot of the working tree, run ~21:5x UTC, against tests/test_provider_redaction.py,
test_sealed_values_masked.py, test_unmodeled_secrets.py, test_reveal_and_log_redaction.py,
test_redact_typed.py, test_secret_file_modes.py, test_key_created_once.py,
test_secret_store_discovery.py and test_breakglass.py.

| Mutant | Result | By |
|---|---|---|
| canary: the masked read raises | killed (49, and 8 errors) | every masking test of the provider boundary and the log |
| 1 the guard never set | killed (2) | `test_c4218_a_masked_read_on_a_store_with_no_key_writes_none`, `test_the_guard_holds_its_own_thread_only` |
| 2 the producer never checks the guard | killed (2) | the same two |
| 3 the producer refuses even with a key | survived the first run; killed (1) by a test added for it | `test_a_masked_read_opens_a_key_an_earlier_process_made` |
| 4 the guard left on after the read | killed (4) | `test_a_write_after_a_masked_read_still_makes_the_key`, `test_the_guard_holds_its_own_thread_only`, two of `TestTheKeyIsTheFloor` |
| 5 the device read outside the guard | killed (1) | `test_c4218_a_masked_read_on_a_store_with_no_key_writes_none` |
| 6 the guard on every thread | killed (1) | `test_the_guard_holds_its_own_thread_only` |

Mutant 3's survival was a missing test, not an equivalent: a guard that refused a key that is
there would have left every profile password and device override out of the masking table, and
said nothing (the record's failures 0, a template secret still masked). The added test seals a
template secret and a profile's password in one process and reads both in a fresh one, the key's
bytes unchanged.

**The result: 6 mutants with the canary, all killed (one after its test was added).**

## 2026-12-24: the alert history's retention read once a pass (C4559), by hand

`alert_history.expire` moves each alert transition older than its network's retention into
that network's archive (data off the host). It read the retention (`retention_days`, a parse
of the settings file) once for every transition; it now reads each network's once a pass and
holds it for the pass's rows (`kept_for`, a dict local to the pass, so a setting changed
between passes is read at the next). Which rows move, and to which archive, is unchanged. The
changed lines: the held lookup's miss test and its read. Each mutant alone in a throwaway
worktree of a snapshot of the working tree, run ~03:3x UTC, against
tests/test_alert_history.py.

| Mutant | Result | By |
|---|---|---|
| canary: the retention read as no days | killed (2) | `test_c4559_each_networks_retention_is_read_once_a_pass`, `test_only_rows_older_than_the_longest_retention_move` |
| 1 the retention read per row (the hold never used) | killed (1) | `test_c4559_each_networks_retention_is_read_once_a_pass` |

**The result: 1 mutant with the canary, both killed.**

## 2026-12-24: VTP's password masked by position (C2201), by hand

`redact._POSITIONAL` gains `vtp_password`: VTP's domain password, `vtp password <p> [hidden |
secret]` in any case, a one-digit word before another value read as its type as the other
carriers' are, is masked by position as `<redacted:vtp_password>`, every other byte kept; a
`vtp` line holding no password is left whole. `redact_text` (the masking on the way out,
egress included) reads the same table, and the AI gateway's `MASK_WORDS` names the label. The
changed lines: the rule's label, its pattern and its case flag. Each mutant alone in a
throwaway worktree of a snapshot of the working tree, run ~04:1x UTC, against
tests/test_redact_ios_shapes.py.

| Mutant | Result | By |
|---|---|---|
| canary: no vtp rule (the pattern matches nothing) | killed (3) | the three cases of `test_c2201_a_vtp_password_is_masked_by_position_and_every_other_byte_kept` |
| 1 another label (`user_password`) | killed (3) | the same three |
| 2 the case flag dropped | killed (1) | its `VTP` case |

**The result: 2 mutants with the canary, all killed.**

## 2026-12-24: the emergency access record's enable secrets tracked (C336), by hand

`breakglass.enable_digest` digests each device's enable secret, salted by its hostname and
under its own material (`nmas-breakglass-enable`), never the login's; `enable_digests_of`
maps a list's devices to them. The export log's row keeps the map (`record_export`), the
export plan's hash covers it, the export refuses a record whose enable secrets are not the
ones put in, `compare` sets a device as differing when both sides carry enable maps and its
digest moved, `currency` and job health's `breakglass_rows` pass both sides' maps, and the
kept-file check (`breakglass_export.check_file`, `nmas-breakglass`) compares them. A record
written before this change carries no map and reads as it did. No value is printed, logged
or kept: only the digests. Each mutant alone in a throwaway worktree of a snapshot of the
working tree, run ~15:2x to 15:4x UTC, against tests/test_breakglass_currency.py
(`TestTheEnableSecret`) and tests/test_breakglass_export.py
(`test_c336_a_kept_file_with_an_older_enable_secret_differs`).

| Mutant | Result | By |
|---|---|---|
| canary: the enable digest under the login's material | killed (1) | `test_its_digest_is_its_own_and_salted_by_hostname` |
| a `compare` ignores the enable maps | killed (3) | `test_an_older_enable_secret_differs_and_a_record_without_them_is_unchanged`, `test_the_export_log_keeps_them_and_job_health_names_the_device`, the kept-file test |
| b the export log keeps no enable map | killed (1) | `test_the_export_log_keeps_them_and_job_health_names_the_device` |
| c `currency` passes no enable maps | killed (1) | the same |
| d job health passes no current enable map | killed (1) | the same |
| e the kept-file check compares logins alone | killed (1) | `test_c336_a_kept_file_with_an_older_enable_secret_differs` |

b, c and d first failed on the test's own key lookup (`KeyError`); its two lookups became
`.get` and the three were run again, each failing its assertion.

**The result: 5 mutants with the canary, all killed.**

## 2026-12-24: a rotation's staged password written owner-only from creation (C333, C211), by hand

`credential_rotation.stage_plaintext` parks a rotation's new password, encrypted, before
anything is pushed. It created the file under the process umask and chmod-ed it 0600 after
the write, so the encrypted value sat on disk loose for that moment. It now writes through
`config.open_secure`, which creates the file 0600 before any byte is written. The changed
lines: the open and the dropped chmod. Each mutant alone in a throwaway worktree of a
snapshot of the working tree, run ~16:3x UTC, against tests/test_credential_rotation.py
(`test_c333_the_stage_file_is_owner_only_before_its_value_is_written`, which reads the file's
mode at the moment its value is encrypted, under a umask of 0, and the existing
`test_the_stage_file_is_owner_only` and `test_a_staged_password_round_trips`).

| Mutant | Result | By |
|---|---|---|
| canary: the stage file opened as any file, no chmod | killed (2) | the C333 test (mode 0666 at the write) and `test_the_stage_file_is_owner_only` (0664 after) |
| a created loose and chmod-ed after the write, the old shape | killed (1) | the C333 test (mode 0666 at the write) |

**The result: 1 mutant with the canary, all killed.**

## 2026-12-24: an SDN pack's alert source sent in today's words (C2140), by hand

`explain.sent_sections` decides what of a stored pack leaves the host for Explain. An SDN
detection's pack built before C1867 stored its alert section's source as a Grafana reader's
(35 of the host's 1,006 packs, read 2026-12-24); the card drew today's words, Explain still
sent the stored ones. It now sends `evidence_pack.SDN_ALERT_SOURCE` for an SDN pack's alert
section, and nothing else of the section changes; a Grafana alert's pack keeps its stored
source. The changed lines: the one condition and its replacement. Each mutant alone in a
throwaway worktree of a snapshot of the working tree, run ~18:1x UTC, against
tests/test_sdn_source_egress.py (`test_c2140_a_pack_from_before_c1867_sends_today_s_alert_source`,
which plants an old-worded pack and a Grafana one).

| Mutant | Result | By |
|---|---|---|
| canary: the condition never true (the stored source sent) | killed (1) | the C2140 test (the old words sent) |
| every pack's alert source replaced, a Grafana alert's too | killed (1) | the C2140 test (the Grafana pack's source changed) |

**The result: 1 mutant with the canary, all killed.**

## 2026-12-24: an OSPF virtual link's first key masked (C2200), by hand

`redact._POSITIONAL`'s `ospf_virtual_link_key` read the LAST carrier on an `area N
virtual-link` line, so a line carrying both `authentication-key` and `message-digest-key`
(the syntax gives them as alternatives) kept the first key in clear through `redact_text`
(probed with planted lines, either order). A second rule of the same label reads the first
carrier, only where another carrier follows it, so a line's one key is still found once by
the rule before (an identity callback names it once). Each mutant alone in a throwaway
worktree of a snapshot of the working tree, run ~18:1x UTC, against
tests/test_redact_ios_shapes.py's virtual-link forms (two new forms carrying both carriers,
IPv4 and IPv6, beside the five single-carrier ones): masked with every other byte kept,
`redact_text` and the egress mask agreeing, the parsers finding each value once.

| Mutant | Result | By |
|---|---|---|
| canary: the last-carrier rule matches nothing | killed (4 tests) | every virtual-link form |
| the first-carrier rule removed | killed (3 tests) | the two-carrier forms (the first key in clear) |
| the first-carrier rule read with no carrier after it | killed (1) | the parsers' count (a line's one key named twice) |
| the first-carrier rule's prefix greedy | **equivalent** | with two carriers the lookahead alone stops at the first; it differs only at three carriers on one line, which the syntax does not give |

**The result: 3 mutants with the canary, 2 killed, 1 equivalent (its reason above).**

## 2026-12-25: an action's end told led by its outcome (C3504), by hand

**What changed in the tier:** data off the host. An action's end (`heal_notice.action_facts`) now
carries a `lead`, its first line in the email and a field of the webhook's payload: the outcome's
own words, withheld as the outcome is (`EP.withhold(words, lines)`, the decision's program
lines). The danger: a configuration line leaving the host in the lead where the outcome withholds
it. The message's own mask covers every byte after it, as before. The hand-over, blind and CI
notices' leads carry no configuration (a write-up's impact, a store's headline, a sha).

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree, run ~21:5x UTC, against
tests/test_heal_action_records.py's `test_c3504_the_message_leads_with_how_it_ended_its_program_withheld`
(a bounce whose words carry `shutdown on interface GigabitEthernet4`, the program's line), with
the other notices' c3504 tests beside it.

| Mutant | Result | By |
|---|---|---|
| the lead the outcome's words unwithheld, the outcome still withheld | killed (1) | the lead and the outcome then differ, so the outcome is said twice; the line is in the text too |
| the lead and the outcome both unwithheld | killed (1) | the program's line in the text and in the payload |
| the action's lead removed (the canary) | killed (1) | the facts-first layout drawn |

**The result: 2 mutants with the canary, all killed.**

## 2026-12-29: the AI's evidence leaves a declared drill's window out (C3920), by hand

**What changed in the tier:** data off the host. The evidence pack's History and logs sections
(`evidence_pack.history_section`, `logs_section`), which reach the AI provider, now leave out the
events and lines on the device inside a declared fault drill's window
(`evidence_pack._drill_windows`, `_in_drill`, `_drill_words`; `fault_drills.declared_on`,
`covers`). A drill covering the pack's own time or the alert's onset stays. The change only
removes material from what leaves the host, and adds words naming a count and the drill record's
read failure (`_failed`'s exception type and message, as every section says one), never a
configuration line. The danger it guards: an exercise read as the device's own recurrence, and
a drill's own evidence dropped from the incident it is.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (414644e1), run 13:34 UTC, against
tests/test_evidence_pack.py's `TestADrillIsNotTheDevicesOwnPast` (8 tests; the baseline 8
passed).

| Mutant | Result | By |
|---|---|---|
| `_in_drill` always False (the canary) | killed (3) | the log line and the History event kept |
| the pack's own times ignored: every drill left out | killed (3) | a drill covering the onset left out, in logs, History and the pack's History |
| the logs filter removed | killed (1) | the line inside the drill kept |
| the History filter removed | killed (2) | the event inside the drill kept |
| the pack's History not given the onset | killed (1) | the pack's History drops the onset's drill |
| an unreadable record raises out of the section | killed (1) | the logs section raised |
| an unreadable record said nowhere | killed (1) | the source silent |
| the left-out count said nowhere | killed (2) | the sources silent |
| `declared_on` ignores an exercise's devices | killed (1) | the exercise on r1 and r2 missed |
| `covers` ignores the drill's end | killed (1) | a line after an ended drill left out |

**The result: 9 mutants with the canary, all killed.**

## 2026-12-29: a two-pass loop's pass 2 fitted to the room pass 1 leaves (C3896), by hand

**What changed in the tier:** data off the host. In a loop of two passes (`read_loop.run`'s
non-iterative branch: heal analysis, the SDN analyst, the assistant), pass 2's reads, which
reach the AI provider, are cut to the room pass 1's provider count leaves inside the context
window (`counted_room`, `_within_room`, the iterative loop's own C3890 rule), before they are
logged. The change only shortens what leaves the host (each cut answer ends in `ROOM_CUT`, its
sent size and digest the cut one's), or sends no pass 2 when no room is left. Masking is
untouched: the reads are masked before this point, as before.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (44aa931c), run 14:03 UTC, against
tests/test_ai_read_loop.py's `TestPassTwoFitsTheRoomPassOneLeaves` (4 tests; the baseline 4
passed).

| Mutant | Result | By |
|---|---|---|
| no fit (the canary) | killed (2) | the read sent whole past the room; pass 2 run with no room |
| the room the feature's, never pass 1's count | killed (2) | as the canary: a two-pass feature declares no room |
| no room still runs pass 2 | killed (1) | a pass 2 of cut markers asked |
| the fit said nowhere | killed (1) | the result's `fitted` empty |

**The result: 3 mutants with the canary, all killed.**

## 2026-12-29: pass 1's retry trims the standard reads when the feature's own evidence is spent (C3893), by hand

**What changed in the tier:** data off the host. When the provider refuses pass 1 as too long
and the feature has nothing more of its own evidence to cut (`refit_first` answers nothing),
`read_loop.run`'s pass-1 `refit` now cuts the standard reads gathered before pass 1 to the
provider's count (`_within_room`, the C3890 rule), logs each cut read again as now sent (a new
reads row, its sent size and digest the cut one's) before the retry is asked, and asks pass 1
once more. The change only shortens what leaves the host; masking is untouched (the reads are
masked before this point). With no standard reads, or none that can be cut, there is no retry,
as before.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (6c4c2e03), run 15:06 UTC, against
tests/test_ai_read_loop.py's `TestPassOnesRetryTrimsTheStandardReads` (3 tests; the baseline 3
passed).

| Mutant | Result | By |
|---|---|---|
| no trim of the standard reads (the canary) | killed (1) | no retry asked |
| the cut reads not logged again | killed (1) | no second reads row with the cut size |
| the trim kept off what is sent | killed (1) | the read sent whole on the retry |
| the reads trimmed before the feature's own cut | killed (1) | the feature's cut not taken first |
| the trim said nowhere | killed (1) | the result's `fitted` words |

**The result: 4 mutants with the canary, all killed.**

## 2026-12-30: the AI batch's wait from the batches measured (C2167), by hand

**What changed in the tier:** data off the host, its bound. `gateway.ask_batch` waits on a
submitted batch for `BATCH_WAIT_S`, then asks the provider to cancel it. The wait was 2.5 times
the hour the provider says most batches finish within (9,000 s). It is now 2.5 times the
longest of the 26 batches the host's call ledger holds (425.9 s of 91 s to 426 s;
`BATCH_EXPECTED_S = 426.0`, so 1,065 s), and a firing bound's words name the measurement.
Nothing else in what is sent, kept or masked moves: a bound that fires asks the provider to
cancel, as before.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (42d91aca5c), run 2026-12-30 ~03:26 UTC, against
tests/test_ai_batch.py's tests selected by `wait or bound` (3 tests; the baseline 3 passed).

| Mutant | Result | By |
|---|---|---|
| the provider's hour kept (the canary) | killed (1) | the wait's bound, 1,065 s |
| the bound not 2.5 times the measured batch | killed (1) | the wait's bound, 1,065 s |
| the firing bound's words name the provider's hour | killed (1) | the refusal's words |

**The result: 2 mutants with the canary, all killed.**

## 2026-12-30: a NetBox modification's field recorded as a pair, its after masked (C641), by hand

**What changed in the tier:** masking at rest, in the record of NetBox modifications.
`netbox_guard.record_modified` stored the fields it was given as given. `changed_fields`, its
one product caller's source, masks each side by `record_value`. Any other writer's field went
in unmasked, in any shape. Each field now goes through `_as_pair`: a before and after pair is
kept as `changed_fields` made it, and anything else is stored as its after, masked by
`record_value`, with its before unknown, and said in the log. Nothing else that is kept, sent
or masked moves.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (deb11fc40f), run 2026-12-30 ~03:52 UTC, against
tests/test_netbox_update_provenance.py's tests selected by `c641` (1 test; the baseline 1
passed).

| Mutant | Result | By |
|---|---|---|
| a field stored as given (the canary: the code before) | killed (1) | the pair's shape |
| a non-pair's after stored unmasked | killed (1) | the community string absent at rest |
| a pair re-wrapped as unknown before | killed (1) | a pair kept as given |

**The result: 2 mutants with the canary, all killed.**

## 2026-12-30: every folder the product makes goes through the refusing maker (C1092), by hand

**What changed in the tier:** where secret values are stored, the folder each is written into.
The 90 direct `os.makedirs(…, exist_ok=True)` calls in modules/ and routes/ now go through
`filestore.make_dirs`. Among them are the tier's own: the credentials file's folder
(`credentials`), the rotation's staging folder of encrypted values (`credential_rotation`), the
scheduled rotation's lock folder, the secret refs' records folder, and a session slot's folder
(`connection`, kept 0o700). `make_dirs` now takes a `mode`. It makes any folder as
`os.makedirs` did, with that mode, except a folder under `lists/` whose network was deleted,
which it refuses by name. Nothing about what is written, kept, sent or masked moves: each value
is written as before, into a folder made as before.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (63c2304564), run 2026-12-30 ~21:47 UTC, against
tests/test_deleted_network.py's tests selected by `c1092` (4 tests; the baseline 4 passed).

| Mutant | Result | By |
|---|---|---|
| the rotation's staging folder made by `os.makedirs` (the canary: the code before) | killed (1) | every folder made here |
| the credentials file's folder by `os.makedirs` | killed (1) | every folder made here |
| the secret refs' records folder by `os.makedirs` | killed (1) | every folder made here |
| the rotation lock's folder by `os.makedirs` | killed (1) | every folder made here |
| a session slot's folder by `os.makedirs` | killed (1) | every folder made here |
| the mode dropped | killed (1) | a mode is kept |
| a deleted network's folder made | killed (2) | a deleted network's folder refused |

**The result: 6 mutants with the canary, all killed.**

## 2026-12-31: the heal diagnosis's journal masks credentials in free text (C4535), by hand

**What changed in the tier:** masking. `diagnose_stream.collector_journal`, which reads the
telemetry collector's journal lines into a diagnosis's evidence (stored, drawn on the device
page, and sent with a diagnosis), masked each line with `redact_text`, which knows
configuration shapes only: a collector's own words ("password=…", "token: …", "secret …")
passed in clear. Each line is now masked with `redact_typed`, which masks those typed values in
free text as well as the configuration shapes. Nothing else read, kept or sent moves.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (cce359102e and the four after it), run 2026-12-31
~05:12 UTC, against tests/test_heal_resubscribe.py's `TestTheJournalMasksFreeText` (1 test; the
baseline passed in the batch's aimed run, 1,466 passed).

| Mutant | Result | By |
|---|---|---|
| `redact_text` in its place (the canary: the code before) | killed (1) | a credential in free text never draws |
| no masking at all | killed (1) | a credential in free text never draws |
| `redact_egress` in its place | killed (1) | a credential in free text never draws (a token drawn) |
| only a line's first 20 characters masked | killed (1) | a credential in free text never draws |
| the line cut to 30 characters before it is masked | killed (1) | a credential in free text never draws |

**The result: 4 mutants with the canary, all killed.**

## 2026-12-31: History's Download withholds AI amounts from a viewer who may not see them (C4605), by hand

**What changed in the tier:** data off the host. A History download (CSV or JSON, the browser's
or the host's copy) carried each AI call's dollar amount, the days' and the features' sums and
the summary's, to any viewer; Settings › AI's admins-only switch (`ai_amounts_admins_only`)
hid them only on screen. `history_export.download` now asks `amounts_seen` for the viewer: for
one network, `amounts.seen` on it; for every network, `amounts.seen` on each one (all of them
must allow it); an answer that cannot be read withholds. Withheld, every amount is "hidden"
(`_withheld`) and the header and the JSON's amounts line say the amounts were withheld
(`AMOUNTS_WITHHELD`). Calls, tokens and outcomes are carried as before.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (e943ecf2d9 and the six after it), run 2026-12-31
~05:12 UTC, against tests/test_history_export.py's
`TestAmountsWithheldFromAViewerWhoMayNotSeeThem` (4 tests; the baseline 4 passed in the batch's
aimed run).

| Mutant | Result | By |
|---|---|---|
| every viewer sees every amount (the canary: the code before) | killed (3) | a viewer who may not see them gets none; every network needs every network's figures; an unreadable answer withholds |
| any network's figures enough for a download of all (`any` for `all`) | killed (1) | every network needs every network's figures |
| an unreadable answer shows them | killed (1) | an unreadable answer withholds |
| the summary's amount kept | killed (3) | the three above |
| the call rows' amounts kept | killed (2) | a viewer who may not see them gets none; an unreadable answer withholds |
| the viewer not passed for one network (`""` in its place) | killed (1) | a viewer who may not see them gets none |
| the header says the amounts are carried when they are withheld | killed (2) | a viewer who may not see them gets none; an unreadable answer withholds |

**The result: 6 mutants with the canary, all killed.**

## 2027-01-01: a part that is not text reaches the model as JSON (C3973), by hand

**What changed in the tier:** data off the host. The AI gateway framed every part of a request
with `str`, so a list or a mapping reached the provider as Python's text of it. `_unframed`
now sends a part that is not text as JSON (`json.dumps`, keys sorted, `ensure_ascii` off so
the egress masking reads each value as the part holds it), and escapes a frame tag inside it
as in any text. Text parts are sent exactly as before.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (c139cf779 and the change), run 2027-01-01 ~14:13
UTC, against tests/test_ai_gateway_parts.py and tests/test_ai_assistant.py (31 tests; all
passed in the batch's aimed run).

| Mutant | Result | By |
|---|---|---|
| every part as Python's text of it (the canary: the code before) | killed (2) | a part that is not text is sent as JSON; the passages part quoted as JSON quotes it |
| characters outside ASCII escaped (`ensure_ascii` on) | killed (2) | the same two |
| a mapping's keys in the order it holds them | killed (1) | a part that is not text is sent as JSON, its keys sorted |
| text sent as JSON too (the guard dropped) | killed (4) | the request body as sent; a part cannot close its frame (both cases); text with no frame tag sent as it is |
| a part that is not text sent without escaping its frame tag | killed (1) | a part that is not text is sent as JSON, its frame tag escaped |

**The result: 4 mutants with the canary, all killed.**

## 2027-01-01: the Slack-, Teams-compatible and PagerDuty webhook formats (C2387), by hand

**What changed in the tier:** egress. `modules/notify/webhook.py` shapes each event in the
webhook's format (`body_of`: the generic JSON, or Slack's, Teams' or PagerDuty's), every body
masked by `message.mask` and checked by the backstop (`message.carries_secret`) with Slack's
and Teams' URL held as their secret; PagerDuty's routing key is joined to the body after the
check; only the generic format is signed. `modules/notify/teams.py` requires a secret for the
generic and PagerDuty formats and refuses one for Slack and Teams.

**The method:** each mutant one exact replacement, alone, in a `scripts/nmas-control` throwaway
worktree of a snapshot of the working tree (1afe66e65 and the change), run 2027-01-01 ~16:55
UTC, against tests/test_notify.py and tests/test_notify_v2.py (132 tests and a skip; all passed
in the aimed run).

| Mutant | Result | By |
|---|---|---|
| the body sent unmasked (the canary) | killed (4) | nothing a webhook carries holds a secret; nothing a receiver format carries holds one (Slack, Teams, PagerDuty) |
| Slack's and Teams' URL not held by the backstop | killed (1) | a Slack body that would carry its URL is refused |
| the backstop off | killed (2) | with the redaction table unreadable a send carrying its secret is refused; the Slack body carrying its URL |
| the routing key joined before the check | killed (5) | every PagerDuty case (the trigger, both resolves, the test send, the masking) |
| every format signed | killed (3) | the Slack, Teams and PagerDuty posts are unsigned |
| the generic format unsigned | killed (1) | the post is signed over the timestamp and the exact body |
| the routing key in a header too | killed (2) | the PagerDuty trigger's key never in a header; the masking of its headers |
| a typed secret not required | killed (1) | a webhook whose secret is gone is refused and not posted |
| Slack's control characters not escaped | killed (1) | a fact cannot read as a Slack link or mention |
| a button carrying a path | killed (1) | a link without Mercury's address draws no button |
| a secret typed for Slack or Teams kept | killed (3) | such a secret is refused (both), and the page's Slack add refuses it |
| PagerDuty resolving nothing | killed (2) | a heal or a clear resolves the incident's alert (both) |

**The result: 11 mutants with the canary, all killed.**

## 2027-01-01: a typed secret is captured only from a line the deploy sent (C3428), by hand

**What changed in the tier:** the code that stores secret values. After a verified deploy,
`credential_rotation.capture_typed_secrets` stored the device's printed form of each typed
account secret, whether or not the deploy sent that account's line; it now captures only an
account whose `username <name>` line is among the lines the deploy sent
(`sent_account`, the first two words), which the pipeline passes from its confirmed list.

**The method:** as above, 2027-01-01 ~17:00 UTC, against tests/test_secret_capture_back.py and
tests/test_read_account_intent.py (46 tests, then 47).

| Mutant | Result | By |
|---|---|---|
| no sent check (the canary: the code before) | killed (4) | a line this deploy did not send is never captured (all four cases) |
| a line whose name only starts with the account's counts | killed (1) | the case of another name (`labx`) |
| any account's line counts | killed (2) | the cases of another name and another account |
| the pipeline gives the capture nothing it sent | killed (1) | a verified device is captured, given exactly what was sent |
| the stage's helper passes nothing on | **survived**, then killed (1) | the helper's own case, added after this run: the capture is given the lines the deploy sent |

**The result: 4 mutants with the canary, all killed; one survived the first run and is killed
by the test added for it.**

## 2027-01-01: an app's egress is bounded as a whole call (C2922), by hand

**What changed:** `mercury_app.egress` (the SDK an app reaches the network through) reads its
answer against one deadline (`_read_by`), each read's socket bounded by the time left, where
`urlopen`'s timeout bounded each operation alone.

**The method:** as above, 2027-01-01 ~17:00 UTC, against tests/test_app_egress.py (50 tests,
then 52).

| Mutant | Result | By |
|---|---|---|
| one read bounded per operation (the canary: the code before) | killed (4) | a trickled answer is cut at the timeout; an answer sent whole past the deadline is not taken (IPv4 and IPv6) |
| the deadline never checked between reads | **survived**, then killed (2) | where the socket is reached its bound stops the read anyway; an error's answer, whose socket the SDK cannot reach, was not tested: the case added after this run, a trickled error answer cut at the timeout (both) |
| each read's socket not bounded by the time left | killed (2) | an answer sent whole past the deadline (both) |
| the deadline taken after the headers | killed (6) | an answer sent whole past the deadline; the redirect and error cases crash on the missing deadline, the first a clean kill |

**The result: 3 mutants with the canary, all killed; one survived the first run and is killed
by the test added for it.**

## 2027-01-01: the AI caps count a recorded, unsettled call once (C2054), by hand

**What changed:** the gateway's cap judge leaves out a reservation whose call's row the record's
spend already counts (`reservations.uncounted`, over `calls.spent_usd`'s ``ids``), for the caps
read from the record (the installation's day cap, a background feature's caps, a batch's day
cap); a caller's own cap keeps every reservation, its spend holding no row until the call
returns.

**The method:** as above, 2027-01-01 ~18:10 UTC, against tests/test_ai_reservations.py,
tests/test_ai_batch.py and tests/test_sdn_loop_parallel.py (109 tests).

| Mutant | Result | By |
|---|---|---|
| every reservation counted (the canary: the code before) | killed (3) | a recorded, unsettled call counts once against the day cap, a feature's cap and a batch |
| the caller's own cap leaves recorded calls out too | **survived**, then killed (1) | the own-cap test asked on a fixed past day no row falls in, so the case never arose; corrected to ask on the row's day, it is killed |
| the spend names no row | killed (3) | the three counts-once tests |
| `uncounted` leaves everything in | killed (3) | the three counts-once tests |
| the batch's judge counts every reservation | killed (1) | a batch |
| the feature cap counts every reservation | killed (1) | a feature's cap |

**The result: 5 mutants with the canary, all killed; one survived the first run and is killed
by the test corrected for it.**

## 2027-01-01: a value beginning with "<" is masked (C4724), by hand

**What changed:** `redact._VALUE` and `_VALUE_TO_EOL` refuse as a value only a closed `<…>`
mention ending its token (`_MENTION`) and a type or key number followed by one
(`_NOT_A_VALUE`), where every token beginning with `<` was refused unless Mercury wrote it.

**The method:** as above, 2027-01-01 ~18:10 UTC, against tests/test_provider_redaction.py,
test_redact_ios_shapes.py, test_reveal_and_log_redaction.py, test_redact_positional_kept.py,
test_redact_typed.py, test_credential_rotation.py and test_adopt_apply.py (1,474 tests, then
1,476).

| Mutant | Result | By |
|---|---|---|
| every `<` refused but a placeholder (the canary: the code before) | killed (10) | a value beginning with `<` is masked; a guard's form is left whole |
| no guard for a number before a mention | killed (4) | a guard's form is left whole, never its number masked |
| a mention need not end its token | killed (1) | `community <a>b RO` is masked |
| a placeholder Mercury wrote counts as a mention | killed (23) | masking twice changes nothing; each shape's own label |
| the value to the line's end keeps the old refusal | **survived**, then killed (1) | masking `<a` alone already removed `<a b c`; the case added after this run, a clear key beginning with `<` masked to its line's end |
| any token beginning with `<` is a mention | killed (7) | a value beginning with `<` is masked |
| a mention holds no spaces (the fix's first form) | killed (1) | adopt's `<its same password>` is left whole |

**The result: 6 mutants with the canary, all killed; one survived the first run and is killed
by the test added for it.**

## 2027-01-02: a rotation's inventory path names its network (C1140), by hand

**What changed:** `credential_rotation._csv_path_for` (the inventory path `_commit`'s write,
`preflight`, `platform_of`, `recover_staged` and `rotate_op._inventory_login` read) refuses an
empty or blank network name, naming it, where it answered the installation's active list's
inventory; `inventory.is_stale` and `stale_message`, which the rotation's preflight asks, take
their network with no default and refuse one that is empty (`inventory._named`).

**The method:** as above, 2027-01-02 ~00:07 UTC, each mutant alone in a scripts/nmas-control
copy, against tests/test_network_stores_never_fall_back.py, test_netbox_inventory.py and
test_credential_rotation.py (259 tests).

| Mutant | Result | By |
|---|---|---|
| the fallback to the active list back (the canary: the code before) | killed (1) | no network named is refused and no active list is asked |
| only an empty name refused, a blank one taken | killed (1) | the same, its blank case |
| the named network's folder ignored (Default's always) | killed (1) | a network named is its own |
| the stale reads refuse nothing | killed (1) | no network named is refused |
| `is_stale` falls back to the active list | killed (1) | no active list is asked |
| `stale_message` refuses nothing | killed (1) | no network named is refused |

**The result: 5 mutants with the canary, all killed.** The rotation, restore, drift, inventory
and adopt tests pass (960).

## 2027-01-02: the masking rules from before C745 cross no line (C2076), by hand

**What changed:** in `modules/redact.py`, the rules written before C745 put `[ \t]` between a
shape's tokens where they had `\s`, which matched a line end: `_HASH_TYPE`, `snmp_community`
(both forms), `user_password` (IOS, AOS-CX, ProCurve), `enable_secret`, `key_string`,
`line_password`, `http_client_password`, `ppp_password`, and the egress rules
`egress_password`, `egress_key`, `egress_snmp_auth` and `egress_snmp_priv` (22 lines).

**The method:** as above, 2027-01-02 ~03:1x UTC, in one scripts/nmas-control copy: the baseline,
then the canary, then each rule's lines put back to `\s`, one rule at a time, the file restored
and compared byte for byte after the last. The aimed tests, run with `-x`:
tests/test_redact_ios_shapes.py and tests/test_redact_egress.py (1,036 tests).

| Mutant | Result | First test failing |
|---|---|---|
| the canary: `_positional` raises | killed | a line holding no secret is left whole |
| `_HASH_TYPE` back to `\s` | killed | a type ending its line is the value (`enable secret 5`) |
| `snmp_community` | killed | a keyword ending its line takes nothing from the next |
| `snmp_community`, the host form (five lines) | killed | the same (`snmp-server host`) |
| `user_password`, IOS (three lines) | killed | the same (`username … secret`) |
| `enable_secret` | killed | the same (`enable secret`) |
| `user_password`, AOS-CX | killed | the same (`user … password ciphertext`) |
| `user_password`, ProCurve (two lines) | killed | ProCurve's next line is kept |
| `key_string` | killed | a keyword ending its line (`key-string`) |
| `line_password` | killed | the same (a vty's `password`) |
| `http_client_password` | killed | the same (`ip http client password`) |
| `ppp_password` | killed | the same (`ppp chap password`) |
| `egress_password` | killed | an egress shape ending its line (`password`) |
| `egress_key` | killed | the C2085 golden masked on egress whole (its key chain) |
| `egress_snmp_auth` | killed | an egress shape ending its line (`auth sha`) |
| `egress_snmp_priv` | killed | the same (`priv aes`) |

**The result: 15 mutants with the canary, all killed.** The redaction, masking, secret, parser,
round-trip and config-read tests pass (1,850 in 38 files).

## 2027-01-02: a ProCurve account line keeps its account keyword (C4745), by hand

**What changed:** `redact.py`'s `line_password` gains a negative lookahead: it leaves ProCurve's
whole account line, `password {manager|operator} [user-name <u>] {sha1|sha256|plaintext}
<hash>` with its hash present, whose hash `user_password` masks. A bare `password manager`
stays masked (an IOS line's password may be the word itself).

**The method:** as above, 2027-01-02 ~04:1x UTC, in one scripts/nmas-control copy, each mutant
of the guard alone, against tests/test_redact_ios_shapes.py and tests/test_redact_egress.py
(1,043 tests), with `-x`.

| Mutant | Result | First test failing |
|---|---|---|
| the canary: no guard (the code before) | killed | a full ProCurve line keeps `manager` |
| the hash not required after the type | killed | ` password manager sha1` stays masked |
| the account keyword alone refused (the unsafe fix) | killed | a bare `password manager` stays masked |
| no `user-name` clause | killed | `password manager user-name "admin" sha1 …` keeps `manager` |
| `sha1` only | killed | `password manager plaintext …` keeps `manager` |
| `manager` only | killed | `password operator sha1 …` keeps `operator` |

**The result: 5 mutants with the canary, all killed.** The redaction, masking, secret, parser,
round-trip and config-read tests pass (1,885 with the register's).

## 2027-01-02: a seed that does not commit keeps none of the secrets it stored (C337), by hand

**What changed:** `seed.apply` stores the golden's secret values before its one commit. It now
reads what the credential store held under each key it will write
(`credentials.template_secret_entries`, the entries still sealed), and when the device's seed
does not commit (its write refused as a leak, a store failing part way, or the commit failing)
it returns those keys to it (`credentials.put_back_template_secrets`): an entry held before is
restored whole, with its value, kind, owner and age, and a key that was not stored is removed.
The result says so. The device is held for the whole apply, so no other writer of its keys
runs meanwhile.

**The method:** 2027-01-02 ~05:4x UTC, each mutant alone in one scripts/nmas-control copy,
against tests/test_seed_intent.py and tests/test_device_seed_v2.py (42 tests).

| Mutant | Result | First tests failing |
|---|---|---|
| no put-back anywhere (the canary: the code before) | killed (3) | each of the three paths keeps a secret |
| no put-back after a failed commit | killed (1) | a failed commit |
| no put-back after a refused write | killed (1) | a refused write |
| no put-back after a store failing part way | killed (1) | a store failing at its second key |
| the written keys not remembered for the commit | killed (1) | a failed commit |
| the snapshot taken after the store | killed (3) | a failed commit, a refused write |
| a key that was absent not removed | killed (2) | a failed commit, a refused write |
| a held entry not restored | killed (3) | a refused write, a failed store |
| the put-back never saved | killed (3) | a refused write, a failed store |
| the put-back run after a commit that succeeded too | killed (3) | the secrets move into the store; a seed that commits keeps them |

**The result: 9 mutants with the canary, all killed.** The credential, secret, seed and
resolver tests pass (607, 16 skipped).

## 2027-01-02: importing the device chain opens no application key (C2615), by hand

**What changed:** `modules/device.py`'s `fernet`, which encrypts and decrypts the inventory's
stored credentials, was `Fernet(load_key())` at import, so importing the module read the
application key, or created one in a store that held none. It is now `_StoreFernet`, which
opens the key on its first encrypt or decrypt and keeps it for the process, under a lock.

**The method:** 2027-01-02 ~06:5x UTC, each mutant alone in one scripts/nmas-control copy,
against tests/test_harness_isolation.py, test_adopt_account.py, test_credential_rotation.py,
test_credential_check_is_three_valued.py, test_breakglass.py and test_console_keys.py (401 tests).

| Mutant | Result | First tests failing |
|---|---|---|
| the key opened at import (the canary: the code before) | killed (1) | importing the device chain opens no key |
| the key opened when the object is made | killed (1) | the same |
| encrypt returns its input | killed (3) | a written copy is seen; the inventory row is written; the round trip |
| decrypt under a fresh key | killed (2) | a written copy is seen; the round trip |

Two mutants were not run, each equivalent by construction: the key opened anew on every call
(`load_key` returns the one key the store holds, so every answer is the same), and `ttl` not
passed on (no caller passes one).

**The result: 3 mutants with the canary, all killed.**
