"""The one way in which the project asks an AI model: an address, a model name and a key.

No model answers in these tests and nothing is sent anywhere: a stand-in takes the place
of the request and keeps what it was handed. The key in these tests is a made-up word.
"""

from __future__ import annotations

import json

import pytest

from retail.ai import setting

ADDRESS = "http://127.0.0.1:8080/v1/chat/completions"
MESSAGES = [
    {"role": "system", "content": "You write one query."},
    {"role": "user", "content": "Question: how many?"},
]
A_KEY = "a-made-up-key-for-tests"


def good(text: str = "SELECT 1", **more: object) -> bytes:
    answer = {
        "choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 900, "completion_tokens": 12},
        **more,
    }
    return json.dumps(answer).encode("utf-8")


def stand_in(status: int = 200, content: bytes | None = None):
    """A stand-in for the request: it keeps what it was handed and gives one answer."""

    def post(address: str, headers: dict[str, str], body: bytes) -> tuple[int, bytes]:
        post.handed.append((address, headers, json.loads(body)))
        return status, good() if content is None else content

    post.handed = []
    return post


def test_one_request_goes_to_the_address_of_the_setting_and_to_no_other_place():
    post = stand_in()
    one = setting.Setting(ADDRESS, "a-model", extra={"cache_prompt": True})
    reply = setting.ask(one, MESSAGES, 400, post)
    ((address, headers, asked),) = post.handed
    assert address == ADDRESS
    assert headers == {"Content-Type": "application/json"}
    assert asked == {
        "model": "a-model",
        "messages": MESSAGES,
        "temperature": 0,
        "seed": setting.SEED,
        "max_tokens": 400,
        "stream": False,
        "cache_prompt": True,
    }
    assert (reply.text, reply.tokens_read, reply.tokens_written) == ("SELECT 1", 900, 12)
    assert reply.stopped_because == "stop" and reply.seconds >= 0


def test_the_same_question_is_asked_in_the_same_way_every_time():
    """Temperature 0 and a fixed seed: the request itself never differs between two runs."""
    first, second = stand_in(), stand_in()
    one = setting.Setting(ADDRESS, "a-model")
    setting.ask(one, MESSAGES, 40, first)
    setting.ask(one, MESSAGES, 40, second)
    assert first.handed == second.handed
    assert first.handed[0][2]["temperature"] == 0


def test_a_setting_without_a_key_sends_no_key(monkeypatch):
    monkeypatch.setenv("A_MODEL_KEY", A_KEY)
    post = stand_in()
    setting.ask(setting.Setting(ADDRESS, "a-model"), MESSAGES, 40, post)
    assert "Authorization" not in post.handed[0][1]
    assert A_KEY not in json.dumps(post.handed)


def test_the_key_is_read_from_the_environment_and_sent_only_as_a_header(monkeypatch):
    monkeypatch.setenv("A_MODEL_KEY", f"  {A_KEY}\n")
    post = stand_in()
    one = setting.Setting("https://models.example/v1/chat/completions", "a-model", "A_MODEL_KEY")
    setting.ask(one, MESSAGES, 40, post)
    ((address, headers, asked),) = post.handed
    assert headers["Authorization"] == f"Bearer {A_KEY}"
    assert A_KEY not in address and A_KEY not in json.dumps(asked)
    # The setting itself holds the name of the variable, never the key.
    assert A_KEY not in repr(one)


def test_a_setting_that_names_a_key_does_not_ask_without_it(monkeypatch):
    monkeypatch.delenv("A_MODEL_KEY", raising=False)
    post = stand_in()
    one = setting.Setting(ADDRESS, "a-model", "A_MODEL_KEY")
    with pytest.raises(setting.ModelError, match="A_MODEL_KEY"):
        setting.ask(one, MESSAGES, 40, post)
    monkeypatch.setenv("A_MODEL_KEY", "   ")
    with pytest.raises(setting.ModelError, match="it is empty"):
        setting.ask(one, MESSAGES, 40, post)
    assert post.handed == []


@pytest.mark.parametrize(
    ("status", "content", "said"),
    [
        (400, b'{"error": {"message": "the request exceeds the available context size"}}', "400"),
        (500, b"Internal Server Error", "status 500"),
        (503, b"", "status 503"),
        (200, b"this is no JSON", "another form"),
        (200, b'{"choices": []}', "another form"),
        (200, b'{"choices": [{"text": "SELECT 1"}]}', "another form"),
        (200, b'["a", "list"]', "another form"),
        (200, b'{"choices": [{"message": {"content": ["SELECT 1"]}}]}', "not text"),
    ],
)
def test_an_answer_that_is_no_answer_is_a_matter_of_the_one_request(status, content, said):
    """The server answered, so the next request may well work: the caller can go on."""
    with pytest.raises(setting.NoUsableAnswer, match=said):
        setting.ask(setting.Setting(ADDRESS, "a-model"), MESSAGES, 40, stand_in(status, content))
    # It is a ModelError too, for a caller that does not tell the two apart.
    assert issubclass(setting.NoUsableAnswer, setting.ModelError)


