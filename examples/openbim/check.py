"""Compare the synthetic IFC/IDS result with the mock skill and report fixtures."""

import json
from pathlib import Path
import unittest

import ifcopenshell
from ifcopenshell.util.element import get_pset
from ifcopenshell.validate import json_logger, validate
from ifctester import ids
from xmlschema import XMLSchema


HERE = Path(__file__).resolve().parent


class WallInformationTest(unittest.TestCase):
    def test_w01(self):
        model = ifcopenshell.open(str(HERE / "walls.ifc"))
        log = json_logger()
        validate(model, log)
        self.assertEqual(log.statements, [])

        # Validate/decode with local schemas only. IfcTester 0.8.5 drops
        # @identifier when constructing Specification from the decoded XML.
        xsd = XMLSchema(Path(ids.__file__).with_name("ids.xsd"), allow="local")
        data = xsd.decode(
            HERE / "walls.ids", validation="strict", strip_namespaces=True,
            namespaces={"": "http://standards.buildingsmart.org/IDS"},
        )
        self.assertEqual(data["specifications"]["specification"][0]["@identifier"], "W01")
        rules = ids.Ids().parse(data)
        rules.validate(model)
        (spec,) = rules.specifications
        self.assertIn(model.schema_identifier, spec.ifcVersion)
        self.assertEqual(len(spec.requirements), 1)
        self.assertFalse(spec.status)
        self.assertEqual(len(spec.applicable_entities), 12)
        walls = model.by_type("IfcWall")
        self.assertEqual(set(walls), set(spec.applicable_entities))
        failed = {wall.GlobalId for wall in spec.failed_entities}
        page = json.loads((HERE.parent / "ids-page.json").read_text(encoding="utf-8"))
        rows = page["output"]["rows"]
        self.assertEqual(failed, {row["subject"] for row in rows})
        self.assertEqual(len(failed), 2)
        for row in rows:
            wall = model.by_guid(row["subject"])
            value = get_pset(wall, "Pset_WallCommon", "FireRating")
            self.assertIn(value, (None, ""))
            reason = "absent" if value is None else "empty"
            self.assertEqual(row["detail"], f"Pset_WallCommon.FireRating is {reason}")
            self.assertEqual((row["rule"], row["outcome"]), ("W01", "fail"))

        case = HERE.parents[1] / "skills/ifc-ids-check/examples/case.json"
        expected = json.loads(case.read_text(encoding="utf-8"))["output"]
        self.assertEqual(expected, {
            "report_id": page["input"]["report_id"],
            "checked": len(spec.applicable_entities),
            "failed": len(failed),
            "skipped": len(set(walls) - set(spec.applicable_entities)),
            "verdict": "pass" if spec.status else "fail",
        })


if __name__ == "__main__":
    unittest.main()
