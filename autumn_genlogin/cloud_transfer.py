"""Cloud transfer previews, run on workers without importing Tkinter."""

import os

from .team_sync import safe_profile_metadata

_ENGINE = os.environ.get("AUTUMN_CLOUD_MERGE_ENGINE", "python")
if _ENGINE == "rust":
    from cloud_merge_rs import merge_cloud_documents, prepare_cloud_profile_pull
elif _ENGINE == "python":
    from .cloud_merge import merge_cloud_documents, prepare_cloud_profile_pull
else:
    raise ValueError("AUTUMN_CLOUD_MERGE_ENGINE must be python or rust")


def preview_push(client, store, team_id, name, passphrase, baseline, document):
    expected_revision, base_document = baseline
    local = safe_profile_metadata(store) if name == "profiles" else document
    revision, remote = client.pull(team_id, name, passphrase)
    if expected_revision is not None and (
        revision < expected_revision
        or (revision == expected_revision and remote != base_document)
    ):
        return {"conflicts": ("remote-revision-regressed",)}
    merged, conflicts = merge_cloud_documents(name, base_document, local, remote)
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
    if not document or name != "profiles":
        return state
    if baseline is not None and (
        revision < baseline[0]
        or (revision == baseline[0] and document != baseline[1])
    ):
        return {**state, "conflicts": ("remote-revision-regressed",)}
    local = safe_profile_metadata(store)
    merged, conflicts = prepare_cloud_profile_pull(
        local, document, baseline[1] if baseline else None)
    state["conflicts"] = conflicts
    if conflicts:
        return state
    before = {item["id"]: item for item in local["profiles"]}
    changes = [item for item in merged["profiles"] if before.get(item["id"]) != item]
    state["expected_local"] = local
    state["pending"] = {"format": merged["format"], "profiles": changes}
    return state
