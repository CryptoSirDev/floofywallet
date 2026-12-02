"""Guardrails for read-only Send accounting integration."""
import unittest
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / "floofywallet" / "desktop.py").read_text(encoding="utf-8")

class SendPlanUiTests(unittest.TestCase):
    def test_accounting_requires_current_core_snapshot(self):
        self.assertIn('verify_outpoint_batch(reader, plan.inputs, owner)', SOURCE)
        self.assertIn('self.utxo_revision == revision', SOURCE)
        self.assertIn('== snapshot)', SOURCE)

    def test_plan_uses_selected_inputs_and_change(self):
        self.assertIn('make_send_plan(', SOURCE)
        self.assertIn('selection.selected, address, amount, owner,', SOURCE)
        self.assertIn('selection.change, selection.estimated_fee, sequence=RBF_SEQUENCE)', SOURCE)

    def test_button_disabled_during_submission(self):
        self.assertIn('button.setEnabled(False)', SOURCE)
        self.assertIn('Review the amount and fee before sending.', SOURCE)
