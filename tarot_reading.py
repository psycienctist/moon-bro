"""Lunatick Tarot: reflective, non-fatalistic readings using the public-domain Rider–Waite–Smith deck.

Readings are symbolic prompts, not certain predictions. Artwork is served from Wikimedia Commons'
Special:FilePath endpoint; internet access is needed to display the card images.
"""
from __future__ import annotations

import json
import random
import re
from datetime import datetime, timezone
from urllib.parse import quote
import requests
import streamlit as st
import reading_requests

TAROT_MODULE_VERSION = "lunatick_tarot_v2"

# ---------------------------------------------------------------------------
# SETTINGS: models and provider orders. Swap a model or an order on one line.
# Keys go in Streamlit secrets under [tarot]: openrouter, groq,
# cloudflare_account_id, cloudflare_api_token (see .streamlit/secrets.toml.example).
# ---------------------------------------------------------------------------
GROQ_MODEL = "openai/gpt-oss-20b"
GROQ_REASONING_EFFORT = "low"  # keeps gpt-oss's thinking short so the reply fits in 320 tokens
CLOUDFLARE_MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
OPENROUTER_FREE_MODELS = (  # tried in this order, one call each, until one answers
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "google/gemma-4-26b-a4b-it:free",
)
CARD_ROTATION = ("groq", "cloudflare")                # cards take turns: Groq, Cloudflare, Groq...
SYNTHESIS_CHAIN = ("openrouter", "groq", "cloudflare")  # first reading; second opinion uses a different one

MAJORS = [
("The Fool","beginnings, openness, a leap of faith","recklessness, hesitation, or a need to check your footing","Approach the next step with curiosity, while giving yourself enough information to feel grounded."),
("The Magician","initiative, resourcefulness, focused action","scattered effort, self-doubt, or using influence carelessly","You may have more tools than you realize. Choose one clear intention and put a practical skill to work."),
("The High Priestess","intuition, quiet knowledge, patient observation","noise, withheld information, or disconnect from your inner voice","Make room for stillness. You do not need to force an answer before you have listened carefully."),
("The Empress","nurturing, creativity, growth, abundance","overgiving, stagnation, or neglecting your own needs","Growth is supported by care. Include yourself in the care you offer others."),
("The Emperor","structure, boundaries, responsibility","rigidity, control, or a lack of useful structure","A steady framework can help you feel safer and act more confidently. Keep structure flexible enough to serve people."),
("The Hierophant","learning, shared wisdom, tradition, belonging","questioning conventions, restrictive rules, or finding your own path","Learn from trusted sources, then decide which principles genuinely fit your life."),
("The Lovers","connection, values, meaningful choice","misalignment, avoidance, or a need for honest communication","Bring your choices into line with your values. Clear, respectful honesty can deepen connection."),
("The Chariot","determination, direction, self-command","conflicting priorities, forcing progress, or losing focus","Progress comes from steering competing impulses toward one chosen destination."),
("Strength","courage, patience, compassionate confidence","harsh self-judgment, exhaustion, or reacting from fear","Gentleness is not weakness. A calm response may accomplish more than trying to overpower the situation."),
("The Hermit","reflection, solitude, inner guidance","isolation, overthinking, or reluctance to reconnect","Take space to hear yourself, but remember you can return to others when you are ready."),
("Wheel of Fortune","change, cycles, opportunity, turning points","resistance to change, unstable timing, or repeating patterns","You cannot control every turn, but you can notice the pattern and choose how to meet this moment."),
("Justice","fairness, accountability, clear-eyed decisions","bias, avoidance of responsibility, or an incomplete picture","Look at the facts with compassion and honesty. A balanced decision considers both impact and context."),
("The Hanged Man","pause, surrender, a fresh perspective","stalled action, needless sacrifice, or resisting a useful pause","A pause can be productive when it helps you see differently. Decide what is worth releasing and what needs action."),
("Death","ending, transition, renewal, letting go","clinging to an expired chapter, fear of change, or unfinished closure","This card is about transition, not literal death. Naming what has run its course can make room for renewal."),
("Temperance","balance, integration, patience, healing","extremes, impatience, or difficulty finding a workable middle","Small adjustments can restore balance. Give different needs time to find a sustainable rhythm."),
("The Devil","attachment, temptation, limiting patterns","recognizing a pattern, reclaiming agency, or loosening a bond","Notice where you feel stuck without shaming yourself. Naming a pattern is a first step toward choosing differently."),
("The Tower","disruption, revelation, unstable foundations","fear of change, delayed truth, or rebuilding after upheaval","A sudden change can be difficult, but it can also reveal what needs repair. Start with what is real and rebuild one piece at a time."),
("The Star","hope, renewal, perspective, quiet trust","discouragement, depleted faith, or needing rest","Hope does not require certainty. Let one small, restorative action remind you that recovery can begin gently."),
("The Moon","uncertainty, dreams, intuition, ambiguity","confusion clearing, checking assumptions, or fear shaping perception","Not everything is clear yet. Separate what you know from what you fear, and let evidence emerge before deciding."),
("The Sun","clarity, vitality, warmth, confidence","temporary low energy, overexposure, or overlooking a simple joy","Make room for what is working. A realistic moment of joy can be meaningful even when life remains complicated."),
("Judgement","reckoning, self-forgiveness, awakening, a new chapter","harsh self-criticism, avoiding a call, or difficulty moving on","Review the past to learn, not to punish yourself. You can acknowledge what happened and still choose a new response."),
("The World","completion, integration, accomplishment","unfinished business, a delayed milestone, or difficulty recognizing progress","Notice how far you have come. If something remains, define the final practical step rather than dismissing the whole journey."),
]

SUITS = {
"Wands": ("fire, energy, creativity, initiative", "bold action, inspiration, momentum", "burnout, impatience, scattered energy", "Choose a manageable action that gives your enthusiasm somewhere useful to go."),
"Cups": ("water, feelings, relationships, imagination", "emotional honesty, connection, compassion", "avoidance, overwhelm, unclear boundaries", "Make space for your feelings without treating every feeling as a final verdict."),
"Swords": ("air, thought, communication, discernment", "clarity, truth, decisions, perspective", "mental overload, conflict, assumptions", "Slow the story down. Identify the facts, name the concern, and choose the next clear conversation or decision."),
"Pentacles": ("earth, resources, work, body, daily life", "patience, stability, practical growth", "scarcity thinking, rigidity, neglected basics", "Support the larger goal with one concrete, sustainable step in everyday life."),
}
RANKS = [
("Ace","a seed of potential, a fresh opening","hesitation, an opening needing care"),
("Two","choice, balance, or collaboration","indecision, imbalance, or competing needs"),
("Three","learning through teamwork and practice","miscommunication, uneven effort, or a need to refine"),
("Four","stability, protection, or consolidation","holding too tightly, restlessness, or reconsidering security"),
("Five","friction, challenge, or adjustment","repair, perspective, or moving beyond unhelpful conflict"),
("Six","progress, support, or a transition","slow progress, lingering baggage, or accepting help"),
("Seven","assessment, perseverance, or discernment","second-guessing, impatience, or revising a strategy"),
("Eight","movement, dedication, or focused effort","delays, scattered attention, or a need to reset"),
("Nine","near-completion, independence, or resilience","fatigue, overextension, or asking for support"),
("Ten","culmination, responsibility, or a larger pattern","a burden to redistribute, a cycle ending, or simplifying"),
("Page","curiosity, a message, or beginner's mind","inexperience, distraction, or a lesson not yet integrated"),
("Knight","pursuit, momentum, or a chosen approach","overdoing it, inconsistency, or acting before reflecting"),
("Queen","mature understanding, stewardship, or inner mastery","neglecting your own needs, insecurity, or imbalance"),
("King","leadership, command, or responsible mastery","rigidity, overcontrol, or a need to lead more thoughtfully"),
]

