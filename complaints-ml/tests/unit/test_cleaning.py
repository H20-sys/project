import pandas as pd
import pytest

from src.cleaning import clean_frame, clean_text, clean_texts


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("My CREDIT Card!!", "my credit card"),
        ("See https://example.com/page and www.bank.com now", "see and now"),
        ("Write to john.doe@mail.com please", "write to please"),
        ("On XX/XX/2019 I paid {$1,200.00} to XXXX", "on i paid amount to"),
        ("I don't know, it's   unfair.", "i dont know its unfair"),
        ("Café débité", "cafe debite"),
        ("", ""),
    ],
)
def test_clean_text(raw, expected):
    assert clean_text(raw) == expected


def test_clean_text_non_string():
    assert clean_text(None) == ""
    assert clean_text(float("nan")) == ""


def test_clean_text_is_idempotent():
    text = "On XX/XX/2020, my BANK charged {$35.00}! See http://x.y — it's wrong."
    once = clean_text(text)
    assert clean_text(once) == once


def test_case_and_punctuation_invariance():
    base = "The bank charged me an overdraft fee on my checking account."
    assert clean_text(base.upper()) == clean_text(base)
    assert clean_text(base.replace(".", " !!! ")) == clean_text(base)


def test_clean_texts():
    assert clean_texts(["A b", None]) == ["a b", ""]


def test_clean_frame_drops_short_and_duplicates():
    df = pd.DataFrame(
        {
            "text": ["My card was charged twice.", "MY CARD WAS CHARGED TWICE!", "XXXX", "Short"],
            "label": ["credit_card"] * 4,
        }
    )
    out, stats = clean_frame(df, min_length=10)
    assert len(out) == 1
    assert stats == {"rows_in": 4, "dropped_too_short": 2, "dropped_duplicates": 1, "rows_out": 1}
    assert out.loc[0, "clean_text"] == "my card was charged twice"


def test_clean_frame_keeps_duplicates_when_disabled():
    df = pd.DataFrame({"text": ["Same complaint text here", "same complaint text here"], "label": ["loan"] * 2})
    out, _ = clean_frame(df, min_length=5, drop_duplicates=False)
    assert len(out) == 2
