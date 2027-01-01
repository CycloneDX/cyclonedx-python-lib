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


"""
This set of classes represents the patent-related data types in the CycloneDX standard.

.. note::
    Introduced in CycloneDX v1.7

.. note::
    See the CycloneDX Schema for patents: https://cyclonedx.org/docs/1.7/json/#definitions_patents
"""

from collections.abc import Iterable
from datetime import date
from enum import Enum
from json import loads as json_loads
from typing import Any, Optional, Union
from xml.etree.ElementTree import Element  # nosec B405

import py_serializable as serializable
from sortedcontainers import SortedSet

from .._internal.bom_ref import bom_ref_from_str as _bom_ref_from_str
from .._internal.compare import ComparableTuple as _ComparableTuple
from ..exception.serialization import CycloneDxDeserializationException, SerializationOfUnexpectedValueException
from . import ExternalReference
from .bom_ref import BomRef
from .contact import OrganizationalContact, OrganizationalEntity


def _xml_tag(tag: str, xmlns: Optional[str]) -> str:
    return f'{{{xmlns}}}{tag}' if xmlns else tag


def _xml_local_tag(elem: Element, default_ns: Optional[str]) -> str:
    return elem.tag if default_ns is None else elem.tag.replace(f'{{{default_ns}}}', '')


@serializable.serializable_enum
class PatentLegalStatus(str, Enum):
    """
    Enum object that defines the legal status of a patent or patent application.
    Aligned with concepts in WIPO ST.27.

    .. note::
        Introduced in CycloneDX v1.7

    .. note::
        See the CycloneDX Schema: https://cyclonedx.org/docs/1.7/xml/#type_patentLegalStatusEnum
    """

    PENDING = 'pending'
    GRANTED = 'granted'
    REVOKED = 'revoked'
    EXPIRED = 'expired'
    LAPSED = 'lapsed'
    WITHDRAWN = 'withdrawn'
    ABANDONED = 'abandoned'
    SUSPENDED = 'suspended'
    REINSTATED = 'reinstated'
    OPPOSED = 'opposed'
    TERMINATED = 'terminated'
    INVALIDATED = 'invalidated'
    IN_FORCE = 'in-force'


@serializable.serializable_enum
class PatentAssertionType(str, Enum):
    """
    Enum object that defines the type of assertion made about a patent or patent family.

    .. note::
        Introduced in CycloneDX v1.7

    .. note::
        See the CycloneDX Schema: https://cyclonedx.org/docs/1.7/xml/#type_patentAssertionTypeEnum
    """

    OWNERSHIP = 'ownership'
    LICENSE = 'license'
    THIRD_PARTY_CLAIM = 'third-party-claim'
    STANDARDS_INCLUSION = 'standards-inclusion'
    PRIOR_ART = 'prior-art'
    EXCLUSIVE_RIGHTS = 'exclusive-rights'
    NON_ASSERTION = 'non-assertion'
    RESEARCH_OR_EVALUATION = 'research-or-evaluation'


PatentAssignee = Union[OrganizationalEntity, OrganizationalContact]
"""Type alias: an assignee of a patent is either an organization or an individual."""

PatentAsserter = Union[OrganizationalEntity, OrganizationalContact, BomRef]
"""Type alias: the asserter of a patent claim is an organization, an individual, or a reference to either."""


def _party_sort_key(o: Union[OrganizationalEntity, OrganizationalContact, BomRef]) -> tuple[int, Any]:
    # mixed types are not comparable with each other - so sort by kind first, then by value.
    if isinstance(o, OrganizationalEntity):
        return 0, o
    if isinstance(o, OrganizationalContact):
        return 1, o
    return 2, o


def _json_party_denormalize(o: dict[str, Any]) -> PatentAssignee:
    # JSON does not tell entities and contacts apart explicitly; use the properties that only one of them has.
    if any(k in o for k in ('email', 'phone')):
        return OrganizationalContact.from_json(o)  # type:ignore[attr-defined,no-any-return]
    return OrganizationalEntity.from_json(o)  # type:ignore[attr-defined,no-any-return]


