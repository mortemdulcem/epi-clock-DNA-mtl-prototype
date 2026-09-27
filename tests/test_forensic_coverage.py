# -*- coding: utf-8 -*-
"""forensic_coverage paketi icin birim testleri. Harici bagimlilik gerektirmez."""
import math
import unittest

from forensic_coverage import (accurate_mass as am, metabolite_rules as mr,
                               physchem as pc, retention_time as rt,
                               crm_registry as cr, panel_coverage as pcv,
                               matrix_stability as ms, detection_window as dw,
                               legal_status as ls, emergence_prior as ep,
                               uncertainty as un, suspect_screening as ss,
                               integration as ig)


class TestAccurateMass(unittest.TestCase):
    def test_parse_and_mass(self):
        self.assertEqual(am.parse_formula("C24H23NO"),
                         {"C": 24, "H": 23, "N": 1, "O": 1})
        # JWH-018 monoizotopik kutle ~341,178
        self.assertAlmostEqual(am.monoisotopic_mass("C24H23NO"), 341.1780, places=3)

    def test_adduct(self):
        self.assertAlmostEqual(am.adduct_mz("C24H23NO", "[M+H]+"), 342.1852, places=3)

    def test_rdbe(self):
        self.assertAlmostEqual(am.rdbe("C24H23NO"), 14.0, places=6)

    def test_isotope_chlorine(self):
        pat = am.isotope_pattern("C10H10Cl2", max_peaks=3)
        m2 = [a for d, a in pat if abs(d - 1.997) < 0.02]
        self.assertTrue(m2 and 0.55 < m2[0] < 0.72)  # Cl2 M+2 ~%65

    def test_bad_formula(self):
        with self.assertRaises(am.FormulaError):
            am.parse_formula("C24Xx3")


class TestMetabolites(unittest.TestCase):
    def test_hydroxylation_adds_oxygen(self):
        mets = mr.predict_metabolites("C21H28FN3O3", generations=1)
        self.assertTrue(any(m.route == "hydroxylation" for m in mets))

    def test_defluorination_removes_f(self):
        mets = {m.route: m for m in mr.predict_metabolites("C21H28FN3O3", generations=1)}
        d = mets.get("oxidative_defluorination")
        self.assertIsNotNone(d)
        self.assertNotIn("F", am.parse_formula(d.formula))

    def test_priority_nonempty(self):
        self.assertTrue(len(mr.priority_metabolites("C21H28FN3O3", top=4)) > 0)


class TestRetentionTime(unittest.TestCase):
    def test_requires_calibration(self):
        with self.assertRaises(RuntimeError):
            rt.QSRRModel().predict(4.0)

    def test_fit_quality(self):
        m = rt.fit([2.0, 3.0, 4.0, 5.0], [4.0, 6.0, 8.0, 10.0])
        self.assertAlmostEqual(m.slope, 2.0, places=6)
        self.assertGreater(m.r2, 0.999)


class TestCRM(unittest.TestCase):
    def test_unknown_defaults_to_screening_only(self):
        reg = cr.CRMRegistry()
        r = reg.get("HIC-YOK")
        self.assertIs(r.status, cr.CRMStatus.UNKNOWN)
        self.assertIs(r.confirmation, cr.ConfirmationLevel.SCREENING_ONLY)

    def test_procurement_excludes_in_house(self):
        reg = cr.CRMRegistry([cr.CRMRecord("X", "C2H6", cr.CRMStatus.IN_HOUSE)])
        self.assertEqual(reg.procurement_list(["X"]), [])


class TestPanelCoverage(unittest.TestCase):
    def test_no_data_is_unknown_not_invented(self):
        pv = pcv.PanelCoverage()
        r = pv.assess("X", "C2H6")
        self.assertIs(r.coverage, pcv.Coverage.UNKNOWN)
        self.assertIsNone(r.cross_reactivity_pct)

    def test_low_cross_reactivity_means_add_to_panel(self):
        pv = pcv.PanelCoverage([pcv.KitDeclaration("K", "X", 3.0)])
        self.assertIs(pv.assess("X").coverage, pcv.Coverage.NOT_COVERED)


