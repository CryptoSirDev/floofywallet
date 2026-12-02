import unittest
from floofywallet.transaction_links import tx_link_html

class TransactionLinksTest(unittest.TestCase):
    def test_valid(self):
        txid = 'ab' * 32
        self.assertIn('href="https://explorer.floofychain.com/tx/' + txid + '"', tx_link_html(txid))
        self.assertIn('>' + txid + '</a>', tx_link_html(txid))

    def test_invalid(self):
        self.assertEqual(tx_link_html('<script>'), '&lt;script&gt;')
        self.assertNotIn('href', tx_link_html('a' * 63))
