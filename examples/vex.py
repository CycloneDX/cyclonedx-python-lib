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

"""Record a Vulnerability Exploitability eXchange (VEX) assessment for a specific build."""

from cyclonedx.model.bom import Bom
from cyclonedx.model.component import Component, ComponentType
from cyclonedx.model.impact_analysis import ImpactAnalysisJustification, ImpactAnalysisState
from cyclonedx.model.vulnerability import BomTarget, Vulnerability, VulnerabilityAnalysis
from cyclonedx.output import make_outputter
from cyclonedx.schema import OutputFormat, SchemaVersion

bom = Bom()

# Use an explicit, unique bom-ref so the assessment points to this exact build.
library = Component(
    type=ComponentType.LIBRARY,
    name='example-reader',
    version='1.2.0',
    bom_ref='example-reader-1.2.0-minimal',
)
bom.components.add(library)

# In this fictional advisory, only the optional PDF reader is affected.
# The build manifest confirms that this build omits the module.
bom.vulnerabilities.add(Vulnerability(
    id='EXAMPLE-2026-001',
    affects=[BomTarget(ref=str(library.bom_ref))],
    analysis=VulnerabilityAnalysis(
        state=ImpactAnalysisState.NOT_AFFECTED,
        justification=ImpactAnalysisJustification.CODE_NOT_PRESENT,
        detail='The minimal build excludes the optional PDF reader module.',
    ),
))

outputter = make_outputter(bom, OutputFormat.JSON, SchemaVersion.V1_6)
print(outputter.output_as_string(indent=2))
