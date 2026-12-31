import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import impact


class Files:
    """A commit made up for a test: the real files, with some of them replaced."""
    def __init__(self, **replaced):
        self.replaced = replaced

    def json(self, path):
        text = self.text(path)
        return None if text is None else json.loads(text)

    def text(self, path):
        if path in self.replaced:
            value = self.replaced[path]
            return value if value is None or isinstance(value, str) else json.dumps(value)
        file = ROOT / path
        return file.read_text(encoding="utf-8") if file.is_file() else None


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


NOW = Files()
EVERYTHING = impact.all_jobs(read("manifest.json")["profiles"])


class ImpactTests(unittest.TestCase):
    def plan(self, *paths, base=NOW, head=NOW):
        plan = impact.make_plan(paths, base, head)
        self.assertEqual(sorted(plan["jobs"] + plan["skip"]), sorted(EVERYTHING))
        self.assertLessEqual(set(impact.CONTROL), set(plan["jobs"]))
        return set(plan["jobs"]) - set(impact.CONTROL)

    def assertAll(self, jobs):
        self.assertEqual(jobs | set(impact.CONTROL), set(EVERYTHING))

    def test_job_names_match_the_workflow(self):
        text = (ROOT / ".github/workflows/compatibility.yml").read_text()
        smoke, join = (re.split(r", *", m) for m in re.findall(r"^ +profile: \[(.+)\]$", text, re.M))
        wires = [f"wires ({s}, {r})" for s, r in re.findall(r"\{seed: (\d+), radius: (\d+)\}", text)]
        self.assertEqual(EVERYTHING, [f"smoke ({p})" for p in smoke] + wires + [f"join ({p})" for p in join])

    def test_unknown_and_shared_files_select_everything(self):
        for path in ("new-folder/file.txt", "pyproject.toml", ".github/workflows/compatibility.yml", ".github/actions/join/action.yml",
                     "tools/pack.py", "tools/impact.py", "compat/build.gradle", "tests/namespaces.json",
                     "compat/src/main/java/uk/alexpitcher/atccompat/AtcCompat.java",
                     "compat/src/main/java/uk/alexpitcher/atccompat/mixin/BrainMixin.java",
                     "compat/src/main/java/uk/alexpitcher/atccompat/mixin/NewMixin.java",
                     "compat/src/main/resources/datapacks/block_fixes/pack.mcmeta",
                     "compat/src/main/resources/data/c/tags/item/glass.json"):
            with self.subTest(path):
                self.assertAll(self.plan(path))

    def test_full_pack_files_need_only_the_controls(self):
        for path in ("combined.json", "extras.json", "research/CI.md", "README.md", "tests/test_ci.py", "tools/release.py",
                     ".github/workflows/combined.yml", "tests/ingame/combined.json"):
            with self.subTest(path):
                self.assertEqual(self.plan(path), set())

    def test_a_known_file_does_not_hide_an_unknown_one(self):
        self.assertAll(self.plan("combined.json", "surprise.bin"))

    def test_tools_reach_jobs_through_imports(self):
        self.assertAll(self.plan("tools/smoke.py"))
        self.assertAll(self.plan("tools/inventory.py"))  # smoke.py imports it
        self.assertEqual({j.split()[0] for j in self.plan("tools/join.py")}, {"join"})
        self.assertEqual({j.split()[0] for j in self.plan("tools/wires.py")}, {"wires"})
        # A tool that main still needs is not harmless just because the change stops importing it.
        self.assertTrue(self.plan("tools/first_join.py", head=Files(**{"tools/join.py": "import smoke"})))

    def test_files_of_one_profile(self):
        self.assertEqual(self.plan("tests/ingame/frequency.json"), {"smoke (frequency)"})
        self.assertAll(self.plan("tests/ingame/unheard-of.json"))
        self.assertEqual({j.split()[0] for j in self.plan("tests/ingame/base.json")}, {"smoke"})
        self.assertEqual(self.plan("overrides/config/lithium.properties"), set())  # network is a control
        self.assertEqual({j.split()[0] for j in self.plan("tests/wires/infiniterailways-common.toml")}, {"wires"})

    def locks(self, change):
        lock = read("lock.json")
        change(lock)
        return Files(**{"lock.json": lock})

    def test_pins(self):
        # Any mod in the profile, added, removed or changed, asked for or only a dependency.
        for change in (lambda l: l["profiles"]["food"].pop(), lambda l: l["profiles"]["food"].append({"slug": "new"}),
                       lambda l: l["profiles"]["food"][-1].update(sha512="0")):
            for files in ({"head": self.locks(change)}, {"base": self.locks(change)}):
                self.assertEqual(self.plan("lock.json", **files), {"smoke (food)", "join (food)"})
        found = self.plan("lock.json", head=self.locks(lambda l: l["profiles"]["network"].pop()))
        self.assertEqual(found, {"join (network)", *impact.WIRES})
        self.assertAll(self.plan("lock.json", head=self.locks(lambda l: l.update(neoforge="21.1.270"))))
        self.assertAll(self.plan("lock.json", head=self.locks(lambda l: l.update(something="new"))))
        manifest = read("manifest.json")
        manifest["profiles"]["food"] = manifest["profiles"]["food"][:-1]
        self.assertEqual(self.plan("manifest.json", head=Files(**{"manifest.json": manifest})), {"smoke (food)", "join (food)"})
        self.assertAll(self.plan("manifest.json", base=Files(**{"manifest.json": None})))

    def test_data_goes_by_the_mods_that_a_profile_holds(self):
        data = "compat/src/main/resources/datapacks/block_fixes/data/{}/loot_table/x.json"
        self.assertEqual(self.plan(data.format("garnished")), {"smoke (decor)", "smoke (treats)", "join (decor)", "join (treats)"})
        self.assertEqual(self.plan(data.format("immersive_aircraft")), set())
        for shared in ("minecraft", "c", "create"):
            self.assertAll(self.plan(data.format(shared)))
        # After a change of a profile, the list of namespaces says nothing until it is made again.
        self.assertAll(self.plan(data.format("garnished"), head=self.locks(lambda l: l["profiles"]["food"].pop())))
        self.assertAll(self.plan(data.format("garnished"), head=Files(**{impact.NAMESPACES: None})))

    def test_mixins(self):
        folder = "compat/src/main/java/uk/alexpitcher/atccompat/mixin/"
        self.assertEqual(self.plan(folder + "FrequencyEntryMixin.java"), {"smoke (frequency)"})
        self.assertEqual(self.plan(folder + "OrganEntityMixin.java"), set())
        listed = read(impact.MIXINS)
        without = {**listed, "server": [n for n in listed["server"] if n != "FrequencyEntryMixin"]}
        self.assertEqual(self.plan(impact.MIXINS, base=Files(**{impact.MIXINS: without})), {"smoke (frequency)"})
        self.assertAll(self.plan(impact.MIXINS, base=Files(**{impact.MIXINS: {**listed, "mixins": []}})))
        self.assertAll(self.plan(impact.MIXINS, base=Files(**{impact.MIXINS: {**listed, "required": False}})))
        names = read(impact.NAMESPACES)["mixins"]
        self.assertLessEqual({f"{n}.java" for n in names}, {p.name for p in (ROOT / folder).iterdir()})

    def test_report_needs_a_result_from_every_job(self):
        plan = impact.make_plan(["combined.json"], NOW, NOW)
        jobs = [{"name": n, "conclusion": "success", "seconds": 60} for n in EVERYTHING]
        good = impact.compare(plan, jobs)
        self.assertTrue(good["complete"])
        self.assertEqual((good["seconds"], good["saved"], good["missed"]), (29 * 60, 26 * 60, []))
        for bad in ([], jobs[1:], [{**jobs[0], "conclusion": "skipped"}, *jobs[1:]], [{**jobs[0], "conclusion": "cancelled"}, *jobs[1:]]):
            self.assertFalse(impact.compare(plan, bad)["complete"])
            self.assertIn("No evidence", impact.markdown(plan, impact.compare(plan, bad)))
        jobs = [{**j, "conclusion": "failure" if j["name"] in ("smoke (core)", "smoke (food)") else "success"} for j in jobs]
        found = impact.compare(plan, jobs)
        self.assertEqual((found["caught"], found["missed"]), (["smoke (core)"], ["smoke (food)"]))


if __name__ == "__main__":
    unittest.main()
