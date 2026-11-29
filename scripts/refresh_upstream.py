"""Refresh the upstream documentation snapshot in ``docs/upstream/`` (``/refresh-upstream``).

The World Agricultural Supply and Demand Estimates (WASDE) are documented on two sites:
ESMIS, the National Agricultural Library's catalog of USDA reports, which publishes the
release files, and the World Agricultural Outlook Board's (WAOB) pages on www.usda.gov,
which describe the report, its release dates, its changes and its historical data. The
script declares its snapshot, ``SNAPSHOT``, to core's frame, ``xippios.core.refresh``,
which fetches every page through core's client, checks the attribution, writes the files
and ``FETCHED.md`` and compares with ``--check`` (sdk-core ADR-0062; conventions §3). The
snapshot keeps:

- ``pages/publication-wasde.md``: the ESMIS publication page, converted to Markdown;
- ``pages/release-wasde.md``: the ESMIS page of the newest release, the first row of the
  publication page's release list, converted to Markdown;
- ``pages/wasde-report.md``, ``pages/about-wasde.md``, ``pages/wasde-faqs.md``,
  ``pages/historical-changes-revisions.md`` and ``pages/historical-wasde-report-data.md``:
  WAOB's WASDE page and the four pages its menu links, converted to Markdown;
- ``New_WASDE_Filename_Format.pdf``: WAOB's 2018 notice of the file names, byte for byte;

and records the XML schema that the July 2010 XML file names, which www.usda.gov answers
with its page-not-found page, in a row without a file. www.usda.gov answers 403 at its CDN
edge to a script for some of WAOB's pages. Each of them is declared twice (``Waob``): at
its www.usda.gov URL by its status, which the frame lists under Not fetched, and at the
same path on USDA's CDN origin, usda.azureedge.us, which serves the same Drupal site and
from which the file is kept. The frame takes one status a page, so a run stops when
www.usda.gov answers a page otherwise than it is declared, and the declaration then
follows the answer.

The frame builds its client from the slug, named ``xippios-usda-wasde/<version>``; the
snapshot sends no credential. The script's own code is its hooks: ``reduce`` converts each
HTML page with ``markdownify``, the converter that the dev group of ``pyproject.toml``
pins, and checks its one ``<h1>`` and, on a WAOB page, the exit notice of its settings;
``linked`` reads the newest release's page from the publication page; ``sections`` writes
the section on the documentation's public domain. A page that changed in a way the script
does not know stops the run before anything is written. No key is needed or read. Run from
the repository root::

    uv run scripts/refresh_upstream.py            # fetch, then write the snapshot
    uv run scripts/refresh_upstream.py --check    # fetch and compare; write nothing

A run sends 14 requests, the 13 declared pages and the newest release's page, and one more
for each redirect on a page's host that the frame follows, 6 on 2026-11-20, 20 in all then.
The frame asks a page once more at most, after a network error, a 5xx or a 429, so a run
sends at most 40 with those redirects, and it follows at most 10 redirects a request.
"""

import re
import textwrap
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from markdownify import ATX, BACKSLASH, MarkdownConverter
from xippios.core.refresh import (
    NotFetched,
    Page,
    Response,
    Row,
    Section,
    Snapshot,
    changed,
    decode,
    run,
)

ROOT = Path(__file__).resolve().parents[1]
NAME = "USDA WAOB World Agricultural Supply and Demand Estimates"
DOCS_URL = "https://esmis.nal.usda.gov/publication/world-agricultural-supply-and-demand-estimates"
"""Where the documentation lives: ``upstream_docs_url`` in ``.copier-answers.yml``."""
USDA = "https://www.usda.gov"
"""The canonical site of WAOB's pages; its CDN edge answers 403 to a script for some."""
ORIGIN = "https://usda.azureedge.us"
"""USDA's CDN origin: the Drupal site that www.usda.gov fronts, served without the edge."""
PUBLICATION_FILE = "pages/publication-wasde.md"
RELEASE_FILE = "pages/release-wasde.md"
TITLE = "World Agricultural Supply and Demand Estimates"
"""The ``<h1>`` of the ESMIS publication page and of the page of each of its releases."""
OBSERVED = "OBSERVED.md"
"""What upstream does but never documents, each note with its evidence: the one file under
``docs/upstream/`` written by hand (conventions §3), here the release files' layouts as
observed (sdk-core ADR-0020 decision 2). The frame lists it in a row of its own and neither
writes nor checks it."""
EXIT_NOTICE = (
    "Once you access another site through a link that we provide, you are subject to the "
    "copyright and licensing restrictions of the new site."
)
"""A sentence of the notice that the usda.gov pages' settings carry for a link off the site.

The section on the public domain quotes it; a run stops when a WAOB page kept as Markdown,
from either host, no longer carries it.
"""

