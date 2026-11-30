"""Cloud transfer previews, run on workers without importing Tkinter."""

import importlib
import logging
import os

from .team_sync import safe_profile_metadata

_LOGGER = logging.getLogger(__name__)


def get_merge_engine():
    """Resolve the optional experimental backend when a preview needs it."""
    from . import cloud_merge

    requested = os.environ.get("AUTUMN_CLOUD_MERGE_ENGINE", "python")
    if requested == "python":
        return cloud_merge
    if requested == "rust":
        try:
            native = importlib.import_module("cloud_merge_rs")
        except (ImportError, OSError):
            _LOGGER.warning("Experimental Rust cloud merge backend is unavailable. Using Python.")
            return cloud_merge
        if getattr(native, "MARKER_CODEC_VERSION", 0) == 2:
            return native
        _LOGGER.warning("Experimental Rust cloud merge backend needs an update. Using Python.")
        return cloud_merge
    _LOGGER.warning("Unknown cloud merge engine configuration. Using Python.")
    return cloud_merge


def preview_push(client, store, team_id, name, passphrase, baseline, document):
    expected_revision, base_document = baseline
    local = safe_profile_metadata(store) if name == "profiles" else document
    revision, remote = client.pull(team_id, name, passphrase)
    if expected_revision is not None and (
        revision < expected_revision
        or (revision == expected_revision and remote != base_document)
    ):
        return {"conflicts": ("remote-revision-regressed",)}
    merged, conflicts = get_merge_engine().merge_cloud_documents(name, base_document, local, remote)
    if conflicts:
        return {"conflicts": conflicts}
    return {
        "revision": revision,
        "remote": remote,
        "merged": merged,
        "local": local,
        "needs_review": remote is not None and remote != base_document,
    }


def preview_pull(client, store, team_id, name, passphrase, baseline):
    revision, document = client.pull(team_id, name, passphrase)
    state = {"revision": revision, "doc": document}
    if document is None:
        return state
    if name == "workflows":
        from .cloud_merge import _workflow

        state["doc"] = _workflow(document)
        return state
    if name != "profiles":
        raise ValueError("Unknown team document type")
    if baseline is not None and (
        revision < baseline[0]
        or (revision == baseline[0] and document != baseline[1])
    ):
        return {**state, "conflicts": ("remote-revision-regressed",)}
    local = safe_profile_metadata(store)
    merged, conflicts = get_merge_engine().prepare_cloud_profile_pull(
        local, document, baseline[1] if baseline else None)
    state["conflicts"] = conflicts
    if conflicts:
        return state
    before = {item["id"]: item for item in local["profiles"]}
    changes = [item for item in merged["profiles"] if before.get(item["id"]) != item]
    state["expected_local"] = local
    state["pending"] = {"format": merged["format"], "profiles": changes}
    return state
