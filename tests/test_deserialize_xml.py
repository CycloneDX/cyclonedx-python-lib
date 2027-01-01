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

from collections.abc import Callable
from io import StringIO
from os.path import join
from typing import Any
from unittest import TestCase
from unittest.mock import patch
from warnings import warn
from xml.etree.ElementTree import fromstring  # nosec B405

from ddt import ddt, named_data

from cyclonedx.exception import MissingOptionalDependencyException
from cyclonedx.model.bom import Bom
from cyclonedx.model.component import Component, ComponentType
from cyclonedx.model.crypto import (
    CryptoAssetType,
    CryptoProperties,
    Ikev2TransformTypes,
    ProtocolProperties,
    ProtocolPropertiesType,
)
from cyclonedx.output import make_outputter
from cyclonedx.schema import OutputFormat, SchemaVersion
from cyclonedx.validation.xml import XmlValidator
from tests import OWN_DATA_DIRECTORY, SCHEMA_TESTDATA_DIRECTORY, DeepCompareMixin, SnapshotMixin, mksname
from tests._data.models import (
    all_get_bom_funct_valid_immut,
    all_get_bom_funct_valid_reversible_migrate,
    all_get_bom_funct_with_incomplete_deps,
    get_bom_v1_6_with_crypto_protocol_ikev2,
)

_LATEST_SCHEMA = SchemaVersion.V1_7


