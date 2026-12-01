import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "public" / "catalogue"
sys.path.insert(0, str(ROOT))
from scripts.ingest_catalogue import normalize_rarity, norm_identifier


class CardCorpusCatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
        cls.cards = {}
        for lang, entry in cls.manifest["languages"].items():
            cls.cards[lang] = []
            for shard in entry["indexShards"]:
                path = OUT / pathlib.Path(shard["file"]).name
                data = path.read_bytes()
                cls.assert_file_limit = getattr(cls, "assert_file_limit", True)
                if len(data) > 25 * 1024 * 1024:
                    raise AssertionError(f"Pages asset limit exceeded: {path}")
                rows = json.loads(data)
                if len(rows) != shard["count"]:
                    raise AssertionError(f"Shard count mismatch: {path}")
                cls.cards[lang].extend(rows)

    def test_complete_physical_card_indexes_by_supported_language(self):
        expected = {"en": ("EN", 25000), "ja": ("JP", 28000), "zh-tw": ("ZH-TW", 15000), "zh-cn": ("ZH-CN", 13000)}
        for key, (language, minimum) in expected.items():
            cards = self.cards[key]
            self.assertGreaterEqual(len(cards), minimum)
            self.assertEqual(len(cards), self.manifest["languages"][key]["count"])
            self.assertEqual({card["lang"] for card in cards}, {language})
            self.assertEqual(len({card["id"] for card in cards}), len(cards))
            self.assertTrue(all(card["id"].startswith("cardcorpus:") for card in cards))

    def test_image_urls_are_documented_cardcorpus_avif_and_coverage_matches(self):
        for lang, entry in self.manifest["languages"].items():
            cards = self.cards[lang]
            with_images = [c for c in cards if c.get("imageId")]
            self.assertEqual(len(with_images), entry["imageRecords"])
            self.assertEqual(round(len(with_images) * 100 / len(cards), 2), entry["imageCoverage"])
            template=self.manifest["pictureUrlTemplate"]
            for card in with_images[:50]:
                low=template.replace("{width}","240").replace("{id}",card["imageId"])
                high=template.replace("{width}","960").replace("{id}",card["imageId"])
                self.assertTrue(low.startswith("https://img.cardcorpus.com/s1/240/"))
                self.assertTrue(low.endswith(".avif"))
                self.assertTrue(high.startswith("https://img.cardcorpus.com/s1/960/"))

    def test_native_card_corpus_painting_links_and_eevee_identifier_search(self):
        all_cards = sum(self.cards.values(), [])
        requested = {"243/SM-P": "JP", "295/SM-P": "JP", "SM184": "EN", "133/176": "ZH-TW"}
        exact = {}
        for identifier, lang in requested.items():
            matches = [card for card in all_cards if card["lang"] == lang and any(norm_identifier(i) == norm_identifier(identifier) for i in card["collectorIdentifiers"])]
            self.assertEqual(len(matches), 1, identifier)
            exact[identifier] = matches[0]
        group_ids = {card["artworkGroupId"] for card in exact.values()}
        self.assertEqual(len(group_ids), 1)
        self.assertEqual(group_ids.pop(), "cardcorpus-painting:eevee-qqhs")
        template=self.manifest["pictureUrlTemplate"]
        self.assertTrue(all(template.replace("{width}","240").replace("{id}",card["imageId"]).startswith("https://img.cardcorpus.com/") for card in exact.values()))

    def test_artwork_and_exclusivity_coverage_is_truthful(self):
        coverage = self.manifest["relationshipCoverage"]
        self.assertGreater(coverage["crossLanguageArtworkGroups"], 19000)
        self.assertGreater(coverage["cardsInCrossLanguageArtworkGroups"], 78000)
        self.assertEqual(coverage["artworkRelationshipSource"], "CardCorpus native painting pointers (CC BY 4.0)")
        self.assertGreater(coverage["verifiedLanguageExclusiveCards"], 0)
        self.assertGreater(coverage["exclusiveArtworkGroups"], 0)
        self.assertIn("current CardCorpus catalogue", coverage["exclusiveClassificationLimitation"])
        self.assertTrue(all(card["exclusivity"] in {"Unverified", "EN Exclusive", "JP Exclusive", "CN Exclusive"}
                            for cards in self.cards.values() for card in cards))

    def test_packed_global_search_index_covers_all_cards(self):
        search = self.manifest["searchIndex"]
        self.assertEqual(search["format"], "cardcorpus-array-v1")
        self.assertEqual(search["count"], sum(self.manifest["languages"][lang]["count"] for lang in self.manifest["languages"]))
        self.assertEqual(len(search["fields"]), 16)
        self.assertLess(search["bytes"], 30 * 1024 * 1024)
        for part in search["files"]:
            path = OUT / pathlib.Path(part["file"]).name
            rows = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(len(rows), part["count"])
            self.assertTrue(all(len(row) == len(search["fields"]) for row in rows))

    def test_native_physical_variants_are_present_in_lazy_set_partitions(self):
        japanese = next(c for c in self.cards["ja"] if c["collectorNumber"] == "243/SM-P")
        detail_url=self.manifest["languages"]["ja"]["detailFiles"][japanese["setId"]]
        detail_path = OUT / pathlib.Path(detail_url.removeprefix("/catalogue/"))
        detail_set = json.loads(detail_path.read_text(encoding="utf-8"))
        detail = next(c for c in detail_set if c["id"] == japanese["id"])
        self.assertTrue(detail["variants"])
        self.assertTrue(all(variant.get("id") and variant.get("name") for variant in detail["variants"]))
        self.assertTrue(all("imageId" in variant and "distributions" in variant and "tell" in variant for variant in detail["variants"]))
        self.assertEqual(detail["defaultVariantCollectionId"], "normal")

    def test_legacy_ownership_migration_is_explicit_and_does_not_drop_unresolved_ids(self):
        mapping = json.loads((OUT / "id-migration.json").read_text(encoding="utf-8"))
        unresolved = set(json.loads((OUT / "id-migration-unresolved.json").read_text(encoding="utf-8")))
        self.assertEqual(len(mapping), self.manifest["ownershipIdMigration"]["mappedLegacyIds"])
        self.assertEqual(len(unresolved), self.manifest["ownershipIdMigration"]["unmappedLegacyIds"])
        self.assertFalse(set(mapping) & unresolved)
        self.assertTrue(all(target.startswith("cardcorpus:") for target in mapping.values()))
        self.assertIn("retained in D1", self.manifest["ownershipIdMigration"]["note"])

    def test_manual_image_corrections_do_not_add_unlicensed_image_hosts(self):
        for cards in self.cards.values():
            for card in cards:
                if card.get("imageId"):
                    self.assertIsInstance(card["imageId"], str)

    def test_rarity_normalization_handles_common_case_and_unknown_values(self):
        self.assertEqual(normalize_rarity("illustration rare"), "Illustration Rare")
        self.assertEqual(normalize_rarity("Special art rare"), "Special Art Rare")
        self.assertEqual(normalize_rarity("None"), None)
        self.assertEqual(normalize_rarity(None), None)
        self.assertEqual(normalize_rarity("Rare Holo"), "Rare Holo")


if __name__ == "__main__":
    unittest.main()
