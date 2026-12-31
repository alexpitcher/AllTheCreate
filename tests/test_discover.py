import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import discover


class DiscoverTests(unittest.TestCase):
    def test_modrinth_pages_and_filters_by_name_or_dependency(self):
        def hit(i, slug):
            return {"project_id": i, "slug": slug, "title": slug, "latest_version": "v" + i}

        def api(path):
            if path.startswith("versions?"):
                return [{"project_id": "b", "dependencies": [{"project_id": "LNytGWDc", "dependency_type": "required"}]}]
            hits = [hit("a", "create-rails"), hit("b", "steam-things"), hit("c", "unrelated")]
            offset = int(path.split("offset=")[1])
            return {"hits": hits[offset:offset + 2], "total_hits": 3}

        self.assertEqual(sorted(r["key"] for r in discover.search_modrinth(api)), ["mr:a", "mr:b"])

    def test_lookup_reads_a_named_file_and_follows_its_libraries(self):
        def info(i, requires=()):
            return {"id": i, "fileName": f"{i}.jar", "hashes": [{"algo": 1, "value": "aa"}], "releaseType": 1,
                    "gameVersions": ["1.21.1", "NeoForge"], "downloadUrl": "u",
                    "dependencies": [{"modId": m, "relationType": 3} for m in requires]}

        def get(path):
            if path == "mods/1/files/10":
                return info(10, [2, 3])
            if path.startswith("mods/2/files?"):
                return [info(20), info(21)]
            return {"slug": path.split("/")[1], "allowModDistribution": True}

        rows = list(discover.lookup(get, [{"slug": "a", "project": 1, "file": 10}], {3}, "1.21.1"))
        self.assertEqual([(r["project"], r["file"], r["distributable"]) for r in rows], [(1, 10, True), (2, 21, True)])

    def test_curseforge_latest_file_and_dependency(self):
        mod = {"id": 7, "slug": "steam-things", "name": "Steam Things",
               "latestFiles": [{"dependencies": [{"modId": 328085, "relationType": 3}]}],
               "latestFilesIndexes": [{"gameVersion": "1.21.1", "modLoader": 6, "fileId": 5},
                                      {"gameVersion": "1.21.1", "modLoader": 1, "fileId": 9}]}
        warnings = []
        rows = discover.search_curseforge(lambda path: [] if path.startswith("categories") else [mod], warnings.append)
        self.assertEqual([(r["key"], r["version"]) for r in rows], [("cf:7", "5")])
        self.assertEqual(len(warnings), 1)

    def test_statuses(self):
        row = discover.candidate
        pinned = {"mr:p": row("mr:p", "create-thing", "create-thing", "v1")}
        found = [row("cf:1", "create-thing", "Create: Thing (NeoForge)"), row("cf:2", "create-bad", "Create Bad", 3),
                 row("cf:3", "create-new", "Create New")]
        rows = discover.reconcile(found, pinned, {"cf:2": {"status": "test-failed", "version": "3"}},
                                  {"mr:old": row("mr:old", "gone", "gone")})
        self.assertEqual({k: r["status"] for k, r in rows.items()},
                         {"mr:p": "pinned", "cf:1": "alias", "cf:2": "test-failed", "cf:3": "unreviewed",
                          "mr:old": "unreviewed"})
        self.assertEqual(discover.retest({"cf:2": {"status": "test-failed", "version": "3"}}, {"cf:2": "4"}), ["cf:2"])

    def test_reviews_apply_by_slug_but_never_override_pins(self):
        row = discover.candidate
        pinned = {"mr:p": row("mr:p", "create-thing", "create-thing", "v1")}
        found = [row("cf:1", "create-held", "Create Held")]
        reviewed = {"createheld": {"status": "held", "note": "why (issue 41)"},
                    "creatething": {"status": "unsuitable", "note": "old (issue 42)"}}
        rows = discover.reconcile(found, pinned, {}, {}, reviewed)
        self.assertEqual({k: r["status"] for k, r in rows.items()}, {"mr:p": "pinned", "cf:1": "held"})
        self.assertEqual(discover.reconcile([], {}, {}, rows)["cf:1"]["note"], "")


if __name__ == "__main__":
    unittest.main()
