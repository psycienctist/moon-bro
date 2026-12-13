"""Tarot tests. Every AI call here is faked: no network, no real keys.

Run with `python test_tarot_reading.py` or with pytest.
"""
import pathlib

import requests

import tarot_reading as tr
from tarot_reading import DECK, POSITIONS, _draw_cards

HERE = pathlib.Path(__file__).resolve().parent
FAKE_KEYS = {
    "openrouter": "fake-or-key",
    "groq": "fake-groq-key",
    "cloudflare_account_id": "fake-acct",
    "cloudflare_api_token": "fake-cf-token",
}


# --- Deck tests (unchanged from before) ------------------------------------

def test_complete_tarot_deck_has_78_unique_cards():
    assert len(DECK) == 78
    assert len({card["name"] for card in DECK}) == 78
    assert sum(card["arcana"] == "Major Arcana" for card in DECK) == 22
    assert sum(card["arcana"] == "Minor Arcana" for card in DECK) == 56


def test_every_card_has_upright_reversed_and_constructive_guidance():
    for card in DECK:
        assert card["upright"].strip()
        assert card["reversed"].strip()
        assert card["advice"].strip()
        assert card["image_file"].strip()


def test_spreads_have_expected_positions():
    assert len(POSITIONS["One-card reflection"]) == 1
    assert len(POSITIONS["Three-card reflection"]) == 3
    assert len(POSITIONS["Celtic Cross"]) == 10


def test_draw_has_no_duplicate_cards():
    for count in (1, 3, 10):
        cards = _draw_cards(count)
        assert len(cards) == count
        assert len({card["name"] for card, _ in cards}) == count


# --- Fake AI ----------------------------------------------------------------

class FakeResponse:
    def __init__(self, status, data):
        self.status_code = status
        self._data = data

    def json(self):
        return self._data


class FakeAI:
    """Stands in for requests.post. `script` maps a target to a reply:
    a string (answers with it), an int (HTTP error), or an exception instance.
    Targets: an OpenRouter model id, "groq" or "cloudflare". Unlisted targets answer "ok".
    """

    def __init__(self, script=None):
        self.script = dict(script or {})
        self.calls = []  # list of target names, in order
        self.payloads = []
        self.urls = []

    def __call__(self, url, headers=None, json=None, timeout=None):
        if "openrouter.ai" in url:
            target = json["model"]
        elif "groq.com" in url:
            target = "groq"
        elif "cloudflare.com" in url:
            target = "cloudflare"
        else:
            raise AssertionError("unexpected URL " + url)
        self.calls.append(target)
        self.payloads.append(json)
        self.urls.append(url)
        reply = self.script.get(target, "ok from " + target)
        if isinstance(reply, list):  # a list gives one reply per call
            reply = reply.pop(0) if reply else "ok from " + target
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, int):
            return FakeResponse(reply, {})
        if target == "cloudflare":
            return FakeResponse(200, {"result": {"response": reply}, "success": True})
        return FakeResponse(200, {"choices": [{"message": {"content": reply}}]})


def install(script=None, keys=FAKE_KEYS):
    fake = FakeAI(script)
    tr.requests.post = fake
    tr._get_key = lambda name: keys.get(name)
    return fake


OR1, OR2, OR3 = tr.OPENROUTER_FREE_MODELS
_ORIGINAL_POST, _ORIGINAL_GET_KEY = requests.post, tr._get_key


def teardown_function(_function=None):
    """Undo the fakes after each test (pytest calls this; the runner below does too)."""
    requests.post = _ORIGINAL_POST
    tr._get_key = _ORIGINAL_GET_KEY


def sample_draw():
    lookup = {card["name"]: card for card in DECK}
    drawn = [(lookup["Justice"], False), (lookup["Six of Swords"], True), (lookup["The Star"], False)]
    labels = POSITIONS["Three-card reflection"]
    meanings = ["meaning one", "meaning two", "meaning three"]
    return drawn, labels, meanings