_CONVERTED = "converted to Markdown; Bytes and sha256 are the HTML page's"
_DENIED = (
    "403 Access Denied at the CDN edge, so not read; the body carries a per-request "
    "reference; the file is kept from USDA's CDN origin"
)
_WASDE_REPORT = (
    "/about-usda/general-information/staff-offices/office-chief-economist/commodity-markets"
    "/wasde-report"
)


@dataclass(frozen=True)
class Waob:
    """A WAOB page on www.usda.gov, and whether its CDN edge refuses a script.

    Attributes:
        path: The page's path, the same on www.usda.gov and on USDA's CDN origin.
        file: Its path under ``docs/upstream/``: Markdown for a page, the original for a PDF.
        what: What it is, for the rows' notes (``WAOB's WASDE page``).
        title: The text of its one ``<h1>``, for a page converted to Markdown.
        more: Added to the note of the row that keeps the file.
        refused: Whether www.usda.gov answers it with 403, as it did on 2026-11-20 (the
            snapshot's ``FETCHED.md`` of that day); the file is then kept from the same path
            on USDA's CDN origin (https://github.com/xippios/sdk-usda-wasde/pull/2).
    """

    path: str
    file: str
    what: str
    title: str | None = None
    more: str = ""
    refused: bool = True

    @property
    def pages(self) -> tuple[Page, ...]:
        """Its pages: the page at www.usda.gov where it is served, else its 403 and the copy."""
        how = _CONVERTED if self.file.endswith(".md") else "verbatim, byte for byte"
        url = f"{USDA}{self.path}"
        if not self.refused:
            served = f"{how}; {self.what}, served by www.usda.gov itself, so no CDN-origin row"
            return (Page(url, self.file, note=f"{served}{self.more}"),)
        kept = f"{how}; {self.what}, from USDA's CDN origin, since www.usda.gov refuses it"
        return (
            Page(url, status=403, stable=False, note=f"{self.what}; {_DENIED}"),
            Page(f"{ORIGIN}{self.path}", self.file, note=f"{kept}{self.more}"),
        )


WAOB: tuple[Waob, ...] = (
    Waob("/oce/commodity/wasde", "pages/wasde-report.md", "WAOB's WASDE page", "WASDE Report"),
    Waob(
        f"{_WASDE_REPORT}/about-wasde",
        "pages/about-wasde.md",
        "About WASDE, from the WASDE page's menu",
        "About WASDE",
        refused=False,
    ),
    Waob("/node/33540", "pages/wasde-faqs.md", "WAOB's WASDE FAQ", "FAQs and Resources"),
    Waob(
        f"{_WASDE_REPORT}/historical-changes-revisions",
        "pages/historical-changes-revisions.md",
        "Historical Changes & Revisions, from the WASDE page's menu",
        "Historical Changes & Revisions",
        more="; the files it links are not fetched",
    ),
    Waob(
        "/node/42884",
        "pages/historical-wasde-report-data.md",
        "WAOB's historical data page",
        "Historical WASDE Report Data",
        more="; the address WAOB's pages link, /oce/commodity-markets/wasde/"
        "historical-wasde-report-data, led to the same page on USDA's CDN origin on "
        "2026-10-28; the data files it links are not fetched",
    ),
    Waob(
        "/sites/default/files/documents/New_WASDE_Filename_Format.pdf",
        "New_WASDE_Filename_Format.pdf",
        "WAOB's notice of the file names (2018)",
    ),
)
"""WAOB's pages, in the order of ``FETCHED.md``'s rows: www.usda.gov served About WASDE
itself on 2026-11-20 and refused the five others."""

PAGES: tuple[Page, ...] = (
    Page(
        DOCS_URL,
        PUBLICATION_FILE,
        note=f"{_CONVERTED}; the first page of the release list, which changes with "
        "every release; the next row is its first row's View link",
    ),
    *(page for waob in WAOB for page in waob.pages),
    Page(
        "http://www.usda.gov/oce/commodity/wasde/WASDE-Schema.xsd",
        status=404,
        stable=False,
        note="the XML schema the July 2010 XML file names in `xsi:schemaLocation`; "
        "www.usda.gov's page-not-found page, status only",
    ),
)
"""Every page the snapshot declares, in the order of ``FETCHED.md``'s rows; ``linked`` adds
the ESMIS page of the newest release right after the publication page, whose release list
names it on every run."""

