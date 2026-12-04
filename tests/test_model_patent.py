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


from datetime import date
from unittest import TestCase
from xml.etree.ElementTree import Element, SubElement  # nosec B405

from cyclonedx.exception.serialization import CycloneDxDeserializationException, SerializationOfUnexpectedValueException
from cyclonedx.model import XsUri
from cyclonedx.model.bom_ref import BomRef
from cyclonedx.model.contact import OrganizationalContact, OrganizationalEntity
from cyclonedx.model.definition import Definitions
from cyclonedx.model.patent import (
    Patent,
    PatentAssertion,
    PatentAssertionType,
    PatentFamily,
    PatentLegalStatus,
    PriorityApplication,
    _PatentAsserterSerializationHelper,
    _PatentAssigneesSerializationHelper,
    _PatentsRepositorySerializationHelper,
)
from cyclonedx.schema.schema import SchemaVersion1Dot7


def _patent(number: str = 'US1234567', **kwargs: object) -> Patent:
    return Patent(patent_number=number, jurisdiction='US', patent_legal_status=PatentLegalStatus.GRANTED,
                  **kwargs)  # type:ignore[arg-type]


class TestModelPriorityApplication(TestCase):

    def test_equal_and_hash(self) -> None:
        pa1 = PriorityApplication(application_number='US62000001', jurisdiction='US', filing_date=date(2018, 3, 1))
        pa2 = PriorityApplication(application_number='US62000001', jurisdiction='US', filing_date=date(2018, 3, 1))
        self.assertEqual(pa1, pa2)
        self.assertEqual(hash(pa1), hash(pa2))
        self.assertNotEqual(pa1, 'other')

    def test_sort(self) -> None:
        pa1 = PriorityApplication(application_number='A1', jurisdiction='EP', filing_date=date(2018, 3, 1))
        pa2 = PriorityApplication(application_number='A1', jurisdiction='US', filing_date=date(2018, 3, 1))
        pa3 = PriorityApplication(application_number='A2', jurisdiction='US', filing_date=date(2018, 3, 1))
        self.assertListEqual([pa1, pa2, pa3], sorted([pa3, pa1, pa2]))


class TestModelPatent(TestCase):

    def test_minimal(self) -> None:
        p = _patent()
        self.assertEqual('US1234567', p.patent_number)
        self.assertEqual('US', p.jurisdiction)
        self.assertIs(PatentLegalStatus.GRANTED, p.patent_legal_status)
        self.assertFalse(p.bom_ref)
        self.assertEqual(0, len(p.patent_assignees))
        self.assertEqual(0, len(p.external_references))
        self.assertIsNone(p.patent_expiration_date)

    def test_equal_and_hash(self) -> None:
        p1 = _patent(bom_ref='p', title='t')
        p2 = _patent(bom_ref='p', title='t')
        self.assertEqual(p1, p2)
        self.assertEqual(hash(p1), hash(p2))
        self.assertNotEqual(p1, _patent(bom_ref='p', title='other'))
        self.assertNotEqual(p1, 'other')

    def test_mixed_assignees_are_sortable(self) -> None:
        org = OrganizationalEntity(name='ACME')
        person = OrganizationalContact(name='Jane', email='jane@example.com')
        p = _patent(patent_assignees=[person, org])
        self.assertListEqual([org, person], list(p.patent_assignees))
        self.assertEqual(p, _patent(patent_assignees=[org, person]))

    def test_sort_patents_before_families(self) -> None:
        f1 = PatentFamily(family_id='F1')
        p1 = _patent('US1')
        p2 = _patent('US2')
        self.assertListEqual([p1, p2, f1], sorted([f1, p2, p1]))
        self.assertListEqual([p1, p2, f1], list(Definitions(patents=[f1, p2, p1]).patents))

    def test_compare_other_type(self) -> None:
        with self.assertRaises(TypeError):
            _ = _patent() < 'other'  # type:ignore[operator]


class TestModelPatentFamily(TestCase):

    def test_members(self) -> None:
        p1 = _patent('US1', bom_ref='p1')
        p2 = _patent('US2', bom_ref='p2')
        f = PatentFamily(family_id='F1', members=[p2.bom_ref, p1.bom_ref])
        self.assertListEqual([p1.bom_ref, p2.bom_ref], list(f.members))

    def test_equal_and_hash(self) -> None:
        f1 = PatentFamily(family_id='F1', members=[BomRef('a')])
        f2 = PatentFamily(family_id='F1', members=[BomRef('a')])
        self.assertEqual(f1, f2)
        self.assertEqual(hash(f1), hash(f2))
        self.assertNotEqual(f1, PatentFamily(family_id='F2'))
        self.assertNotEqual(f1, 'other')


