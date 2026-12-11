"""The Anthropic adapter's contract, field by field (`modules/ai/anthropic_adapter.py`, the
irreversible tier's send: PHASE8_PLAN 15.12), through a fake session, no network: what one
request carries, what each answer becomes (its kind, its words, its status, attempts and the
rate-limit headers kept), the waits it sleeps and when it stops. Written from tier run #63's
survivors in `send`, `_error_words`, `_retry_after` and `ratelimit_headers` (2026-10-25):
tests/test_ai_gateway.py held each answer's KIND, and this file holds the rest.
"""
import pytest
import requests

from modules.ai import anthropic_adapter as A
from tests.test_ai_gateway import OK_BODY, _Resp, _Session

KEY = "sk-planted-test-key-0123456789"
BODY = {"model": "claude-haiku-5-5", "max_tokens": 64, "messages": [{"role": "user",
                                                                   "content": "w"}]}
KEPT = {"anthropic-ratelimit-requests-remaining": "49"}


def _err(status, kind="api_error", message="the provider's own words", headers=None):
    return _Resp(status, {"error": {"type": kind, "message": message}}, headers or dict(KEPT))


def _raised(*responses, **kw):
    with pytest.raises(A.AdapterError) as got:
        A.send(BODY, KEY, session=_Session(*responses), sleep=kw.pop("sleep", pytest.fail), **kw)
    return got.value


# ---------------------------------------------------------------------------- one request

def test_one_request_carries_the_body_its_three_headers_and_the_timeout():
    s = _Session(_Resp(200, OK_BODY, dict(KEPT)))
    A.send(BODY, KEY, session=s, sleep=pytest.fail)
    (sent,) = s.sent
    # Every send is streamed (7b0bb884): the body is the request with "stream": true, posted
    # with stream=True, under the connect and idle bounds.
    assert sent["json"] == dict(BODY, stream=True) and sent["timeout"] == A.TIMEOUT
    assert sent["stream"] is True
    assert sent["headers"] == {"x-api-key": KEY, "anthropic-version": "2023-06-01",
                               "content-type": "application/json"}


def test_a_reply_carries_its_latency_by_the_clock_given():
    # The stream reads the same clock for each event's gap (7b0bb884), so the send's start is
    # its first reading and every later reading is the answer's end.
    ticks = iter([100.0])
    reply = A.send(BODY, KEY, session=_Session(_Resp(200, OK_BODY, {})), sleep=pytest.fail,
                   clock=lambda: next(ticks, 102.5))
    assert reply.latency_s == 2.5


def test_no_key_refuses_in_its_words():
    with pytest.raises(A.KeyRefused) as no_key:
        A.send(BODY, "", session=_Session())
    assert str(no_key.value) == "no API key is set"


# ---------------------------------------------------------------------------- each failure

@pytest.mark.parametrize("status,cls", [(401, A.KeyRefused), (403, A.KeyRefused),
                                        (400, A.BadRequest), (404, A.BadRequest),
                                        (413, A.BadRequest), (405, A.ProviderDown),
                                        (414, A.ProviderDown), (501, A.ProviderDown)])
def test_each_refusal_is_its_kind_with_its_words_status_attempts_and_headers(status, cls):
    got = _raised(_err(status, "some_error", "it said why"))
    assert type(got) is cls, (status, type(got))
    assert str(got) == f"HTTP {status}: some_error: it said why"
    assert (got.status, got.attempts, got.headers) == (status, 1, KEPT)


def test_a_200_that_is_not_json_is_the_provider_down_with_its_fields():
    """A 200 whose body is no event stream (an HTML page from a proxy) is a broken stream
    (7b0bb884: every send streamed): `StreamFailed`, never parsed, with nothing billed said
    (no message_start, no output, no usage), its attempts and headers kept. Said as what it
    was, a 200 that is no event stream, with its status (the correctness review's audit, half
    1 row 4, 2026-11-18: eefb5f42 dropped both with no decision, copying the product's "the
    stream ended" words)."""
    got = _raised(_Resp(200, None, dict(KEPT), text="<html>"))
    assert type(got) is A.StreamFailed
    assert str(got) == "HTTP 200 with a body that is not an event stream: no event in it"
    assert (got.status, got.attempts, got.headers) == (200, 1, KEPT)
    assert (got.partial, got.output_began, got.usage) == (False, False, {})


