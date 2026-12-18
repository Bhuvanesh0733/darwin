import importlib
import json
import os

import hypothesis
import hypothesis.strategies as st
import pytest
from hypothesis import given, settings


def get_target_module():
    target_module_path = os.getenv("DARWIN_TARGET_MODULE", "targets.tangled_json")
    allow_skip = os.getenv("DARWIN_ALLOW_SKIP", "0") == "1"
    try:
        return importlib.import_module(target_module_path)
    except ImportError:
        if allow_skip:
            pytest.skip(f"Could not import {target_module_path}")
        raise

# Deleted fixture

@hypothesis.seed(int(os.getenv("DARWIN_FUZZ_SEED", "42")))
@settings(max_examples=150, derandomize=False)
@given(st.recursive(
    st.none() | st.booleans() | st.floats(allow_nan=False, allow_infinity=False) | st.text() | st.integers(),
    lambda children: st.lists(children) | st.dictionaries(st.text(), children)
))
def test_differential_fuzz(data):
    target_module = get_target_module()
    serialized = json.dumps(data)
    target_result = target_module.loads(serialized)
    oracle_result = json.loads(serialized)
    assert target_result == oracle_result

@hypothesis.seed(int(os.getenv("DARWIN_FUZZ_SEED", "42")))
@settings(max_examples=150, derandomize=False)
@given(st.text())
def test_mutated_json_fuzz(s):
    target_module = get_target_module()
    # If json.loads fails, target must also fail.
    try:
        json.loads(s)
    except ValueError:
        with pytest.raises(ValueError):
            target_module.loads(s)
