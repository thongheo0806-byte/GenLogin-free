"""Cloud previews exercise merge safety without importing the desktop UI."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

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
