# SPDX-License-Identifier: Apache-2.0
# Copyright (c) OWASP Foundation. All Rights Reserved.

from unittest import TestCase

from cyclonedx.contrib.hash.exceptions import UnknownHashTypeException
from cyclonedx.contrib.hash.factories import HashTypeFactory
from cyclonedx.model import HashAlgorithm


class TestHashTypeFactoryFromCompositeStr(TestCase):
    def test_valid_prefixes(self) -> None:
        factory = HashTypeFactory()
        cases = {
            'md5:abc': HashAlgorithm.MD5,
            'sha1:abc': HashAlgorithm.SHA_1,
            'sha256:abc': HashAlgorithm.SHA_256,
            'sha384:abc': HashAlgorithm.SHA_384,
            'sha512:abc': HashAlgorithm.SHA_512,
            'sha3-256:abc': HashAlgorithm.SHA3_256,
            'sha3-384:abc': HashAlgorithm.SHA3_384,
            'sha3-512:abc': HashAlgorithm.SHA3_512,
            'blake2b256:abc': HashAlgorithm.BLAKE2B_256,
            'blake2b384:abc': HashAlgorithm.BLAKE2B_384,
            'blake2b512:abc': HashAlgorithm.BLAKE2B_512,
            'blake3:abc': HashAlgorithm.BLAKE3,
        }
        for composite, alg in cases.items():
            with self.subTest(composite=composite):
                result = factory.from_composite_str(composite)
                self.assertEqual(result.alg, alg)
                self.assertEqual(result.content, 'abc')

    def test_unknown_prefix_raises(self) -> None:
        factory = HashTypeFactory()
        for composite in ('unknown:abc', 'sha:abc', 'sha3:abc', 'blake2:abc', 'blake2b-256:abc'):
            with self.subTest(composite=composite):
                with self.assertRaises(UnknownHashTypeException):
                    factory.from_composite_str(composite)

    def test_missing_or_extra_colon_raises(self) -> None:
        factory = HashTypeFactory()
        for composite in ('sha256abc', 'sha256:abc:def', ''):
            with self.subTest(composite=composite):
                with self.assertRaises(UnknownHashTypeException):
                    factory.from_composite_str(composite)