TITLES: dict[str, str] = {
    PUBLICATION_FILE: TITLE,
    RELEASE_FILE: TITLE,
    **{waob.file: waob.title for waob in WAOB if waob.title},
}
"""The text of each converted page's one ``<h1>``, by its file: a run stops on another."""

_ESMIS = "https://esmis.nal.usda.gov"
_DOCUMENTS = f"{USDA}/sites/default/files/documents"
_ERS = "https://www.ers.usda.gov"
_CORNELL = "https://usda.library.cornell.edu/concern/publications"

RELEASE_FOLDER = f"{_ESMIS}/sites/default/release-files/"
"""ESMIS's folder of release files, a folder per release, which holds release files alone."""
FOLDERS = (RELEASE_FOLDER,)
"""The rows of ``NOT_FETCHED`` that are folders, each the row of the files under it, which
move with every release; every other row, a URL ending in ``/`` among them, is one page's."""

EARLIER_RELEASES = (
    "2026-10-09",
    "2026-09-11",
    "2026-08-12",
    "2026-07-10",
    "2026-06-11",
    "2026-05-12-0",
    "2026-04-09",
    "2026-03-10",
    "2026-02-10",
)
"""The rows of the publication page's release list after the first, each by its View link's
last path segment. The list shows the newest releases, so a capture after a release sets
these anew; ``tests/test_refresh_upstream.py`` names a linked page that is no row."""

REPORT_FILES = (("wasde1126", "November 2026"), ("wasde1026", "October 2026"))
"""The reports whose files the WASDE page links on www.usda.gov, by the files' stem: the
newest two, which a capture after a release sets anew."""

_MONTHS = tuple(f"{month:02}" for month in range(1, 13))
HISTORICAL_DATA: tuple[str, ...] = (
    *(
        f"2026-{month}.csv"
        for month in ("01", "02", "03", "04", "05-V2", "06-V2", "07", "08", "09", "10", "11")
    ),
    *(f"2025-{month}.csv" for month in _MONTHS if month != "10"),
    *(f"{year}-{month}.csv" for year in (2024, 2023, 2022, 2021) for month in _MONTHS),
    "2010-04-to-2015-12.zip",
    "2016-01-to-2020-12.zip",
)
"""The files the historical data page links, by their names after ``oce-wasde-report-data-``,
in the page's order: a CSV a month since 2021, none for 2025-10 and the reposted one
(``V2``) for May and June 2026, then two ZIPs of the months before. The page adds a CSV
after each release, which a capture then adds here."""

