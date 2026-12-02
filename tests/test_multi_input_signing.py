import unittest
from decimal import Decimal
from types import SimpleNamespace
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from floofywallet.keys import address_from_private
from floofywallet.offline_signing import sign_p2pkh, serialize, dsha, p2pkh_script


def scripts_from_raw(raw):
    count = raw[4]
    assert count < 253
    pos = 5
    scripts = []
    for _ in range(count):
        pos += 36
        length = raw[pos]
        pos += 1
        scripts.append(raw[pos:pos + length])
        pos += length + 4
    return scripts


def extract_sig_pub(script):
    n = script[0]
    signature = script[1:1 + n]
    offset = 1 + n
    pub = script[offset + 1:offset + 1 + script[offset]]
    return signature, pub


class MultiInputSigning(unittest.TestCase):
    def setUp(self):
        self.key = (1).to_bytes(32, 'big')
        self.address = address_from_private(self.key)
        self.inputs = [SimpleNamespace(txid=f'{i:064x}', vout=i, amount=Decimal('2')) for i in (1, 2, 3)]
        self.outputs = [(self.address, Decimal('2.5')), (self.address, Decimal('3.4'))]

    def verify(self, signature, pub, index, inputs=None, outputs=None):
        inputs = self.inputs if inputs is None else inputs
        outputs = self.outputs if outputs is None else outputs
        scripts = [p2pkh_script(self.address) if j == index else b'' for j in range(len(inputs))]
        digest = dsha(serialize(inputs, outputs, scripts) + b'\x01\x00\x00\x00')
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(), pub).verify(
            signature[:-1], digest, ec.ECDSA(utils.Prehashed(hashes.SHA256())))

    def test_all_three_signatures_verify_independently(self):
        scripts = scripts_from_raw(sign_p2pkh(self.inputs, self.outputs, self.key))
        self.assertEqual(len(scripts), 3)
        for i, script in enumerate(scripts):
            signature, pub = extract_sig_pub(script)
            self.assertEqual(signature[-1], 1)
            self.verify(signature, pub, i)

    def test_changing_second_outpoint_invalidates_all(self):
        scripts = scripts_from_raw(sign_p2pkh(self.inputs, self.outputs, self.key))
        changed = list(self.inputs)
        changed[1] = SimpleNamespace(txid='ff' * 32, vout=2, amount=Decimal('2'))
        for i, script in enumerate(scripts):
            sig, pub = extract_sig_pub(script)
            with self.assertRaises(InvalidSignature):
                self.verify(sig, pub, i, inputs=changed)

    def test_changing_second_output_invalidates_all(self):
        scripts = scripts_from_raw(sign_p2pkh(self.inputs, self.outputs, self.key))
        changed = [self.outputs[0], (self.address, Decimal('3.3'))]
        for i, script in enumerate(scripts):
            sig, pub = extract_sig_pub(script)
            with self.assertRaises(InvalidSignature):
                self.verify(sig, pub, i, outputs=changed)

    def test_duplicate_outpoint_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            sign_p2pkh(self.inputs[:2] + [self.inputs[0]], self.outputs, self.key)
