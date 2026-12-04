"""The names the package contract reads, ``SOURCE`` and ``ENV_VARS``, and no client.

The tasks of this package and the two scripts that read a release,
``scripts/cut_sample.py`` and ``scripts/probe_releases.py``, send to ESMIS's host, which the
dependency xippios-usda-esmis paces, through xippios-usda-esmis's tasks alone, so that esmis's
limiter alone paces that host (conventions §2 and §6; sdk-core ADR-0021, decision 1; sdk-core
ADR-0033, decision 1). This module therefore configures no ``AsyncClient``, no pace and no
error mapping. The snapshot's two pages of ESMIS's host go through the client that core's
refresh frame builds (``scripts/refresh_upstream.py``; conventions §3). The two scripts record
no exchange, since no task of esmis returns one, and the fixtures recorded before stand as
recorded.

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