class _PatentAssigneesSerializationHelper(serializable.helpers.BaseHelper):
    """  THIS CLASS IS NON-PUBLIC API  """

    # In JSON, `patentAssignee` is a plain array of `organizationalEntity` or `organizationalContact`.
    # In XML, `patentAssignee` is a repeated element of `organizationOrIndividualType`,
    # which wraps its content in either `organization` or `individual`.
    # Repeated elements cannot be rendered by a py-serializable helper, therefore XML is rendered in a temporary
    # container element, that is unwrapped by :class:`_PatentsRepositorySerializationHelper`.
    XML_CONTAINER = 'patentAssignees'
    XML_ITEM = 'patentAssignee'

    @classmethod
    def json_normalize(cls, o: Iterable[PatentAssignee], *,
                       view: Optional[type[serializable.ViewType]],
                       **__: Any) -> Optional[list[Any]]:
        items = [json_loads(a.as_json(view_=view)) for a in o]  # type:ignore[union-attr]
        return items or None

    @classmethod
    def json_denormalize(cls, o: list[dict[str, Any]], **__: Any) -> list[PatentAssignee]:
        return [_json_party_denormalize(a) for a in o]

    @classmethod
    def xml_normalize(cls, o: Iterable[PatentAssignee], *,
                      element_name: str,
                      view: Optional[type[serializable.ViewType]],
                      xmlns: Optional[str],
                      **__: Any) -> Optional[Element]:
        container = Element(element_name)
        for a in o:
            item = Element(_xml_tag(cls.XML_ITEM, xmlns))
            if isinstance(a, OrganizationalEntity):
                item.append(a.as_xml(  # type:ignore[attr-defined]
                    view_=view, as_string=False, element_name='organization', xmlns=xmlns))
            elif isinstance(a, OrganizationalContact):
                item.append(a.as_xml(  # type:ignore[attr-defined]
                    view_=view, as_string=False, element_name='individual', xmlns=xmlns))
            else:
                raise SerializationOfUnexpectedValueException(f'unexpected patent assignee: {a!r}')
            container.append(item)
        return container if len(container) > 0 else None

    @classmethod
    def xml_denormalize(cls, o: Element, *,
                        default_ns: Optional[str],
                        **__: Any) -> list[PatentAssignee]:
        assignees: list[PatentAssignee] = []
        for item in o:
            for choice in item:
                tag = _xml_local_tag(choice, default_ns)
                if tag == 'organization':
                    assignees.append(OrganizationalEntity.from_xml(  # type:ignore[attr-defined]
                        choice, default_ns))
                elif tag == 'individual':
                    assignees.append(OrganizationalContact.from_xml(  # type:ignore[attr-defined]
                        choice, default_ns))
                else:
                    raise CycloneDxDeserializationException(f'unexpected patent assignee: {choice!r}')
        return assignees


