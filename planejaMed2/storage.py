from django.contrib.staticfiles.storage import ManifestStaticFilesStorage


class StaticStorage(ManifestStaticFilesStorage):
    """Hashed static files (cache-busting) that tolerate vendored leftovers.

    - Only CSS url()/@import references are rewritten. The JS patterns would
      follow `//# sourceMappingURL=` comments, and bootstrap.min.js points at a
      .map file that isn't shipped, which makes collectstatic fail.
    - manifest_strict=False: a {% static %} path missing from the manifest falls
      back to its plain URL instead of raising a 500.
    """

    patterns = tuple(p for p in ManifestStaticFilesStorage.patterns if p[0] == "*.css")
    manifest_strict = False
