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

from ddt import ddt, named_data, unpack

from cyclonedx.contrib.hash.factories import HashTypeFactory
from cyclonedx.exception.model import UnknownHashTypeException
from cyclonedx.model import HashAlgorithm


@ddt
class TestHashTypeFactoryCompositeStr(TestCase):

    @named_data(
        ('md5', 'md5:ABC', HashAlgorithm.MD5),
        ('sha1', 'sha1:ABC', HashAlgorithm.SHA_1),
        ('sha256', 'sha256:ABC', HashAlgorithm.SHA_256),
        ('sha3-256', 'sha3-256:ABC', HashAlgorithm.SHA3_256),
        ('blake2b256', 'blake2b256:ABC', HashAlgorithm.BLAKE2B_256),
        ('blake3', 'blake3:ABC', HashAlgorithm.BLAKE3),
    )
    @unpack
    def test_known_prefixes(self, composite: str, alg: HashAlgorithm) -> None:
        hash_ = HashTypeFactory().from_composite_str(composite)
        self.assertIs(alg, hash_.alg)
        self.assertEqual('abc', hash_.content)

    @named_data(
        ('unknown', 'unknown:abc'),
        ('blake2b_256', 'blake2b_256:abc'),
        ('sha224', 'sha224:abc'),
        ('sha3_224', 'sha3_224:abc'),
    )
    @unpack
    def test_unsupported_algorithm_raises_unknown_hash_type(self, composite: str) -> None:
        with self.assertRaises(UnknownHashTypeException):
            HashTypeFactory().from_composite_str(composite)

    @named_data(
        ('md5', 'md5'),
        ('sha256', 'sha256'),
        ('sha3-256', 'sha3-256'),
        ('blake3', 'blake3'),
        ('empty', ''),
    )
    @unpack
    def test_missing_separator_raises_unknown_hash_type(self, composite: str) -> None:
        with self.assertRaises(UnknownHashTypeException):
            HashTypeFactory().from_composite_str(composite)