def _image_url(card: dict) -> str:
    filename = card.get("image_file")
    return "https://commons.wikimedia.org/wiki/Special:FilePath/" + quote(filename) if filename else ""

def build_deck() -> list[dict]:
    deck = []
    for index, (name, upright, reversed_meaning, advice) in enumerate(MAJORS):
        deck.append({"name": name, "arcana": "Major Arcana", "upright": upright,
                     "reversed": reversed_meaning, "advice": advice,
                     "keywords": upright, "image_file": f"RWS Tarot {index:02d} {name.removeprefix('The ')}.jpg"})
    for suit, (element, themes, shadows, advice) in SUITS.items():
        for rank_index, (rank, theme, shadow) in enumerate(RANKS):
            name = f"{rank} of {suit}"
            deck.append({
                "name": name, "arcana": "Minor Arcana", "suit": suit, "element": element,
                "upright": f"{theme}; {themes}",
                "reversed": f"{shadow}; {shadows}",
                "advice": advice,
                "keywords": f"{theme}; {element}",
                "image_file": f"{ {'Wands': 'Wands', 'Cups': 'Cups', 'Swords': 'Swords', 'Pentacles': 'Pents'}[suit] }{ (rank_index + 1):02d}.jpg",
            })
    return deck

DECK = build_deck()
POSITIONS = {
    "One-card reflection": ["Your focus"],
    "Three-card reflection": ["What shaped this", "What is present", "A helpful next step"],
    "Celtic Cross": ["Present situation", "The crossing influence", "The foundation", "Recent past", "What you are reaching toward", "Near-term direction", "Your stance", "Your environment", "Hopes and concerns", "A possible trajectory"],
}

# ---------------------------------------------------------------------------
# LLM provider routing (models and orders live in SETTINGS at the top)
# ---------------------------------------------------------------------------
PROVIDER_NAMES = {"openrouter": "OpenRouter", "groq": "Groq", "cloudflare": "Cloudflare"}


def _get_key(name: str) -> str | None:
    """Session-entered value first, then server fallback from the [tarot] section of secrets.toml."""
    user_key = str(st.session_state.get(f"tarot_key_{name}", "") or "").strip()
    if user_key:
        return user_key
    try:
        server_keys = st.secrets.get("tarot", {})
        if server_keys:
            server_key = str(server_keys.get(name, "") or "").strip()
            if server_key:
                return server_key
    except Exception:
        pass
    return None


def _provider_ready(provider: str) -> bool:
    if provider == "cloudflare":
        return bool(_get_key("cloudflare_account_id") and _get_key("cloudflare_api_token"))
    return bool(_get_key(provider))


def _error_reason(exc: Exception) -> str:
    """Short failure reason. Never the exception text, which can contain a URL."""
    if isinstance(exc, requests.Timeout):
        return "timed out"
    if isinstance(exc, requests.RequestException):
        return "connection error"
    return "unreadable reply"


def _post(url: str, headers: dict, payload: dict) -> tuple[dict | None, str | None]:
    """POST and return (json, None) or (None, short reason)."""
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=12)
    except Exception as exc:  # noqa: BLE001
        return None, _error_reason(exc)
    if response.status_code != 200:
        return None, f"HTTP {response.status_code}"
    try:
        return response.json(), None
    except Exception:
        return None, "unreadable reply"


def _chat_text(data: dict) -> tuple[str | None, str | None]:
    try:
        text = (data["choices"][0]["message"]["content"] or "").strip()
    except Exception:
        return None, "unreadable reply"
    return (text, None) if text else (None, "empty reply")


def _call_openrouter(prompt: str, key: str, model: str) -> tuple[str | None, str | None]:
    data, error = _post(
        "https://openrouter.ai/api/v1/chat/completions",
        {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://moonbro.streamlit.app/",
            "X-Title": "LunaTicK",
        },
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 320,
            "temperature": 0.7,
        },
    )
    return (None, error) if error else _chat_text(data)


def _call_groq(prompt: str, key: str) -> tuple[str | None, str | None]:
    data, error = _post(
        "https://api.groq.com/openai/v1/chat/completions",
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        {
            "model": GROQ_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 320,
            "temperature": 0.7,
            "reasoning_effort": GROQ_REASONING_EFFORT,
        },
    )
    return (None, error) if error else _chat_text(data)


def _call_cloudflare(prompt: str, account_id: str, token: str) -> tuple[str | None, str | None]:
    data, error = _post(
        f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{CLOUDFLARE_MODEL}",
        {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 320,
            "temperature": 0.7,
        },
    )
    if error:
        return None, error
    try:
        text = str(data["result"]["response"] or "").strip()
    except Exception:
        return None, "unreadable reply"
    return (text, None) if text else (None, "empty reply")


def _run_provider(provider: str, prompt: str) -> tuple[str | None, str | None, list[str]]:
    """One provider's turn. Returns (text, label, failures).

    OpenRouter walks OPENROUTER_FREE_MODELS in order and stops at the first usable reply.
    A provider with no key makes no call and adds no failure line.
    """
    failures: list[str] = []
    name = PROVIDER_NAMES.get(provider, provider)
    if provider == "openrouter":
        key = _get_key("openrouter")
        if not key:
            return None, None, failures
        for model in OPENROUTER_FREE_MODELS:
            text, error = _call_openrouter(prompt, key, model)
            if text:
                return text, f"{name} ({model})", failures
            failures.append(f"{name} ({model}): {error}")
        return None, None, failures
    if provider == "groq":
        key = _get_key("groq")
        if not key:
            return None, None, failures
        text, error = _call_groq(prompt, key)
        label = f"{name} ({GROQ_MODEL})"
    elif provider == "cloudflare":
        account_id, token = _get_key("cloudflare_account_id"), _get_key("cloudflare_api_token")
        if not (account_id and token):
            return None, None, failures
        text, error = _call_cloudflare(prompt, account_id, token)
        label = f"{name} ({CLOUDFLARE_MODEL})"
    else:
        return None, None, failures
    if text:
        return text, label, failures
    failures.append(f"{label}: {error}")
    return None, None, failures


def _run_chain(prompt: str, chain: tuple[str, ...]) -> dict:
    """Try each provider in order until one answers.

    Returns {"provider", "label", "text", "failures"}; provider is None when nobody answered.
    """
    failures: list[str] = []
    for provider in chain:
        text, label, provider_failures = _run_provider(provider, prompt)
        failures.extend(provider_failures)
        if text:
            return {"provider": provider, "label": label, "text": text, "failures": failures}
    return {"provider": None, "label": None, "text": None, "failures": failures}


# --- Card readings: Groq and Cloudflare take turns card by card ------------

