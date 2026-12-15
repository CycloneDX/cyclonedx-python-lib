.. # Licensed under the Apache License, Version 2.0 (the "License");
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

Examples
========

Complex Serialize
-----------------

.. literalinclude:: ../examples/complex_serialize.py
  :language: python
  :linenos:


Complex Deserialize
-------------------

.. literalinclude:: ../examples/complex_deserialize.py
  :language: python
  :linenos:


Complex Validation
------------------

.. literalinclude:: ../examples/complex_validation.py
  :language: python
  :linenos:


Record a VEX assessment for a component
---------------------------------------

A Vulnerability Exploitability eXchange (VEX) assessment describes how a
vulnerability affects a particular product or build. In this example, the
component's ``bom-ref`` links the build to the vulnerability through
``affects[].ref``. The ``analysis`` explains why the build is unaffected.
Use ``in_triage`` while the investigation is still in progress.

.. literalinclude:: ../examples/vex.py
  :language: python
  :linenos:
