import pytest
import typer

from mn.typer_options import parse_custom_meta


def test_parse_custom_meta_empty_and_none():
    assert parse_custom_meta(None) == {}
    assert parse_custom_meta([]) == {}


def test_parse_custom_meta_pairs_and_values_with_equals():
    parsed = parse_custom_meta(
        [
            "mood=focused",
            "  sprint = 42  ",
            "url=https://example.com?a=1&b=2",
        ]
    )

    assert parsed == {
        "mood": "focused",
        "sprint": "42",
        "url": "https://example.com?a=1&b=2",
    }


@pytest.mark.parametrize(
    "bad_items",
    [
        ["missing_equals"],
        ["=value_without_key"],
        ["   =value"],
        ["valid=ok", "broken_item"],
    ],
)
def test_parse_custom_meta_rejects_malformed_entries(bad_items: list[str]):
    with pytest.raises(typer.BadParameter):
        parse_custom_meta(bad_items)
