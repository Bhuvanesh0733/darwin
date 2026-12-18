import importlib
import json
import math
import os

import pytest


def get_target_module():
    target_module_path = os.getenv("DARWIN_TARGET_MODULE", "targets.tangled_json")
    allow_skip = os.getenv("DARWIN_ALLOW_SKIP", "0") == "1"
    try:
        return importlib.import_module(target_module_path)
    except ImportError:
        if allow_skip:
            pytest.skip(f"Could not import {target_module_path}")
        raise

def compare_values(v1, v2):
    if type(v1) is not type(v2):
        return False
    if isinstance(v1, float):
        # Check sign of zero and exact value
        if math.copysign(1, v1) != math.copysign(1, v2):
            return False
        return v1 == v2
    if isinstance(v1, list):
        if len(v1) != len(v2):
            return False
        return all(compare_values(i1, i2) for i1, i2 in zip(v1, v2))
    if isinstance(v1, dict):
        if len(v1) != len(v2):
            return False
        for k in v1:
            if k not in v2 or not compare_values(v1[k], v2[k]):
                return False
        return True
    return v1 == v2

@pytest.fixture
def target_module():
    return get_target_module()

def test_valid_cases(target_module):
    from arena_fixtures.public_tests.cases import valid_cases
    loads = target_module.loads
    for i, case in enumerate(valid_cases):
        target_result = loads(case)
        oracle_result = json.loads(case)
        assert compare_values(target_result, oracle_result), f"Case {i} mismatch: {target_result} != {oracle_result}"

def test_invalid_cases(target_module):
    from arena_fixtures.public_tests.cases import invalid_cases
    loads = target_module.loads
    for i, case in enumerate(invalid_cases):
        with pytest.raises(ValueError):
            loads(case)