SKY = {"date": "Sunday, December 13, 2026", "moon_phase": "Waning Crescent", "moon_sign": "Scorpio"}


# --- Settings ---------------------------------------------------------------

def test_settings_block_holds_every_model_and_order_once():
    source = (HERE / "tarot_reading.py").read_text()
    for model in (tr.GROQ_MODEL, tr.CLOUDFLARE_MODEL, *tr.OPENROUTER_FREE_MODELS):
        assert source.count(f'"{model}"') == 1, model
    assert tr.CARD_ROTATION == ("groq", "cloudflare")
    assert tr.SYNTHESIS_CHAIN == ("openrouter", "groq", "cloudflare")
    assert all(model.endswith(":free") for model in tr.OPENROUTER_FREE_MODELS)


def test_gemini_is_gone():
    source = (HERE / "tarot_reading.py").read_text().lower()
    assert "gemini" not in source
    assert "generativelanguage" not in source


def test_tarot_module_does_not_import_app():
    source = (HERE / "tarot_reading.py").read_text()
    assert "import app" not in source and "from app" not in source


def test_app_passes_date_and_moon_before_rendering_tarot():
    source = (HERE / "app.py").read_text()
    block = source[source.index('elif current_page == "Tarot":'):source.index("tarot_reading.render_tarot()")]
    assert 'st.session_state["tarot_sky"]' in block
    assert "get_celestial_data" in block and '"moon_phase"' in block and '"moon_sign"' in block


# --- End tag ----------------------------------------------------------------

def test_tag_on_last_line_is_read_and_removed():
    assert tr.parse_tag("A hopeful thread.\nSYNTHESIS") == ("A hopeful thread.", "SYNTHESIS")
    assert tr.parse_tag("No clear thread.\nNONE") == ("No clear thread.", "NONE")
    assert tr.parse_tag("No clear thread.\n\n**none**") == ("No clear thread.", "NONE")
    assert tr.parse_tag("Text.\nTag: NONE") == ("Text.", "NONE")


def test_all_caps_tag_at_end_of_last_line_is_read():
    assert tr.parse_tag("Keep going. SYNTHESIS") == ("Keep going.", "SYNTHESIS")
    assert tr.parse_tag("Each card helps alone. NONE") == ("Each card helps alone.", "NONE")


def test_missing_tag_counts_as_synthesis_and_keeps_text():
    assert tr.parse_tag("A reading with no tag.") == ("A reading with no tag.", "SYNTHESIS")
    # the ordinary word "none" is not a tag
    assert tr.parse_tag("Worries? There are none.") == ("Worries? There are none.", "SYNTHESIS")


def test_auto_second_opinion_only_on_none():
    assert tr.needs_auto_second_opinion({"text": "x", "tag": "NONE"})
    assert not tr.needs_auto_second_opinion({"text": "x", "tag": "SYNTHESIS"})
    assert not tr.needs_auto_second_opinion({"text": None, "tag": None})


# --- Card readings: alternation and fallback --------------------------------

def test_cards_alternate_and_next_reading_starts_with_last_second():
    assert tr.card_provider_orders(0, 3) == [("groq", "cloudflare"), ("cloudflare", "groq"), ("groq", "cloudflare")]
    assert tr.next_card_start(0) == 1
    assert tr.card_provider_orders(1, 3) == [("cloudflare", "groq"), ("groq", "cloudflare"), ("cloudflare", "groq")]
    assert tr.next_card_start(1) == 0


def test_card_reading_calls_follow_the_alternation():
    fake = install()
    results = tr.read_cards(["p1", "p2", "p3"], 0)
    assert fake.calls == ["groq", "cloudflare", "groq"]
    assert [r["provider"] for r in results] == ["groq", "cloudflare", "groq"]
    fake = install()
    tr.read_cards(["p1", "p2", "p3"], tr.next_card_start(0))
    assert fake.calls == ["cloudflare", "groq", "cloudflare"]


