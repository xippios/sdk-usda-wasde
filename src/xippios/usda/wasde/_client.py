"""The package's one configured ``AsyncClient`` and its error mapping (conventions §6).

No task sends through it: every request a task makes goes through ``xippios-usda-esmis``'s
tasks (sdk-core ADR-0021), whose client keeps ESMIS's pace and keeps its answers in core's
response cache for 300 seconds. It stays for the scripts that fetch a release's file
themselves, ``scripts/cut_sample.py``, which sends its one download through it by core's
``send_once``, and ``scripts/probe_releases.py``: a script imports nothing private of its
dependency, and core's recorder sends through the source's own client, so no script
builds one (https://github.com/xippios/sdk-usda-wasde/issues/29). It reaches ESMIS at
ESMIS's pace and keeps no cache, since ``send_once`` never reads one. ``SOURCE`` names this
package in every ``ResultMeta``, and ``ENV_VARS`` beside it the variables the package
reads, which a host reads from the package contract: none, as the API is keyless.
"""

import httpx
from xippios.core import AsyncClient, ClientConfig, EnvVar, RateLimit, XippiosError

from xippios.usda.wasde._version import __version__

SOURCE = "usda-wasde"
BASE_URL = "https://esmis.nal.usda.gov"
ENV_VARS: tuple[EnvVar, ...] = ()
"""The variables the package reads, for a host (conventions §7; sdk-core ADR-0026, amendment
2026-11-18, point c): none, as the API is keyless. An ``EnvVar`` names a variable and reads
none; a variable the source reads beside these joins the list."""
# A self-imposed pace: upstream documents no per-second or per-minute limit (sdk-core ADR-0033
# decision 1).
RATE_LIMIT = RateLimit(per_minute=30, burst=1)


def classify(response: httpx.Response) -> XippiosError | None:
    """Upstream's documented error shapes as taxonomy errors, else ``None`` (conventions §6).

    The ``ClientConfig.classify`` hook: it sees every response before core's status mapping.
    """
    return None


config = ClientConfig(
    source=SOURCE,
    version=__version__,
    base_url=BASE_URL,
    rate_limit=RATE_LIMIT,
    classify=classify,
)

# A source with a documented hourly or daily quota installs a QuotaPolicy of its own on
# config (conventions §6, sdk-core ADR-0037); core's README shows how.

client = AsyncClient(config)

__all__ = [
    "BASE_URL",
    "ENV_VARS",
    "RATE_LIMIT",
    "SOURCE",
    "classify",
    "client",
    "config",
]