def card_provider_orders(start: int, count: int) -> list[tuple[str, str]]:
    """(first choice, backup) for each card. start is the index in CARD_ROTATION of the first card."""
    rotation = CARD_ROTATION
    orders = []
    for i in range(count):
        primary = rotation[(start + i) % len(rotation)]
        backup = rotation[(start + i + 1) % len(rotation)]
        orders.append((primary, backup))
    return orders


def next_card_start(start: int) -> int:
    """The next reading starts with whichever provider went second this time."""
    return (start + 1) % len(CARD_ROTATION)


def read_cards(prompts: list[str], start: int) -> list[dict]:
    """One result per card: {"provider", "label", "text", "failures"}. Text is None when both failed."""
    return [_run_chain(prompt, order) for prompt, order in zip(prompts, card_provider_orders(start, len(prompts)))]


# --- Synthesis: first reading and second opinion ---------------------------

_TAG_LINE = re.compile(r"^[\s*_`#>\-\[\(]*(?:tag\s*:\s*)?(SYNTHESIS|NONE)[\s*_`\]\).!:]*$", re.IGNORECASE)
_TAG_INLINE = re.compile(r"[\s*_`\[\(]*\b(SYNTHESIS|NONE)\b[\s*_`\]\).!]*$")


def parse_tag(text: str) -> tuple[str, str]:
    """Split the hidden end tag from a reading. Returns (reading without tag, "SYNTHESIS" or "NONE").

    The tag is read from the last line (any case) or from an all-caps last word.
    A missing tag counts as SYNTHESIS.
    """
    body = (text or "").rstrip()
    lines = body.split("\n")
    if lines and _TAG_LINE.match(lines[-1].strip()):
        tag = _TAG_LINE.match(lines[-1].strip()).group(1).upper()
        return "\n".join(lines[:-1]).strip(), tag
    match = _TAG_INLINE.search(body)
    if match:
        return body[: match.start()].strip(), match.group(1)
    return body.strip(), "SYNTHESIS"


def reviewer_chain(first_provider: str | None, chain: tuple[str, ...] | None = None) -> tuple[str, ...]:
    """Providers for the second opinion: the ones after the first writer in the synthesis order,
    wrapping round, and never the first writer itself."""
    chain = tuple(chain or SYNTHESIS_CHAIN)
    if first_provider not in chain:
        return chain
    i = chain.index(first_provider)
    return tuple(p for p in chain[i + 1:] + chain[:i] if p != first_provider)


def _context_lines(drawn, labels, meanings, intention: str, sky: dict | None) -> str:
    lines = []
    if sky:
        if sky.get("date"):
            lines.append(f"Today's date: {sky['date']}")
        if sky.get("moon_phase") or sky.get("moon_sign"):
            moon = " in ".join(p for p in (sky.get("moon_phase"), sky.get("moon_sign")) if p)
            lines.append(f"Tonight's moon: {moon}")
    lines.append(f"The reader's intention: {intention}" if intention else "The reader did not state an intention.")
    blocks = []
    for (card, reversed_card), position, meaning in zip(drawn, labels, meanings):
        orientation = "reversed" if reversed_card else "upright"
        blocks.append(f"{position} — {card['name']} ({orientation})\nMeaning: {meaning}")
    return "\n".join(lines) + "\n\n" + "\n\n".join(blocks)


_TAG_INSTRUCTION = (
    "On a final line by itself, write only SYNTHESIS if the cards genuinely connect into one hopeful thread, "
    "or NONE if they honestly do not."
)


def _synthesis_prompt(drawn, labels, meanings, intention: str, sky: dict | None = None) -> str:
    """First reading. Placeholder prompt; tuning comes after beta testing."""
    return (
        "You are a reflective tarot guide for LunaTicK, a non-fatalistic app. "
        "The reader has drawn three cards: what shaped this, what is present, and a helpful next step.\n\n"
        + _context_lines(drawn, labels, meanings, intention, sky) + "\n\n"
        "Look as hard as you honestly can for how these three cards connect into one hopeful story. "
        "Find the silver lining in each card, the upside in the present, and one practical next step. "
        "No pessimism, no predictions, no filler, and no 'the universe' or 'energy' talk. "
        "If you honestly find no connecting thread, say so kindly and give what is useful from each card. "
        "Plain prose, under 90 words.\n"
        + _TAG_INSTRUCTION
    )


def _review_prompt(drawn, labels, meanings, intention: str, sky: dict | None, first_reading: str) -> str:
    """Second opinion. Placeholder prompt; tuning comes after beta testing."""
    return (
        "You are a reflective tarot guide for LunaTicK, a non-fatalistic app. "
        "Another AI wrote the reading below from these same three cards. You are reviewing its work.\n\n"
        + _context_lines(drawn, labels, meanings, intention, sky) + "\n\n"
        f"The other AI's reading:\n{first_reading}\n\n"
        "Do you agree with it? Say why or why not. If you agree, develop it further. "
        "If you do not, offer your own reading of how these cards connect. "
        "No pessimism, no predictions, no filler. Plain prose, under 90 words.\n"
        + _TAG_INSTRUCTION
    )


def first_reading(drawn, labels, meanings, intention: str, sky: dict | None = None) -> dict:
    """Run the first synthesis. Returns the _run_chain dict plus "tag", with the tag removed from text."""
    result = _run_chain(_synthesis_prompt(drawn, labels, meanings, intention, sky), SYNTHESIS_CHAIN)
    result["tag"] = None
    if result["text"]:
        result["text"], result["tag"] = parse_tag(result["text"])
    return result


def second_opinion(first: dict, drawn, labels, meanings, intention: str, sky: dict | None = None) -> dict:
    """Run the second opinion with a different provider from the first writer."""
    prompt = _review_prompt(drawn, labels, meanings, intention, sky, first.get("text") or "")
    result = _run_chain(prompt, reviewer_chain(first.get("provider")))
    result["tag"] = None
    if result["text"]:
        result["text"], result["tag"] = parse_tag(result["text"])
    return result


def needs_auto_second_opinion(first: dict) -> bool:
    return bool(first.get("text")) and first.get("tag") == "NONE"


def _card_prompt(card: dict, reversed_card: bool, position: str, intention: str) -> str:
    orientation = "reversed" if reversed_card else "upright"
    intention_line = f"The reader's intention: {intention}" if intention else "The reader did not state an intention."
    return (
        "You are a reflective tarot guide for LunaTicK, a non-fatalistic app. "
        f"Write one short paragraph (2-3 sentences) interpreting this card for the reader.\n\n"
        f"Card: {card['name']}\n"
        f"Orientation: {orientation}\n"
        f"Position in the spread: {position}\n"
        f"{intention_line}\n\n"
        "Tone: warm, grounded, and honest about challenges without doom, fear tactics, or fixed predictions. "
        "Frame the card as a reflection prompt, not a forecast. "
        "Do not use 'the universe' or 'energy' as filler. "
        "Do not tell the reader what WILL happen. Keep it under 55 words. "
        "Plain prose only — no markdown, no greeting, no labels."
    )


def _fallback_meaning(card: dict, reversed_card: bool) -> str:
    meaning = card["reversed"] if reversed_card else card["upright"]
    return meaning.capitalize() + "."


def _draw_cards(count: int) -> list[tuple[dict, bool]]:
    chosen = random.sample(DECK, count)
    return [(card, random.random() < 0.28) for card in chosen]


def _display_card(
    card: dict,
    reversed_card: bool,
    position: str,
    meaning_override: str | None = None,
) -> None:
    with st.container(border=True):
        st.markdown(f"**{position}**")
        st.markdown(f"### {card['name']}" + (" · Reversed" if reversed_card else ""))
        url = _image_url(card)
        if url:
            st.image(url, width=110)
        st.caption("Reversed reading" if reversed_card else "Upright reading")
        if meaning_override:
            st.write(meaning_override)
        else:
            st.write(_fallback_meaning(card, reversed_card))
        st.write("**A constructive way forward:** " + card["advice"])
        st.caption("Keywords: " + card["keywords"])


def _build_reading_markdown(
    drawn: list[tuple[dict, bool]],
    labels: list[str],
    intention: str,
    meanings: list[str],
    synthesis: str | None,
) -> str:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [f"# LunaTicK Tarot Reading — {today}", ""]
    if intention:
        lines += [f"**Intention:** {intention}", ""]
    for (card, reversed_card), position, meaning in zip(drawn, labels, meanings):
        orientation = "Reversed" if reversed_card else "Upright"
        lines.append(f"## {position} — {card['name']} ({orientation})")
        lines.append(meaning)
        lines.append("")
    if synthesis:
        lines.append("## Bringing the reading together")
        lines.append(synthesis)
        lines.append("")
    lines.append("---")
    lines.append(
        "_Reflection, not fate: this reading is a symbolic prompt, not a prediction. "
        "Use it as a question to carry, not a verdict._"
    )
    return "\n".join(lines)


_SYNTHESIS_STATE_KEYS = (
    "tarot_synthesis_text",  # pre-framework key, cleared for warm sessions
    "tarot_first_reading",
    "tarot_second_opinion",
    "tarot_second_failures",
    "tarot_card_failures",
)


def _clear_synthesis_state() -> None:
    for state_key in _SYNTHESIS_STATE_KEYS:
        st.session_state.pop(state_key, None)


def synthesis_markdown(first: dict | None, second: dict | None) -> str | None:
    """Both readings, each labelled with the provider that wrote it, for the saved .md file."""
    if not first or not first.get("text"):
        return None
    parts = [f"**First reading — {first['label']}**", first["text"]]
    if second and second.get("text"):
        parts += ["", f"**Second opinion — {second['label']}**", second["text"]]
    return "\n".join(parts)


def failure_message(failures: list[str]) -> str:
    return "Didn't answer: " + "; ".join(failures) + "."


# ---------------------------------------------------------------------------
# Slot machine, re-rolls, votes, export and import
# ---------------------------------------------------------------------------
SLOT_LABELS = POSITIONS["Three-card reflection"]
MAX_REROLLS = 3  # "New synthesis" taps allowed per reading
REVERSED_CHANCE = 0.28  # same chance as _draw_cards
# Every synthesis model, in SYNTHESIS_CHAIN order. A re-roll starts at the model after the last writer.
SYNTHESIS_MODELS = tuple(
    (provider, model)
    for provider in SYNTHESIS_CHAIN
    for model in (
        OPENROUTER_FREE_MODELS if provider == "openrouter"
        else (GROQ_MODEL,) if provider == "groq"
        else (CLOUDFLARE_MODEL,) if provider == "cloudflare"
        else ()
    )
)
EXPORT_FORMAT = "lunatick-tarot-reading"
EXPORT_VERSION = 1
MAX_IMPORT_BYTES = 200_000
_CARD_LOOKUP = {card["name"]: card for card in DECK}

_READING_STATE_KEYS = (
    "tarot_slots",
    "tarot_selected_slot",
    "tarot_selected_reading",
    "tarot_card_meanings",
    "tarot_card_details",
    "tarot_cards_pending",
    "tarot_synthesis_versions",
    "tarot_synthesis_view",
    "tarot_reroll_count",
    "tarot_desc_mode",
    "tarot_votes",
    "tarot_synthesis_error",
    "tarot_failed_attempts",
)


def _pull_card(taken) -> tuple[dict, bool]:
    """One random card that is not already in the reading, reversed 28% of the time."""
    taken = set(taken)
    pool = [card for card in DECK if card["name"] not in taken]
    return random.choice(pool), random.random() < REVERSED_CHANCE


def pull_into_slots(slots: list) -> list:
    """Fill the next empty slot, left to right. Returns the new slot list (at most 3)."""
    slots = list(slots)
    if len(slots) >= 3:
        return slots
    card, reversed_card = _pull_card(name for name, _ in slots)
    slots.append((card["name"], reversed_card))
    return slots


def _model_label(provider: str, model: str) -> str:
    return f"{PROVIDER_NAMES.get(provider, provider)} ({model})"


def synthesis_model_index(result: dict | None) -> int | None:
    """Where the model that wrote this reading sits in SYNTHESIS_MODELS."""
    label = (result or {}).get("label")
    for index, (provider, model) in enumerate(SYNTHESIS_MODELS):
        if _model_label(provider, model) == label:
            return index
    return None


def reroll_order(previous_index: int | None) -> tuple[tuple[str, str], ...]:
    """Models for a re-roll: the one after the last writer first, wrapping round, never the last writer."""
    count = len(SYNTHESIS_MODELS)
    if previous_index is None:
        return SYNTHESIS_MODELS
    return tuple(SYNTHESIS_MODELS[(previous_index + step) % count] for step in range(1, count))


def _run_model(provider: str, model: str, prompt: str) -> tuple[str | None, str | None, list[str]]:
    """One model's turn. OpenRouter calls only the named model; Groq and Cloudflare have one model each."""
    if provider == "openrouter":
        key = _get_key("openrouter")
        if not key:
            return None, None, []
        label = _model_label(provider, model)
        text, error = _call_openrouter(prompt, key, model)
        if text:
            return text, label, []
        return None, None, [f"{label}: {error}"]
    return _run_provider(provider, prompt)


def reroll_reading(previous: dict | None, drawn, labels, meanings, intention: str, sky: dict | None = None) -> dict:
    """A new synthesis with the same prompt, starting at the model after the one that wrote `previous`."""
    prompt = _synthesis_prompt(drawn, labels, meanings, intention, sky)
    failures: list[str] = []
    for provider, model in reroll_order(synthesis_model_index(previous)):
        text, label, model_failures = _run_model(provider, model, prompt)
        failures.extend(model_failures)
        if text:
            body, tag = parse_tag(text)
            return {"provider": provider, "label": label, "text": body, "tag": tag, "failures": failures}
    return {"provider": None, "label": None, "text": None, "tag": None, "failures": failures}


def can_reroll(state) -> bool:
    return bool(state.get("tarot_synthesis_versions")) and int(state.get("tarot_reroll_count", 0)) < MAX_REROLLS


def _secrets_have_keys() -> bool:
    """True when Streamlit secrets hold a key for at least one provider. The keys box is then hidden."""
    try:
        server_keys = st.secrets.get("tarot", {}) or {}
        has = lambda name: bool(str(server_keys.get(name, "") or "").strip())  # noqa: E731
        return has("openrouter") or has("groq") or (has("cloudflare_account_id") and has("cloudflare_api_token"))
    except Exception:
        return False


def reading_drawn(reading: dict) -> list[tuple[dict, bool]]:
    return [(_CARD_LOOKUP[name], bool(reversed_card)) for name, reversed_card in reading["cards"]]


