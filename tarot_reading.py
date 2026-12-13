"""Lunatick Tarot: reflective, non-fatalistic readings using the public-domain Rider–Waite–Smith deck.

Readings are symbolic prompts, not certain predictions. Artwork is served from Wikimedia Commons'
Special:FilePath endpoint; internet access is needed to display the card images.
"""
from __future__ import annotations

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


def render_tarot() -> None:
    tarot_tab, private_tab = st.tabs(["Tarot", "Community Requests"])
    with private_tab:
        reading_requests.render_reading_requests()
    with tarot_tab:
        st.markdown("## ✦ Tarot")
        st.caption("A reflective reading for perspective—not a fixed prediction or a substitute for your own judgment.")

        # --- Session defaults -------------------------------------------------
        if "tarot_grid_order" not in st.session_state:
            st.session_state["tarot_grid_order"] = random.sample(DECK, len(DECK))
        if "tarot_grid_selected" not in st.session_state:
            st.session_state["tarot_grid_selected"] = []
        if "tarot_grid_revealed" not in st.session_state:
            st.session_state["tarot_grid_revealed"] = False

        labels = ["What shaped this", "What is present", "A helpful next step"]
        selected_indices = st.session_state["tarot_grid_selected"]

        # --- 1. Card picker grid (top of page) --------------------------------
        st.caption(f"Cards selected: {len(selected_indices)} of 3")
        st.write("Tap any three face-down cards. Their identities stay hidden until you reveal your draw.")

        with st.container(key="tarot_picker_grid"):
            for start in range(0, len(DECK), 6):
                cols = st.columns(6)
                for offset, col in enumerate(cols):
                    grid_index = start + offset
                    if grid_index >= len(DECK):
                        continue
                    with col:
                        is_selected = grid_index in selected_indices
                        if st.session_state["tarot_grid_revealed"] and is_selected:
                            card_name = st.session_state["tarot_grid_order"][grid_index]["name"]
                            button_label = "✓"
                            help_text = card_name
                        else:
                            button_label = "✦" if not is_selected else "✓"
                            help_text = "Selected card" if is_selected else "Face-down tarot card"
                        disabled = st.session_state["tarot_grid_revealed"] or (len(selected_indices) >= 3 and not is_selected)
                        if st.button(button_label, key=f"tarot_grid_card_{grid_index}", help=help_text,
                                     use_container_width=True, disabled=disabled):
                            if is_selected:
                                selected_indices.remove(grid_index)
                            elif len(selected_indices) < 3:
                                selected_indices.append(grid_index)
                            st.session_state["tarot_grid_selected"] = selected_indices
                            st.rerun()

        selected_animation_css = "".join(
            f".st-key-tarot_grid_card_{idx} button{{animation:tarotFlip .55s ease-out;}}"
            for idx in selected_indices
        )
        st.markdown(
            "<style>"
            "@keyframes tarotFlip{0%{transform:perspective(500px) rotateY(0deg) scale(1);}"
            "45%{transform:perspective(500px) rotateY(90deg) scale(.94);}"
            "100%{transform:perspective(500px) rotateY(0deg) scale(1);}}"
            ".st-key-tarot_picker_grid [data-testid=\"stHorizontalBlock\"]{gap:.4rem!important;}"
            ".st-key-tarot_picker_grid [data-testid=\"column\"]{min-width:0!important;}"
            ".st-key-tarot_picker_grid button{min-height:58px!important;font-size:1.25rem!important;"
            "border:1px solid rgba(188,140,255,.65)!important;border-radius:9px!important;"
            "background:linear-gradient(145deg,rgba(49,31,84,.95),rgba(9,12,22,.98))!important;"
            "box-shadow:inset 0 0 0 2px rgba(188,140,255,.08);transition:transform .2s ease,border-color .2s ease;}"
            ".st-key-tarot_picker_grid button:hover{border-color:#d7b7ff!important;transform:translateY(-2px);}"
            "@media(max-width:600px){"
            ".st-key-tarot_picker_grid [data-testid=\"stHorizontalBlock\"]{flex-wrap:wrap!important;}"
            ".st-key-tarot_picker_grid [data-testid=\"column\"]{flex:1 0 28%!important;width:28%!important;min-width:28%!important;}"
            "}"
            "@media(prefers-reduced-motion:reduce){.st-key-tarot_picker_grid button{animation:none!important;transition:none!important;}}"
            + selected_animation_css +
            "</style>", unsafe_allow_html=True
        )

        # --- 2. Intention input -----------------------------------------------
        intention = st.text_input(
            "Optional question or intention", max_chars=240,
            placeholder="What would be useful to reflect on?", key="tarot_intention_picker"
        )
        st.caption("You can leave this blank. Avoid entering private information you would not want saved in the app session.")

        # --- 3. API keys (session only) ---------------------------------------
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

        # --- 4. Reveal button -------------------------------------------------
        if len(selected_indices) == 3 and not st.session_state["tarot_grid_revealed"]:
            if st.button("Reveal my three cards", type="primary", use_container_width=True, key="tarot_reveal_grid"):
                st.session_state["tarot_grid_revealed"] = True
                st.session_state["tarot_selected_reading"] = {
                    "cards": [
                        (st.session_state["tarot_grid_order"][idx]["name"], random.random() < 0.28)
                        for idx in selected_indices
                    ],
                    "intention": intention.strip(),
                }
                st.session_state.pop("tarot_card_meanings", None)
                _clear_synthesis_state()
                st.rerun()

        # --- 5. Revealed reading ---------------------------------------------
        if st.session_state["tarot_grid_revealed"]:
            reading = st.session_state.get("tarot_selected_reading")
            if reading:
                lookup = {card["name"]: card for card in DECK}
                drawn = [(lookup[name], reversed_card) for name, reversed_card in reading["cards"]]

                # Compute each card's meaning once per drawing.
                if "tarot_card_meanings" not in st.session_state:
                    with st.spinner("Reading your cards..."):
                        start = int(st.session_state.get("tarot_card_start", 0)) % len(CARD_ROTATION)
                        prompts = [
                            _card_prompt(card, reversed_card, position, reading.get("intention", ""))
                            for (card, reversed_card), position in zip(drawn, labels)
                        ]
                        results = read_cards(prompts, start)
                        st.session_state["tarot_card_start"] = next_card_start(start)
                        st.session_state["tarot_card_meanings"] = [
                            result["text"] if result["text"] else _fallback_meaning(card, reversed_card)
                            for result, (card, reversed_card) in zip(results, drawn)
                        ]
                        st.session_state["tarot_card_failures"] = [
                            line for result in results for line in result["failures"]
                        ]
                meanings = st.session_state["tarot_card_meanings"]

                st.markdown("### Your revealed reading")
                st.markdown(
                    "<style>.st-key-tarot_reveal_row [data-testid=\"stHorizontalBlock\"]{flex-wrap:nowrap!important;gap:.45rem!important}"
                    ".st-key-tarot_reveal_row [data-testid=\"stHorizontalBlock\"]>div[data-testid=\"column\"]{min-width:0!important;flex:1 1 0!important;width:33.333%!important}"
                    ".st-key-tarot_reveal_row img{max-width:100%!important;height:auto!important}"
                    ".st-key-tarot_reveal_row [data-testid=\"stMarkdownContainer\"]{overflow-wrap:anywhere;font-size:.88rem}"
                    "@media(max-width:600px){.st-key-tarot_reveal_row [data-testid=\"stHorizontalBlock\"]{flex-wrap:wrap!important}"
                    ".st-key-tarot_reveal_row [data-testid=\"stHorizontalBlock\"]>div[data-testid=\"column\"]{flex:1 1 100%!important;width:100%!important;min-width:100%!important}}"
                    "@media(prefers-reduced-motion:reduce){.st-key-tarot_reveal_row *{scroll-behavior:auto!important;}}"
                    "</style>", unsafe_allow_html=True
                )
                with st.container(key="tarot_reveal_row"):
                    reveal_cols = st.columns(3, gap="small")
                    for col, ((card, reversed_card), position, meaning) in zip(
                        reveal_cols, zip(drawn, labels, meanings)
                    ):
                        with col:
                            _display_card(card, reversed_card, position, meaning_override=meaning)
                card_failures = st.session_state.get("tarot_card_failures") or []
                if card_failures:
                    st.caption("Card readings: " + failure_message(card_failures)
                               + " A card with no AI reading shows its written meaning.")

                # --- Synthesis --------------------------------------------------
                intention_text = reading.get("intention", "")
                sky = st.session_state.get("tarot_sky")
                first = st.session_state.get("tarot_first_reading")
                second = st.session_state.get("tarot_second_opinion")
                if first:
                    st.markdown("### Bringing the reading together")
                    st.markdown(f"**First reading** · {first['label']}")
                    st.markdown(first["text"])
                    if first.get("failures"):
                        st.caption(failure_message(first["failures"]))
                    if second:
                        st.markdown(f"**Second opinion** · {second['label']}")
                        st.markdown(second["text"])
                        if second.get("failures"):
                            st.caption(failure_message(second["failures"]))
                    else:
                        second_failures = st.session_state.get("tarot_second_failures")
                        if second_failures is not None:
                            st.warning(
                                "A second opinion isn't available right now. "
                                + (failure_message(second_failures) if second_failures
                                   else "No other provider has a key set.")
                            )
                        if st.button(
                            "Get a second opinion",
                            use_container_width=True,
                            key="tarot_second_opinion_button",
                            help="A different AI reviews this reading and says whether it agrees.",
                        ):
                            with st.spinner("Getting a second opinion..."):
                                result = second_opinion(first, drawn, labels, meanings, intention_text, sky)
                            if result["text"]:
                                st.session_state["tarot_second_opinion"] = result
                                st.session_state.pop("tarot_second_failures", None)
                            else:
                                st.session_state["tarot_second_failures"] = result["failures"]
                            st.rerun()
                else:
                    if st.button(
                        "✨ Synthesize my reading",
                        type="primary",
                        use_container_width=True,
                        key="tarot_synthesis_button",
                        help="Weave the three cards into one closing reflection.",
                    ):
                        if not any(_provider_ready(provider) for provider in SYNTHESIS_CHAIN):
                            st.warning("Add an API key above to synthesize your reading.")
                        else:
                            with st.spinner("Bringing your reading together..."):
                                result = first_reading(drawn, labels, meanings, intention_text, sky)
                            if result["text"]:
                                st.session_state["tarot_first_reading"] = result
                                if needs_auto_second_opinion(result):
                                    with st.spinner("Getting a second opinion..."):
                                        review = second_opinion(result, drawn, labels, meanings, intention_text, sky)
                                    if review["text"]:
                                        st.session_state["tarot_second_opinion"] = review
                                    else:
                                        st.session_state["tarot_second_failures"] = review["failures"]
                                st.rerun()
                            else:
                                st.warning(
                                    "Synthesis is unavailable right now. Your three cards above still stand — "
                                    "try the button again in a moment. "
                                    + (failure_message(result["failures"]) if result["failures"] else "")
                                )

                st.info(
                    "Reflection, not fate: a difficult theme is not a sentence or a guarantee. "
                    "Use it as a prompt to prepare, seek support, set a boundary, or choose a different approach."
                )

                # --- Save reading -----------------------------------------------
                md = _build_reading_markdown(
                    drawn, labels, reading.get("intention", ""), meanings,
                    synthesis_markdown(
                        st.session_state.get("tarot_first_reading"),
                        st.session_state.get("tarot_second_opinion"),
                    ),
                )
                st.download_button(
                    "📥 Save this reading (.md)",
                    data=md,
                    file_name=f"lunatick-reading-{datetime.now(timezone.utc).strftime('%Y%m%d')}.md",
                    mime="text/markdown",
                    use_container_width=True,
                    key="tarot_save_reading",
                )

            if st.button("Shuffle and draw again", use_container_width=True, key="tarot_grid_shuffle_again"):
                st.session_state["tarot_grid_order"] = random.sample(DECK, len(DECK))
                st.session_state["tarot_grid_selected"] = []
                st.session_state["tarot_grid_revealed"] = False
                st.session_state.pop("tarot_selected_reading", None)
                st.session_state.pop("tarot_card_meanings", None)
                _clear_synthesis_state()
                st.rerun()

        with st.expander("Browse all 78 cards and their meanings"):
            for card in DECK:
                st.markdown(f"**{card['name']}** — {card['upright']}.")