class TestStability(unittest.TestCase):
    def test_missing_data_flagged(self):
        a = ms.StabilityModel().assess("sk", ms.Matrix.BLOOD_PM, 3.0)
        self.assertFalse(a.data_available)
        self.assertIsNone(a.remaining_fraction)

    def test_decay_math(self):
        m = ms.StabilityModel([ms.StabilityParam("sk", ms.Matrix.BLOOD_PM,
                                                 half_life_days=2.0)])
        a = m.assess("sk", ms.Matrix.BLOOD_PM, 2.0)
        self.assertAlmostEqual(a.remaining_fraction, 0.5, places=6)


class TestDetectionWindow(unittest.TestCase):
    def test_window_scales_with_half_life(self):
        pk = dw.PKParams("X", half_life_h=4.0, vd_l_per_kg=5.0)
        w = dw.detection_window(pk, dose_mg=5.0, lod_ng_ml=1.0)
        self.assertGreater(w.window_h, 0)

    def test_below_lod(self):
        pk = dw.PKParams("X", half_life_h=4.0, vd_l_per_kg=100.0)
        w = dw.detection_window(pk, dose_mg=0.001, lod_ng_ml=100.0)
        self.assertEqual(w.window_h, 0.0)


class TestLegal(unittest.TestCase):
    def test_not_listed_wording(self):
        reg = ls.LegalRegistry([ls.LegalRecord("X", ls.LegalStatus.NOT_LISTED)])
        self.assertIn("hukuki nitelendirme", reg.get("X").reporting_obligation)


class TestEmergence(unittest.TestCase):
    def test_easy_potent_precedented_ranks_above_exotic(self):
        a = ep.VariantEvidence("kolay", synthetic_steps=1, precursor_controlled=False,
                               structural_distance_to_scheduled=0.1,
                               predicted_potency_norm=0.9, scaffold_seizure_count=40)
        b = ep.VariantEvidence("egzotik", synthetic_steps=9, precursor_controlled=True,
                               structural_distance_to_scheduled=0.9,
                               predicted_potency_norm=0.05, scaffold_seizure_count=0)
        r = ep.rank_variants([b, a])
        self.assertEqual(r[0].identifier, "kolay")

    def test_missing_inputs_lower_confidence(self):
        s = ep.score_variant(ep.VariantEvidence("bos"))
        self.assertEqual(s.confidence, "dusuk")
        self.assertEqual(len(s.missing), 5)


class TestUncertainty(unittest.TestCase):
    def test_rss_combination(self):
        b = un.UncertaintyBudget("X", "kan")
        b.add("a", 3.0); b.add("b", 4.0)
        self.assertAlmostEqual(b.combined_pct, 5.0, places=6)
        self.assertAlmostEqual(b.expanded_pct, 10.0, places=6)

    def test_inconclusive_when_interval_spans_cutoff(self):
        b = un.UncertaintyBudget("X", "kan"); b.add("a", 20.0)
        self.assertIn("KARARSIZ", b.decision(0.52, 0.50)["verdict"])


class TestSuspectScreening(unittest.TestCase):
    def test_builds_parent_and_metabolites(self):
        bl = ss.SuspectScreeningBuilder()
        rows = bl.build([ss.VariantInput("X", "C21H28FN3O3")])
        self.assertTrue(any(r.analyte_role == "ana bilesik" for r in rows))
        self.assertTrue(any(r.analyte_role == "metabolit" for r in rows))

    def test_inclusion_list_fields(self):
        bl = ss.SuspectScreeningBuilder()
        inc = bl.inclusion_list([ss.VariantInput("X", "C21H28FN3O3")], max_entries=3)
        self.assertTrue(all("mz" in e and "polarity" in e for e in inc))


class TestIntegration(unittest.TestCase):
    def test_platform_probe_never_raises(self):
        self.assertIsInstance(ig.platform_available(), dict)

    def test_markush_conversion_skips_formula_less(self):
        got = ig.from_markush_variants([{"formula": "C2H6"}, {"identifier": "yok"}])
        self.assertEqual(len(got), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
