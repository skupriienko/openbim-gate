"""Shared fixtures for ifc43-ids-openbim-gate test suite."""

from __future__ import annotations

import pytest

SAMPLE_IFC_STEP = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [IFC4X3_ADD2]'),'2;1');
FILE_NAME('sample.ifc','2026-04-15T10:00:00',('Architect'),('Studio'),'OpenBIM','Exporter','');
FILE_SCHEMA(('IFC4X3_ADD2'));
ENDSEC;
DATA;
#10=IFCWALL('2O2Fr$t4X7Zf8NOew3FLOH',$,'Wall-01',$,$,$,$,'W-01',.STANDARD.);
#20=IFCPROPERTYSINGLEVALUE('FireRating',$,IFCLABEL('REI60'),$);
#21=IFCPROPERTYSINGLEVALUE('IsExternal',$,IFCBOOLEAN(.T.),$);
#22=IFCPROPERTYSET('3O2Fr$t4X7Zf8NOew3FL01',$,'Pset_WallCommon',$,(#20,#21));
#23=IFCRELDEFINESBYPROPERTIES('4O2Fr$t4X7Zf8NOew3FL02',$,$,$,(#10),#22);
#30=IFCCLASSIFICATION('Uniclass','2024',$,'Uniclass 2015',$,$,$);
#31=IFCCLASSIFICATIONREFERENCE($,'EF_25_10','Uniclass',#30,$,$);
#32=IFCRELASSOCIATESCLASSIFICATION('5O2Fr$t4X7Zf8NOew3FL03',$,$,$,(#10),#31);
#40=IFCMATERIAL('Reinforced Concrete',$,$);
#41=IFCRELASSOCIATESMATERIAL('6O2Fr$t4X7Zf8NOew3FL04',$,$,$,(#10),#40);
ENDSEC;
END-ISO-10303-21;
"""

SAMPLE_IDS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<ids xmlns="http://standards.buildingsmart.org/IDS"
     xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <info>
    <title>IFC 4.3 Wall Fire &amp; Material Delivery Spec</title>
  </info>
  <specifications>
    <specification name="Walls-Fire-Classification-Material" ifcVersion="IFC4X3_ADD2">
      <applicability>
        <entity>
          <name><simpleValue>IFCWALL</simpleValue></name>
          <predefinedType><simpleValue>STANDARD</simpleValue></predefinedType>
        </entity>
      </applicability>
      <requirements>
        <property dataType="IFCLABEL">
          <propertySet><simpleValue>Pset_WallCommon</simpleValue></propertySet>
          <baseName><simpleValue>FireRating</simpleValue></baseName>
          <value>
            <xs:restriction base="xs:string">
              <xs:pattern value="REI(30|60|90|120)"/>
            </xs:restriction>
          </value>
        </property>
        <classification>
          <system><simpleValue>Uniclass</simpleValue></system>
          <value>
            <xs:restriction base="xs:string">
              <xs:pattern value="EF_25_.*"/>
            </xs:restriction>
          </value>
        </classification>
        <material>
          <value><simpleValue>Reinforced Concrete</simpleValue></value>
        </material>
      </requirements>
    </specification>
  </specifications>
</ids>
"""


@pytest.fixture
def sample_ifc_step() -> str:
    """Return a valid IFC 4.3 STEP model."""
    return SAMPLE_IFC_STEP


@pytest.fixture
def sample_ids_xml() -> str:
    """Return a valid buildingSMART IDS 1.0 XML specification."""
    return SAMPLE_IDS_XML
