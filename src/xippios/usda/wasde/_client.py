"""The names the package contract reads, ``SOURCE`` and ``ENV_VARS``, and no client.

Every request this package makes goes to ESMIS's host, which its dependency
xippios-usda-esmis paces, so it sends through xippios-usda-esmis's tasks alone, the tasks of
this package and its scripts alike, and esmis's limiter alone paces that host (conventions §2
and §6; sdk-core ADR-0021, decision 1; sdk-core ADR-0033, decision 1). This module therefore
configures no ``AsyncClient``, no pace and no error mapping. The snapshot's two pages of
ESMIS's host go through the client that core's refresh frame builds
(``scripts/refresh_upstream.py``; conventions §3). A new recording of an ESMIS exchange waits
for a public route through xippios-usda-esmis, since no task of esmis returns the exchange;
the fixtures recorded before stay as recorded.

``SOURCE`` names this package in every ``ResultMeta``, and ``ENV_VARS`` beside it the
variables the package reads, which a host reads from the package contract: none, as the API
is keyless (conventions §8).
"""

from xippios.core import EnvVar

SOURCE = "usda-wasde"
ENV_VARS: tuple[EnvVar, ...] = ()
"""The variables the package reads, for a host (conventions §7; sdk-core ADR-0026, amendment
2026-11-18, point c): none, as the API is keyless. An ``EnvVar`` names a variable and reads
none; a variable the source reads beside these joins the list."""

__all__ = [
    "ENV_VARS",
    "SOURCE",
]