@pytest.mark.parametrize("exc,words,attempts", [
    # C1987: a read timeout is sent once more at most, a connection error up to MAX_RETRIES.
    (requests.Timeout("t"), "no answer within 60 s (Timeout) after 2 attempts", 2),
    (requests.ConnectionError("c"),
     f"could not reach {A.URL} (ConnectionError) after 3 attempts", 3),
    (requests.ConnectTimeout("c"), "could not connect within 5 s (ConnectTimeout) after 3 "
                                   "attempts", 3),
])
def test_no_answer_and_no_route_say_which(exc, words, attempts):
    got = _raised(*[exc] * attempts, sleep=lambda s: None)
    assert type(got) is A.ProviderDown and str(got) == words and got.attempts == attempts


def test_a_request_that_cannot_be_made_is_never_retried():
    got = _raised(requests.exceptions.InvalidURL("u"))
    assert type(got) is A.ProviderDown and got.attempts == 1 and got.retries == []
    assert str(got) == f"could not reach {A.URL} (InvalidURL)"


# ---------------------------------------------------------------------------- C1987's retries

@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_a_provider_failure_that_processed_nothing_is_retried_as_a_429_is(status):
    slept = []
    s = _Session(_err(status), _Resp(200, OK_BODY, {}))
    reply = A.send(BODY, KEY, session=s, sleep=slept.append)
    assert (reply.attempts, slept, len(s.sent)) == (2, [1.0], 2)
    assert reply.retries == [{"why": f"HTTP {status}", "wait_s": 1.0}]
    assert reply.may_bill_twice is False


def test_a_503_waits_what_retry_after_says_and_its_last_says_its_attempts():
    slept = []
    A.send(BODY, KEY, session=_Session(_err(503, headers={"retry-after": "3"}),
                                       _Resp(200, OK_BODY, {})), sleep=slept.append)
    assert slept == [3.0]
    got = _raised(*[_err(503, "api_error", "down")] * 3, sleep=lambda s: None)
    assert type(got) is A.ProviderDown
    assert str(got) == "HTTP 503 after 3 attempts: api_error: down"
    assert (got.status, got.attempts) == (503, 3)
    assert got.retries == [{"why": "HTTP 503", "wait_s": 1.0}, {"why": "HTTP 503", "wait_s": 2.0}]
    over = _raised(_err(502, headers={"retry-after": "21"}))
    assert type(over) is A.ProviderDown and "asks for 21 s, over the 20 s" in str(over)


@pytest.mark.parametrize("exc,why", [(requests.ConnectionError("c"), "ConnectionError"),
                                     (requests.ConnectTimeout("c"), "ConnectTimeout")])
def test_a_connection_error_is_retried_and_bills_nothing_twice(exc, why):
    slept = []
    reply = A.send(BODY, KEY, session=_Session(exc, exc, _Resp(200, OK_BODY, {})),
                   sleep=slept.append)
    assert (reply.attempts, slept) == (3, [1.0, 2.0])
    assert reply.retries == [{"why": why, "wait_s": 1.0}, {"why": why, "wait_s": 2.0}]
    assert reply.may_bill_twice is False


def test_a_read_timeout_is_sent_once_more_and_says_it_may_be_billed_twice():
    slept = []
    s = _Session(requests.ReadTimeout("r"), _Resp(200, OK_BODY, {}))
    reply = A.send(BODY, KEY, session=s, sleep=slept.append)
    assert (reply.attempts, slept, len(s.sent)) == (2, [1.0], 2)
    assert reply.retries == [{"why": "ReadTimeout", "wait_s": 1.0, "may_bill_twice": True}]
    assert reply.may_bill_twice is True


