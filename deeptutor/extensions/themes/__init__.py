"""Runtime external theme packs.

A theme pack is a directory under ``<data>/user/settings/themes/<theme-id>``
holding ``theme.json`` plus a token file. The service validates every value
against a fixed token whitelist, regenerates CSS scoped to
``html[data-theme="<theme-id>"]`` and serves it through the API, so a pack can
be dropped in (or removed) while the container keeps running.
"""