def test_failed_card_provider_tries_the_other_then_reports():
    fake = install({"groq": [429, "groq ok", "groq ok"]})
    results = tr.read_cards(["p1", "p2", "p3"], 0)
    assert fake.calls == ["groq", "cloudflare", "cloudflare", "groq"]
    assert results[0]["provider"] == "cloudflare"
    assert results[0]["failures"] == [f"Groq ({tr.GROQ_MODEL}): HTTP 429"]


def test_card_with_both_providers_failing_has_no_text():
    fake = install({"groq": 500, "cloudflare": 503})
    results = tr.read_cards(["p1"], 0)
    assert fake.calls == ["groq", "cloudflare"]
    assert results[0]["text"] is None
    assert len(results[0]["failures"]) == 2  # the page then shows the written meaning


def test_card_provider_without_key_is_skipped_without_a_call():
    fake = install(keys={"groq": "k"})
    results = tr.read_cards(["p1", "p2", "p3"], 0)
    assert fake.calls == ["groq", "groq", "groq"]
    assert all(r["failures"] == [] for r in results)


# --- Synthesis order and second opinion --------------------------------------

def test_synthesis_tries_openrouter_free_models_in_order_then_groq_then_cloudflare():
    drawn, labels, meanings = sample_draw()
    fake = install({OR1: 429, OR2: 404, OR3: 502, "groq": 500, "cloudflare": "Thread found.\nSYNTHESIS"})
    result = tr.first_reading(drawn, labels, meanings, "", SKY)
    assert fake.calls == [OR1, OR2, OR3, "groq", "cloudflare"]
    assert result["provider"] == "cloudflare"
    assert result["label"] == f"Cloudflare ({tr.CLOUDFLARE_MODEL})"
    assert result["text"] == "Thread found." and result["tag"] == "SYNTHESIS"
    assert len(result["failures"]) == 4


def test_first_reading_stops_at_first_answer():
    drawn, labels, meanings = sample_draw()
    fake = install({OR1: 429, OR2: "Good.\nSYNTHESIS"})
    result = tr.first_reading(drawn, labels, meanings, "", SKY)
    assert fake.calls == [OR1, OR2]
    assert result["label"] == f"OpenRouter ({OR2})"


def test_reviewer_chain_never_includes_the_first_writer():
    for first in tr.SYNTHESIS_CHAIN:
        chain = tr.reviewer_chain(first)
        assert first not in chain and len(chain) == 2
    assert tr.reviewer_chain("openrouter") == ("groq", "cloudflare")
    assert tr.reviewer_chain("groq") == ("cloudflare", "openrouter")
    assert tr.reviewer_chain("cloudflare") == ("openrouter", "groq")


def test_second_opinion_comes_from_a_different_provider_even_when_one_fails():
    drawn, labels, meanings = sample_draw()
    for first_provider in tr.SYNTHESIS_CHAIN:
        first = {"provider": first_provider, "text": "first text", "tag": "NONE"}
        fake = install()
        review = tr.second_opinion(first, drawn, labels, meanings, "", SKY)
        assert review["provider"] != first_provider
        assert review["provider"] == tr.reviewer_chain(first_provider)[0]
    # reviewer's first choice fails: it moves on, and still never uses the first writer
    first = {"provider": "openrouter", "text": "first text", "tag": "NONE"}
    fake = install({"groq": 429})
    review = tr.second_opinion(first, drawn, labels, meanings, "", SKY)
    assert fake.calls == ["groq", "cloudflare"]
    assert review["provider"] == "cloudflare"


def test_call_counts_for_a_full_reading():
    drawn, labels, meanings = sample_draw()
    # Synthesis found: 3 card calls + 1 first reading = 4; the button adds 1.
    fake = install({OR1: "Thread.\nSYNTHESIS"})
    tr.read_cards(["p1", "p2", "p3"], 0)
    first = tr.first_reading(drawn, labels, meanings, "", SKY)
    assert not tr.needs_auto_second_opinion(first)
    assert len(fake.calls) == 4
    tr.second_opinion(first, drawn, labels, meanings, "", SKY)
    assert len(fake.calls) == 5
    # No synthesis: first reading + automatic second opinion = 2 calls.
    fake = install({OR1: "No thread.\nNONE"})
    first = tr.first_reading(drawn, labels, meanings, "", SKY)
    assert tr.needs_auto_second_opinion(first)
    tr.second_opinion(first, drawn, labels, meanings, "", SKY)
    assert fake.calls == [OR1, "groq"]


