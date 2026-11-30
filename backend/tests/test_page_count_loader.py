"""Every page rendered at publish time loads the site's one page-count loader.

frontend/public/seiche-web.js is the cookieless PostHog loader. The committed static
pages carry its tag (frontend/tests/seicheWeb.test.mjs); the pages the backend and the
question builder render at publish time carry it through family_shell.WEB, the
dispatch template's beacon block and the question templates. CI never sees most of
those pages, so the contract is held here.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from seiche import ampleness, dispatch_pages, family_shell, methodology, referee, skeptic, weekly_note

REPO = Path(__file__).resolve().parents[2]
TAG = '<script src="/seiche-web.js" defer></script>'


def _once_in_head(page: str, name: str) -> None:
    assert page.count(TAG) == 1, f"{name} loads the loader once"
    assert page.index(TAG) < page.index("</head>"), f"{name} loads it in the head"


def test_one_tag_everywhere():
    assert family_shell.WEB == TAG
    assert dispatch_pages._BEACON.endswith(TAG)
    builder = REPO / "scripts" / "build_question_pages.py"
    if not builder.is_file():
        pytest.skip("the scripts tree is not part of this install")
    spec = importlib.util.spec_from_file_location("build_question_pages", builder)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.SEICHE_WEB == TAG


def test_publish_time_pages_load_the_loader_in_their_head():
    pages = {
        "methodology.html": methodology.render_methodology_html(),
        "skeptic.html": skeptic.render_skeptic_html({}),
        "ampleness.html": ampleness.render_ampleness_html({}),
        "referee.html": referee.render_referee_html({}),
        "weekly note": weekly_note._shell(
            "Seiche weekly note", "https://seiche.info/weekly/", "A note.", {"@type": "WebPage"}, "<p>body</p>"
        ),
        "dispatch page": dispatch_pages._page(
            "A dispatch", "A dispatch page.", "/dispatches/example/", {"@type": "Article"}, "<p>body</p>"
        ),
    }
    for name, page in pages.items():
        _once_in_head(page, name)


def test_the_loader_file_is_served_from_the_site_root():
    loader = REPO / "frontend" / "public" / "seiche-web.js"
    if not loader.parent.is_dir():
        pytest.skip("the frontend tree is not part of this install")
    text = loader.read_text(encoding="utf-8")
    assert 'var API_HOST = "/e";' in text and 'cookieless_mode: "always"' in text