class _PatentAsserterSerializationHelper(serializable.helpers.BaseHelper):
    """  THIS CLASS IS NON-PUBLIC API  """

    @classmethod
    def json_normalize(cls, o: PatentAsserter, *,
                       view: Optional[type[serializable.ViewType]],
                       **__: Any) -> Any:
        if isinstance(o, BomRef):
            return o.value
        if isinstance(o, (OrganizationalEntity, OrganizationalContact)):
            return json_loads(o.as_json(view_=view))  # type:ignore[union-attr]
        raise SerializationOfUnexpectedValueException(f'unexpected patent asserter: {o!r}')

    @classmethod
    def json_denormalize(cls, o: Any, **__: Any) -> PatentAsserter:
        if isinstance(o, str):
            return BomRef(o)
        if isinstance(o, dict):
            return _json_party_denormalize(o)
        raise CycloneDxDeserializationException(f'unexpected patent asserter: {o!r}')

    @classmethod
    def xml_normalize(cls, o: PatentAsserter, *,
                      element_name: str,
                      view: Optional[type[serializable.ViewType]],
                      xmlns: Optional[str],
                      **__: Any) -> Element:
        elem = Element(element_name)
        if isinstance(o, BomRef):
            ref = Element(_xml_tag('ref', xmlns))
            ref.text = o.value
            elem.append(ref)
        elif isinstance(o, OrganizationalEntity):
            elem.append(o.as_xml(  # type:ignore[attr-defined]
                view_=view, as_string=False, element_name='organization', xmlns=xmlns))
        elif isinstance(o, OrganizationalContact):
            elem.append(o.as_xml(  # type:ignore[attr-defined]
                view_=view, as_string=False, element_name='contact', xmlns=xmlns))
        else:
            raise SerializationOfUnexpectedValueException(f'unexpected patent asserter: {o!r}')
        return elem

    @classmethod
    def xml_denormalize(cls, o: Element, *,
                        default_ns: Optional[str],
                        **__: Any) -> PatentAsserter:
        for choice in o:
            tag = _xml_local_tag(choice, default_ns)
            if tag == 'ref':
                return BomRef(choice.text)
            if tag == 'organization':
                return OrganizationalEntity.from_xml(choice, default_ns)  # type:ignore[attr-defined,no-any-return]
            if tag == 'contact':
                return OrganizationalContact.from_xml(choice, default_ns)  # type:ignore[attr-defined,no-any-return]
        raise CycloneDxDeserializationException(f'unexpected patent asserter: {o!r}')


@serializable.serializable_class(ignore_unknown_during_deserialization=True)
class PriorityApplication:
    """
    The priority application contains the essential data necessary to identify and reference an earlier patent
    filing for priority rights: the jurisdiction (office code), the application number, and the filing date.

    .. note::
        Introduced in CycloneDX v1.7

    .. note::
        See the CycloneDX Schema: https://cyclonedx.org/docs/1.7/xml/#type_priorityApplicationType
    """

    def __init__(
        self, *,
        application_number: str,
        jurisdiction: str,
        filing_date: date,
    ) -> None:
        self.application_number = application_number
        self.jurisdiction = jurisdiction
        self.filing_date = filing_date

    @property
    @serializable.xml_sequence(1)
    def application_number(self) -> str:
        """
        The unique number assigned to a patent application when it is filed with a patent office.

        Returns:
            `str`
        """
        return self._application_number

    @application_number.setter
    def application_number(self, application_number: str) -> None:
        self._application_number = application_number

    @property
    @serializable.xml_sequence(2)
    def jurisdiction(self) -> str:
        """
        The jurisdiction or patent office where the priority application was filed, specified using WIPO ST.3 codes.

        Returns:
            `str`
        """
        return self._jurisdiction

    @jurisdiction.setter
    def jurisdiction(self, jurisdiction: str) -> None:
        self._jurisdiction = jurisdiction

    @property
    @serializable.type_mapping(serializable.helpers.XsdDate)
    @serializable.xml_sequence(3)
    def filing_date(self) -> date:
        """
        The date the priority application was filed.

        Returns:
            `date`
        """
        return self._filing_date

    @filing_date.setter
    def filing_date(self, filing_date: date) -> None:
        self._filing_date = filing_date

    def __comparable_tuple(self) -> _ComparableTuple:
        return _ComparableTuple((self.jurisdiction, self.application_number, self.filing_date))

    def __eq__(self, other: object) -> bool:
        if isinstance(other, PriorityApplication):
            return self.__comparable_tuple() == other.__comparable_tuple()
        return False

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, PriorityApplication):
            return self.__comparable_tuple() < other.__comparable_tuple()
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.__comparable_tuple())

    def __repr__(self) -> str:
        return f'<PriorityApplication jurisdiction={self.jurisdiction!r}, ' \
            f'application_number={self.application_number!r}, filing_date={self.filing_date!r}>'