def test_no_keys_means_no_calls():
    drawn, labels, meanings = sample_draw()
    fake = install(keys={})
    result = tr.first_reading(drawn, labels, meanings, "", SKY)
    assert fake.calls == [] and result["text"] is None and result["failures"] == []
    assert not any(tr._provider_ready(p) for p in tr.SYNTHESIS_CHAIN)
    tr._get_key = lambda name: {"cloudflare_account_id": "a"}.get(name)
    assert not tr._provider_ready("cloudflare")  # needs both Cloudflare values


# --- Visible failures, payloads, prompts ------------------------------------

def test_failures_are_reported_without_leaking_keys():
    drawn, labels, meanings = sample_draw()
    leaky = requests.ConnectionError("failed for https://x/?key=fake-or-key")
    install({OR1: requests.Timeout("slow"), OR2: leaky, OR3: 500, "groq": "", "cloudflare": 401})
    result = tr.first_reading(drawn, labels, meanings, "", SKY)
    assert result["text"] is None
    message = tr.failure_message(result["failures"])
    assert message.startswith("Didn't answer: ")
    assert f"OpenRouter ({OR1}): timed out" in message
    assert f"OpenRouter ({OR2}): connection error" in message
    assert f"Groq ({tr.GROQ_MODEL}): empty reply" in message
    assert f"Cloudflare ({tr.CLOUDFLARE_MODEL}): HTTP 401" in message
    for secret in FAKE_KEYS.values():
        assert secret not in message


def test_provider_payloads():
    fake = install()
    tr.read_cards(["p1", "p2"], 0)
    groq_payload, cf_payload = fake.payloads
    assert groq_payload["model"] == tr.GROQ_MODEL
    assert groq_payload["reasoning_effort"] == "low"
    assert fake.urls[1].endswith(f"/accounts/fake-acct/ai/run/{tr.CLOUDFLARE_MODEL}")
    assert cf_payload["messages"][0]["content"] == "p2"


def test_prompts_carry_date_moon_and_neutral_review():
    drawn, labels, meanings = sample_draw()
    first_prompt = tr._synthesis_prompt(drawn, labels, meanings, "steadier path", SKY)
    assert "Today's date: Sunday, December 13, 2026" in first_prompt
    assert "Tonight's moon: Waning Crescent in Scorpio" in first_prompt
    assert "steadier path" in first_prompt and "Six of Swords (reversed)" in first_prompt
    assert "silver lining" in first_prompt and "SYNTHESIS" in first_prompt and "NONE" in first_prompt
    assert "Today's date" not in tr._synthesis_prompt(drawn, labels, meanings, "", None)
    review = tr._review_prompt(drawn, labels, meanings, "", SKY, "THE FIRST READING")
    assert "Another AI wrote the reading below" in review and "reviewing its work" in review
    assert "THE FIRST READING" in review and "Do you agree" in review
    assert "flaw" not in review.lower()


def test_saved_reading_labels_both_opinions():
    first = {"label": "OpenRouter (m)", "text": "one"}
    second = {"label": "Groq (g)", "text": "two"}
    md = tr.synthesis_markdown(first, second)
    assert "**First reading — OpenRouter (m)**" in md and "**Second opinion — Groq (g)**" in md
    assert tr.synthesis_markdown(first, None).count("Second opinion") == 0
    assert tr.synthesis_markdown(None, None) is None


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in sorted(globals().items()) if name.startswith("test_") and callable(fn)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print("PASS", name)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print("FAIL", name, repr(exc))
        finally:
            teardown_function()
    print(f"{len(tests) - failed} of {len(tests)} passed")
    raise SystemExit(1 if failed else 0)