def test_a_second_read_timeout_is_not_sent_again():
    s = _Session(requests.ReadTimeout("r"), requests.ReadTimeout("r"), _Resp(200, OK_BODY, {}))
    with pytest.raises(A.ProviderDown) as got:
        A.send(BODY, KEY, session=s, sleep=lambda w: None)
    assert len(s.sent) == 2 and got.value.attempts == 2
    assert str(got.value) == "no answer within 60 s (ReadTimeout) after 2 attempts"
    assert got.value.may_bill_twice is True


def test_a_read_timeout_never_resent_bills_nothing_twice():
    """The flag says a request was SENT again after a read timeout: a timeout on the last
    attempt, resent by nobody, leaves it False."""
    got = _raised(_err(503), _err(503), requests.ReadTimeout("r"), sleep=lambda s: None)
    assert type(got) is A.ProviderDown and got.attempts == 3
    assert [r["why"] for r in got.retries] == ["HTTP 503", "HTTP 503"]
    assert got.may_bill_twice is False


def test_a_workspace_limit_and_a_broken_stream_after_a_retry_carry_the_retries():
    limit = _err(400, "invalid_request_error",
                 "You have reached your specified workspace API usage limits.")
    got = _raised(_err(503), limit, sleep=lambda s: None)
    assert type(got) is A.WorkspaceLimit and got.attempts == 2
    assert got.retries == [{"why": "HTTP 503", "wait_s": 1.0}]
    broken = _raised(requests.ConnectionError("c"), _Resp(200, None, {}, text="<html>"),
                     sleep=lambda s: None)
    assert type(broken) is A.StreamFailed and broken.attempts == 2
    assert broken.retries == [{"why": "ConnectionError", "wait_s": 1.0}]


def test_an_error_after_a_retry_carries_the_retries_before_it():
    got = _raised(requests.ReadTimeout("r"), _err(401, "authentication_error", "no"),
                  sleep=lambda s: None)
    assert type(got) is A.KeyRefused and got.attempts == 2
    assert got.retries == [{"why": "ReadTimeout", "wait_s": 1.0, "may_bill_twice": True}]
    assert got.may_bill_twice is True


# ---------------------------------------------------------------------------- the waits

def test_a_retry_after_of_zero_is_slept_as_zero():
    slept = []
    A.send(BODY, KEY, session=_Session(_err(429, headers={"retry-after": "0"}),
                                       _Resp(200, OK_BODY, {})), sleep=slept.append)
    assert slept == [0.0]


def test_a_retry_after_at_the_bound_is_waited_and_one_over_it_is_not():
    slept = []
    A.send(BODY, KEY, session=_Session(_err(529, headers={"retry-after": "20"}),
                                       _Resp(200, OK_BODY, {})), sleep=slept.append)
    assert slept == [20.0]
    got = _raised(_err(529, "overloaded_error", "busy", headers={"retry-after": "21"}))
    assert type(got) is A.Overloaded
    assert str(got) == ("HTTP 529: the provider asks for 21 s, over the 20 s a waiting call "
                        "allows: overloaded_error: busy")
    assert (got.status, got.attempts, got.headers) == (529, 1, {"retry-after": "21"})


def test_the_last_retry_says_its_attempts_and_keeps_its_fields():
    got = _raised(*[_err(429, "rate_limit_error", "slow down")] * 3, sleep=lambda s: None)
    assert type(got) is A.RateLimited
    assert str(got) == "HTTP 429 after 3 attempts: rate_limit_error: slow down"
    assert (got.status, got.attempts, got.headers) == (429, 3, KEPT)


@pytest.mark.parametrize("second,cls", [
    (_err(401), A.KeyRefused), (_err(400), A.BadRequest), (_err(501), A.ProviderDown),
    (_Resp(200, None, {}, text="<html>"), A.StreamFailed),  # no stream: broken (7b0bb884)
    # C1987: a timeout and a connection error are retried now (their own tests above); a
    # request that cannot be made is not.
    (requests.exceptions.InvalidURL("u"), A.ProviderDown),
    (_err(529, headers={"retry-after": "60"}), A.Overloaded),
])
def test_an_error_after_a_retry_counts_both_attempts(second, cls):
    got = _raised(_err(429, headers={"retry-after": "1"}), second, sleep=lambda s: None)
    assert type(got) is cls and got.attempts == 2, (type(got), got.attempts)


