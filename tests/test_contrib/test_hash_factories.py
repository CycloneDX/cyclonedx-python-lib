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


class TestHashTypeFactoryFromCompositeStr(TestCase):

    def test_unsupported_blake2_prefix_raises_unknown_hash_type_exception(self) -> None:
        with self.assertRaises(UnknownHashTypeException):
            HashTypeFactory().from_composite_str(
                'blake2b_256:b7ce149a00dd41f10bc29e5921b496af8b574d8413afcd5e30dfa0ed46c2cc5e'
            )

    def test_unsupported_sha_prefix_raises_unknown_hash_type_exception(self) -> None:
        with self.assertRaises(UnknownHashTypeException):
            HashTypeFactory().from_composite_str(
                'sha224:724673dee32fdfee47614cc790aefe049b461959e37cb8469c6937ff'
            )

    def test_missing_colon_raises_unknown_hash_type_exception(self) -> None:
        with self.assertRaises(UnknownHashTypeException):
            HashTypeFactory().from_composite_str('md5')