NOT_FETCHED: tuple[NotFetched, ...] = (
    NotFetched(
        f"{_ESMIS}/release-calendar",
        "ESMIS's release calendar, the release dates of every report ESMIS catalogs, WASDE's "
        "among them: a calendar, no API documentation; xippios-usda-esmis, whose tasks this "
        "package uses, keeps it as an excerpt",
    ),
    NotFetched(
        RELEASE_FOLDER,
        "the folder of the release files that the publication page's release list and the "
        "newest release's page link, a folder per release with its XML, XLS, TXT and PDF: "
        f"data, no documentation; `{OBSERVED}` notes their layouts as observed, and "
        "xippios-usda-esmis's `download_release_file` fetches one on a caller's request",
    ),
    *(
        NotFetched(
            f"{DOCS_URL}/{path}",
            "the page of an earlier release, which the publication page's release list links, "
            "its date and its files: a catalogue entry, no API documentation; the snapshot "
            "keeps the newest release's page",
        )
        for path in EARLIER_RELEASES
    ),
    *(
        NotFetched(
            f"{USDA}/oce/commodity/wasde/{stem}.{extension}",
            f"the {extension.upper()} of the {month} report, which the WASDE page links on "
            "www.usda.gov: data, no documentation; ESMIS's folder of release files holds a "
            "file of the same name",
        )
        for stem, month in REPORT_FILES
        for extension in ("pdf", "xml", "xls", "txt")
    ),
    NotFetched(
        f"{_ERS}/topics/farm-economy/commodity-outlook/wasde-projections-at-a-glance/",
        "ERS's WASDE Visualization, which the WASDE page links among its related content: "
        "charts of the projections, no API documentation",
    ),
    NotFetched(
        f"{USDA}/oce/commodity-markets/cotton-estimates",
        "WAOB's Upland and Extra Long Staple Cotton Estimates, which the WASDE page links "
        "among its related content: another report, no API documentation",
    ),
    NotFetched(
        f"{_ESMIS}/publication/weekly-weather-and-crop-bulletin",
        "ESMIS's page of the Weekly Weather and Crop Bulletin, which the WASDE page links "
        "among its related content: another report, no API documentation",
    ),
    NotFetched(
        "https://public.govdelivery.com/accounts/USDAOC/subscriber/topics",
        "the sign-up for WAOB's notifications, which the WASDE page links: a subscription "
        "form on a third party's site, no API documentation",
    ),
    NotFetched(
        f"{USDA}/secretarys-briefing",
        "the Secretary's briefings after each report, which the WASDE page links: no API "
        "documentation",
    ),
    *(
        NotFetched(
            url,
            f"{name}, which About WASDE lists among the secretarial directives: no API "
            "documentation",
        )
        for url, name in (
            (
                f"{_DOCUMENTS}/Secretary-Memo-1769-1972-03-07-ICEC-Creation.pdf",
                "ICEC Creation, the Secretary's memorandum of 1972-03-07",
            ),
            (
                f"{_DOCUMENTS}/Secretary-Memo-1920-1977-06-03-WAOB-Established.pdf",
                "WAOB Creation, the Secretary's memorandum of 1977-06-03",
            ),
            (f"{USDA}/directives/sm-1077-014", "ICEC Reaffirmation"),
        )
    ),
    NotFetched(
        "https://us02web.zoom.us/rec/share/4MXKn9OVlomI215KxKIR-zPfLs90fRRh3sxtuFyAvNRPJEJt_ZFJQ4_"
        "BbFFHh9Jr.i0gv825vjh0JDZnW",
        "the recording of WAOB's webinar on its forecasting methodology, which the FAQ "
        "links: a video on a third party's site, no API documentation",
    ),
    NotFetched(
        f"{_CORNELL}/3t945q76s?locale=en&page=62",
        "a page of the archive of WASDE reports since 1974 at Cornell's Mann Library, which "
        "the FAQ links for the reports before the consolidated data: a list of reports, no "
        "API documentation",
    ),
    *(
        NotFetched(
            url,
            f"{name}, which the FAQ lists among the reports that follow each WASDE: another "
            "report, no API documentation",
        )
        for url, name in (
            (f"{_ERS}/publications/pub-details/?pubid=108981", "ERS's Feed Outlook"),
            (f"{_ERS}/publications/pub-details/?pubid=108990", "ERS's Rice Outlook"),
            (f"{_ERS}/publications/pub-details/?pubid=108962", "ERS's Oil Crops Outlook"),
            (
                f"{_ERS}/topics/crops/cotton-and-wool/market-outlook/",
                "ERS's Cotton and Wool Outlook",
            ),
            (f"{_ERS}/publications/pub-details/?pubid=108973", "ERS's Wheat Outlook"),
            (
                f"{_ERS}/publications/pub-details/?pubid=109020",
                "ERS's Sugar and Sweeteners Outlook",
            ),
            (
                f"{_ERS}/publications/pub-details/?pubid=108793",
                "ERS's Livestock, Poultry and Dairy Outlook",
            ),
            (f"{_CORNELL}/5q47rn72z?locale=en", "FAS's World Agricultural Production"),
            (f"{_CORNELL}/tx31qh68h?locale=en", "FAS's Oilseeds: World Markets and Trade"),
            (
                "https://apps.fas.usda.gov/psdonline/circulars/grain.pdf",
                "FAS's Grain: World Markets and Trade",
            ),
            (
                "https://apps.fas.usda.gov/psdonline/circulars/cotton.pdf",
                "FAS's Cotton: World Markets and Trade",
            ),
        )
    ),
    *(
        NotFetched(
            url,
            f"{name}, which the FAQ lists among its data resources: another agency's data, no "
            "API documentation",
        )
        for url, name in (
            (
                "http://apps.fas.usda.gov/psdonline/psdHome.aspx",
                "FAS's Production, Supply and Distribution Database (PSD Online)",
            ),
            (
                "http://apps.fas.usda.gov/gats/default.aspx",
                "FAS's Global Agricultural Trade System (U.S. Exports and Imports)",
            ),
            ("http://apps.fas.usda.gov/esrquery/", "FAS's Export Sales Report"),
            (
                "http://gain.fas.usda.gov/Pages/Default.aspx",
                "FAS's Global Agricultural Information Network (Agricultural Attaché Reports)",
            ),
            ("https://quickstats.nass.usda.gov/", "NASS's Quick Stats"),
            (f"{_ERS}/data-products/feed-grains-database/", "ERS's Feed Grains Database"),
            (f"{_CORNELL}/tm70mv177", "the Crop Production Report at Cornell's Mann Library"),
            (
                f"{_ERS}/data-products/livestock-and-meat-domestic-data/",
                "ERS's Livestock and Meat Domestic Data",
            ),
            (
                f"{_ERS}/publications/?page=1&topicId=0&authorId=0&seriesCode=LDPM"
                "&sort=CopyrightDate&sortDir=desc",
                "ERS's list of the Livestock, Dairy, and Poultry Outlook, whose link runs the "
                "address of the report's archive at Cornell's Mann Library into its fragment",
            ),
            (f"{_ERS}/data-products/dairy-data/", "ERS's Dairy Data"),
            ("https://www.ams.usda.gov/market-news", "AMS's USDA Market News"),
        )
    ),
    *(
        NotFetched(
            url,
            f"{what}, which Historical Changes & Revisions links under {when}: printed pages of "
            "a past change, which the page describes in its text, no API documentation",
        )
        for url, what, when in (
            (
                f"{_DOCUMENTS}/wasde-636-mockup-tables.pdf",
                "the mock tables of the report with the revised wheat by-class table",
                "May 2023",
            ),
            (
                f"{_DOCUMENTS}/wasde-624-mockup-tables.pdf",
                "the mock tables of the report",
                "May 2022",
            ),
            (
                f"{_DOCUMENTS}/wasde-612-mockup-tables-V4.pdf",
                "the mock tables of the report",
                "May 2021",
            ),
            (
                f"{_DOCUMENTS}/WASDE052015_SamplePgs.pdf",
                "two sample pages of the report",
                "May 2015",
            ),
            (
                f"{USDA}/oce/commodity/wasde/revisions/May2013ExamplePages.pdf",
                "five sample pages of the report",
                "May 2013",
            ),
            (
                f"{_DOCUMENTS}/May%20WASDE%202012-Final.pdf",
                "the changes to the soybean and products and milk supply and use tables",
                "May 2012",
            ),
        )
    ),
    *(
        NotFetched(
            url,
            f"{what}, which Historical Changes & Revisions links under {when}: data, no "
            "documentation",
        )
        for url, what, when in (
            (
                f"{_DOCUMENTS}/october-2020-egg-su-table.xlsx",
                "the U.S. egg supply and use tables as adjusted",
                "October 2020",
            ),
            (
                f"{_DOCUMENTS}/China_Grain_Revisions_Nov_2018.xlsx",
                "China's grain revisions, the revised and previous data and their differences",
                "November 2018",
            ),
            (
                f"{_DOCUMENTS}/China_Oilseeds_and_Products_Revisions_Nov_2018.xlsx",
                "China's oilseed revisions, the revised and previous data and their differences",
                "November 2018",
            ),
            (
                f"{_DOCUMENTS}/Egg%20SU%20Table.xlsx",
                "the egg supply and use as adjusted",
                "May 2018",
            ),
            (f"{_DOCUMENTS}/Dairy%20S&Us.xlsx", "the dairy supply and use as adjusted", "May 2017"),
            (
                f"{_DOCUMENTS}/ChinaNov2015ConsumptionandStocksChanges.xlsx",
                "China's corn feeding and stocks as revised",
                "November 2015",
            ),
            (
                f"{_DOCUMENTS}/BrazilNov2015StockFeedChange.xlsx",
                "Brazil's corn feeding and stocks as revised",
                "November 2015",
            ),
            (f"{_DOCUMENTS}/Historical_Turkey.xls", "the historical turkey data, XLS", "May 2010"),
            (f"{_DOCUMENTS}/Historical_Turkey.pdf", "the historical turkey data, PDF", "May 2010"),
            (
                f"{_DOCUMENTS}/Historical%205-Area.xls",
                "the historical five-area steer prices, XLS",
                "May 2010",
            ),
            (
                f"{_DOCUMENTS}/Historical%205-Area.pdf",
                "the historical five-area steer prices, PDF",
                "May 2010",
            ),
            (f"{_DOCUMENTS}/Historical_Dairy.xls", "the historical dairy imports, XLS", "May 2010"),
            (f"{_DOCUMENTS}/Historical_Dairy.pdf", "the historical dairy imports, PDF", "May 2010"),
        )
    ),
    NotFetched(
        "https://www.eia.gov/pressroom/releases/press477.php",
        "the U.S. Energy Information Administration's release on its changed biofuels data, "
        "which Historical Changes & Revisions cites under May 2021: a third party's page, no "
        "API documentation",
    ),
    NotFetched(
        "https://www.eia.gov/biofuels/update/table2.pdf",
        "Table 2C of the U.S. Energy Information Administration's Monthly Biofuels Capacity "
        "and Feedstocks Update, which WASDE follows for soybean oil used for biofuel, as "
        "Historical Changes & Revisions says under May 2021: a third party's data, no "
        "documentation",
    ),
    NotFetched(
        "https://www.fsa.usda.gov/FSA/epasReports?area=home&subject=ecpa&topic=foa-rp",
        "the Farm Service Agency's reports, which publish the outstanding loans that the "
        "report dropped, as Historical Changes & Revisions says under May 2015: another "
        "agency's data, no API documentation",
    ),
    NotFetched(
        "https://eia.gov/biofuels/biodiesel/production/",
        "the U.S. Energy Information Administration's Monthly Biodiesel Production Report, "
        "which Historical Changes & Revisions cites under October 2012: a third party's data, "
        "no documentation",
    ),
    NotFetched(
        "https://apps.fas.usda.gov/psdonline/",
        "FAS's Production, Supply and Distribution data portal, which the historical data page "
        "names as the official series with every revision: another agency's data, no API "
        "documentation",
    ),
    *(
        NotFetched(
            f"{_DOCUMENTS}/oce-wasde-report-data-{name}",
            "a file of WASDE report data, which the historical data page links, a CSV a month "
            "or a ZIP of earlier months: data, no documentation",
        )
        for name in HISTORICAL_DATA
    ),
)
"""Every page the documentation links that the snapshot deliberately does not request, in
the order of the pages that link them; a row that ``FOLDERS`` names is the row of the files
under it. A space in an address is written ``%20``: a table cell's URL is no Markdown link,
and GitHub links it only up to a space."""


