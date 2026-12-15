# This file is part of CycloneDX Python Library
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) OWASP Foundation. All Rights Reserved.

from unittest import TestCase

from cyclonedx.contrib.hash.factories import HashTypeFactory
from cyclonedx.exception.model import UnknownHashTypeException
from cyclonedx.model import HashAlgorithm

_DIGEST = '4721f391ed90541fddacab5acf947aa0d3dc7d27b2e1e8eda2be8970586c3274'


class TestHashTypeFactoryFromCompositeStr(TestCase):

    def test_known_prefixes(self) -> None:
        factory = HashTypeFactory()
        for composite, expected in (
            (f'md5:{_DIGEST}', HashAlgorithm.MD5),
            (f'sha1:{_DIGEST}', HashAlgorithm.SHA_1),
            (f'SHA256:{_DIGEST}', HashAlgorithm.SHA_256),
            (f'sha3-256:{_DIGEST}', HashAlgorithm.SHA3_256),
            (f'blake2b256:{_DIGEST}', HashAlgorithm.BLAKE2B_256),
            (f'blake3:{_DIGEST}', HashAlgorithm.BLAKE3),
        ):
            with self.subTest(composite=composite):
                self.assertEqual(expected, factory.from_composite_str(composite).alg)

    def test_unknown_hash_raises_documented_exception(self) -> None:
        factory = HashTypeFactory()
        for composite in (
            f'unknown:{_DIGEST}',
            f'blake2b_256:{_DIGEST}',  # PyPI wheel digest key
            f'sha224:{_DIGEST}',  # not a supported algorithm
            f'sha3-224:{_DIGEST}',
            f'blake2b999:{_DIGEST}',
            f'sha3X256:{_DIGEST}',  # malformed sha3 separator
            f'sha3_256:{_DIGEST}',
            f'blake3-512:{_DIGEST}',  # not exactly blake3
            f'blake3_invalid:{_DIGEST}',
            'sha256:',  # empty digest
            f'sha256:{_DIGEST}:extra',  # more than one separator
            'md5',  # separator missing
            'sha256',
            '',
        ):
            with self.subTest(composite=composite), self.assertRaises(UnknownHashTypeException):
                factory.from_composite_str(composite)
