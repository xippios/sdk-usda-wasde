"""The capture script's declaration and its hooks on core's frame, offline: nothing is fetched.

``scripts/refresh_upstream.py`` declares its snapshot, ``SNAPSHOT``, to ``xippios.core.refresh``,
whose fetch, attribution check, ``FETCHED.md`` with its row of ``OBSERVED.md`` and its table
``Not fetched``, write and ``--check`` core's tests hold (sdk-core ADR-0062), as core's family
check holds the notes of ``OBSERVED.md``. What stays here is the script's own: its pages, each
WAOB page that www.usda.gov refuses declared twice, the page of the newest release that the
publication page names, its hooks, which convert a page to Markdown and check its ``<h1>`` and
the exit notice, and the rows of ``Not fetched`` that it declares, each a page that a page of
the snapshot links. A hook is handed an answer built from a literal of the page's shape, never
one fetched.
"""

import importlib.util
import json
import re
from pathlib import Path
from types import ModuleType
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

import pytest
from xippios.core.refresh import Page, Response, Row

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "refresh_upstream.py"
UPSTREAM = ROOT / "docs" / "upstream"
FILES = "## Files and pages"
LEFT_OUT = "## Not fetched"
KINDS = ("no API documentation", "no documentation", "cited, not snapshotted", "a feed")
"""The reasons a page is not requested, as the template's ``NotFetched`` names them."""
LINK = re.compile(r"\]\(([^)]*)\)")
SOURCE = re.compile(r"^Converted by `scripts/refresh_upstream\.py` from (\S+?)[,;] ")
NOTED_URL = re.compile(r"https?://[^\s;,]+")
NOTED_PATH = re.compile(r"(?<=\s)/[\w./-]+")
CALENDAR = "https://esmis.nal.usda.gov/release-calendar"
"""The one row that no page of the snapshot links: ESMIS's release calendar, which the
snapshot names for WASDE's release dates."""
NEWEST = "2026-11-10"
"""The newest release on 2026-11-20, whose page ``pages/release-wasde.md`` keeps."""


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("refresh_upstream", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


script = load_script()


def answer(url: str, body: bytes, *, redirects: tuple[tuple[int, str], ...] = ()) -> Response:
    """The answer at ``url``, as the frame hands it to a hook.

    The body is an input of the test, not an answer from ESMIS or www.usda.gov: a literal of
    the page's shape, cut to what the hook reads.
    """
    return Response(
        url=url,
        status=200,
        body=body,
        content_type="text/html; charset=UTF-8",
        etag=None,
        last_modified=None,
        redirects=redirects,
    )


def waob_page(title: str, *, notice: bool = True) -> bytes:
    """A WAOB page in the shape of the Drupal site, its settings carrying the exit notice.

    An input of the test, not an answer from www.usda.gov: the settings, a menu, which the
    conversion drops, and a ``<main>`` with its ``<h1>``, a paragraph with a no-break space
    and a link relative to the site, and an image.
    """
    settings = json.dumps({"exitNotice": script.EXIT_NOTICE if notice else "another notice"})
    return (
        "<html><head><script type='application/json' data-drupal-selector="
        f"'drupal-settings-json'>{settings}</script></head><body>"
        "<nav><a href='/'>Home</a></nav><main>"
        f"<h1>{title}</h1><p>WASDE&nbsp;is <a href='/node/42884'>monthly</a>.<br></p>"
        "<img src='/logo.png' alt='USDA'></main></body></html>"
    ).encode()


def publication_page(first: str = NEWEST, latest: str = NEWEST) -> bytes:
    """The ESMIS publication page, cut to its Latest Release and its release list's View links.

    An input of the test, not an answer from ESMIS: the block of the Latest Release dated
    ``latest``, then the list whose first row is ``first`` and whose second is 2026-10-09.
    """
    path = "/publication/world-agricultural-supply-and-demand-estimates"
    return (
        f"<html><body><main><h1>{script.TITLE}</h1>"
        "<div id='block-views-blockpublication-releases-latest-release-block'>"
        f'<time datetime="{latest}T12:00:00Z">{latest}</time></div><table>'
        f'<tr><td><a href="{path}/{first}">View</a></td></tr>'
        f'<tr><td><a href="{path}/2026-10-09">View</a></td></tr>'
        "</table></main></body></html>"
    ).encode()


def declared(file: str) -> Page:
    """The page that ``SNAPSHOT`` declares to keep ``file``."""
    (found,) = [page for page in script.SNAPSHOT.pages if page.file == file]
    page: Page = found
    return page


def first_line(file: str) -> str:
    """The first line of the committed ``file`` under ``docs/upstream/``, which names its URL."""
    return (UPSTREAM / file).read_text(encoding="utf-8").splitlines()[0]


# --- the declaration -------------------------------------------------------------------


def test_the_snapshot_declares_its_pages_and_hooks() -> None:
    """The publication page first, whose newest release ``linked`` adds, WAOB's pages, each
    that www.usda.gov refuses at its URL by its status and at USDA's CDN origin with its file,
    then the schema's row without a file: 13 pages, 14 requests with the newest release's.
    The frame builds the client from the slug, since the snapshot sends no credential."""
    snapshot = script.SNAPSHOT
    usda, origin = script.USDA, script.ORIGIN
    report = "/about-usda/general-information/staff-offices/office-chief-economist"
    report += "/commodity-markets/wasde-report"
    pdf = "/sites/default/files/documents/New_WASDE_Filename_Format.pdf"
    assert [(page.url, page.file, page.status) for page in snapshot.pages] == [
        (script.DOCS_URL, "pages/publication-wasde.md", 200),
        (f"{usda}/oce/commodity/wasde", None, 403),
        (f"{origin}/oce/commodity/wasde", "pages/wasde-report.md", 200),
        (f"{usda}{report}/about-wasde", "pages/about-wasde.md", 200),
        (f"{usda}/node/33540", None, 403),
        (f"{origin}/node/33540", "pages/wasde-faqs.md", 200),
        (f"{usda}{report}/historical-changes-revisions", None, 403),
        (
            f"{origin}{report}/historical-changes-revisions",
            "pages/historical-changes-revisions.md",
            200,
        ),
        (f"{usda}/node/42884", None, 403),
        (f"{origin}/node/42884", "pages/historical-wasde-report-data.md", 200),
        (f"{usda}{pdf}", None, 403),
        (f"{origin}{pdf}", "New_WASDE_Filename_Format.pdf", 200),
        ("http://www.usda.gov/oce/commodity/wasde/WASDE-Schema.xsd", None, 404),
    ]
    assert (snapshot.name, snapshot.slug, snapshot.out) == (script.NAME, "usda-wasde", UPSTREAM)
    hooks = (snapshot.reduce, snapshot.linked, snapshot.sections)
    assert hooks == (script.reduce, script.linked, script.sections)
    assert snapshot.not_fetched == script.NOT_FETCHED
    assert snapshot.client is None
    assert (snapshot.attribution, snapshot.vocabulary, snapshot.variables) == ((), (), ())


def test_each_page_that_www_usda_gov_refuses_is_declared_twice() -> None:
    """A refused page stands at its www.usda.gov URL by its 403 alone, with no file, and the
    page after it keeps the file from the same path on USDA's CDN origin; a page that
    www.usda.gov serves has its one row there (sdk-core ADR-0062, ``Page.origin`` gone)."""
    pages = list(script.SNAPSHOT.pages)
    for waob in script.WAOB:
        url = f"{script.USDA}{waob.path}"
        (at,) = [index for index, page in enumerate(pages) if page.url == url]
        if not waob.refused:
            assert (pages[at].file, pages[at].status) == (waob.file, 200), waob.path
            assert f"{script.ORIGIN}{waob.path}" not in {page.url for page in pages}
            continue
        refused, kept = pages[at], pages[at + 1]
        assert (refused.file, refused.status, refused.stable) == (None, 403, False), waob.path
        assert (kept.url, kept.file, kept.status) == (
            f"{script.ORIGIN}{waob.path}",
            waob.file,
            200,
        )
    assert [waob.file for waob in script.WAOB if not waob.refused] == ["pages/about-wasde.md"]


# --- linked: the newest release ---------------------------------------------------------


def test_the_publication_page_links_the_newest_release() -> None:
    """The first row's View link, the Latest Release, is the page the committed file keeps."""
    page = declared("pages/publication-wasde.md")
    (release,) = script.linked(Row(page, answer(page.url, publication_page()), None))
    assert (release.url, release.file) == (f"{script.DOCS_URL}/{NEWEST}", "pages/release-wasde.md")
    committed = first_line("pages/release-wasde.md")
    assert committed.endswith(f" from {release.url}; see `../FETCHED.md`.")
    assert script.linked(Row(declared("pages/wasde-faqs.md"), answer(page.url, b""), None)) == ()


def test_a_first_row_that_is_not_the_latest_release_stops_the_run() -> None:
    page = declared("pages/publication-wasde.md")
    body = publication_page(first="2026-10-09")
    with pytest.raises(SystemExit, match=re.escape("(2026-10-09) is not the Latest Release")):
        script.linked(Row(page, answer(page.url, body), None))


# --- reduce: the Markdown -----------------------------------------------------------------


def test_a_page_kept_from_the_cdn_origin_names_both_urls() -> None:
    """The file's first line names the URL it was served from and the www.usda.gov URL it is
    the copy of, as the committed file does; the menu and the image leave."""
    page = declared("pages/wasde-faqs.md")
    moved = ((301, f"{script.ORIGIN}/oce/commodity-markets/wasde/faqs"),)
    served = answer(page.url, waob_page("FAQs and Resources"), redirects=moved)
    header, text = script.reduce(page, served).decode().split("\n\n", 1)
    assert header == first_line("pages/wasde-faqs.md")
    assert text == "# FAQs and Resources\n\nWASDE is [monthly](/node/42884).\n"


def test_a_page_that_www_usda_gov_serves_names_its_one_url() -> None:
    page = declared("pages/about-wasde.md")
    content = script.reduce(page, answer(page.url, waob_page("About WASDE")))
    assert content.decode().splitlines()[0] == first_line("pages/about-wasde.md")


def test_a_page_with_another_h1_stops_the_run() -> None:
    page = declared("pages/wasde-faqs.md")
    with pytest.raises(SystemExit, match=re.escape("changed: the <h1> is ['FAQs']")):
        script.reduce(page, answer(page.url, waob_page("FAQs")))


def test_a_waob_page_without_the_exit_notice_stops_the_run() -> None:
    page = declared("pages/wasde-report.md")
    with pytest.raises(SystemExit, match="no longer carry the exit notice"):
        script.reduce(page, answer(page.url, waob_page("WASDE Report", notice=False)))


def test_an_esmis_page_needs_no_exit_notice() -> None:
    page = declared("pages/publication-wasde.md")
    content = script.reduce(page, answer(page.url, publication_page()))
    assert content.decode().splitlines()[0] == first_line("pages/publication-wasde.md")


def test_the_notice_of_the_file_names_is_kept_byte_for_byte() -> None:
    page = declared("New_WASDE_Filename_Format.pdf")
    body = (UPSTREAM / "New_WASDE_Filename_Format.pdf").read_bytes()
    assert script.reduce(page, answer(page.url, body)) == body


def test_the_public_domain_section_quotes_the_exit_notice() -> None:
    (section,) = script.sections([])
    assert section.heading == "Public domain"
    text = " ".join(section.text.split())
    assert "17 U.S.C. § 105" in text
    assert script.EXIT_NOTICE in text


# --- Not fetched ------------------------------------------------------------------------


def test_every_row_of_not_fetched_gives_its_reason() -> None:
    urls = [page.url for page in script.NOT_FETCHED]
    assert len(urls) == len(set(urls))
    for page in script.NOT_FETCHED:
        assert any(kind in page.reason for kind in KINDS), page.url


def page_of(url: str) -> str:
    """The page a URL names: its fragment, which is never sent, and a trailing slash dropped,
    an escape such as ``%20`` read as its character, and USDA's CDN origin named as
    www.usda.gov, whose site it serves at the same paths."""
    url = unquote(urldefrag(url).url).rstrip("/")
    origin: str = script.ORIGIN
    usda: str = script.USDA
    return usda + url.removeprefix(origin) if url.startswith(f"{origin}/") else url


def test_no_url_of_not_fetched_holds_a_space() -> None:
    """A table cell's URL is no Markdown link, and GitHub links it only up to a space, so a
    space in a page's address is written ``%20``, which ``page_of`` reads back."""
    assert [page.url for page in script.NOT_FETCHED if " " in page.url] == []
    documents = f"{script.USDA}/sites/default/files/documents"
    assert page_of(f"{documents}/Egg%20SU%20Table.xlsx") == f"{documents}/Egg SU Table.xlsx"


def linked() -> set[str]:
    """Every page that a Markdown page of the snapshot links.

    A link starting with ``/`` is read against the site the page was served from, which its
    first line names; a ``mailto:`` link names no page.
    """
    pages: set[str] = set()
    for path in sorted((UPSTREAM / "pages").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        source = SOURCE.match(text)
        assert source, path.name
        for link in LINK.findall(text):
            url = urljoin(source.group(1), link)
            if urlsplit(url).scheme in ("http", "https"):
                pages.add(page_of(url))
    return pages


def recorded() -> set[str]:
    """Every page the snapshot records: each page it declares, and in the committed table of
    files each row's URL, each redirect's target in its note and each address the note gives
    for the same page, such as the address WAOB's pages link for the historical data page.

    A row of the frame's form ends in a comment for the secret scan after its last cell.
    """
    text = (UPSTREAM / "FETCHED.md").read_text(encoding="utf-8")
    table = text.split(FILES)[1].split(LEFT_OUT)[0]
    pages = {page_of(page.url) for page in script.SNAPSHOT.pages}
    for line in table.splitlines():
        row = re.sub(r"\s*<!--.*-->$", "", line.strip())
        cells = [cell.strip() for cell in row.strip("|").split(" | ")]
        if len(cells) != 9 or cells[1] in ("URL", "---", "-"):
            continue
        url, note = cells[1], cells[8]
        pages.add(page_of(url))
        pages |= {page_of(found) for found in NOTED_URL.findall(note)}
        pages |= {page_of(urljoin(url, found)) for found in NOTED_PATH.findall(note)}
    return pages


def test_every_page_the_snapshot_links_is_fetched_or_not_fetched() -> None:
    """Each page that a page of the snapshot links is recorded or has a row of ``Not
    fetched``, never both. A folder that ``FOLDERS`` names is the row of the files under it;
    every other row is its own page's alone (conventions §3)."""
    left_out = {page_of(page.url) for page in script.NOT_FETCHED}
    folders: tuple[str, ...] = script.FOLDERS
    assert folders
    assert set(folders) <= {page.url for page in script.NOT_FETCHED}
    fetched = recorded()
    found = linked()
    assert len(found) >= 150
    assert sorted(left_out & fetched) == []
    unlisted = found - fetched - left_out
    assert sorted(url for url in unlisted if not url.startswith(folders)) == []


def still_linked(url: str, found: set[str]) -> bool:
    """Whether a row's page is linked: a folder's by a linked file under it."""
    if url in script.FOLDERS:
        return any(page.startswith(url) for page in found)
    return page_of(url) in found


def test_every_row_of_not_fetched_is_a_page_the_snapshot_links() -> None:
    """A row whose page no page of the snapshot links any more is stale, as after a release
    that drops the oldest of the release list: every row's page is linked, but the release
    calendar's (conventions §3)."""
    found = linked()
    urls = [page.url for page in script.NOT_FETCHED]
    assert CALENDAR in urls
    stale = [url for url in urls if url != CALENDAR and not still_linked(url, found)]
    assert stale == []
