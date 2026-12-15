from html.parser import HTMLParser

import pytest

from app.bot import formatting, texts
from app.gamification import load_season_config

CFG = load_season_config(2027)
PAYLOAD = {
    "entry_id": 7,
    "user_id": 1,
    "season_year": 2027,
    "xp": 30,
    "consistency": "normale",
    "size": "media",
    "location": "lavoro",
}


def created(*, payload=None, name="Mario", note=None):
    return formatting.entry_created_text(payload or PAYLOAD, name=name, note=note, cfg=CFG)


class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.text = ""

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)

    def handle_data(self, data):
        self.text += data


def parsed(markup: str) -> _Tags:
    parser = _Tags()
    parser.feed(markup)
    return parser


def test_entry_created_follows_the_spec_format():
    text = created()
    assert text == "💩 <b>Mario</b> ha appena flushato: 💩 Normale · 🔶 Media · 🏢 Lavoro (+30 XP)"


def test_public_note_follows_the_dash_before_the_xp():
    assert created(note="che sollievo").endswith('· 🏢 Lavoro — "che sollievo" (+30 XP)')


def test_no_xp_suffix_without_a_positive_integer_xp():
    for xp in (0, -3, "30", True, None):
        assert "XP" not in created(payload={**PAYLOAD, "xp": xp})


def test_unknown_codes_are_escaped_and_not_trusted_as_markup():
    text = created(payload={**PAYLOAD, "consistency": "<b>x</b>", "location": "a&b"})
    assert "<b>x</b>" not in text
    assert "&lt;b&gt;x&lt;/b&gt;" in text and "a&amp;b" in text


@pytest.mark.parametrize(
    "hostile",
    [
        "<script>alert(1)</script>",
        '<a href="https://evil.example">clicca</a>',
        "</b><i>oops",
        "Tom & <Jerry>",
        "&lt;already&gt;",
        '"><img src=x onerror=1>',
    ],
)
def test_html_in_notes_and_names_never_becomes_markup(hostile):
    page = parsed(created(name=hostile, note=hostile))
    assert page.tags == ["b"]
    assert page.text.count(hostile) == 2


def test_html_in_trophy_and_welcome_text_is_inert_too():
    hostile = "<a href='x'>t</a>"
    assert parsed(
        formatting.achievement_text(name=hostile, title=hostile, emoji="<i>", secret=False)
    ).tags == ["b"]
    assert parsed(texts.welcome(hostile)).tags == []


def test_note_is_flattened_and_capped():
    text = created(note="riga uno\nriga due\r\n" + "x" * 500)
    assert "\n" not in text
    assert len(text) < 500


def test_bidi_and_zero_width_characters_are_dropped():
    text = created(name="Ma‮rio​", note="a⁦b﻿c")
    for char in ("‮", "​", "⁦", "﻿"):
        assert char not in text
    assert "<b>Mario</b>" in text and '"abc"' in text


def test_blank_note_is_omitted():
    assert "—" not in created(note="   ​  ")


def test_only_whitelisted_payload_fields_are_rendered():
    text = created(
        payload={
            **PAYLOAD,
            "lat": 45.4642,
            "lng": 9.19,
            "accuracy": 12,
            "note_private": "segreto",
            "tags": ["x"],
            "occurred_at": "2027-03-10T10:00:00+00:00",
        }
    )
    for leaked in ("45.4642", "9.19", "segreto", "2027-03-10"):
        assert leaked not in text


def test_display_name_prefers_first_name_then_username():
    assert formatting.display_name("Mario", "mario") == "Mario"
    assert formatting.display_name(None, "mario") == "@mario"
    assert formatting.display_name("  ​ ", "mario") == "@mario"
    assert formatting.display_name(None, None) == formatting.UNKNOWN_NAME


def test_visible_trophy_is_announced_with_title_and_emoji():
    text = formatting.achievement_text(name="Mario", title="Prima Cacca", emoji="💩", secret=False)
    assert text == "🏆 <b>Mario</b> ha sbloccato 💩 Prima Cacca"


def test_hidden_trophy_is_announced_as_a_secret_without_its_title():
    text = formatting.achievement_text(name="Mario", title="Natale", emoji="🎄", secret=True)
    assert text == "🏆 <b>Mario</b> ha sbloccato un trofeo segreto 🤫"
    assert "Natale" not in text and "🎄" not in text


def test_trophy_fields_are_escaped():
    text = formatting.achievement_text(name="<b>", title="<i>t</i>", emoji="&", secret=False)
    assert "<i>" not in text and "&lt;i&gt;t&lt;/i&gt;" in text and "&amp;" in text


