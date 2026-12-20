"""One quantity label governs every attached progress measure, in both import modes."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from examples.workbench import manifest_demo as demo, pc, proof, trial
from servers import workbench_input as single, workbench_manifest as batch
from servers.storage import encode


def _inputs():
    packet = trial.packet(demo.TOOL, pc.cases()[demo.TOOL])
    content = {}
    config = dict(profile=batch.PROFILE, tool=demo.TOOL, mode="sample", project=pc.SCOPE["project"],
                  period_start=pc.SCOPE["period_start"], as_of=pc.SCOPE["as_of"], revision="A",
                  reason="Đối chiếu riêng đơn vị khối lượng", required=[], tables=[], previous=None)
    for asset, (keys, amounts, recipient, links) in demo.TABLES.items():
        data = packet["assets"][asset]
        name = data["table"]
        rows = demo._source(data["rows"], amounts)
        if name == "Progress":
            rows[-1].update(Gross=145000000, Rework=5000, Revision="B")
        path = name + ".json"
        content[path] = encode(rows)
        source = dict(name=path, sheet=None, authorized=True, revision="A", sha256=sha256(content[path]).hexdigest())
        columns = [dict(source=k, target=k, type="number" if k in amounts else "unit" if k == "Unit"
                        else "date" if k == "Day" else "text") for k in rows[0]]
        unit = {"column": "Unit", "from": "mm²", "to": "m²", "rule": "mm2_to_m2", "fields": list(amounts)}
        table = dict(name=name, asset=asset, path=["rows"], key=keys, source=source, recipient=recipient,
                     columns=columns, units=[unit], depends_on=links)
        if "Day" in rows[0]:
            table["day_field"] = "Day"
        config["required"].append(name)
        config["tables"].append(table)
    return config, packet, content


def _import(config, packet, contents, table, multiple):
    """Exercise the public importer without creating files or touching a real project."""
    map_config = {k: table[k] for k in ("asset", "path", "columns", "source", "units")}
    map_config.update(profile="workbench-input-v1", tool=demo.TOOL, project=config["project"], as_of=config["as_of"])
    raw = encode(packet)
    files = dict(contents, **{"packet.json": raw, "map.json": encode(map_config),
                               "manifest.json": encode(dict(config, template_sha256=sha256(raw).hexdigest()))})
    root = Path.cwd()
    args = (dict(manifest=root / "manifest.json") if multiple else
            dict(mapping=root / "map.json", source=root / table["source"]["name"]))
    exported = []

    def capture(path, doc, *unused):
        exported.append(json.loads(doc))
        return {"packet": path.name}

    with patch.object(single, "_read", side_effect=lambda path, limit: files[path.name]), \
            patch.object(single, "_write_pair", side_effect=capture), patch.object(batch, "_publish", side_effect=capture):
        result = single.run(root / "packet.json", output=root / "new.json", **args)
    return result, exported


class QuantityUnits(unittest.TestCase):
    def setUp(self):
        self.config, self.packet, self.contents = _inputs()
        self.diary = self.config["tables"][2]

    def blocked(self, table, code):
        for multiple in (False, True):
            with self.subTest(manifest=multiple, table=table["name"]):
                result, exported = _import(self.config, self.packet, self.contents, table, multiple)
                self.assertFalse(result["valid"])
                self.assertFalse(exported)
                self.assertEqual(result["errors"][0]["error"], code)

    def test_area_units_apply_to_rework_and_gross_in_both_modes(self):
        for multiple in (False, True):
            result, exported = _import(self.config, self.packet, self.contents, self.diary, multiple)
            self.assertTrue(result["valid"], result["errors"])
            packet, = exported
            row = packet["assets"]["pc-diary"]["rows"][-1]
            self.assertEqual((row["Unit"], row["Gross"], row["Rework"]), ("m²", 145, 0.005))
            # Independent sum: 4 x 120 + (145,000,000 - 5,000) / 1,000,000.
            summary = proof.invoke(demo.TOOL, packet)["summary"]
            self.assertEqual((summary["actual"], summary["rework"], summary["accepted"]), (624.995, 0.005, 540))
            self.assertEqual(summary["remaining"], 375.005)

    def test_separate_length_rule_cannot_convert_an_area(self):
        for name in ("Gross", "Rework"):
            self.diary["units"] = [
                {"column": "Unit", "from": "mm²", "to": "m²", "rule": "mm2_to_m2",
                 "fields": ["Gross" if name == "Rework" else "Rework"]},
                {"column": None, "from": "mm", "to": "m", "rule": "mm_to_m", "fields": [name]},
            ]
            self.blocked(self.diary, "INCONSISTENT_QUANTITY_UNIT")

    def test_text_and_omitted_conversion_do_not_skip_rework_check(self):
        self.diary["units"][0]["fields"].remove("Rework")
        self.blocked(self.diary, "MISSING_UNIT_RULE")
        self.diary["columns"][-1]["type"] = "text"
        self.blocked(self.diary, "INCONSISTENT_QUANTITY_UNIT")
        self.diary["columns"].pop()
        self.packet["assets"]["pc-diary"]["rows"] = []
        self.blocked(self.diary, "MISSING_QUANTITY_COLUMN")

    def test_missing_source_label_never_turns_into_a_fixed_unit(self):
        for table in self.config["tables"]:
            with self.subTest(name=table["name"]):
                original = deepcopy(table)
                table["columns"][3]["type"] = "text"
                table["units"][0]["column"] = None
                self.blocked(table, "EXPECTED_UNIT_COLUMN")
                table["columns"].pop(3)
                self.blocked(table, "EXPECTED_UNIT_COLUMN")
                table.update(original)

    def test_extra_unit_label_cannot_absorb_shared_quantity(self):
        self.diary["columns"][1]["type"] = "unit"
        self.diary["units"][0]["fields"] = ["Gross"]
        self.diary["units"].append({"column": "BOQ", "from": "W01", "to": "W01",
                                    "rule": "identity", "fields": ["Rework"]})
        self.blocked(self.diary, "INCONSISTENT_QUANTITY_UNIT")

    def test_period_amounts_cannot_use_a_time_rule(self):
        amounts = ["Approved", "planned", "actual", "accepted", "rework"]
        columns = [dict(source="Unit", target="Unit", type="unit"),
                   *[dict(source=k, target=k, type="number") for k in amounts],
                   dict(source="RemainingMin", target="RemainingMin", type="integer")]
        config = dict(tool="project_controls_reconcile_periods", columns=columns,
                      units=[{"column": "Unit", "from": "mm²", "to": "m²", "rule": "mm2_to_m2",
                              "fields": amounts},
                             {"column": None, "from": "min", "to": "min", "rule": "identity",
                              "fields": ["RemainingMin"]}])
        factors, _ = single._units(config)
        self.assertEqual(factors["RemainingMin"], 1)
        self.assertEqual(str(factors["rework"]), "0.000001")
        config["units"][1]["fields"].append(amounts.pop())
        with self.assertRaisesRegex(ValueError, "INCONSISTENT_QUANTITY_UNIT"):
            single._units(config)

    def test_localized_headers_and_numeric_text_remain_supported(self):
        folder = Path(demo.__file__).parent
        original = json.loads((folder / "column-map.json").read_bytes())
        table = dict(self.diary, **{k: original[k] for k in ("columns", "units", "source")})
        filename = table["source"]["name"]
        result, docs = _import(self.config, self.packet, {filename: (folder / filename).read_bytes()}, table, False)
        self.assertTrue(result["valid"], result["errors"])
        last = docs[0]["assets"]["pc-diary"]["rows"][-1]
        self.assertEqual((last["Gross"], last["Rework"], last["Unit"]), ("145", "5", "m²"))
        self.assertEqual(proof.invoke(demo.TOOL, docs[0])["summary"]["actual"], 620)