def test_a_server_that_does_not_answer_is_another_matter():
    def post(address, headers, body):
        raise setting.ModelError("The model did not answer: URLError.")

    with pytest.raises(setting.ModelError) as caught:
        setting.ask(setting.Setting(ADDRESS, "a-model"), MESSAGES, 40, post)
    assert not isinstance(caught.value, setting.NoUsableAnswer)


def test_nothing_listens_at_an_address_that_nobody_serves():
    """The real request, to a port of this machine at which nothing answers."""
    with pytest.raises(setting.ModelError, match="did not answer") as caught:
        setting.post_plainly("http://127.0.0.1:9/v1/chat/completions", {}, b"{}")
    assert not isinstance(caught.value, setting.NoUsableAnswer)


def test_an_error_is_shown_in_part_and_never_with_the_key(monkeypatch):
    monkeypatch.setenv("A_MODEL_KEY", A_KEY)
    long = (f"The key {A_KEY} is not allowed. " + "x" * 1000).encode("utf-8")
    one = setting.Setting(ADDRESS, "a-model", "A_MODEL_KEY")
    with pytest.raises(setting.NoUsableAnswer) as caught:
        setting.ask(one, MESSAGES, 40, stand_in(401, long))
    said = str(caught.value)
    assert A_KEY not in said and "<the key>" in said
    assert len(said) < 400


def test_an_empty_answer_is_an_answer_and_thinking_is_left_out():
    post = stand_in(200, good("<think>Which table? The weekly one.</think>\n SELECT 1 "))
    reply = setting.ask(setting.Setting(ADDRESS, "a-model"), MESSAGES, 40, post)
    assert reply.text == "SELECT 1" and reply.thinking > 0
    assert setting.ask(setting.Setting(ADDRESS, "a-model"), MESSAGES, 40, stand_in()).thinking == 0
    empty = json.dumps({"choices": [{"message": {"content": None}, "finish_reason": "length"}]})
    reply = setting.ask(
        setting.Setting(ADDRESS, "a-model"), MESSAGES, 40, stand_in(200, empty.encode("utf-8"))
    )
    assert (reply.text, reply.stopped_because) == ("", "length")
    assert reply.tokens_read is None and reply.tokens_written is None


@pytest.mark.parametrize(
    ("written", "kept"),
    [
        ("SELECT 1", "SELECT 1"),
        ("<think>a</think>SELECT 1", "SELECT 1"),
        ("<think>a</think>SELECT<think>b\nc</think> 1", "SELECT 1"),
        # The model ran out of room while it was thinking: nothing of it is an answer.
        ("<think>The question asks about the replay_weekly table and", ""),
        ("replay_weekly <think>or is it another", "replay_weekly"),
        # The server gave the start of the block to the model and hands on only its end.
        ("It may be kpi_weekly.</think>replay_weekly", "replay_weekly"),
        ("a</think>b</think> replay_weekly", "replay_weekly"),
        ("<think></think>", ""),
        ("", ""),
    ],
)
def test_thinking_is_no_part_of_an_answer_also_when_its_block_is_left_open(written, kept):
    assert setting.without_thinking(written) == kept
    reply = setting.ask(
        setting.Setting(ADDRESS, "a-model"), MESSAGES, 40, stand_in(200, good(written))
    )
    assert reply.text == kept
    assert reply.thinking == len(written.strip()) - len(kept)


def test_thinking_that_a_server_keeps_apart_is_counted_and_never_taken_for_the_answer():
    apart = {"role": "assistant", "content": "", "reasoning_content": " The user asks. "}
    answer = {"choices": [{"message": apart, "finish_reason": "length"}]}
    reply = setting.ask(
        setting.Setting(ADDRESS, "a-model"),
        MESSAGES,
        40,
        stand_in(200, json.dumps(answer).encode("utf-8")),
    )
    assert (reply.text, reply.stopped_because, reply.thinking) == ("", "length", 14)
    apart["reasoning_content"] = ["a", "list"]
    with pytest.raises(setting.NoUsableAnswer, match="not text"):
        setting.ask(
            setting.Setting(ADDRESS, "a-model"),
            MESSAGES,
            40,
            stand_in(200, json.dumps(answer).encode("utf-8")),
        )


def test_counts_that_are_no_whole_numbers_are_not_taken_for_counts():
    odd = good(usage={"prompt_tokens": "many", "completion_tokens": True}, timings=["fast"])
    reply = setting.ask(setting.Setting(ADDRESS, "a-model"), MESSAGES, 40, stand_in(200, odd))
    assert reply.tokens_read is None and reply.tokens_written is None
    assert reply.timings == {}