@serializable.serializable_class(ignore_unknown_during_deserialization=True)
class Patent:
    """
    A patent is a legal instrument, granted by an authority, that confers certain rights over an invention for a
    specified period, contingent on public disclosure and adherence to relevant legal requirements.

    .. note::
        Introduced in CycloneDX v1.7

    .. note::
        See the CycloneDX Schema: https://cyclonedx.org/docs/1.7/xml/#type_patentType
    """

    def __init__(
        self, *,
        patent_number: str,
        jurisdiction: str,
        patent_legal_status: PatentLegalStatus,
        bom_ref: Optional[Union[str, BomRef]] = None,
        application_number: Optional[str] = None,
        priority_application: Optional[PriorityApplication] = None,
        publication_number: Optional[str] = None,
        title: Optional[str] = None,
        abstract: Optional[str] = None,
        filing_date: Optional[date] = None,
        grant_date: Optional[date] = None,
        patent_expiration_date: Optional[date] = None,
        patent_assignees: Optional[Iterable[PatentAssignee]] = None,
        external_references: Optional[Iterable[ExternalReference]] = None,
    ) -> None:
        self._bom_ref = _bom_ref_from_str(bom_ref)
        self.patent_number = patent_number
        self.application_number = application_number
        self.jurisdiction = jurisdiction
        self.priority_application = priority_application
        self.publication_number = publication_number
        self.title = title
        self.abstract = abstract
        self.filing_date = filing_date
        self.grant_date = grant_date
        self.patent_expiration_date = patent_expiration_date
        self.patent_legal_status = patent_legal_status
        self.patent_assignees = patent_assignees or ()
        self.external_references = external_references or ()

    @property
    @serializable.type_mapping(BomRef)
    @serializable.json_name('bom-ref')
    @serializable.xml_name('bom-ref')
    @serializable.xml_attribute()
    def bom_ref(self) -> BomRef:
        """
        An optional identifier which can be used to reference the patent elsewhere in the BOM.
        Every `bom-ref` MUST be unique within the BOM.

        Returns:
            `BomRef`
        """
        return self._bom_ref

    @property
    @serializable.xml_sequence(1)
    def patent_number(self) -> str:
        """
        The unique number assigned to the granted patent by the issuing authority.

        Returns:
            `str`
        """
        return self._patent_number

    @patent_number.setter
    def patent_number(self, patent_number: str) -> None:
        self._patent_number = patent_number

    @property
    @serializable.xml_sequence(2)
    def application_number(self) -> Optional[str]:
        """
        The unique number assigned to the patent application when it was filed with a patent office.

        Returns:
            `str` or `None`
        """
        return self._application_number

    @application_number.setter
    def application_number(self, application_number: Optional[str]) -> None:
        self._application_number = application_number

    @property
    @serializable.xml_sequence(3)
    def jurisdiction(self) -> str:
        """
        The jurisdiction or patent office, specified using WIPO ST.3 codes.

        Returns:
            `str`
        """
        return self._jurisdiction

    @jurisdiction.setter
    def jurisdiction(self, jurisdiction: str) -> None:
        self._jurisdiction = jurisdiction

    @property
    @serializable.xml_sequence(4)
    def priority_application(self) -> Optional[PriorityApplication]:
        """
        The priority application of this patent.

        Returns:
            `PriorityApplication` or `None`
        """
        return self._priority_application

    @priority_application.setter
    def priority_application(self, priority_application: Optional[PriorityApplication]) -> None:
        self._priority_application = priority_application

    @property
    @serializable.xml_sequence(5)
    def publication_number(self) -> Optional[str]:
        """
        The number assigned to the patent application once it is published.

        Returns:
            `str` or `None`
        """
        return self._publication_number

    @publication_number.setter
    def publication_number(self, publication_number: Optional[str]) -> None:
        self._publication_number = publication_number

    @property
    @serializable.xml_sequence(6)
    def title(self) -> Optional[str]:
        """
        The title of the patent, summarising the invention it protects.

        Returns:
            `str` or `None`
        """
        return self._title

    @title.setter
    def title(self, title: Optional[str]) -> None:
        self._title = title

    @property
    @serializable.xml_sequence(7)
    def abstract(self) -> Optional[str]:
        """
        A brief summary of the invention described in the patent.

        Returns:
            `str` or `None`
        """
        return self._abstract

    @abstract.setter
    def abstract(self, abstract: Optional[str]) -> None:
        self._abstract = abstract

    @property
    @serializable.type_mapping(serializable.helpers.XsdDate)
    @serializable.xml_sequence(8)
    def filing_date(self) -> Optional[date]:
        """
        The date the patent application was filed with the jurisdiction.

        Returns:
            `date` or `None`
        """
        return self._filing_date

    @filing_date.setter
    def filing_date(self, filing_date: Optional[date]) -> None:
        self._filing_date = filing_date

    @property
    @serializable.type_mapping(serializable.helpers.XsdDate)
    @serializable.xml_sequence(9)
    def grant_date(self) -> Optional[date]:
        """
        The date the patent was granted by the jurisdiction.

        Returns:
            `date` or `None`
        """
        return self._grant_date

    @grant_date.setter
    def grant_date(self, grant_date: Optional[date]) -> None:
        self._grant_date = grant_date

    @property
    @serializable.type_mapping(serializable.helpers.XsdDate)
    @serializable.xml_sequence(10)
    def patent_expiration_date(self) -> Optional[date]:
        """
        The date the patent expires.

        Returns:
            `date` or `None`
        """
        return self._patent_expiration_date

    @patent_expiration_date.setter
    def patent_expiration_date(self, patent_expiration_date: Optional[date]) -> None:
        self._patent_expiration_date = patent_expiration_date

    @property
    @serializable.xml_sequence(11)
    def patent_legal_status(self) -> PatentLegalStatus:
        """
        The current legal status of the patent or patent application, based on the WIPO ST.27 standard.

        Returns:
            `PatentLegalStatus`
        """
        return self._patent_legal_status

    @patent_legal_status.setter
    def patent_legal_status(self, patent_legal_status: PatentLegalStatus) -> None:
        self._patent_legal_status = patent_legal_status

    @property
    @serializable.json_name(_PatentAssigneesSerializationHelper.XML_ITEM)
    @serializable.xml_name(_PatentAssigneesSerializationHelper.XML_CONTAINER)
    @serializable.type_mapping(_PatentAssigneesSerializationHelper)
    @serializable.xml_sequence(12)
    def patent_assignees(self) -> 'SortedSet[PatentAssignee]':
        """
        Organisations or individuals to whom the patent rights are assigned. Supports joint ownership.

        Returns:
            Set of `OrganizationalEntity` or `OrganizationalContact`
        """
        return self._patent_assignees

    @patent_assignees.setter
    def patent_assignees(self, patent_assignees: Iterable[PatentAssignee]) -> None:
        self._patent_assignees = SortedSet(patent_assignees, key=_party_sort_key)

    @property
    @serializable.xml_array(serializable.XmlArraySerializationType.NESTED, 'reference')
    @serializable.xml_sequence(13)
    def external_references(self) -> 'SortedSet[ExternalReference]':
        """
        External references related to the patent.

        Returns:
            Set of `ExternalReference`
        """
        return self._external_references

    @external_references.setter
    def external_references(self, external_references: Iterable[ExternalReference]) -> None:
        self._external_references = SortedSet(external_references)

    def __comparable_tuple(self) -> _ComparableTuple:
        return _ComparableTuple((
            self.jurisdiction, self.patent_number, self.bom_ref.value,
            self.application_number, self.publication_number, self.patent_legal_status,
            self.title, self.abstract, self.filing_date, self.grant_date, self.patent_expiration_date,
            self.priority_application,
            _ComparableTuple(map(_party_sort_key, self.patent_assignees)),
            _ComparableTuple(self.external_references),
        ))

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Patent):
            return self.__comparable_tuple() == other.__comparable_tuple()
        return False

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, Patent):
            return self.__comparable_tuple() < other.__comparable_tuple()
        if isinstance(other, PatentFamily):
            return True  # self before any PatentFamily
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.__comparable_tuple())

    def __repr__(self) -> str:
        return f'<Patent bom-ref={self.bom_ref!r}, jurisdiction={self.jurisdiction!r}, ' \
            f'patent_number={self.patent_number!r}, legal_status={self.patent_legal_status}>'