def _vote_mark(vote: str | None) -> str:
    return {"up": "👍", "down": "👎"}.get(vote or "", "")


def export_markdown(state) -> str:
    """The .md file: the existing _build_reading_markdown (unchanged), fed with every synthesis
    version and each vote, so that function itself did not need to change."""
    reading = state["tarot_selected_reading"]
    drawn = reading_drawn(reading)
    votes = state.get("tarot_votes") or {}
    meanings = []
    for index, meaning in enumerate(state.get("tarot_card_meanings") or []):
        mark = _vote_mark(votes.get(f"card-{index}"))
        meanings.append(meaning + (f"\n\n_Your vote: {mark}_" if mark else ""))
    versions = state.get("tarot_synthesis_versions") or []
    blocks = []
    for index, version in enumerate(versions):
        text = synthesis_markdown(version.get("first"), version.get("second"))
        if not text:
            continue
        if len(versions) > 1:
            text = f"**Version {index + 1}**\n\n" + text
        marks = [
            f"{name}: {_vote_mark(votes.get(f'{prefix}-{index}'))}"
            for prefix, name in (("syn", "first reading"), ("rev", "second opinion"))
            if votes.get(f"{prefix}-{index}")
        ]
        if marks:
            text += "\n\n_Your votes: " + ", ".join(marks) + "_"
        blocks.append(text)
    return _build_reading_markdown(drawn, SLOT_LABELS, reading.get("intention", ""), meanings,
                                   "\n\n".join(blocks) or None)


def _clean_result(result: dict | None) -> dict | None:
    if not result or not result.get("text"):
        return None
    return {
        "provider": result.get("provider"),
        "label": result.get("label"),
        "text": str(result.get("text")),
        "tag": result.get("tag"),
        "failures": [str(line) for line in (result.get("failures") or [])],
    }


def export_json(state) -> str:
    """The .json file: everything needed to open the reading again with Import."""
    reading = state["tarot_selected_reading"]
    payload = {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reading": {
            "cards": [[name, bool(reversed_card)] for name, reversed_card in reading["cards"]],
            "intention": reading.get("intention", ""),
        },
        "meanings": list(state.get("tarot_card_meanings") or []),
        "card_details": list(state.get("tarot_card_details") or []),
        "synthesis_versions": [
            {
                "first": _clean_result(version.get("first")),
                "second": _clean_result(version.get("second")),
                "second_failures": version.get("second_failures"),
            }
            for version in (state.get("tarot_synthesis_versions") or [])
        ],
        "votes": dict(state.get("tarot_votes") or {}),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def parse_reading_file(raw: bytes) -> dict:
    """Check an exported .json file and return the reading in it. Raises ValueError with a plain message."""
    not_a_reading = "That file isn't a LunaTicK reading. Import the .json file from Export."
    if len(raw) > MAX_IMPORT_BYTES:
        raise ValueError(not_a_reading)
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        raise ValueError(not_a_reading) from None
    if not isinstance(data, dict) or data.get("format") != EXPORT_FORMAT:
        raise ValueError(not_a_reading)
    damaged = "That reading file is damaged, so it couldn't be opened."
    reading = data.get("reading") if isinstance(data.get("reading"), dict) else {}
    cards = reading.get("cards")
    if not isinstance(cards, list) or len(cards) != 3:
        raise ValueError(damaged)
    parsed_cards = []
    for item in cards:
        if not isinstance(item, list) or len(item) != 2 or item[0] not in _CARD_LOOKUP:
            raise ValueError(damaged)
        parsed_cards.append((item[0], bool(item[1])))
    if len({name for name, _ in parsed_cards}) != 3:
        raise ValueError(damaged)
    meanings = data.get("meanings")
    if not (isinstance(meanings, list) and len(meanings) == 3 and all(isinstance(m, str) for m in meanings)):
        meanings = [_fallback_meaning(_CARD_LOOKUP[name], rev) for name, rev in parsed_cards]
    details = data.get("card_details")
    if not (isinstance(details, list) and all(isinstance(d, dict) for d in details)):
        details = []
    versions = []
    for version in data.get("synthesis_versions") or []:
        if not isinstance(version, dict):
            continue
        first = _clean_result(version.get("first") if isinstance(version.get("first"), dict) else None)
        if not first:
            continue
        second = _clean_result(version.get("second") if isinstance(version.get("second"), dict) else None)
        second_failures = version.get("second_failures")
        if not isinstance(second_failures, list):
            second_failures = None
        versions.append({"first": first, "second": second, "second_failures": second_failures})
    votes = data.get("votes") if isinstance(data.get("votes"), dict) else {}
    votes = {str(k): v for k, v in votes.items() if v in ("up", "down")}
    return {
        "cards": parsed_cards,
        "intention": str(reading.get("intention") or "")[:240],
        "meanings": meanings,
        "card_details": [
            {"label": d.get("label"), "failures": [str(x) for x in (d.get("failures") or [])]} for d in details
        ],
        "versions": versions[: MAX_REROLLS + 1],
        "votes": votes,
    }


def reset_reading(state) -> None:
    for state_key in _READING_STATE_KEYS + _SYNTHESIS_STATE_KEYS:
        state.pop(state_key, None)
    state["tarot_reading_id"] = int(state.get("tarot_reading_id", 0)) + 1


def apply_imported_reading(state, parsed: dict) -> None:
    """Open an imported reading in the slots and the description box."""
    reset_reading(state)
    state["tarot_slots"] = list(parsed["cards"])
    state["tarot_selected_reading"] = {"cards": list(parsed["cards"]), "intention": parsed["intention"]}
    state["tarot_card_meanings"] = list(parsed["meanings"])
    state["tarot_card_details"] = list(parsed["card_details"])
    state["tarot_synthesis_versions"] = list(parsed["versions"])
    state["tarot_synthesis_view"] = max(len(parsed["versions"]) - 1, 0)
    state["tarot_reroll_count"] = max(len(parsed["versions"]) - 1, 0)
    state["tarot_votes"] = dict(parsed["votes"])
    state["tarot_desc_mode"] = "synthesis" if parsed["versions"] else "card"
    state["tarot_selected_slot"] = 0


def record_pull(state, intention: str) -> None:
    """Lever pull: fill the next slot, select it, and on the third pull set up the finished reading
    with the written meanings and mark the AI card readings as due."""
    slots = pull_into_slots(state.get("tarot_slots") or [])
    state["tarot_slots"] = slots
    state["tarot_selected_slot"] = len(slots) - 1
    state["tarot_desc_mode"] = "card"
    if len(slots) == 3:
        state["tarot_selected_reading"] = {"cards": list(slots), "intention": (intention or "").strip()}
        state["tarot_card_meanings"] = [_fallback_meaning(_CARD_LOOKUP[n], r) for n, r in slots]
        state["tarot_card_details"] = []
        state["tarot_cards_pending"] = True
        for state_key in _SYNTHESIS_STATE_KEYS:
            state.pop(state_key, None)