def _listed(files: Sequence[str]) -> str:
    """The files in code spans, joined as a sentence: ``a``, ``b`` and ``c``."""
    spans = [f"`{name}`" for name in files]
    return ", ".join(spans[:-1]) + f" and {spans[-1]}" if len(spans) > 1 else "".join(spans)


CAPTURE = "\n\n".join(
    (
        " ".join(
            (
                "The two ESMIS pages, the publication page of the World Agricultural Supply",
                "and Demand Estimates and the page of its newest release, are converted to",
                "Markdown, and so are five pages of the World Agricultural Outlook Board",
                "(WAOB): its WASDE page and the four pages that page's menu links, About WASDE,",
                "the FAQ, Historical Changes & Revisions and the historical data page. The",
                "newest release is the first row of the publication page's release list, read",
                "from its View link on every run; the run stops when that row is not the",
                "page's Latest Release. www.usda.gov answers 403 Access Denied at its CDN edge",
                "to an automated request for some of WAOB's pages: it serves the page kept as",
                _listed([waob.file for waob in WAOB if not waob.refused]),
                "itself and refuses those kept as",
                _listed([waob.file for waob in WAOB if waob.refused]) + ".",
                "A page it refuses is declared twice, at its www.usda.gov URL, which stands",
                f"under Not fetched by its status, and at the same path on {ORIGIN}, the CDN",
                "origin that www.usda.gov fronts, which serves the same Drupal site and from",
                "which the file is kept; the canonical URL is the www.usda.gov one, and each",
                "Markdown file kept from the CDN origin names both. A run stops when",
                "www.usda.gov answers one of WAOB's pages otherwise than so, and the",
                "declaration then follows its answer. The 2018 notice of the file names is",
                "kept byte for byte as a PDF; the script does not read its text, so a change",
                "to it shows in its sha256.",
            )
        ),
        " ".join(
            (
                "The Markdown is `markdownify`'s rendering of the page's `<main>` element, with",
                "headings in ATX style. Breadcrumbs, menus and the other navigation, forms (the",
                "release list's date filter), buttons, images and icons, share links and",
                "screen-reader-only text are dropped; a `<time>` keeps its `datetime` attribute",
                "in parentheses after its text, a link with a `type` attribute (an ESMIS",
                "release file's media type) keeps it in parentheses after the link, two links",
                "side by side get a space between them, a no-break space becomes a space, an",
                "emphasis holding only spaces becomes a space, and a line break that ends a",
                "paragraph is dropped; trailing spaces are removed. Links are kept as the page",
                "prints them: a link starting with `/` is relative to the site the page was",
                "served from, which for WAOB's pages is www.usda.gov as well. No table on these",
                "pages has merged cells or a nested table; the run stops on one, and on a page",
                "whose `<h1>` is not the one the script expects. The ESMIS pages change with",
                "every release.",
            )
        ),
        " ".join(
            (
                "No upstream page documents the layout of the XML, XLS or TXT files:",
                f"`{OBSERVED}` describes them as observed in release files, by hand, and says",
                "what it was written from; its row records no fetch.",
            )
        ),
    )
)
"""``FETCHED.md``'s "How this is captured": what is converted, cut or left out, and why."""