@serializable.serializable_class(ignore_unknown_during_deserialization=True)
class PatentFamily:
    """
    A patent family is a group of related patent applications or granted patents that cover the same or similar
    invention.

    .. note::
        Introduced in CycloneDX v1.7

    .. note::
        See the CycloneDX Schema: https://cyclonedx.org/docs/1.7/xml/#type_patentFamilyType
    """

    def __init__(
        self, *,
        family_id: str,
        bom_ref: Optional[Union[str, BomRef]] = None,
        priority_application: Optional[PriorityApplication] = None,
        members: Optional[Iterable[BomRef]] = None,
        external_references: Optional[Iterable[ExternalReference]] = None,
    ) -> None:
        self._bom_ref = _bom_ref_from_str(bom_ref)
        self.family_id = family_id
        self.priority_application = priority_application
        self.members = members or ()
        self.external_references = external_references or ()

    @property
    @serializable.type_mapping(BomRef)
    @serializable.json_name('bom-ref')
    @serializable.xml_name('bom-ref')
    @serializable.xml_attribute()
    def bom_ref(self) -> BomRef:
        """
        An optional identifier which can be used to reference the patent family elsewhere in the BOM.
        Every `bom-ref` MUST be unique within the BOM.

        Returns:
            `BomRef`
        """
        return self._bom_ref

    @property
    @serializable.json_name('familyId')
    @serializable.xml_name('familyId')
    @serializable.xml_sequence(1)
    def family_id(self) -> str:
        """
        The unique identifier for the patent family.

        Returns:
            `str`
        """
        return self._family_id

    @family_id.setter
    def family_id(self, family_id: str) -> None:
        self._family_id = family_id

    @property
    @serializable.xml_sequence(2)
    def priority_application(self) -> Optional[PriorityApplication]:
        """
        The priority application of this patent family.

        Returns:
            `PriorityApplication` or `None`
        """
        return self._priority_application

    @priority_application.setter
    def priority_application(self, priority_application: Optional[PriorityApplication]) -> None:
        self._priority_application = priority_application

    @property
    @serializable.xml_array(serializable.XmlArraySerializationType.NESTED, 'ref')
    @serializable.xml_sequence(3)
    def members(self) -> 'SortedSet[BomRef]':
        """
        Patents or applications that belong to this family, each identified by a `bom-ref` pointing to a
        :class:`Patent` defined elsewhere in the BOM.

        Returns:
            Set of `BomRef`
        """
        return self._members

    @members.setter
    def members(self, members: Iterable[BomRef]) -> None:
        self._members = SortedSet(members)

    @property
    @serializable.xml_array(serializable.XmlArraySerializationType.NESTED, 'reference')
    @serializable.xml_sequence(4)
    def external_references(self) -> 'SortedSet[ExternalReference]':
        """
        External references related to the patent family.

        Returns:
            Set of `ExternalReference`
        """
        return self._external_references

    @external_references.setter
    def external_references(self, external_references: Iterable[ExternalReference]) -> None:
        self._external_references = SortedSet(external_references)

    def __comparable_tuple(self) -> _ComparableTuple:
        return _ComparableTuple((
            self.family_id, self.bom_ref.value,
            self.priority_application,
            _ComparableTuple(self.members),
            _ComparableTuple(self.external_references),
        ))

    def __eq__(self, other: object) -> bool:
        if isinstance(other, PatentFamily):
            return self.__comparable_tuple() == other.__comparable_tuple()
        return False

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, PatentFamily):
            return self.__comparable_tuple() < other.__comparable_tuple()
        if isinstance(other, Patent):
            return False  # self after any Patent
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.__comparable_tuple())

    def __repr__(self) -> str:
        return f'<PatentFamily bom-ref={self.bom_ref!r}, family_id={self.family_id!r}>'


