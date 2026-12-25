"""Synthetic unit and integration tests; no historical catalogue is used."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from makran.catalogue.parser import parse_catalogue, split_record
from makran.data.io import verified_bytes, write_new_run
from makran.data.pipeline import preflight, run
from makran.depth.analysis import summarize_depth
from makran.magnitude.gr import bootstrap_b, fit_b, frequency_distribution, goodness_of_fit, maximum_curvature
from makran.magnitude.selection import select_magnitude
from makran.processing.catalogue import process_events
from makran.temporal.analysis import annual_selected

RAW = b"EVENTID,TYPE,AUTHOR,DATE,TIME,LAT,LON,DEPTH,DEPFIX,AUTHOR,TYPE,MAG\n1,ke,ISC,2020-01-01,01:02:03,25,60,10,TRUE,ISC,mb,4.0,GCMT,MW,4.5\n2,se,ISC,2020-02-01,01:02:03,25,60,12,,ISC,mb,3.8\n3,km,ISC,2020-02-01,01:02:03,25,60,12,,ISC,mb,3.8\n"
CAT = b"event_id,event_type,origin_date,depth_km,depfix,selected_magnitude,selected_magnitude_type,selected_magnitude_author,selected_report_index\n1,ke,2020-01-01,10,TRUE,4.5,MW,GCMT,2\n2,se,2020-02-01,12,,3.8,mb,ISC,1\n"


class ModularTests(unittest.TestCase):
    def test_failed_stage_logging_does_not_include_private_input_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = {"output_root": ".", "output_dir": "run", "inputs": {}}
            with self.assertLogs("makran.pipeline", level="INFO") as captured:
                with self.assertRaises(ValueError):
                    run(config, root, "week2")
            self.assertIn("failed", captured.output[-1])
            self.assertNotIn(folder, " ".join(captured.output))

    def test_split_and_invalid_header(self):
        fields, slots, trailing = split_record(["1"] * 9 + ["a", "mb", "4", ""])
        self.assertEqual((len(fields), slots, trailing), (9, [("a", "mb", "4")], True))
        with self.assertRaises(ValueError):
            parse_catalogue(b"bad,header\n")

    def test_selection_rules(self):
        selected = select_magnitude("ISC", [("ISC", "mb", "4.0"), ("GCMT", "MW", "4.5")])
        self.assertEqual((selected["selected_magnitude_author"], selected["selected_report_index"]), ("GCMT", 2))
        selected = select_magnitude("", [("IDC", "mb1", "6"), ("IDC", "mb", "3")])
        self.assertEqual(selected["selected_magnitude"], "3")
        selected = select_magnitude("NEIC", [("NEIC", "Mwc", "6"), ("NEIC", "Mww", "5")])
        self.assertEqual(selected["selected_magnitude_type"], "Mww")

    def test_processing_and_depth(self):
        records, counts = process_events(parse_catalogue(RAW))
        self.assertEqual((counts["retained"], counts["explosions"]), (2, 1))
        result = summarize_depth(records)
        self.assertEqual(result["primary"]["median_km"], 11)
        self.assertEqual(result["excluding_explicit_fixed"]["count"], 1)
        self.assertEqual(result["primary"]["depth_10km_count"], 1)

    def test_gr(self):
        values = [4.0, 4.1, 4.1, 4.2]
        distribution = frequency_distribution(values)
        self.assertEqual([row["cumulative_count"] for row in distribution], [4, 3, 1])
        self.assertEqual(fit_b(values, 4.0)["n"], 4)
        self.assertTrue(goodness_of_fit(values))
        self.assertEqual(maximum_curvature(values), [4.1000000000000005])
        self.assertEqual(bootstrap_b(values, 4.0, 20), bootstrap_b(values, 4.0, 20))
        with self.assertRaises(ValueError):
            frequency_distribution([float("nan")])

    def test_temporal_filter(self):
        rows = [{"origin_date": "2020-01-01", "event_type": "se", "selected_magnitude": "3.8", "selected_magnitude_type": "mb", "selected_magnitude_author": "ISC"},
                {"origin_date": "2020-03-01", "event_type": "ke", "selected_magnitude": "4.0", "selected_magnitude_type": "mb", "selected_magnitude_author": "ISC"}]
        self.assertEqual(annual_selected(rows)[0]["n_events"], 2)
        self.assertEqual(annual_selected(rows, True)[0]["n_events"], 1)

    def test_hash_and_output_safety(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input"
            source.write_bytes(b"fixture")
            digest = hashlib.sha256(b"fixture").hexdigest()
            self.assertEqual(verified_bytes(source, digest), b"fixture")
            with self.assertRaises(ValueError):
                verified_bytes(source, "0" * 64)
            out = root / "out"
            write_new_run(out, {"summary.json": {"value": 1}}, root)
            with self.assertRaises(FileExistsError):
                write_new_run(out, {"summary.json": {"value": 2}}, root)
            self.assertEqual(json.loads((out / "summary.json").read_text())["value"], 1)

    def test_stages_and_missing_dependencies(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw = root / "raw.csv"
            raw.write_bytes(RAW)
            config = {"output_root": ".", "output_dir": "run", "inputs": {"raw": {"path": "raw.csv", "sha256": hashlib.sha256(RAW).hexdigest()}}}
            with self.assertRaisesRegex(ValueError, "sample_counts"):
                preflight(config, root, "week3")
            self.assertFalse((root / "run").exists())
            with self.assertRaisesRegex(ValueError, "Week 1"):
                preflight(config, root, "week1")
            run(config, root, "week2")
            self.assertTrue((root / "run" / "week2_summary.json").exists())
            metadata = json.loads((root / "run" / "run_metadata.json").read_text())
            self.assertEqual(metadata["input_identifiers"], ["raw"])
            self.assertEqual(metadata["verified_sha256"]["raw"], hashlib.sha256(RAW).hexdigest())
            self.assertEqual(metadata["sample_definitions"]["P-SE"], "P excluding event type se")
            self.assertEqual(metadata["software_version"], "unreleased")

    def test_complete_synthetic_sequence(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw_hash = hashlib.sha256(RAW).hexdigest()
            cat_hash = hashlib.sha256(CAT).hexdigest()
            inputs = {"raw": RAW, "catalogue": CAT,
                      "annual_counts": b"year,total_earthquakes,suspected_earthquakes,other_earthquake_types,is_partial_year\n2020,2,1,1,True\n",
                      "sample_counts": b"sample_type,total_events\nprimary_mb_isc,1\nprimary_sensitivity_mb_isc,0\nsecondary_ml_dsn_teh,0\nsecondary_sensitivity_ml_dsn_teh,0\n",
                      "decisions": f"{raw_hash} {cat_hash}".encode(), "provenance": raw_hash.encode()}
            config = {"output_root": ".", "output_dir": "run", "inputs": {}}
            for name, payload in inputs.items():
                (root / name).write_bytes(payload)
                config["inputs"][name] = {"path": name, "sha256": hashlib.sha256(payload).hexdigest()}
            run(config, root, "all")
            summary = json.loads((root / "run" / "week3_summary.json").read_text())
            self.assertEqual(summary["isc_mb_availability"], {"available": 2, "selected": 1, "available_not_selected": 1})
            self.assertEqual(summary["depth"]["explicit_fixed_count"], 1)

    def test_bad_hash_stops_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "raw.csv").write_bytes(RAW)
            config = {"output_root": ".", "output_dir": "run", "inputs": {"raw": {"path": "raw.csv", "sha256": "0" * 64}}}
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                run(config, root, "week2")
            self.assertFalse((root / "run").exists())

    def test_week3_requires_raw_before_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = {"output_dir": "run", "inputs": {}}
            with self.assertRaisesRegex(ValueError, "raw: required input path is missing"):
                run(config, root, "week3")
            self.assertFalse((root / "run").exists())


if __name__ == "__main__":
    unittest.main()
