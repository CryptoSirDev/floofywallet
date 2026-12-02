import unittest
from unittest.mock import patch
from floofywallet.core_broadcast import CoreRPCError, SubmissionRejected, SubmissionUncertain
from test_core_broadcast import BroadcastTests

class SubmissionErrorTests(unittest.TestCase):
    def test_explicit_rejections(self):
        for code in (-22, -25, -26):
            with self.subTest(code=code):
                f=BroadcastTests(); f.setUp()
                with self.assertRaises(SubmissionRejected) as cm:
                    f.run_case(CoreRPCError(code))
                self.assertEqual(cm.exception.code,code)
                self.assertEqual(len(f.calls),2)
    def test_already_known_is_uncertain(self):
        f=BroadcastTests(); f.setUp()
        with self.assertRaises(SubmissionUncertain) as cm:
            f.run_case(CoreRPCError(-27))
        self.assertNotIsInstance(cm.exception,SubmissionRejected)