@serializable.serializable_class(ignore_unknown_during_deserialization=True)
class PatentAssertion:
    """
    An assertion linking a patent or patent family to a component or service.
    This allows expression of ownership, licensing, third-party claims, and other legal relationships.

    .. note::
        Introduced in CycloneDX v1.7

    .. note::
        See the CycloneDX Schema: https://cyclonedx.org/docs/1.7/xml/#type_patentAssertionType
    """

    def __init__(
        self, *,
        assertion_type: PatentAssertionType,
        asserter: PatentAsserter,
        bom_ref: Optional[Union[str, BomRef]] = None,
        patent_refs: Optional[Iterable[BomRef]] = None,
        notes: Optional[str] = None,
    ) -> None:
        self._bom_ref = _bom_ref_from_str(bom_ref)
        self.assertion_type = assertion_type
        self.patent_refs = patent_refs or ()
        self.asserter = asserter
        self.notes = notes

    @property
    @serializable.type_mapping(BomRef)
    @serializable.json_name('bom-ref')
    @serializable.xml_name('bom-ref')
    @serializable.xml_attribute()
    def bom_ref(self) -> BomRef:
        """
        An optional identifier which can be used to reference the assertion elsewhere in the BOM.
        Every `bom-ref` MUST be unique within the BOM.

        Returns:
            `BomRef`
        """
        return self._bom_ref

    @property
    @serializable.xml_sequence(1)
    def assertion_type(self) -> PatentAssertionType:
        """
        The type of the assertion.

        Returns:
            `PatentAssertionType`
        """
        return self._assertion_type

    @assertion_type.setter
    def assertion_type(self, assertion_type: PatentAssertionType) -> None:
        self._assertion_type = assertion_type

    @property
    @serializable.json_name('patentRefs')
    @serializable.xml_name('patentRefs')
    @serializable.xml_array(serializable.XmlArraySerializationType.NESTED, 'bom-ref')
    @serializable.xml_sequence(2)
    def patent_refs(self) -> 'SortedSet[BomRef]':
        """
        References (`bom-ref`) to the :class:`Patent` or :class:`PatentFamily` associated with this assertion.

        Returns:
            Set of `BomRef`
        """
        return self._patent_refs

    @patent_refs.setter
    def patent_refs(self, patent_refs: Iterable[BomRef]) -> None:
        self._patent_refs = SortedSet(patent_refs)

    @property
    @serializable.type_mapping(_PatentAsserterSerializationHelper)
    @serializable.xml_sequence(3)
    def asserter(self) -> PatentAsserter:
        """
        The organisation, individual, or a reference to either, asserting the patent claim.

        Returns:
            `OrganizationalEntity`, `OrganizationalContact` or `BomRef`
        """
        return self._asserter

    @asserter.setter
    def asserter(self, asserter: PatentAsserter) -> None:
        self._asserter = asserter

    @property
    @serializable.xml_sequence(4)
    def notes(self) -> Optional[str]:
        """
        Additional notes or clarifications regarding the assertion.

        Returns:
            `str` or `None`
        """
        return self._notes

    @notes.setter
    def notes(self, notes: Optional[str]) -> None:
        self._notes = notes

    def __comparable_tuple(self) -> _ComparableTuple:
        return _ComparableTuple((
            self.assertion_type, self.bom_ref.value,
            _ComparableTuple(self.patent_refs),
            _party_sort_key(self.asserter),
            self.notes,
        ))

    def __eq__(self, other: object) -> bool:
        if isinstance(other, PatentAssertion):
            return self.__comparable_tuple() == other.__comparable_tuple()
        return False

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, PatentAssertion):
            return self.__comparable_tuple() < other.__comparable_tuple()
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.__comparable_tuple())

    def __repr__(self) -> str:
        return f'<PatentAssertion bom-ref={self.bom_ref!r}, assertion_type={self.assertion_type}, ' \
            f'asserter={self.asserter!r}>'