@ddt
class TestDeserializeXml(TestCase, SnapshotMixin, DeepCompareMixin):

    @named_data(*all_get_bom_funct_valid_immut,
                *all_get_bom_funct_valid_reversible_migrate)
    @patch('cyclonedx.contrib.this.builders.__ThisVersion', 'TESTING')
    def test_prepared(self, get_bom: Callable[[], Bom], *_: Any, **__: Any) -> None:
        # only latest schema will have all data populated in serialized form
        snapshot_name = mksname(get_bom, _LATEST_SCHEMA, OutputFormat.XML)
        expected = get_bom()
        with open(self.getSnapshotFile(snapshot_name)) as s:
            bom = Bom.from_xml(s)
        self.assertBomDeepEqual(expected, bom,
                                fuzzy_deps=get_bom in all_get_bom_funct_with_incomplete_deps)

    def test_component_evidence_identity(self) -> None:
        xml_file = join(OWN_DATA_DIRECTORY, 'xml',
                        SchemaVersion.V1_6.to_version(),
                        'component_evidence_identity.xml')
        with open(xml_file) as f:
            bom: Bom = Bom.from_xml(f)  # <<< is expected to not crash
        self.assertIsNotNone(bom)

    def test_crypto_ikev2_transform_types_roundtrip_v1_6(self) -> None:
        # the snapshots are written, and validated against the XML schema, by `TestOutputXml`;
        # the 1.7 snapshot is read back by `test_prepared`
        snapshot_name = mksname(get_bom_v1_6_with_crypto_protocol_ikev2, SchemaVersion.V1_6, OutputFormat.XML)
        expected = get_bom_v1_6_with_crypto_protocol_ikev2()
        with open(self.getSnapshotFile(snapshot_name)) as s:
            bom = Bom.from_xml(s)
        self.assertBomDeepEqual(expected, bom, fuzzy_deps=False)

    @named_data(
        ('1.6', SchemaVersion.V1_6, 'valid-cryptography-full-1.6.xml'),
        ('1.7-deprecated', SchemaVersion.V1_7, 'valid-cryptography-full-deprecated-1.7.xml'),
    )
    def test_crypto_ikev2_transform_types_bom_refs(self, sv: SchemaVersion, file_name: str) -> None:
        xml_file = join(SCHEMA_TESTDATA_DIRECTORY, sv.to_version(), file_name)
        with open(xml_file) as f:
            bom: Bom = Bom.from_xml(f)  # <<< is expected to not crash
        component = next(c for c in bom.components if c.bom_ref.value == 'asset-2')
        ikev2 = component.crypto_properties.protocol_properties.ikev2_transform_types
        self.assertEqual(['bom-ref-to-encr'], [r.value for r in ikev2.encr])
        self.assertEqual(['bom-ref-to-prf'], [r.value for r in ikev2.prf])
        self.assertEqual(['bom-ref-to-integ'], [r.value for r in ikev2.integ])
        self.assertEqual(['bom-ref-to-ke'], [r.value for r in ikev2.ke])
        self.assertIs(True, ikev2.esn)
        self.assertEqual(['bom-ref-to-auth'], [r.value for r in ikev2.auth])

    @named_data(
        ('to-1.6', SchemaVersion.V1_6),
        ('to-1.7', SchemaVersion.V1_7),
    )
    def test_crypto_ikev2_transform_types_detailed_form_v1_7(self, out_sv: SchemaVersion) -> None:
        # the detailed form that CycloneDX 1.7 added is not modelled yet (#903): its entries are left out,
        # and the BOM can still be written as schema-valid XML
        xml_file = join(SCHEMA_TESTDATA_DIRECTORY, '1.7', 'valid-cryptography-full-1.7.xml')
        with open(xml_file) as f:
            bom: Bom = Bom.from_xml(f)
        component = next(c for c in bom.components if c.bom_ref.value == 'asset-3')
        ikev2 = component.crypto_properties.protocol_properties.ikev2_transform_types
        for refs in (ikev2.encr, ikev2.prf, ikev2.integ, ikev2.ke, ikev2.auth):
            self.assertEqual([], list(refs))
        xml = make_outputter(bom, OutputFormat.XML, out_sv).output_as_string()
        try:
            errors = XmlValidator(out_sv).validate_str(xml)
        except MissingOptionalDependencyException:
            warn('!!! skipped schema validation',
                 category=UserWarning, stacklevel=0)
        else:
            self.assertIsNone(errors)

    def test_crypto_ikev2_transform_types_mixed_forms_v1_7(self) -> None:
        # in a list that mixes both forms, the references are kept
        ns = 'http://cyclonedx.org/schema/bom/1.7'
        protocol_properties = ProtocolProperties.from_xml(fromstring(  # nosec B314
            f'<protocolProperties xmlns="{ns}"><type>ike</type><ikev2TransformTypes>'
            '<encr>ref-1</encr><encr><name>AES-128-GCM</name><algorithm>ref-2</algorithm></encr>'
            '</ikev2TransformTypes></protocolProperties>'), ns)
        self.assertEqual(['ref-1'], [r.value for r in protocol_properties.ikev2_transform_types.encr])

    @named_data(
        ('to-1.6', SchemaVersion.V1_6),
        ('to-1.7', SchemaVersion.V1_7),
    )
    def test_crypto_ikev2_transform_types_bom_ref_without_value(self, out_sv: SchemaVersion) -> None:
        # a reference to a component that has no `bom-ref` value yet is kept, and written with the generated value
        algo = Component(name='aes', type=ComponentType.CRYPTOGRAPHIC_ASSET)
        self.assertIsNone(algo.bom_ref.value)
        proto = Component(name='ike', type=ComponentType.CRYPTOGRAPHIC_ASSET, crypto_properties=CryptoProperties(
            asset_type=CryptoAssetType.PROTOCOL, protocol_properties=ProtocolProperties(
                type=ProtocolPropertiesType.IKE, ikev2_transform_types=Ikev2TransformTypes(encr=[algo.bom_ref]))))
        xml = make_outputter(Bom(components=[algo, proto]), OutputFormat.XML, out_sv).output_as_string()
        try:
            errors = XmlValidator(out_sv).validate_str(xml)
        except MissingOptionalDependencyException:
            warn('!!! skipped schema validation',
                 category=UserWarning, stacklevel=0)
        else:
            self.assertIsNone(errors)
        bom: Bom = Bom.from_xml(StringIO(xml))
        algo_read = next(c for c in bom.components if c.name == 'aes')
        proto_read = next(c for c in bom.components if c.name == 'ike')
        ikev2 = proto_read.crypto_properties.protocol_properties.ikev2_transform_types
        self.assertIsNotNone(algo_read.bom_ref.value)
        self.assertEqual([algo_read.bom_ref.value], [r.value for r in ikev2.encr])