PUBLIC_DOMAIN = textwrap.fill(
    " ".join(
        (
            "The documentation and the release files are works of the United States Government",
            "(USDA: the World Agricultural Outlook Board, https://www.usda.gov, and the National",
            "Agricultural Library's ESMIS, https://esmis.nal.usda.gov), in the public domain in",
            "the United States under 17 U.S.C. \N{SECTION SIGN} 105. The WASDE FAQ, read for",
            "terms of use and a citation wording, states neither. The 2018 notice of the file",
            "names, a PDF whose text the script does not read, stated none either when this",
            "snapshot was set up (2026-10-28). The usda.gov pages carry in their settings the",
            "notice a browser shows when a reader follows a link off the site; it says that",
            "the linked site's copyright and licensing restrictions apply there",
            f'("{EXIT_NOTICE}") and states nothing about USDA\'s own pages; the script stops',
            "when a WAOB page it keeps no longer carries it.",
        )
    ),
    width=88,
    break_long_words=False,
    break_on_hyphens=False,
)
"""The section on the documentation's public domain, which ``sections`` writes."""

_VIEW = re.compile(
    r'<a href="(/publication/world-agricultural-supply-and-demand-estimates/'
    r'(\d{4}-\d{2}-\d{2})(?:-\d+)?)"[^>]*>View</a>'
)
_LATEST_BLOCK = "block-views-blockpublication-releases-latest-release-block"
_DATETIME = re.compile(r'<time datetime="(\d{4}-\d{2}-\d{2})T[^"]*"')
_DROP_TAGS = frozenset(
    {"nav", "form", "button", "img", "svg", "iframe", "script", "style", "noscript", "template"}
)
_DROP_CLASSES = frozenset({"usa-sr-only", "visually-hidden", "share"})
_WAOB_HOSTS = frozenset({urlsplit(USDA).netloc, urlsplit(ORIGIN).netloc})


