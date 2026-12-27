import ast

from src.edit_scope import edit_size
from src.stage5_validate import named_functions, top_level_functions


def test_stage5_target_function_edit_size():
    base = "def solve(x):\n    a = x\n    return a\n"
    fixed = "def solve(x):\n    a = x + 1\n    b = a * 2\n    return b\n"
    assert edit_size(base, fixed, "solve") == 3
    assert set(top_level_functions(base)) == {"solve"}


def test_stage5_class_method_name():
    base = "class Worker:\n    def run(self):\n        return 1\n"
    fixed = "class Worker:\n    def run(self):\n        return 2\n"
    assert set(named_functions(base)) == {"Worker.run"}