def run_card_readings(state) -> None:
    """The one read_cards call after the third pull. AI readings replace the written meanings."""
    if not state.get("tarot_cards_pending"):
        return
    reading = state["tarot_selected_reading"]
    drawn = reading_drawn(reading)
    start = int(state.get("tarot_card_start", 0)) % len(CARD_ROTATION)
    prompts = [
        _card_prompt(card, reversed_card, position, reading.get("intention", ""))
        for (card, reversed_card), position in zip(drawn, SLOT_LABELS)
    ]
    results = read_cards(prompts, start)
    state["tarot_card_start"] = next_card_start(start)
    state["tarot_card_meanings"] = [
        result["text"] if result["text"] else _fallback_meaning(card, reversed_card)
        for result, (card, reversed_card) in zip(results, drawn)
    ]
    state["tarot_card_details"] = [{"label": r["label"], "failures": list(r["failures"])} for r in results]
    state["tarot_cards_pending"] = False


def _synthesis_inputs(state):
    reading = state["tarot_selected_reading"]
    return (reading_drawn(reading), SLOT_LABELS, list(state["tarot_card_meanings"]),
            reading.get("intention", ""), state.get("tarot_sky"))


def _new_version(state, result: dict, drawn, labels, meanings, intention, sky) -> dict:
    """Wrap a synthesis; after NONE a second opinion from a different provider runs on its own."""
    version = {"first": result, "second": None, "second_failures": None}
    if needs_auto_second_opinion(result):
        review = second_opinion(result, drawn, labels, meanings, intention, sky)
        if review["text"]:
            version["second"] = review
        else:
            version["second_failures"] = review["failures"]
    return version


def run_synthesis(state) -> bool:
    """The first synthesis (existing first_reading). Returns True when a reading came back."""
    run_card_readings(state)
    if not any(_provider_ready(provider) for provider in SYNTHESIS_CHAIN):
        state["tarot_synthesis_error"] = "Add an API key to synthesize your reading."
        return False
    drawn, labels, meanings, intention, sky = _synthesis_inputs(state)
    result = first_reading(drawn, labels, meanings, intention, sky)
    if not result["text"]:
        state.setdefault("tarot_failed_attempts", []).append({"what": "Synthesis", "failures": result["failures"]})
        state["tarot_synthesis_error"] = (
            "Synthesis is unavailable right now. Your three cards still stand. Try again in a moment."
        )
        return False
    state["tarot_synthesis_versions"] = [_new_version(state, result, drawn, labels, meanings, intention, sky)]
    state["tarot_synthesis_view"] = 0
    state["tarot_reroll_count"] = 0
    state["tarot_desc_mode"] = "synthesis"
    state.pop("tarot_synthesis_error", None)
    return True


def run_reroll(state) -> bool:
    """"New synthesis": the next model after the latest version's writer. Only a reading that comes
    back counts toward the limit of MAX_REROLLS."""
    if not can_reroll(state):
        return False
    versions = state["tarot_synthesis_versions"]
    drawn, labels, meanings, intention, sky = _synthesis_inputs(state)
    result = reroll_reading(versions[-1]["first"], drawn, labels, meanings, intention, sky)
    if not result["text"]:
        state.setdefault("tarot_failed_attempts", []).append({"what": "New synthesis", "failures": result["failures"]})
        state["tarot_synthesis_error"] = "A new synthesis isn't available right now. Try again in a moment."
        return False
    versions.append(_new_version(state, result, drawn, labels, meanings, intention, sky))
    state["tarot_synthesis_versions"] = versions
    state["tarot_synthesis_view"] = len(versions) - 1
    state["tarot_reroll_count"] = int(state.get("tarot_reroll_count", 0)) + 1
    state["tarot_desc_mode"] = "synthesis"
    state.pop("tarot_synthesis_error", None)
    return True


def run_second_opinion(state, index: int) -> None:
    """The "Get a second opinion" button for one synthesis version (existing second_opinion)."""
    version = state["tarot_synthesis_versions"][index]
    drawn, labels, meanings, intention, sky = _synthesis_inputs(state)
    review = second_opinion(version["first"], drawn, labels, meanings, intention, sky)
    if review["text"]:
        version["second"] = review
        version["second_failures"] = None
    else:
        version["second_failures"] = review["failures"]


def details_lines(state) -> tuple[list[str], list[str]]:
    """For the hidden Details menu: (which model wrote what, which providers failed and why).
    Failure lines carry only a provider, a model and a short reason such as HTTP 429, never a key."""
    wrote, failed = [], []
    for index, detail in enumerate(state.get("tarot_card_details") or []):
        position = SLOT_LABELS[index] if index < len(SLOT_LABELS) else f"Card {index + 1}"
        wrote.append(f"Card {index + 1} ({position}): " + (detail.get("label") or "written meaning, no AI reading"))
        failed += [f"Card {index + 1}: {line}" for line in detail.get("failures") or []]
    versions = state.get("tarot_synthesis_versions") or []
    for index, version in enumerate(versions):
        name = "Synthesis" if index == 0 else f"New synthesis {index}"
        first = version.get("first") or {}
        wrote.append(f"{name}: {first.get('label') or 'unknown'}")
        failed += [f"{name}: {line}" for line in first.get("failures") or []]
        second = version.get("second")
        if second:
            wrote.append(f"{name}, second opinion: {second.get('label') or 'unknown'}")
            failed += [f"{name}, second opinion: {line}" for line in second.get("failures") or []]
        elif version.get("second_failures") is not None:
            lines = version["second_failures"] or ["no other provider has a key set"]
            failed += [f"{name}, second opinion: {line}" for line in lines]
    for attempt in state.get("tarot_failed_attempts") or []:
        lines = attempt.get("failures") or ["no provider has a key set"]
        failed += [f"{attempt.get('what')} (no reading): {line}" for line in lines]
    return wrote, failed


# --- Page ---------------------------------------------------------------------

_SLOT_CSS = (
    "<style>"
    ".st-key-tarot_slot_row [data-testid=\"stHorizontalBlock\"]{flex-wrap:nowrap!important;gap:.4rem!important}"
    ".st-key-tarot_slot_row [data-testid=\"stHorizontalBlock\"]>div[data-testid=\"column\"],"
    ".st-key-tarot_slot_row [data-testid=\"stHorizontalBlock\"]>div[data-testid=\"stColumn\"]"
    "{min-width:0!important;flex:1 1 0!important;width:33.333%!important}"
    ".st-key-tarot_slot_row img{width:100%!important;max-width:100%!important;height:auto!important;"
    "display:block;margin:0 auto;border-radius:6px}"
    ".st-key-tarot_slot_row [data-testid=\"stImage\"],.st-key-tarot_slot_row [data-testid=\"stFullScreenFrame\"]"
    "{width:100%!important}"
    ".st-key-tarot_slot_row [data-testid=\"stElementContainer\"]:has(button),"
    ".st-key-tarot_slot_row [data-testid=\"stButton\"]{width:100%!important}"
    ".st-key-tarot_slot_row button{min-height:58px!important;width:100%!important;padding:.3rem .25rem!important;"
    "border:1px solid rgba(188,140,255,.65)!important;border-radius:9px!important}"
    ".st-key-tarot_slot_row button p{font-size:.78rem!important;line-height:1.15!important;"
    "white-space:normal!important;overflow-wrap:anywhere!important}"
    ".st-key-tarot_slot_row [data-testid=\"stCaptionContainer\"]{text-align:center;font-size:.7rem}"
    "</style>"
)

