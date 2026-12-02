- `list_releases(since=...)` and the tasks that read a month find the releases before December
  2018 that 0.2.0 missed. For any `since` after 1995-01-31 its walk of ESMIS's list ended at the
  list's fourth page at the latest, where a release of 1995 stands among those of 2018 to 2020:
  on the pages recorded on 2026-11-27 a walk from 2015-10-01 returned 97 of the 135 releases
  dated from then on, and 2016-05 was refused as a month without a release. A month found now
  whose XML has a layout that the reader does not know is refused after its download.
  (https://github.com/xippios/sdk-usda-esmis/issues/67,
  https://github.com/xippios/sdk-usda-wasde/issues/19)
