"""Non-invasive extensions that plug into the runtime without touching core.

Each extension is its own package with a manifest under
``deeptutor/extensions/manifests``. The module catalog discovers those
manifests next to the built-in ones, so enabling or disabling an extension is
the same ``data/system/modules.json`` switch that ships for every other
module, and no extension needs an edit to ``deeptutor/modules/manifests``.
"""