# The ☰ toggle sits in the tab row, top right (it lives in the Tarot tab, so it only shows there).
# On narrow phones the side padding is trimmed, only while the Tarot page is on screen.
_MENU_CSS = (
    "<style>"
    ".st-key-tarot_page{position:relative}"
    # The options trigger holds the top right corner of every page, so it reads
    # as the same control in each tab bar. Its layout wrappers are flattened so
    # the fixed overlay adds no height to the page.
    ".st-key-tarot_menu_toggle{position:fixed!important;"
    "top:calc(.9rem + env(safe-area-inset-top))!important;"
    "right:calc(1rem + env(safe-area-inset-right))!important;"
    "width:auto!important;z-index:1000002}"
    ".stElementContainer:has(.st-key-tarot_menu_toggle),"
    "[data-testid='stLayoutWrapper']:has(.st-key-tarot_menu_toggle),"
    ".stElementContainer:has(.st-key-tarot_menu_row),"
    "[data-testid='stLayoutWrapper']:has(.st-key-tarot_menu_row){display:contents!important}"
    ".st-key-tarot_menu_toggle button{"
        "align-items:center;background:#11161d!important;"
        "border:1px solid #2b3542!important;border-radius:10px!important;"
        "box-shadow:inset 0 1px 0 rgba(255,255,255,.05)!important;"
        "color:#ffffff!important;display:flex;"
        "font-size:1.05rem!important;font-weight:700;"
        "height:2.15rem!important;justify-content:center;line-height:1;"
        "min-height:2.15rem!important;min-width:2.15rem!important;padding:0!important;"
        "transition:background 160ms ease,border-color 160ms ease,box-shadow 160ms ease;"
        "width:2.15rem!important}"
    ".st-key-tarot_menu_toggle button:hover{"
        "border-color:#bc8cff!important;"
        "box-shadow:0 0 12px rgba(188,140,255,.35)!important}"
    ".st-key-tarot_menu_toggle button:active{transform:scale(.94)}"
    ".st-key-tarot_menu_toggle button[kind='primary'],"
    ".st-key-tarot_menu_toggle [data-testid='stBaseButton-primary']{"
        "background:linear-gradient(180deg,#9b4dff,#7420e0)!important;"
        "border-color:#a86bff!important;"
        "box-shadow:0 0 14px rgba(155,77,255,.55)!important}"
    # The row rolls out to the left of the trigger, one emoji-sized button each.
    ".st-key-tarot_menu_row{position:fixed!important;"
    "top:calc(.9rem + env(safe-area-inset-top))!important;"
    "right:calc(3.7rem + env(safe-area-inset-right))!important;"
    "width:auto!important;flex-wrap:nowrap!important;z-index:1000001}"
    ".st-key-tarot_menu_row button{height:2.15rem!important;width:2.15rem!important;"
    "min-height:2.15rem!important;min-width:2.15rem!important;"
    "padding:0!important;font-size:1rem!important;border-radius:10px!important}"
    # Popover triggers carry Streamlit's own dropdown caret; drop it so each
    # button is only as wide as its emoji.
    ".st-key-tarot_menu_row [data-testid='stPopover'] > button > svg,"
    ".st-key-tarot_menu_row [data-testid='stButton'] > button > svg{display:none!important}"
    "@media (max-width:480px){"
    "[data-testid=\"stMainBlockContainer\"]:has(.st-key-tarot_page)"
    "{padding-left:.5rem!important;padding-right:.5rem!important}}"
    "</style>"
)

# The five menu buttons: (icon, hover/long-press tooltip).
MENU_ITEMS = (
    ("🃏", "Browse all 78 cards"),
    ("⬆️", "Export this reading"),
    ("⬇️", "Import a saved reading"),
    ("ℹ️", "Details: which AI wrote what"),
    ("🔄", "New reading: clear this one and start again"),
)


def _vote_buttons(vote_key: str) -> None:
    """Anonymous thumbs up / down, kept in this session only and included in Export."""
    votes = st.session_state.setdefault("tarot_votes", {})
    current = votes.get(vote_key)
    reading_id = st.session_state.get("tarot_reading_id", 0)
    with st.container(horizontal=True, gap="small"):
        for choice, icon, tip in (("up", "👍", "Helpful"), ("down", "👎", "Not helpful")):
            if st.button(icon, key=f"tarot_vote_{reading_id}_{vote_key}_{choice}", help=tip,
                         type="primary" if current == choice else "secondary"):
                if current == choice:
                    votes.pop(vote_key, None)  # tap again to take the vote back
                else:
                    votes[vote_key] = choice
                st.rerun()


def _render_menu_toggle() -> None:
    state = st.session_state
    with st.container(key="tarot_menu_toggle"):
        is_open = bool(state.get("tarot_menu_open"))
        if st.button("☰", key="tarot_menu_button", help="Close menu" if is_open else "Menu",
                     type="primary" if is_open else "secondary"):
            state["tarot_menu_open"] = not is_open
            st.rerun()


def _render_top_bar() -> None:
    state = st.session_state
    if not state.get("tarot_menu_open"):
        return
    icons = dict(MENU_ITEMS)
    with st.container(horizontal=True, gap="small", key="tarot_menu_row"):
        with st.popover("🃏", help=icons["🃏"]):
            with st.container(height=360):
                for card in DECK:
                    st.markdown(f"**{card['name']}** — {card['upright']}.")
        with st.popover("⬆️", help=icons["⬆️"]):
            if state.get("tarot_selected_reading"):
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
                st.download_button("Reading to keep (.md)", data=export_markdown(state),
                                   file_name=f"lunatick-reading-{stamp}.md", mime="text/markdown",
                                   key="tarot_export_md", use_container_width=True)
                st.download_button("File to import later (.json)", data=export_json(state),
                                   file_name=f"lunatick-reading-{stamp}.json", mime="application/json",
                                   key="tarot_export_json", use_container_width=True)
                st.caption("The .md file is easy to read. The .json file opens the reading again with Import.")
            else:
                st.caption("Draw three cards to export a reading.")
        with st.popover("⬇️", help=icons["⬇️"]):
            uploaded = st.file_uploader("Open a reading you exported (.json)", type=["json"],
                                        key="tarot_import_file")
            if uploaded is not None:
                upload_id = getattr(uploaded, "file_id", None) or f"{uploaded.name}:{uploaded.size}"
                if state.get("tarot_import_done") != upload_id:
                    try:
                        parsed = parse_reading_file(uploaded.getvalue())
                    except ValueError as exc:
                        st.warning(str(exc))
                    else:
                        apply_imported_reading(state, parsed)
                        state["tarot_import_done"] = upload_id
                        st.rerun()
                else:
                    st.caption("Reading opened.")
        with st.popover("ℹ️", help=icons["ℹ️"]):
            wrote, failed = details_lines(state)
            st.caption("Which AI wrote each part of this reading.")
            if wrote:
                st.markdown("\n".join(f"- {line}" for line in wrote))
            else:
                st.caption("Nothing yet.")
            if failed:
                st.markdown("**Didn't answer**")
                st.markdown("\n".join(f"- {line}" for line in failed))
        # Same behaviour as the old "↻ New" under the cards; greyed out until a card is pulled.
        if st.button("🔄", key="tarot_new", help=icons["🔄"], disabled=not state.get("tarot_slots")):
            reset_reading(state)
            st.rerun()