def _served(response: Response) -> str:
    """The URL the body came from: the last redirect's target, or the URL asked for."""
    return response.redirects[-1][1] if response.redirects else response.url


def _dropped(tag: Any) -> bool:
    classes = tag.get("class") or []
    return tag.name in _DROP_TAGS or not _DROP_CLASSES.isdisjoint(classes)


class _Markdown(MarkdownConverter):
    """``markdownify``'s converter for one page: its ``<main>``, navigation dropped.

    ``convert_soup`` is ``markdownify``'s hook for a parsed document; this one picks the
    ``<main>`` element, checks it and prepares it as ``CAPTURE`` describes before the
    converter renders it.
    """

    def __init__(self, url: str, title: str) -> None:
        super().__init__(heading_style=ATX, bullets="-", newline_style=BACKSLASH)
        self.url = url
        self.title = title

    def convert_soup(self, soup: Any) -> str:
        """Render the page's one ``<main>``, prepared; stop on one the script does not know."""
        url = self.url
        mains = soup.find_all("main")
        if len(mains) != 1:
            raise changed(url, f"expected one <main>, found {len(mains)}")
        main = mains[0]
        for element in main.find_all(True):
            if not element.decomposed and _dropped(element):
                element.decompose()
        headings = [" ".join(h1.get_text().split()) for h1 in main.find_all("h1")]
        if headings != [self.title]:
            raise changed(url, f"the <h1> is {headings}, not [{self.title!r}]")
        for table in main.find_all("table"):
            cells = table.find_all(["td", "th"])
            if table.find_all("table") or any(c.get("rowspan") or c.get("colspan") for c in cells):
                raise changed(
                    url,
                    "a table with merged cells or a nested table, which this script does not "
                    "convert yet; extend it to keep such a table as HTML (conventions §3)",
                )
        for moment in main.find_all("time", datetime=True):
            moment.append(f" (`{moment['datetime']}`)")
        for link in main.find_all("a", type=True):
            link.insert_after(f" (`{link['type']}`)")
        for link in main.find_all("a"):
            if getattr(link.next_sibling, "name", None) == "a":
                link.insert_after(" ")
        for text in main.find_all(string=lambda value: "\N{NO-BREAK SPACE}" in value):
            text.replace_with(text.replace("\N{NO-BREAK SPACE}", " "))
        for emphasis in main.find_all(["strong", "b", "em", "i"]):
            if emphasis.get_text() and not emphasis.get_text().strip():
                emphasis.replace_with(" ")
        for brk in main.find_all("br"):
            if all(isinstance(after, str) and not after.strip() for after in brk.next_siblings):
                brk.decompose()
        return super().convert_soup(main)