def test_welcome_escapes_the_first_name():
    assert "<b>" not in texts.welcome("<b>Mario</b>")
    assert texts.welcome(None).startswith("Ciao!")


def test_magic_url_carries_the_token_in_the_fragment_the_web_page_reads():
    url = texts.magic_url("https://timeshit.example/", "abc_DEF-123")
    assert url == "https://timeshit.example/auth/magic/#t=abc_DEF-123"


def test_app_button_opens_the_mini_app_as_a_web_app():
    button = texts.app_keyboard("https://timeshit.example").inline_keyboard[0][0]
    assert button.web_app is not None
    assert button.web_app.url == "https://timeshit.example/wc/"


WATER_SLOTS = {
    9: ("Si parte: un bicchiere prima di tutto.", "Il primo sorso della giornata, campione."),
    11: (
        "Un bicchiere adesso, il trono ringrazia.",
        "Idratazione = produzione. Fai il pieno, campione.",
    ),
    13: ("Pranzo? Prima un bicchiere.", "La digestione inizia dal rubinetto."),
    15: ("Calo del pomeriggio: acqua, non caffè.", "Un bicchiere e torni in forma."),
    17: ("Ultimo sprint: un bicchiere.", "Il secchio comune conta su di te."),
    19: (
        "Aperitivo? Intanto un bicchiere d'acqua.",
        "Prima l'acqua, poi tutto il resto.",
    ),
    21: ("L'ultimo della giornata.", "Domani il trono ti aspetta. Buonanotte, campione."),
}


WATER_PROGRESS = {
    9: "<code>▰▱▱▱▱▱▱</code>  <b>1/7</b> · 0,3 L su 2 L",
    11: "<code>▰▰▱▱▱▱▱</code>  <b>2/7</b> · 0,6 L su 2 L",
    13: "<code>▰▰▰▱▱▱▱</code>  <b>3/7</b> · 0,9 L su 2 L",
    15: "<code>▰▰▰▰▱▱▱</code>  <b>4/7</b> · 1,1 L su 2 L",
    17: "<code>▰▰▰▰▰▱▱</code>  <b>5/7</b> · 1,4 L su 2 L",
    19: "<code>▰▰▰▰▰▰▱</code>  <b>6/7</b> · 1,7 L su 2 L",
    21: "<code>▰▰▰▰▰▰▰</code>  <b>7/7</b> · 2,0 L su 2 L",
}


@pytest.mark.parametrize(("hour", "pair"), WATER_SLOTS.items())
def test_water_text_renders_the_pair_and_the_step_of_its_slot(hour, pair):
    line, tail = pair
    assert formatting.water_text(hour) == (
        f"💧 <b>ORA DELL'ACQUA</b> · {hour:02d}:00\n\n"
        f"<blockquote><i>{line}</i></blockquote>\n"
        f"{WATER_PROGRESS[hour]}\n"
        f"{tail}"
    )


def test_water_text_shows_the_first_a_middle_and_the_last_step():
    first, middle, last = (formatting.water_text(h).splitlines()[3] for h in (9, 15, 21))
    assert first == "<code>▰▱▱▱▱▱▱</code>  <b>1/7</b> · 0,3 L su 2 L"
    assert middle == "<code>▰▰▰▰▱▱▱</code>  <b>4/7</b> · 1,1 L su 2 L"
    assert last == "<code>▰▰▰▰▰▰▰</code>  <b>7/7</b> · 2,0 L su 2 L"


def test_water_slots_are_exactly_the_scheduler_hours():
    from app.services import reminder_rules as rules

    assert tuple(WATER_SLOTS) == tuple(WATER_PROGRESS) == rules.WATER_HOURS
    assert len({formatting.water_text(h) for h in rules.WATER_HOURS}) == len(rules.WATER_HOURS)


@pytest.mark.parametrize("hour", [0, 8, 10, 22, 23])
def test_water_text_of_an_hour_without_a_slot_reads_like_the_eleven_one_without_a_step(hour):
    line, tail = WATER_SLOTS[11]
    assert formatting.water_text(hour) == (
        f"💧 <b>ORA DELL'ACQUA</b> · {hour:02d}:00\n\n"
        f"<blockquote><i>{line}</i></blockquote>\n{tail}"
    )


@pytest.mark.parametrize("hour", range(24))
def test_water_text_is_valid_telegram_html_with_only_supported_tags(hour):
    text = formatting.water_text(hour)
    expected = (
        ["b", "blockquote", "i", "code", "b"] if hour in WATER_SLOTS else ["b", "blockquote", "i"]
    )
    assert parsed(text).tags == expected
    assert text.count("<") == text.count(">") == 2 * len(expected)
    assert "&" not in text