class TestModelPatentAssertion(TestCase):

    def test_mixed_asserters_are_sortable(self) -> None:
        a1 = PatentAssertion(assertion_type=PatentAssertionType.LICENSE, asserter=BomRef('org'))
        a2 = PatentAssertion(assertion_type=PatentAssertionType.LICENSE, asserter=OrganizationalEntity(name='ACME'))
        a3 = PatentAssertion(assertion_type=PatentAssertionType.LICENSE,
                             asserter=OrganizationalContact(name='Jane'))
        self.assertListEqual([a2, a3, a1], sorted([a1, a3, a2]))

    def test_equal_and_hash(self) -> None:
        a1 = PatentAssertion(assertion_type=PatentAssertionType.OWNERSHIP, asserter=BomRef('org'),
                             patent_refs=[BomRef('p1')], notes='n')
        a2 = PatentAssertion(assertion_type=PatentAssertionType.OWNERSHIP, asserter=BomRef('org'),
                             patent_refs=[BomRef('p1')], notes='n')
        self.assertEqual(a1, a2)
        self.assertEqual(hash(a1), hash(a2))
        self.assertNotEqual(a1, 'other')


class TestModelDefinitionsWithPatents(TestCase):

    def test_patents_only_is_truthy(self) -> None:
        self.assertFalse(Definitions())
        self.assertTrue(Definitions(patents=[_patent()]))

    def test_unequal_patents(self) -> None:
        self.assertNotEqual(Definitions(patents=[_patent('US1')]), Definitions(patents=[_patent('US2')]))


class TestPatentSerializationHelpers(TestCase):

    def test_json_party_denormalize_heuristic(self) -> None:
        h = _PatentAsserterSerializationHelper
        self.assertIsInstance(h.json_denormalize({'name': 'Jane', 'email': 'jane@example.com'}),
                              OrganizationalContact)
        self.assertIsInstance(h.json_denormalize({'name': 'Jane', 'phone': '123'}), OrganizationalContact)
        self.assertIsInstance(h.json_denormalize({'name': 'ACME', 'url': ['https://acme.example']}),
                              OrganizationalEntity)
        # ambiguous: falls back to organization
        self.assertIsInstance(h.json_denormalize({'name': 'ACME'}), OrganizationalEntity)
        self.assertEqual(BomRef('org'), h.json_denormalize('org'))

    def test_asserter_unexpected(self) -> None:
        h = _PatentAsserterSerializationHelper
        with self.assertRaises(CycloneDxDeserializationException):
            h.json_denormalize(42)
        with self.assertRaises(SerializationOfUnexpectedValueException):
            h.json_normalize('foo', view=SchemaVersion1Dot7)  # type:ignore[arg-type]
        with self.assertRaises(SerializationOfUnexpectedValueException):
            h.xml_normalize('foo', element_name='asserter', view=SchemaVersion1Dot7,  # type:ignore[arg-type]
                            xmlns=None)
        with self.assertRaises(CycloneDxDeserializationException):
            h.xml_denormalize(Element('asserter'), default_ns=None)

    def test_assignees_unexpected(self) -> None:
        h = _PatentAssigneesSerializationHelper
        with self.assertRaises(SerializationOfUnexpectedValueException):
            h.xml_normalize([BomRef('foo')], element_name='x', view=SchemaVersion1Dot7,  # type:ignore[list-item]
                            xmlns=None)
        container = Element('patentAssignees')
        SubElement(SubElement(container, 'patentAssignee'), 'foo')
        with self.assertRaises(CycloneDxDeserializationException):
            h.xml_denormalize(container, default_ns=None)

    def test_assignees_xml_roundtrip_without_namespace(self) -> None:
        org = OrganizationalEntity(name='ACME', urls=[XsUri('https://acme.example')])
        person = OrganizationalContact(name='Jane', email='jane@example.com')
        h = _PatentsRepositorySerializationHelper
        elem = h.xml_normalize([_patent(patent_assignees=[org, person])],
                               element_name='patents', view=SchemaVersion1Dot7, xmlns=None)
        assert elem is not None
        patent_elem = elem[0]
        self.assertListEqual(
            ['patentNumber', 'jurisdiction', 'patentLegalStatus', 'patentAssignee', 'patentAssignee'],
            [c.tag for c in patent_elem])
        self.assertListEqual(['organization', 'individual'], [c[0].tag for c in patent_elem[3:]])
        patents = h.xml_denormalize(elem, default_ns=None)
        self.assertListEqual([_patent(patent_assignees=[org, person])], patents)

    def test_patents_unexpected(self) -> None:
        h = _PatentsRepositorySerializationHelper
        with self.assertRaises(CycloneDxDeserializationException):
            h.json_denormalize([{'foo': 'bar'}])
        with self.assertRaises(SerializationOfUnexpectedValueException):
            h.xml_normalize(['foo'], element_name='patents', view=SchemaVersion1Dot7,  # type:ignore[list-item]
                            xmlns=None)
        patents = Element('patents')
        SubElement(patents, 'foo')
        with self.assertRaises(CycloneDxDeserializationException):
            h.xml_denormalize(patents, default_ns=None)

    def test_empty(self) -> None:
        self.assertIsNone(_PatentsRepositorySerializationHelper.json_normalize([], view=SchemaVersion1Dot7))
        self.assertIsNone(_PatentsRepositorySerializationHelper.xml_normalize(
            [], element_name='patents', view=SchemaVersion1Dot7, xmlns=None))
        self.assertIsNone(_PatentAssigneesSerializationHelper.json_normalize([], view=SchemaVersion1Dot7))
