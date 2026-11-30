"""Cloud previews exercise merge safety without importing the desktop UI."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from autumn_genlogin import cloud_merge, cloud_transfer
from autumn_genlogin.cloud_transfer import preview_pull, preview_push
from autumn_genlogin.models import Profile
from autumn_genlogin.storage import Store
from autumn_genlogin.team_sync import safe_profile_metadata


class CloudTransferTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name))
        self.profile = self.store.save(Profile(name="Local"))
        self.local = safe_profile_metadata(self.store)
        self.client = Mock()

    def test_pull_identical_metadata_has_no_pending_rows(self):
        self.client.pull.return_value = (3, self.local)
        result = preview_pull(
            self.client, self.store, "team", "profiles", "passphrase", (3, self.local))
        self.assertFalse(result["conflicts"])
        self.assertEqual(result["pending"]["profiles"], [])
        self.assertEqual(result["expected_local"], self.local)
        self.client.push.assert_not_called()

    def test_push_and_pull_refuse_regressed_or_changed_revision(self):
        for remote in ((2, self.local), (3, {"format": self.local["format"], "profiles": []})):
            self.client.pull.return_value = remote
            baseline = (3, self.local)
            with self.subTest(remote_revision=remote[0]):
                pull = preview_pull(
                    self.client, self.store, "team", "profiles", "passphrase", baseline)
                push = preview_push(
                    self.client, self.store, "team", "profiles", "passphrase", baseline, None)
                self.assertEqual(pull["conflicts"], ("remote-revision-regressed",))
                self.assertEqual(push["conflicts"], ("remote-revision-regressed",))
                self.assertEqual(safe_profile_metadata(self.store), self.local)
                self.client.push.assert_not_called()

    def test_workflow_preview_keeps_document_and_revision(self):
        document = {"format": "AutumnGenLogin/workflow-1",
                    "workflow": [{"action": "wait", "seconds": 1}]}
        self.client.pull.return_value = (0, None)
        push = preview_push(
            self.client, self.store, "team", "workflows", "passphrase", (None, None), document)
        self.assertEqual(push["merged"], document)
        self.assertFalse(push["needs_review"])
        self.client.pull.return_value = (1, document)
        self.assertEqual(
            preview_pull(self.client, self.store, "team", "workflows", "passphrase", None),
            {"revision": 1, "doc": document})

    def test_unknown_pull_type_preserves_payload_without_merging(self):
        for document in (None, {}, [], {"format": "future-1", "value": {"$int": "5"}}):
            self.client.pull.return_value = (7, document)
            with self.subTest(document=document), patch.object(cloud_transfer, "get_merge_engine") as engine:
                result = preview_pull(
                    self.client, None, "team", "future-document", "passphrase", None)
                self.assertEqual(result["revision"], 7)
                self.assertIs(result["doc"], document)
                engine.assert_not_called()


class MergeEngineSelectionTests(unittest.TestCase):
    def setUp(self):
        cloud_transfer._load_merge_engine.cache_clear()
        self.addCleanup(cloud_transfer._load_merge_engine.cache_clear)

    def test_selection_uses_current_environment_lazily(self):
        native = Mock(MARKER_CODEC_VERSION=2)
        with patch.dict(os.environ, {"AUTUMN_CLOUD_MERGE_ENGINE": "python"}), \
                patch.object(cloud_transfer.importlib, "import_module", return_value=native) as load:
            self.assertIs(cloud_transfer.get_merge_engine(), cloud_merge)
            load.assert_not_called()
            with patch.dict(os.environ, {"AUTUMN_CLOUD_MERGE_ENGINE": "rust"}):
                self.assertIs(cloud_transfer.get_merge_engine(), native)
                self.assertIs(cloud_transfer.get_merge_engine(), native)
                load.assert_called_once_with("cloud_merge_rs")

    def test_invalid_configuration_and_unavailable_native_fall_back(self):
        for engine, failure in (("invalid", None), ("rust", ModuleNotFoundError("fixture")),
                                ("rust", OSError("fixture"))):
            cloud_transfer._load_merge_engine.cache_clear()
            with self.subTest(engine=engine, failure=failure), \
                    patch.dict(os.environ, {"AUTUMN_CLOUD_MERGE_ENGINE": engine}), \
                    patch.object(cloud_transfer.importlib, "import_module", side_effect=failure), \
                    self.assertLogs(cloud_transfer.__name__, level="WARNING"):
                self.assertIs(cloud_transfer.get_merge_engine(), cloud_merge)

    def test_workflow_pull_rejects_marker_objects_before_review(self):
        client = Mock()
        for bad in ({}, {"format": cloud_merge.WORKFLOW_FORMAT, "workflow": {"$tuple": []}},
                    {"format": cloud_merge.WORKFLOW_FORMAT,
                     "workflow": [{"action": "wait", "seconds": {"$int": "1"}}]}):
            client.pull.return_value = (1, bad)
            with self.subTest(document=bad), self.assertRaises(ValueError):
                preview_pull(client, None, "team", "workflows", "passphrase", None)

    def test_pre_fix_native_installation_falls_back_to_python(self):
        for native in (object(), Mock(MARKER_CODEC_VERSION=1)):
            cloud_transfer._load_merge_engine.cache_clear()
            with self.subTest(native=native), \
                    patch.dict(os.environ, {"AUTUMN_CLOUD_MERGE_ENGINE": "rust"}), \
                    patch.object(cloud_transfer.importlib, "import_module", return_value=native), \
                    self.assertLogs(cloud_transfer.__name__, level="WARNING"):
                self.assertIs(cloud_transfer.get_merge_engine(), cloud_merge)

    def test_repeated_fallback_warns_and_loads_once(self):
        with patch.dict(os.environ, {"AUTUMN_CLOUD_MERGE_ENGINE": "rust"}), \
                patch.object(cloud_transfer.importlib, "import_module", side_effect=ModuleNotFoundError) as load, \
                self.assertLogs(cloud_transfer.__name__, level="WARNING") as logs:
            self.assertIs(cloud_transfer.get_merge_engine(), cloud_merge)
            self.assertIs(cloud_transfer.get_merge_engine(), cloud_merge)
        load.assert_called_once_with("cloud_merge_rs")
        self.assertEqual(len(logs.output), 1)
