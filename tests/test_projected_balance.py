import unittest
from decimal import Decimal as D
from types import SimpleNamespace as S
from floofywallet.projected_balance import outgoing_projection


def tx(key, amount, height=0, state='Pending'):
    return S(txid=key, amount=D(amount), block_height=height, state=state)


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.history = [tx('a','20',1), tx('b','-2.00454',2)]
        self.summary = S(balance=D('17.99546'), txcount=2)
        self.send = tx('c','-2.00227')
    def test_pending(self):
        self.assertEqual(outgoing_projection(self.summary,self.history,[self.send]),(D('2.00227'),D('15.99319')))
    def test_duplicate(self):
        self.assertEqual(outgoing_projection(self.summary,self.history+[self.send],[self.send]),(D('2.00227'),D('15.99319')))
    def test_confirmed(self):
        self.assertIsNone(outgoing_projection(S(balance=D('15.99319'),txcount=3),self.history+[tx('C','-2.00227',3)],[self.send]))
    def test_multiple(self):
        self.assertEqual(outgoing_projection(self.summary,self.history,[self.send,tx('d','-1.00227')]),(D('3.00454'),D('14.99092')))
    def test_incoming_ignored(self):
        self.assertIsNone(outgoing_projection(self.summary,self.history+[tx('d','10')],[]))
    def test_rejected_ignored(self):
        self.assertIsNone(outgoing_projection(self.summary,self.history,[tx('c','-2',state='Rejected')]))
    def test_uncertain(self):
        self.assertEqual(outgoing_projection(self.summary,self.history,[tx('c','-2',state='Awaiting verification')]),(None,None))
    def test_stale_balance(self):
        self.assertEqual(outgoing_projection(S(balance=D('15.99319'),txcount=2),self.history,[self.send]),(D('2.00227'),None))
    def test_incomplete(self):
        self.assertEqual(outgoing_projection(self.summary,self.history[:1],[self.send]),(D('2.00227'),None))
    def test_core_confirmed_explorer_lag(self):
        self.assertEqual(outgoing_projection(self.summary,self.history,[tx('c','-2',state='Confirmed')]),(None,None))
