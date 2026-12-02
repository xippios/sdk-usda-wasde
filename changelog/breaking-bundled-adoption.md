- This release bundles the adoption of `xippios-core` 0.5.0 and `xippios-usda-esmis` 0.4.0 with
  the package's own changes that this section lists, and accepts the window that this left.
  From 2026-11-28, when `xippios-usda-esmis` 0.4.0 reached PyPI, until this release, the latest
  release of that package and the latest of this one did not install together, since 0.2.0
  requires `xippios-core~=0.4.0` and `xippios-usda-esmis~=0.3.0`, and `xippios-usda-esmis` 0.4.0
  requires `xippios-core~=0.5.0`. (sdk-core ADR-0039,
  https://github.com/xippios/sdk-usda-wasde/issues/56)
