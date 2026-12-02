import unittest
from decimal import Decimal
from types import SimpleNamespace
from floofywallet.send_plan import make_send_plan
from floofywallet.keys import address_from_private

class ImmutablePlanTests(unittest.TestCase):
    def setUp(self):
        self.address = address_from_private((1).to_bytes(32, 'big'))
        self.input = SimpleNamespace(txid='ab'*32, vout=0, amount=Decimal('2'))

    def plan(self):
        return make_send_plan([self.input], self.address, Decimal('1'),
                              self.address, Decimal('0.99'), Decimal('0.01'))

    def test_source_mutation_does_not_change_plan(self):
        plan = self.plan()
        self.input.amount = Decimal('200')
        self.input.txid = 'cd'*32
        self.assertEqual(plan.inputs[0].amount, Decimal('2'))
        self.assertEqual(plan.inputs[0].txid, 'ab'*32)

    def test_plan_input_cannot_be_mutated(self):
        from dataclasses import FrozenInstanceError
        with self.assertRaises(FrozenInstanceError):
            self.plan().inputs[0].amount = Decimal('100')

    def test_invalid_outpoint_rejected(self):
        self.input.vout = -1
        with self.assertRaises(ValueError): self.plan()

    def test_invalid_txid_rejected(self):
        self.input.txid = 'zz'*32
        with self.assertRaises(ValueError): self.plan()