def render_options_menu() -> None:
    """Fixed options trigger and its five menu buttons, shared by every page."""
    st.markdown(_MENU_CSS, unsafe_allow_html=True)
    _render_menu_toggle()
    _render_top_bar()


def _render_slots() -> None:
    state = st.session_state
    slots = state.get("tarot_slots") or []
    selected = state.get("tarot_selected_slot")
    card_mode = state.get("tarot_desc_mode", "card") == "card"
    st.markdown(_SLOT_CSS, unsafe_allow_html=True)
    with st.container(key="tarot_slot_row"):
        columns = st.columns(3, gap="small")
        for index, column in enumerate(columns):
            with column:
                if index < len(slots):
                    name, reversed_card = slots[index]
                    url = _image_url(_CARD_LOOKUP[name])
                    if url:
                        st.image(url, width="stretch")
                    label = name + (" ↺" if reversed_card else "")
                    if st.button(label, key=f"tarot_slot_{index}", help=SLOT_LABELS[index], width="stretch",
                                 type="primary" if (card_mode and index == selected) else "secondary"):
                        state["tarot_selected_slot"] = index
                        state["tarot_desc_mode"] = "card"
                        st.rerun()
                else:
                    st.button("✦", key=f"tarot_slot_{index}", disabled=True, help="Empty slot", width="stretch")
                st.caption(SLOT_LABELS[index])


def _render_lever(intention: str) -> None:
    state = st.session_state
    slots = state.get("tarot_slots") or []
    with st.container(horizontal=True, gap="small", vertical_alignment="center", key="tarot_lever_row"):
        if len(slots) < 3:
            if st.button(f"🎰 Pull the lever · card {len(slots) + 1} of 3", type="primary",
                         width="stretch", key="tarot_lever"):
                record_pull(state, intention)
                st.rerun()
        elif not state.get("tarot_synthesis_versions"):
            if st.button("✨ Synthesize", type="primary", width="stretch", key="tarot_lever_synthesize",
                         help="Weave the three cards into one closing reflection."):
                with st.spinner("Bringing your reading together..."):
                    run_synthesis(state)
                st.rerun()
    if state.get("tarot_synthesis_error"):
        st.warning(state["tarot_synthesis_error"])


def _render_description_box() -> None:
    state = st.session_state
    slots = state.get("tarot_slots") or []
    versions = state.get("tarot_synthesis_versions") or []
    mode = state.get("tarot_desc_mode", "card")
    with st.container(height=300, border=True, key="tarot_description_box"):
        if not slots:
            st.caption("Pull the lever to draw your first card. Each pull fills the next slot, left to right.")
        elif mode == "synthesis" and versions:
            view = min(int(state.get("tarot_synthesis_view", len(versions) - 1)), len(versions) - 1)
            version = versions[view]
            st.markdown("#### Bringing the reading together")
            if len(versions) > 1:
                st.caption(f"Version {view + 1} of {len(versions)}")
            st.markdown("**First reading**")
            st.markdown(version["first"]["text"])
            _vote_buttons(f"syn-{view}")
            if version.get("second"):
                st.markdown("**Second opinion**")
                st.markdown(version["second"]["text"])
                _vote_buttons(f"rev-{view}")
            else:
                if version.get("second_failures") is not None:
                    st.caption("A second opinion isn't available right now.")
                if st.button("Get a second opinion", key=f"tarot_second_opinion_button_{view}",
                             help="A different AI reviews this reading and says whether it agrees."):
                    with st.spinner("Getting a second opinion..."):
                        run_second_opinion(state, view)
                    st.rerun()
        else:
            index = state.get("tarot_selected_slot")
            index = len(slots) - 1 if index is None or index >= len(slots) else index
            name, reversed_card = slots[index]
            card = _CARD_LOOKUP[name]
            meanings = state.get("tarot_card_meanings") or []
            meaning = meanings[index] if len(slots) == 3 and index < len(meanings) else _fallback_meaning(card, reversed_card)
            st.markdown(f"**{SLOT_LABELS[index]}**")
            st.markdown(f"#### {name}" + (" · Reversed" if reversed_card else ""))
            st.write(meaning)
            st.write("**A constructive way forward:** " + card["advice"])
            st.caption("Keywords: " + card["keywords"])
            _vote_buttons(f"card-{index}")


def _render_synthesis_controls() -> None:
    state = st.session_state
    versions = state.get("tarot_synthesis_versions") or []
    if not versions:
        return
    view = int(state.get("tarot_synthesis_view", len(versions) - 1))
    in_synthesis = state.get("tarot_desc_mode") == "synthesis"
    with st.container(horizontal=True, gap="small", key="tarot_synthesis_controls"):
        if len(versions) > 1 or not in_synthesis:
            for index in range(len(versions)):
                label = f"✨ {index + 1}" if len(versions) > 1 else "✨ Synthesis"
                if st.button(label, key=f"tarot_view_version_{index}",
                             type="primary" if (in_synthesis and index == view) else "secondary",
                             help=f"Show synthesis version {index + 1}"):
                    state["tarot_synthesis_view"] = index
                    state["tarot_desc_mode"] = "synthesis"
                    st.rerun()
        left = MAX_REROLLS - int(state.get("tarot_reroll_count", 0))
        if st.button(f"🔄 New synthesis ({left} left)", key="tarot_reroll", disabled=not can_reroll(state),
                     help="A different AI model writes a fresh synthesis of the same cards."):
            with st.spinner("Writing a new synthesis..."):
                run_reroll(state)
            st.rerun()


def render_tarot() -> None:
    page = st.container(key="tarot_page")
    with page:
        tarot_tab, private_tab = st.tabs(["Tarot", "Request"])
    with private_tab:
        reading_requests.render_reading_requests()
    with tarot_tab:
        st.markdown("## ✦ Tarot")

        intention = st.text_input(
            "Optional question or intention", max_chars=240,
            placeholder="What would be useful to reflect on?", key="tarot_intention_picker",
            label_visibility="collapsed"
        )

        _render_slots()
        _render_lever(intention)
        _render_description_box()
        _render_synthesis_controls()

        # The AI card readings run once, after the third pull. The written meanings are already on screen.
        if st.session_state.get("tarot_cards_pending"):
            with st.spinner("Reading your cards..."):
                run_card_readings(st.session_state)
            st.rerun()

        # API keys (session only). Hidden when Streamlit secrets already hold keys.
        if not _secrets_have_keys():
            with st.expander("🔑 Connect API keys (optional)"):
                st.caption(
                    "Keys stay in this browser session only. They are never saved, logged, "
                    "or written to disk, and they disappear when you refresh. "
                    "Without keys, you still get the full reading with the hand-authored card meanings."
                )
                st.text_input("Groq API key", type="password", key="tarot_key_groq",
                              help="Takes turns with Cloudflare on the card readings; second in line for the synthesis.")
                st.text_input("Cloudflare account ID", type="password", key="tarot_key_cloudflare_account_id",
                              help="Cloudflare needs both the account ID and an API token with Workers AI permission.")
                st.text_input("Cloudflare API token", type="password", key="tarot_key_cloudflare_api_token",
                              help="Takes turns with Groq on the card readings; third in line for the synthesis.")
                st.text_input("OpenRouter API key", type="password", key="tarot_key_openrouter",
                              help="Used first for the closing synthesis (free models).")