def markdown(page: Page, response: Response) -> bytes:
    """The page as Markdown: a line naming where it came from, then its ``<main>``.

    A file kept from USDA's CDN origin names the www.usda.gov URL it is the copy of. A WAOB
    page, from either host, must still carry ``EXIT_NOTICE`` in its settings.
    """
    html = decode(response)
    if urlsplit(page.url).netloc in _WAOB_HOSTS and EXIT_NOTICE not in html:
        raise changed(page.url, "the settings no longer carry the exit notice EXIT_NOTICE quotes")
    title = TITLES.get(page.file or "")
    if title is None:
        raise SystemExit(f"{page.url}: TITLES declares no <h1> for {page.file}")
    body = _Markdown(page.url, title).convert(html)
    lines = [line.rstrip() for line in body.strip("\n").splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
    source = _served(response)
    if page.url.startswith(f"{ORIGIN}/"):
        canonical = f"{USDA}{page.url.removeprefix(ORIGIN)}"
        source += f", which USDA's CDN origin serves for {canonical}"
    header = f"Converted by `scripts/refresh_upstream.py` from {source}; see `../FETCHED.md`."
    return f"{header}\n\n{text}\n".encode()


def latest_release(response: Response) -> Page:
    """The ESMIS page of the newest release: the first row of the publication's release list.

    The row's View link gives the URL; the run stops unless its date is the date of the
    page's Latest Release.
    """
    text = decode(response)
    views = _VIEW.findall(text)
    if not views:
        raise changed(response.url, "the release list has no View link")
    path, date = views[0]
    block = text.find(_LATEST_BLOCK)
    latest = _DATETIME.search(text, block) if block >= 0 else None
    if latest is None or latest.group(1) != date:
        found = latest.group(1) if latest else None
        raise changed(
            response.url,
            f"the release list's first row ({date}) is not the Latest Release ({found}), so "
            "the newest release is unclear",
        )
    site = urlsplit(_served(response))
    return Page(
        f"{site.scheme}://{site.netloc}{path}",
        RELEASE_FILE,
        note=f"{_CONVERTED}; the page of the newest release, the first row of the "
        "publication page's release list, so the URL changes with every release",
    )


# --- the hooks -------------------------------------------------------------------------


def reduce(page: Page, response: Response) -> bytes:
    """The content of a page's file: Markdown for an HTML page, else the body as fetched.

    ``markdown`` stops the run with ``changed`` on a page it does not recognise, before
    anything is written.
    """
    if page.file and page.file.endswith(".md"):
        return markdown(page, response)
    return response.body


def linked(row: Row) -> Sequence[Page]:
    """The ESMIS page of the newest release, captured right after the publication page."""
    if row.page.url == DOCS_URL:
        return (latest_release(row.response),)
    return ()


def sections(rows: Sequence[Row]) -> Sequence[Section]:
    """The section on the documentation's public domain, the same in every run.

    It reads no row: the exit notice that it quotes is held on each WAOB page by ``reduce``.
    """
    return (Section("Public domain", PUBLIC_DOMAIN),)


# --- the declaration -------------------------------------------------------------------

SNAPSHOT = Snapshot(
    name=NAME,
    slug="usda-wasde",
    pages=PAGES,
    not_fetched=NOT_FETCHED,
    capture=CAPTURE,
    out=ROOT / "docs" / "upstream",
    reduce=reduce,
    linked=linked,
    sections=sections,
)
"""The snapshot: the publication page, the newest release's page that it names, WAOB's
pages, each that www.usda.gov refuses twice, and the schema's row without a file."""

if __name__ == "__main__":
    raise SystemExit(run(SNAPSHOT))
