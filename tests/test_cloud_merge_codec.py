"""Marker collisions are tested without importing a compiled extension."""
import importlib.util
import json
import math
import random
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


class CloudMergeCodecTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        package = Path(__file__).resolve().parents[1] / "experiments/cloud_merge_rs/python/cloud_merge_rs"
        name = "_autumn_codec_test"
        spec = importlib.util.spec_from_file_location(
            name, package / "__init__.py", submodule_search_locations=[str(package)])
        cls.codec = importlib.util.module_from_spec(spec)
        native = types.ModuleType(name + "._native")
        native.merge_cloud_documents = None
        native.prepare_cloud_profile_pull = None
        with patch.dict(sys.modules, {name: cls.codec, name + "._native": native}):
            spec.loader.exec_module(cls.codec)

    def test_literal_marker_dictionaries_round_trip(self):
        for value in (
            {"name": {"$int": "5"}},
            {"tags": {"$tuple": [1]}},
            {"name": {"$bytes": [65]}},
            {"$num": "abc"},
            {"$int": "zz"},
            {"$dict": [["$tuple", [1]]]},
            {"$undefined": True},
            {"$float": "1.5"},
            {"$set": [1]},
            {"$int": "5", "ordinary": {"$num": "-0"}},
        ):
            with self.subTest(value=value):
                encoded = self.codec._enc(value)
                self.assertEqual(self.codec._dec(json.loads(json.dumps(encoded))), value)

    def test_seeded_nested_dictionaries_preserve_values_and_order(self):
        rng = random.Random(30611)
        keys = ("$int", "$num", "$tuple", "$bytes", "$set", "$dict",
                "$undefined", "$float", "$repr", "$custom", "name", "tags", "")
        atoms = (None, True, False, "", "abc", "zz", 5, 2**100, 1.5)

        def value(depth):
            if depth == 0:
                return rng.choice(atoms)
            choice = rng.randrange(3)
            if choice == 0:
                return {key: value(depth - 1) for key in rng.sample(keys, rng.randrange(4))}
            if choice == 1:
                return [value(depth - 1) for _ in range(rng.randrange(4))]
            return rng.choice(atoms)

        for _ in range(500):
            source = value(4)
            restored = self.codec._dec(json.loads(json.dumps(self.codec._enc(source))))
            self.assertEqual(restored, source)
            if isinstance(source, dict):
                self.assertEqual(list(restored), list(source))

    def test_real_special_values_still_decode(self):
        source = ({1, 2}, b"A", 2**100, {1: {"$int": "5"}})
        self.assertEqual(self.codec._dec(self.codec._enc(source)), source)
        for number in (float("inf"), float("-inf"), -0.0):
            restored = self.codec._dec(self.codec._enc(number))
            self.assertEqual(restored, number)
            self.assertEqual(math.copysign(1, restored), math.copysign(1, number))
        self.assertTrue(math.isnan(self.codec._dec(self.codec._enc(float("nan")))))

    def test_result_envelope_preserves_escaped_user_dictionaries(self):
        wire = {"$tuple": [
            {"$dict": [["$int", "zz"], ["nested", {"$dict": [["$bytes", [65]]]}]]},
            {"$tuple": []},
        ]}
        self.assertEqual(
            self.codec._dec(wire), ({"$int": "zz", "nested": {"$bytes": [65]}}, ()))
