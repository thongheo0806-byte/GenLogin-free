"""Differential regressions for the optional compiled reconciliation backend."""
import json
import os
import random
import unittest
from copy import deepcopy
from dataclasses import asdict
from itertools import product
from pathlib import Path

from autumn_genlogin import cloud_merge
from autumn_genlogin.graph import steps_to_graph
from autumn_genlogin.models import Profile


@unittest.skipUnless(os.environ.get("AUTUMN_CLOUD_MERGE_ENGINE") == "rust",
                     "requires the optional native package and explicit Rust selection")
class NativeCloudMergeTests(unittest.TestCase):
    def test_application_selects_native_entry_points(self):
        import cloud_merge_rs

        from autumn_genlogin import cloud_transfer

        self.assertIs(cloud_transfer.get_merge_engine(), cloud_merge_rs)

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

    def test_marker_looking_text_survives_exported_native_results(self):
        import cloud_merge_rs

        row = {key: value for key, value in asdict(Profile(
            id="00000000-0000-4000-8000-000000000001", name='{"$int":"5"}',
            tags='{"$tuple":[1]}')).items() if key in cloud_merge.PROFILE_FIELDS}
        document = {"format": cloud_merge.PROFILE_FORMAT, "profiles": [row]}
        workflow = {"format": cloud_merge.WORKFLOW_FORMAT,
                    "workflow": [{"action": "fill", "selector": "#fixture",
                                  "text": '{"$bytes":[65]}'}]}
        for name, local in (("profiles", document), ("workflows", workflow)):
            merged, conflicts = cloud_merge_rs.merge_cloud_documents(name, None, local, None)
            self.assertEqual(merged, local)
            self.assertEqual(conflicts, ())
        pulled, conflicts = cloud_merge_rs.prepare_cloud_profile_pull(document, document)
        self.assertEqual(pulled, document)
        self.assertEqual(conflicts, ())

    def test_literal_marker_case_corpus_matches_python(self):
        path = Path(__file__).resolve().parents[1] / "experiments/cloud_merge_rs/marker-cases.jsonl"
        for number, line in enumerate(path.read_text().splitlines()):
            case = json.loads(line)
            with self.subTest(case=number):
                self.assert_equivalent(case["fn"], *case["args"])

    def test_seeded_marker_payloads_preserve_schema_errors(self):
        rng = random.Random(30611)
        row = {key: value for key, value in asdict(Profile(
            id="00000000-0000-4000-8000-000000000001", name="Fixture")).items()
               if key in cloud_merge.PROFILE_FIELDS}
        keys = ("$int", "$num", "$tuple", "$bytes", "$set", "$dict", "$undefined", "$float")
        atoms = ("1280", "abc", "zz", [65], [1], 1, None, {"$int": "5"})
        for _ in range(300):
            payload = deepcopy(rng.choice(atoms))
            for _ in range(rng.randrange(1, 5)):
                payload = {rng.choice(keys): payload}
            document = {"format": cloud_merge.PROFILE_FORMAT, "profiles": [deepcopy(row)]}
            document["profiles"][0][rng.choice(("name", "viewport_width", "browser"))] = payload
            self.assert_equivalent("merge_cloud_documents", "profiles", None, document, None)
            self.assert_equivalent("prepare_cloud_profile_pull", document, document)
