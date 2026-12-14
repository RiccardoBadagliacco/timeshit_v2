import pytest
from pydantic import ValidationError

from app.schemas.entries import EntryCreate

BODY = {"consistency": "normale", "size": "media", "location": "lavoro"}

CONTROL = ["a\x00b", "a\x01b", "a\x07b", "line1\nline2", "tab\there", "a\rb", "a\x7fb", "a\x85b"]
INVISIBLE = [
    "a​b",
    "a‌b",
    "a‍b",
    "a‎b",
    "a‏b",
    "a‪b",
    "a‫b",
    "a‬b",
    "a‭b",
    "a‮b",
    "a⁦b",
    "a⁧b",
    "a⁨b",
    "a⁩b",
    "a﻿b",
    "﻿note",
    "note‮",
]


@pytest.mark.parametrize("text", CONTROL + INVISIBLE)
def test_note_rejects_control_and_invisible_characters(text):
    with pytest.raises(ValidationError) as exc:
        EntryCreate.model_validate({**BODY, "note": text})
    assert exc.value.errors()[0]["loc"] == ("note",)


@pytest.mark.parametrize("text", CONTROL + INVISIBLE)
def test_tags_reject_control_and_invisible_characters(text):
    with pytest.raises(ValidationError) as exc:
        EntryCreate.model_validate({**BODY, "tags": ["ok", text]})
    assert exc.value.errors()[0]["loc"][:2] == ("tags", 1)


@pytest.mark.parametrize(
    "text",
    [
        "ottima giornata",
        "caffè già pronto",
        "日本語のメモ",
        "💩 wow",
        "❤️ ok",
        "a - b, c. d!",
        "ok\n",
    ],
)
def test_ordinary_text_is_accepted(text):
    entry = EntryCreate.model_validate({**BODY, "note": text})
    assert entry.note == text.strip()