def test_each_wait_is_logged_with_its_status_attempt_and_seconds(caplog):
    import logging
    caplog.set_level(logging.INFO, logger=A.__name__)
    A.send(BODY, KEY, session=_Session(_err(429, headers={"retry-after": "3"}),
                                       _Resp(200, OK_BODY, {})), sleep=lambda s: None)
    assert [r.getMessage() for r in caplog.records if r.name == A.__name__] == [
        "anthropic: HTTP 429, attempt 1, waiting 3.0 s"]


@pytest.mark.parametrize("headers,wait", [({"retry-after": "3"}, 3.0),
                                          ({"retry-after": "-4"}, 0.0),
                                          ({"retry-after": "soon"}, None), ({}, None),
                                          (None, None)])
def test_retry_after_is_its_seconds_or_none(headers, wait):
    assert A._retry_after(headers) == wait


# ---------------------------------------------------------------------------- the words

@pytest.mark.parametrize("body,words", [
    ({"error": {"type": "invalid_request_error", "message": "bad thing"}},
     "invalid_request_error: bad thing"),
    ({"error": {"message": "only a message"}}, "only a message"),
    ({"error": {"type": "overloaded_error"}}, "overloaded_error"),
    ({"error": {"type": "t", "message": "a value named X"}}, "t: a value named X"),
    ({"error": {}}, "HTTP 500"),
    ({}, "HTTP 500"),
])
def test_the_error_words_are_the_providers_type_and_message(body, words):
    assert A._error_words(_Resp(500, body)) == words


@pytest.mark.parametrize("body, text, words", [
    ({"error": "Overloaded"}, '{"error": "Overloaded"}', "Overloaded"),
    ({"error": ["a", "b"]}, '{"error": ["a", "b"]}', "['a', 'b']"),
    ({"error": 7}, '{"error": 7}', "7"),
    (["not", "an", "object"], '["not", "an", "object"]', '["not", "an", "object"]'),
    ("a string", '"a string"', '"a string"'),
    ({"error": None}, '{"error": null}', "HTTP 500"),
], ids=["error-a-string", "error-a-list", "error-a-number", "body-a-list", "body-a-string",
        "error-null"])
def test_an_error_of_any_shape_is_said_as_its_text_and_never_raises(body, text, words):
    """C2088: an ``error`` that is not an object, or a body that is not one, raised
    AttributeError out of the adapter, so the gateway recorded a non-adapter failure."""
    assert A._error_words(_Resp(500, body, text=text)) == words


def test_an_error_string_is_its_first_200_characters():
    assert A._error_words(_Resp(500, {"error": "e" * 250}, text="")) == "e" * 200


def test_a_body_that_is_not_json_is_its_first_200_characters():
    assert A._error_words(_Resp(502, None, text="x" * 250)) == "x" * 200
    assert A._error_words(_Resp(502, None, text="")) == "HTTP 502"


def test_the_words_are_cut_at_300_and_masked_without_reading_the_store(monkeypatch):
    from modules import redact

    def never():
        raise AssertionError("the error words read the secrets store")
    monkeypatch.setattr(redact, "known_secret_values", never)
    long = A._error_words(_Resp(500, {"error": {"type": "t", "message": "m" * 400}}))
    assert long == ("t: " + "m" * 400)[:300]
    masked = A._error_words(_Resp(500, {"error": {"type": "t",
                                                  "message": "password plantedPw99 refused"}}))
    assert "plantedPw99" not in masked and "<redacted:" in masked


def test_the_rate_limit_headers_kept_are_the_providers_and_retry_after_in_any_case():
    got = A.ratelimit_headers({"Anthropic-RateLimit-Requests-Remaining": "49",
                               "X-RateLimit-Limit": "50", "Retry-After": "3",
                               "Content-Type": "application/json"})
    assert got == {"anthropic-ratelimit-requests-remaining": "49", "x-ratelimit-limit": "50",
                   "retry-after": "3"}
