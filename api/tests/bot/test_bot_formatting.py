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
