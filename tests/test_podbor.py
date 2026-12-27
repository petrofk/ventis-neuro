import copy, json, math, pathlib, random, sys, unittest
S = pathlib.Path(__file__).resolve().parent.parent / "skills/ventis-neuro"
sys.path.insert(0, str(S / "scripts"))
import podbor as p
PRIMER = json.loads((S / "assets/primer.json").read_text("utf-8"))
tov = lambda: p.zagruzit_ceny(True)[0]
kol = lambda z: {x["kod"]: x["kol"] for x in z["spec"]}


class T(unittest.TestCase):
    def proverit(self, z):
        self.assertEqual(z["itogo"], sum(x["kol"] * x["cena"] for x in z["spec"]))
        for t in z["tochki"]:
            self.assertLessEqual(t["na_trubu"], 30)
            mest = sum({"OWK-2": 2, "DWK-3": 3, "RPF": 2}[k] * n for k, n in t["izdelie"].items())
            self.assertGreaterEqual(mest, t["trub"])
        self.assertGreaterEqual(sum(k["vyvodov"] for k in z["kollektory"]), z["trub"])
        self.assertGreaterEqual(kol(z)["DR-75"] * 10, z["kolec"])
        self.assertGreaterEqual(kol(z)["R-75"] * 50 + 1, z["metrov"])
        for k in z["kollektory"]:
            self.assertLessEqual(k["rashod"], k["vyvodov"] * 30)

    def test_primer(self):
        z = p.podbor(copy.deepcopy(PRIMER), tov())
        self.assertEqual((z["pritok"], z["vytyazhka"]), (285, 285))
        self.assertEqual(z["itogo"], 242420)
        self.proverit(z)

    def test_sluchajnye(self):
        g = random.Random(1)
        for _ in range(1500):
            d = dict(tip_zdaniya=g.choice(["дом", "квартира"]), plita=g.choice(["газовая", "электрическая"]), lyudi=g.randint(1, 9),
                     regulirovka=g.random() < .7, otvody_90=g.randint(0, 5), pomeshcheniya=[dict(tip="кухня", ploshchad=12, vysota=2.7)])
            for _ in range(g.randint(1, 14)):
                d["pomeshcheniya"].append(dict(tip=g.choice(sorted(p.VSE_TIPY)), ploshchad=g.uniform(2, 60), vysota=g.uniform(2.4, 4),
                                               etazh=g.randint(1, 3), trassa_m=g.uniform(2, 70), ustanovka=g.choice(["потолок", "пол"])))
            d["pomeshcheniya"].append(dict(tip="спальня", ploshchad=15, vysota=2.7))
            z = p.podbor(d, tov())
            self.assertEqual(z["pritok"], z["vytyazhka"])
            self.proverit(z)
            for x in z["rooms"]:
                self.assertGreaterEqual(x["v"], p.VLAZHNYE.get(x["tip"], 0))

    def test_korobki(self):
        for n, w in ((1, [6]), (6, [6]), (7, [10]), (11, [15]), (18, [18]), (19, [10, 10]), (36, [18, 18])):
            s = p.korobki(n)
            self.assertEqual(len(s), len(w))
            self.assertGreaterEqual(sum(s), n)
            self.assertEqual(sum(s), sum(w))

    def test_iz_proekta(self):
        d = dict(plita="электрическая", pomeshcheniya=[
            dict(tip="спальня", ploshchad=15, vysota=2.7, pritok=90, vytyazhka=0), dict(tip="санузел", ploshchad=5, vysota=2.7, pritok=0, vytyazhka=50)])
        z = p.podbor(d, tov())
        self.assertEqual((z["pritok"], z["vytyazhka"]), (90, 50))
        self.assertTrue(any("не равны" in x for x in z["preduprezhdeniya"]))
        self.assertEqual(kol(z)["DWK-3"], 1)
        self.assertEqual(kol(z)["TLH-75"], 1)
        del d["pomeshcheniya"][1]["pritok"], d["pomeshcheniya"][1]["vytyazhka"]
        self.assertRaises(p.Oshibka, p.podbor, d, tov())

    def test_primer_iz_spravochnika(self):
        d = dict(tip_zdaniya="квартира", plita="электрическая", pomeshcheniya=[dict(tip=t, pritok=a, vytyazhka=b, trassa_m=8) for t, a, b in (
            ("спальня", 60, 0), ("детская", 45, 0), ("гостиная", 90, 0), ("кухня", 0, 90), ("санузел", 0, 75), ("постирочная", 0, 30))])
        z = p.podbor(d, tov())
        self.assertEqual(kol(z), {"R-75": 3, "pVK-10": 2, "OWK-2": 3, "DWK-3": 3, "TLH-75": 3, "DR-75": 4, "PC-75": 4})
        self.assertEqual((z["itogo"], z["zaglushki_vk"]), (140020, 0))
        self.assertNotIn("заглушки", p.otchet(z, ""))
        z = p.podbor(dict(d, regulirovka=False), tov())
        self.assertEqual(z["zaglushki_vk"], 6)
        self.assertIn("заглушки на свободные выводы VK: 6 шт.", p.otchet(z, ""))

    def test_pol_i_variant(self):
        d = dict(plita="газовая", lyudi=5, vysota=3, pomeshcheniya=[dict(tip="кухня-гостиная", ploshchad=42, ustanovka="пол"),
            dict(tip="спальня", ploshchad=16, lyudi=2), dict(tip="детская", ploshchad=13, lyudi=2), dict(tip="детская", ploshchad=13, lyudi=1),
            dict(tip="санузел", ploshchad=6), dict(tip="туалет", ploshchad=2.5)])
        z = p.podbor(d, tov())
        self.assertEqual([t["trub"] for t in z["tochki"] if "RPF" in t["izdelie"]], [6])
        self.assertEqual([x["v"] for x in z["rooms"] if x["tip"] == "туалет"], [25])
        self.assertTrue(any("вместо pVK-15 можно взять pVK-10" in x for x in z["preduprezhdeniya"]))
        self.assertTrue(any("при 8 м комплект" in x for x in z["preduprezhdeniya"]))

    def test_raskroj(self):
        self.assertEqual(p.raskroj([25, 25]), (1, 0))
        self.assertEqual(p.raskroj([30, 30]), (2, 0))
        self.assertEqual(p.raskroj([60]), (2, 1))

    def test_oshibki(self):
        for pole, v in (("plita", None), ("tip_zdaniya", "офис"), ("pomeshcheniya", []), ("lyudi", 0)):
            self.assertRaises(p.Oshibka, p.podbor, dict(copy.deepcopy(PRIMER), **{pole: v}), tov())
        for pole, v in (("ploshchad", -1), ("ploshchad", math.nan), ("ploshchad", "12"), ("tip", "зал")):
            d = copy.deepcopy(PRIMER)
            d["pomeshcheniya"][0][pole] = v
            self.assertRaises(p.Oshibka, p.podbor, d, tov())


if __name__ == "__main__":
    unittest.main()
