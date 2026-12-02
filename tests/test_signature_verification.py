import unittest
from decimal import Decimal
from types import SimpleNamespace
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from floofywallet.keys import address_from_private
from floofywallet.offline_signing import sign_p2pkh, serialize, dsha, p2pkh_script

class VerifySignatures(unittest.TestCase):
    def setUp(self):
        self.key = (1).to_bytes(32, 'big')
        self.address = address_from_private(self.key)
        self.inputs = [SimpleNamespace(txid='11'*32, vout=0, amount=Decimal('3'))]
        self.outputs = [(self.address, Decimal('2.9'))]

    def signed_parts(self, tx):
        # Version(4), input count(1), outpoint(36), script length(1)
        size = tx[41]
        script = tx[42:42+size]
        siglen = script[0]
        sig = script[1:1+siglen]
        puboffset = 1+siglen
        pub = script[puboffset+1:puboffset+1+script[puboffset]]
        return sig, pub

    def test_cryptographic_signature_verifies(self):
        tx = sign_p2pkh(self.inputs, self.outputs, self.key)
        sig, pub = self.signed_parts(tx)
        self.assertEqual(sig[-1], 1)
        digest = dsha(serialize(self.inputs, self.outputs, [p2pkh_script(self.address)]) + (1).to_bytes(4,'little'))
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(), pub).verify(sig[:-1], digest, ec.ECDSA(utils.Prehashed(hashes.SHA256())))

    def test_wrong_output_does_not_verify(self):
        tx = sign_p2pkh(self.inputs, self.outputs, self.key)
        sig, pub = self.signed_parts(tx)
        digest = dsha(serialize(self.inputs, [(self.address, Decimal('2.8'))], [p2pkh_script(self.address)]) + (1).to_bytes(4,'little'))
        with self.assertRaises(Exception):
            ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(), pub).verify(sig[:-1], digest, ec.ECDSA(utils.Prehashed(hashes.SHA256())))

    def test_wrong_outpoint_does_not_verify(self):
        tx = sign_p2pkh(self.inputs, self.outputs, self.key)
        sig, pub = self.signed_parts(tx)
        wrong = [SimpleNamespace(txid='22'*32, vout=0, amount=Decimal('3'))]
        digest = dsha(serialize(wrong, self.outputs, [p2pkh_script(self.address)]) + (1).to_bytes(4,'little'))
        with self.assertRaises(Exception):
            ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(), pub).verify(sig[:-1], digest, ec.ECDSA(utils.Prehashed(hashes.SHA256())))

    def test_no_inputs_rejected(self):
        with self.assertRaises(ValueError): sign_p2pkh([], self.outputs, self.key)

    def test_no_outputs_rejected(self):
        with self.assertRaises(ValueError): sign_p2pkh(self.inputs, [], self.key)
