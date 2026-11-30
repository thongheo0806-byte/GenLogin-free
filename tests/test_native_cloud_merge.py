"""Differential regressions for the optional compiled reconciliation backend."""
import os
import unittest
from copy import deepcopy
from dataclasses import asdict
from itertools import product

from autumn_genlogin import cloud_merge
from autumn_genlogin.graph import steps_to_graph
from autumn_genlogin.models import Profile


@unittest.skipUnless(os.environ.get("AUTUMN_CLOUD_MERGE_ENGINE") == "rust",
                     "requires the optional native package and explicit Rust selection")
class NativeCloudMergeTests(unittest.TestCase):
    def test_application_selects_native_entry_points(self):
        import cloud_merge_rs

        from autumn_genlogin import cloud_transfer

        self.assertIs(cloud_transfer.merge_cloud_documents, cloud_merge_rs.merge_cloud_documents)
        self.assertIs(cloud_transfer.prepare_cloud_profile_pull, cloud_merge_rs.prepare_cloud_profile_pull)

    def assert_equivalent(self, function, *arguments):
        import cloud_merge_rs

        def outcome(implementation):
            try:
                return ("ok", implementation(*deepcopy(arguments)))
            except (ValueError, TypeError, KeyError, AttributeError) as error:
                return (type(error), str(error))

        expected = outcome(getattr(cloud_merge, function))
        actual = outcome(getattr(cloud_merge_rs, function))
        self.assertEqual(actual, expected)

    def test_profile_merge_preserves_rows_and_conflicts(self):
        row = {key: value for key, value in asdict(Profile(
            id="00000000-0000-4000-8000-000000000001", name="Original")).items()
               if key in cloud_merge.PROFILE_FIELDS}
        document = {"format": cloud_merge.PROFILE_FORMAT, "profiles": [row]}
        empty = {"format": cloud_merge.PROFILE_FORMAT, "profiles": []}
        local = deepcopy(document)
        local["profiles"][0]["name"] = "Local"
        remote = deepcopy(document)
        remote["profiles"][0]["name"] = "Remote"
        disjoint = deepcopy(document)
        disjoint["profiles"][0]["tags"] = "Remote tags"
        variants = (document, empty, local, remote, disjoint)
        for base, ours, theirs in product((None, *variants), variants, variants):
            self.assert_equivalent("merge_cloud_documents", "profiles", base, ours, theirs)
            self.assert_equivalent("prepare_cloud_profile_pull", ours, theirs, base)

    def test_workflows_keep_python_numeric_equality_and_graph_support(self):
        variants = [
            {"format": cloud_merge.WORKFLOW_FORMAT, "workflow": workflow}
            for workflow in (
                [{"action": "wait", "seconds": 1}],
                [{"action": "wait", "seconds": 1.0}],
                [{"action": "click", "selector": "#fixture"}],
                steps_to_graph([{"action": "wait", "seconds": 1}]),
            )
        ]
        for base, local, remote in product((None, *variants), variants, (None, *variants)):
            self.assert_equivalent("merge_cloud_documents", "workflows", base, local, remote)

    def test_invalid_metadata_keeps_error_contract(self):
        for document in (None, {}, [], {"format": cloud_merge.PROFILE_FORMAT, "profiles": [{}]}):
            self.assert_equivalent("merge_cloud_documents", "profiles", None, document, None)
            self.assert_equivalent("prepare_cloud_profile_pull", document, document)