PatentOrFamily = Union[Patent, PatentFamily]
"""Type alias: an item of :attr:`cyclonedx.model.definition.Definitions.patents`."""


class _PatentsRepositorySerializationHelper(serializable.helpers.BaseHelper):
    """  THIS CLASS IS NON-PUBLIC API  """

    @classmethod
    def json_normalize(cls, o: Iterable[PatentOrFamily], *,
                       view: Optional[type[serializable.ViewType]],
                       **__: Any) -> Optional[list[Any]]:
        items = [json_loads(p.as_json(view_=view)) for p in o]  # type:ignore[union-attr]
        return items or None

    @classmethod
    def json_denormalize(cls, o: list[dict[str, Any]], **__: Any) -> list[PatentOrFamily]:
        patents: list[PatentOrFamily] = []
        for p in o:
            if 'familyId' in p:
                patents.append(PatentFamily.from_json(p))  # type:ignore[attr-defined]
            elif 'patentNumber' in p:
                patents.append(Patent.from_json(p))  # type:ignore[attr-defined]
            else:
                raise CycloneDxDeserializationException(f'unexpected patent: {p!r}')
        return patents

    @classmethod
    def xml_normalize(cls, o: Iterable[PatentOrFamily], *,
                      element_name: str,
                      view: Optional[type[serializable.ViewType]],
                      xmlns: Optional[str],
                      **__: Any) -> Optional[Element]:
        elem = Element(element_name)
        assignees_container = _xml_tag(_PatentAssigneesSerializationHelper.XML_CONTAINER, xmlns)
        for p in o:
            if isinstance(p, Patent):
                pe: Element = p.as_xml(  # type:ignore[attr-defined]
                    view_=view, as_string=False, element_name='patent', xmlns=xmlns)
                # unwrap the temporary container - see `_PatentAssigneesSerializationHelper`
                for i, child in enumerate(list(pe)):
                    if child.tag == assignees_container:
                        pe.remove(child)
                        for j, assignee in enumerate(child):
                            pe.insert(i + j, assignee)
                        break
                elem.append(pe)
            elif isinstance(p, PatentFamily):
                elem.append(p.as_xml(  # type:ignore[attr-defined]
                    view_=view, as_string=False, element_name='patentFamily', xmlns=xmlns))
            else:
                raise SerializationOfUnexpectedValueException(f'unexpected patent: {p!r}')
        return elem if len(elem) > 0 else None

    @staticmethod
    def __xml_wrap_assignees(p: Element, default_ns: Optional[str]) -> Element:
        # wrap the repeated assignees in a temporary container - see `_PatentAssigneesSerializationHelper`
        item_tag = _PatentAssigneesSerializationHelper.XML_ITEM
        if not any(_xml_local_tag(c, default_ns) == item_tag for c in p):
            return p
        wrapped = Element(p.tag, p.attrib)
        container: Optional[Element] = None
        for c in p:
            if _xml_local_tag(c, default_ns) == item_tag:
                if container is None:
                    container = Element(_xml_tag(_PatentAssigneesSerializationHelper.XML_CONTAINER, default_ns))
                    wrapped.append(container)
                container.append(c)
            else:
                wrapped.append(c)
        return wrapped

    @classmethod
    def xml_denormalize(cls, o: Element, *,
                        default_ns: Optional[str],
                        **__: Any) -> list[PatentOrFamily]:
        patents: list[PatentOrFamily] = []
        for p in o:
            tag = _xml_local_tag(p, default_ns)
            if tag == 'patent':
                patents.append(Patent.from_xml(  # type:ignore[attr-defined]
                    cls.__xml_wrap_assignees(p, default_ns), default_ns))
            elif tag == 'patentFamily':
                patents.append(PatentFamily.from_xml(p, default_ns))  # type:ignore[attr-defined]
            else:
                raise CycloneDxDeserializationException(f'unexpected patent: {p!r}')
        return patents
