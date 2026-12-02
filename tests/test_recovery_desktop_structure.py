import ast
import unittest
from pathlib import Path

class RecoveryDesktopStructureTests(unittest.TestCase):
    def test_single_recovery_handler_and_fee_policy(self):
        source = (Path(__file__).resolve().parents[1] / 'floofywallet' / 'desktop.py').read_text(encoding='utf-8')
        tree = ast.parse(source)
        handlers = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in ('recovery_options', 'recover_history_transaction')]
        self.assertEqual([n.name for n in handlers], ['recovery_options'])
        calls = [n for n in ast.walk(handlers[0]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'submit_replacement']
        self.assertEqual(len(calls), 1)
        cap = next(k.value for k in calls[0].keywords if k.arg == 'max_fee')
        self.assertEqual(cap.args[0].value, '.1')
        self.assertEqual(source.count('QPushButton("Recovery options")'), 1)
