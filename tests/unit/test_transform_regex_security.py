"""Remote extraction values cannot monopolize a worker through regex transforms."""

import json
import subprocess
import sys

import pytest

from app.extraction.transforms import apply_transform, regex_extract, regex_replace, srcset_largest


def bounded_transform(value, spec):
    # The subprocess deadline also protects this regression against the original
    # stdlib engine, whose catastrophic backtracking cannot be interrupted in-thread.
    source = r'''
import json
import sys
from app.extraction.transforms import apply_transform
value, spec = json.load(sys.stdin)
print(json.dumps(apply_transform(value, spec, None)), flush=True)
'''
    try:
        result = subprocess.run(
            [sys.executable, "-c", source], input=json.dumps([value, spec]),
            capture_output=True, text=True, timeout=3,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(f"{spec['op']} exceeded the externally bounded subprocess deadline")
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize("op", ["regex_extract", "regex_replace", "srcset_largest"])
def test_hostile_remote_values_finish_within_an_external_deadline(op):
    if op == "srcset_largest":
        value, spec = " " * 100_000, {"op": op}
    else:
        value = "prefix " + "a" * 2000 + "!"
        pattern = "prefix|(a+)+$" if op == "regex_replace" else "(a+)+$"
        spec = {"op": op, "pattern": pattern, "group": 0, "replacement": "changed"}
    assert bounded_transform(value, spec) is None


@pytest.mark.parametrize(
    "pattern,value,group,want",
    [
        (r"Nr\.\s*([A-Z0-9-]+)", "Art.-Nr. AB-12", 1, "AB-12"),
        (r"(?P<id>\w+)-(?P=id)$", "abc-abc", "id", "abc"),
        (r"(?<=prefix:)(\w+)(?=!)", "prefix:café!", 0, "café"),
        (r"(?i)(ab)", "AB", 1, "AB"),
        (r"(a)?b", "b", 1, None),
        (r"(x)", "abc", 1, None),
        (r"a", "abc", 2, None),
        (r"(", "abc", 0, None),
        (r"(?|a|b)", "a", 0, None),
    ],
)
def test_extract_preserves_python_syntax_groups_and_missing_values(pattern, value, group, want):
    assert regex_extract(value, pattern, group) == want


@pytest.mark.parametrize(
    "pattern,replacement,count,want",
    [
        (r"(?P<letter>[a-z])(\d)", r"\g<letter>-\2", 0, "a-1 b-2 c-3"),
        (r"([a-z])(\d)", r"\2\1", 1, "1a b2 c3"),
        (r"(?<=\w)\d", "", -1, "a1 b2 c3"),
        (r"x*", "-", 0, "-a-1- -b-2- -c-3-"),
        (r"(", "", 0, None),
        (r"(?|a|b)", "", 0, None),
        (r"(a)", r"\2", 0, None),
        (r"(a)", r"\g<missing>", 0, None),
    ],
)
def test_replace_preserves_backreferences_count_empty_matches_and_invalid_templates(pattern, replacement, count, want):
    assert regex_replace("a1 b2 c3", pattern, replacement, count) == want


@pytest.mark.parametrize(
    "value,want",
    [
        ("a.jpg 300w, b.jpg 1200w, c.jpg 800w", "b.jpg"),
        ("a.jpg, b.jpg 2x", "b.jpg"),
        ("a.jpg 3x, b.jpg 100w", "b.jpg"),
        ("a.jpg 2x, b.jpg 2x", "a.jpg"),
        ("  a.jpg\t1x,\n b.jpg 1.5x  ", "b.jpg"),
        ("a.jpg,b.jpg 2x", "b.jpg"),
        ("a.jpg 1x, data:image/png;base64,AAAA 2x", "data:image/png;base64,AAAA"),
        ("data:image/svg+xml,%3Csvg,%3E 2x, b.jpg 1x", "data:image/svg+xml,%3Csvg,%3E"),
        ("invalid.jpg bogus, b.jpg 2x", "b.jpg"),
        ("a.jpg 2x, invalid.jpg 2q", "a.jpg"),
        ("", None),
    ],
)
def test_srcset_ranking_whitespace_and_comma_boundaries_remain(value, want):
    assert srcset_largest(value) == want


@pytest.mark.parametrize("op", ["regex_extract", "regex_replace"])
def test_alternate_ambiguous_alternation_pattern_fails_safely(op):
    assert bounded_transform("a" * 80 + "!", {"op": op, "pattern": r"(a|aa)+$", "group": 0}) is None


def test_ordinary_long_subjects_are_not_truncated():
    value = "a" * 100_000 + " END"
    assert regex_extract(value, r"(END)$") == "END"
    assert regex_replace(value, r"END$", "done") == "a" * 100_000 + " done"


@pytest.mark.parametrize("op", ["regex_extract", "regex_replace"])
def test_over_nested_invalid_patterns_fail_the_field(op):
    assert apply_transform("a", {"op": op, "pattern": "(" * 200 + "a" + ")" * 199}, None) is None


@pytest.mark.parametrize("op, method", [("regex_extract", "search"), ("regex_replace", "sub")])
def test_mapping_timeout_is_reported_even_when_fallback_succeeds(monkeypatch, op, method):
    from unittest.mock import Mock

    from app.extraction.mapping import apply_mapping
    from app.extraction.page import Page
    from app.extraction.transforms import REGEX_TIMEOUT_MESSAGE

    compiled = Mock()
    getattr(compiled, method).side_effect = TimeoutError
    monkeypatch.setattr("app.extraction.transforms._compile_transform_pattern", lambda _: compiled)
    mapping = {
        "template_id": "example",
        "fields": [{"name": "title", "type": "text", "sources": [
            {"kind": "css", "selector": "h1", "extract": "text",
             "transforms": [{"op": op, "pattern": "(Sample)"}]},
            {"kind": "css", "selector": "h2", "extract": "text"},
        ]}],
    }
    page = Page("<h1>Sample</h1><h2>Fallback</h2>", "https://example.test/product")
    result = apply_mapping(mapping, page)
    assert result.data["title"] == "Fallback"
    assert result.errors["title"] == [REGEX_TIMEOUT_MESSAGE]


def test_variant_regex_timeout_reports_the_affected_field(monkeypatch):
    from unittest.mock import Mock

    from app.extraction.variants import variant_rows

    compiled = Mock()
    compiled.search.side_effect = TimeoutError
    monkeypatch.setattr("app.extraction.transforms._compile_transform_pattern", lambda _: compiled)
    mapping = {"variants": {"fields": [{
        "name": "label", "path": "label", "type": "text",
        "transforms": [{"op": "regex_extract", "pattern": "(Sample)"}],
    }]}}
    timed_out = set()
    rows = variant_rows(mapping, {"label": "Fallback"}, [{"label": "Sample"}], None,
                        "https://example.test/product", timed_out_fields=timed_out)
    assert rows[0][0]["label"] == "Fallback"
    assert timed_out == {"label"}
