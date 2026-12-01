#!/usr/bin/env python3
"""Build the compact application catalogue from CardCorpus's documented API."""
from __future__ import annotations

import argparse
import concurrent.futures as futures
import hashlib
import json
import os
import pathlib
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = os.environ.get("CARDCORPUS_API", "https://pokemon.cardcorpus.com/v1").rstrip("/")
CACHE = ROOT / ".cache" / "cardcorpus"
OUT = ROOT / "public" / "catalogue"
CATALOGUES = {"english": "en", "japanese": "ja", "zh-hant": "zh-tw", "zh-hans": "zh-cn"}
LANGS = {"en": "EN", "ja": "JP", "zh-tw": "ZH-TW", "zh-cn": "ZH-CN"}
UA = "PokemonCollectionTracker/1.0 (+https://github.com/)"

RARITY_CANONICAL = {
    "illustration rare": "Illustration Rare", "special art rare": "Special Art Rare",
    "special illustration rare": "Special Illustration Rare", "double rare": "Double Rare",
    "triple rare": "Triple Rare", "ultra rare": "Ultra Rare", "secret rare": "Secret Rare",
    "hyper rare": "Hyper Rare", "ace spec rare": "ACE SPEC Rare", "shiny rare": "Shiny Rare",
    "rare holo": "Rare Holo", "holo rare": "Holo Rare", "promo": "Promo",
}


def read_json(path: pathlib.Path, fallback=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback


def normalize_rarity(value):
    if value is None:
        return None
    label = str(value).strip()
    if not label or label.casefold() in {"none", "null", "unknown"}:
        return None
    return RARITY_CANONICAL.get(label.casefold(), label)


def request_json(path: str, attempts: int = 5):
    url = path if path.startswith("https://") else f"{API}/{path.lstrip('/')}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
                if not isinstance(payload, (dict, list)):
                    raise ValueError(f"Unexpected JSON root at {url}")
                return payload
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if attempt + 1 == attempts:
                raise
            time.sleep(min(2 ** attempt, 12))


def cached_json(key: str, path: str, refresh: bool):
    target = CACHE / (key + ".json")
    if not refresh:
        cached = read_json(target)
        if cached is not None:
            return cached
    data = request_json(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(target)
    return data


def norm_identifier(value: str) -> str:
    return "".join(ch.casefold() for ch in str(value) if ch.isalnum())


def stable_id(card: dict) -> str:
    # CardCorpus says set and card ids are opaque and stable; the pointer pair is unique.
    return f"cardcorpus:{card['set']}:{card['id']}"


def norm_variant(variant: dict):
    stamp = variant.get("stamp")
    stamps = [str(stamp).replace("_", " ")] if stamp else []
    finish = variant.get("finish") or "normal"
    kind = str(finish).replace("_", " ").casefold()
    kind = {"non holo": "normal", "non-holo": "normal", "reverse holo": "reverse", "reverse-holo": "reverse"}.get(kind, kind)
    picture = variant.get("picture") if isinstance(variant.get("picture"), dict) else {}
    front = picture.get("front") if isinstance(picture.get("front"), dict) else {}
    tell = variant.get("tell") if isinstance(variant.get("tell"), dict) else {}
    distributions = variant.get("distributions") if isinstance(variant.get("distributions"), list) else []
    return {"id": str(variant.get("id") or "normal"), "collectionVariantId": None, "type": kind,
            "stamps": stamps, "name": variant.get("name"), "role": variant.get("role"),
            "finish": variant.get("finish"), "edition": variant.get("edition"),
            "editionMark": variant.get("editionMark"), "printRun": variant.get("printRun"),
            "stamp": variant.get("stamp"), "material": variant.get("material"), "size": variant.get("size"),
            "tell": tell.get("text"), "imageId": front.get("image"),
            "imageOfVariantId": (front.get("of") or {}).get("id") if isinstance(front.get("of"), dict) else None,
            "distributions": [{"id": d.get("id"), "name": d.get("name"), "category": d.get("category")}
                              for d in distributions if isinstance(d, dict)]}


def normalize_card(card: dict, set_data: dict, pictures: dict, detail_file: str):
    number = card.get("number") if isinstance(card.get("number"), dict) else {}
    printed = str(number.get("printed") or number.get("short") or card["id"])
    short = str(number.get("short") or card["id"])
    species = card.get("species") if isinstance(card.get("species"), list) else []
    variants = card.get("variants") if isinstance(card.get("variants"), list) else []
    normalized_variants = [norm_variant(v) for v in variants if isinstance(v, dict)]
    default_variant = str(card.get("defaultVariant") or (normalized_variants[0]["id"] if normalized_variants else "normal"))
    bases = [f"{v['type']}{':' + '+'.join(v['stamps']) if v['stamps'] else ''}" for v in normalized_variants]
    default_key = next((base for v, base in zip(normalized_variants, bases) if v["id"] == default_variant), "normal")
    duplicates = {base for base in bases if bases.count(base) > 1}
    for variant, base in zip(normalized_variants, bases):
        variant["collectionVariantId"] = base if base not in duplicates or variant["id"] == default_variant else f"{base}:{variant['id']}"
    picture = card.get("picture") if isinstance(card.get("picture"), dict) else {}
    front = picture.get("front") if isinstance(picture.get("front"), dict) else {}
    lang_code = str(card.get("language") or set_data.get("language") or "").lower()
    lang = {"en": "EN", "ja": "JP", "zh-hant": "ZH-TW", "zh-hans": "ZH-CN"}.get(lang_code)
    if lang not in LANGS.values():
        raise ValueError(f"Unsupported physical language {lang_code!r} for {card.get('set')}/{card.get('id')}")
    set_id = str(card.get("set") or set_data.get("id") or "")
    native_painting = card.get("painting")
    painting_id = native_painting.get("id") if isinstance(native_painting, dict) else None
    rarity = normalize_rarity(card.get("rarity"))
    identifier_values = list(dict.fromkeys(v for v in (printed, short, str(card["id"])) if v))
    dex = sorted({int(s["id"]) for s in species if isinstance(s, dict) and str(s.get("id", "")).isdigit()})
    artist = card.get("credit") or next((a.get("name") for a in card.get("artists", []) if isinstance(a, dict)), None)
    era = set_data.get("era") if isinstance(set_data.get("era"), dict) else {}
    return {
        "id": stable_id(card), "sourceId": f"{set_id}#{card['id']}", "source": "CardCorpus",
        "lang": lang, "name": str(card.get("name") or ""),
        "englishName": card.get("englishName") or None,
        "englishNames": list(dict.fromkeys(x for x in (card.get("englishName"), card.get("englishSubtitle")) if x)),
        "collectorNumber": printed, "collectorIdentifiers": identifier_values,
        "setId": set_id, "setName": str(set_data.get("name") or set_id),
        "setCardCount": {"official": set_data.get("printedTotal"), "total": set_data.get("actualTotal") or set_data.get("cardCount")},
        "series": era.get("englishName") or era.get("name"),
        "releaseDate": (card.get("released") or {}).get("date") or (set_data.get("released") or {}).get("date"),
        "rarity": rarity, "category": card.get("cardType"), "types": [], "dexId": dex,
        "illustrator": artist, "imageId": front.get("image"),
        "variants": normalized_variants, "defaultVariant": default_variant,
        "defaultVariantCollectionId": default_key,
        "artworkGroupId": f"cardcorpus-painting:{painting_id}" if painting_id else None,
        "exclusivity": "Unverified", "mappingConfidence": "verified" if painting_id else None,
        "mappingProvenance": f"CardCorpus painting {painting_id}" if painting_id else None,
        "detailFile": detail_file,
    }


def apply_manual_metadata(records: list[dict], card_id_aliases: dict[str, dict]):
    """Use the old hand-entered records as corrections, never as duplicate printings or image sources."""
    manual = read_json(ROOT / "data" / "manual-printings.json", []) or []
    by_id = {r["id"]: r for r in records}
    by_lang_number = {}
    for r in records:
        by_lang_number.setdefault((r["lang"], norm_identifier(r["collectorNumber"])), []).append(r)
    for old in manual:
        matches = by_lang_number.get((old.get("lang"), norm_identifier(old.get("collectorNumber", ""))), [])
        if len(matches) == 1:
            target = matches[0]
            card_id_aliases[old.get("id", "")] = target
            for key in ("englishName", "illustrator", "rarity", "coverageNote"):
                if old.get(key) and not target.get(key):
                    target[key] = old[key]
    overrides = read_json(ROOT / "data" / "artwork-overrides.json", {}) or {}
    # Native painting relationships always take precedence. Manual links fill only a gap.
    for group in overrides.get("groups", []):
        selected = []
        for member in group.get("members", []):
            target = by_id.get(member) or card_id_aliases.get(member)
            if target:
                selected.append(target)
        for target in selected:
            if not target.get("artworkGroupId") and len(selected) > 1:
                target["artworkGroupId"] = group.get("id")
                target["mappingConfidence"] = "verified"
                target["mappingProvenance"] = group.get("provenance", "reviewed manual mapping")
    for rule in overrides.get("exclusivity", []):
        for member in rule.get("members", []):
            target = by_id.get(member) or card_id_aliases.get(member)
            if target and rule.get("verified") is True:
                target["exclusivity"] = rule.get("label", "Unverified")
                target["exclusivityProvenance"] = rule.get("provenance", "reviewed manual mapping")


def classify_exclusivity(records: list[dict]):
    """Classify only artwork groups with a native painting and one supported language.

    This is deliberately scoped to the catalogue's four physical languages. A missing
    source record is not treated as proof of worldwide exclusivity.
    """
    groups = {}
    labels = {"EN": "EN Exclusive", "JP": "JP Exclusive", "ZH-TW": "CN Exclusive", "ZH-CN": "CN Exclusive"}
    for card in records:
        group_id = card.get("artworkGroupId")
        if group_id:
            groups.setdefault(group_id, set()).add(card.get("lang"))
    for card in records:
        group_id = card.get("artworkGroupId")
        languages = groups.get(group_id, set())
        categories = {labels[lang] for lang in languages if lang in labels}
        if len(categories) == 1 and card.get("exclusivity") == "Unverified":
            card["exclusivity"] = next(iter(categories))
            card["exclusivityProvenance"] = "CardCorpus native painting coverage within supported EN, JP and CN catalogues"


def build_catalogue(refresh: bool, workers: int):
    index = cached_json("index", "index.json", refresh)
    catalogs = {str(c.get("id")): c for c in index.get("catalogs", []) if isinstance(c, dict)}
    pictures = index.get("pictures") or {}
    all_records: dict[str, list[dict]] = {}
    for catalog, langfile in CATALOGUES.items():
        if catalog not in catalogs:
            raise ValueError(f"CardCorpus index no longer lists required catalogue {catalog}")
        print(f"[{catalog}] fetching card index", flush=True)
        card_index = cached_json(f"cards/{catalog}", f"cards/{catalog}.json", refresh)
        summaries_all = card_index.get("cards")
        if not isinstance(summaries_all, list) or not summaries_all:
            raise ValueError(f"CardCorpus catalogue is empty or malformed: {catalog}")
        target_language = str(catalogs[catalog].get("language", "")).lower()
        summaries = [card for card in summaries_all if str(card.get("language", "")).lower() == target_language]
        if not summaries:
            raise ValueError(f"CardCorpus has no cards for target language {target_language} in {catalog}")
        set_ids = sorted({str(card.get("set")) for card in summaries if isinstance(card, dict) and card.get("set")})
        if not set_ids or len(set_ids) != catalogs[catalog].get("setCount"):
            # card index may omit an empty set; it must never be silently treated as complete.
            set_index = cached_json(f"sets/{catalog}", f"sets/{catalog}.json", refresh)
            set_ids = sorted({str(row.get("id")) for row in set_index.get("sets", []) if row.get("id")})
        else:
            set_index = cached_json(f"sets/{catalog}", f"sets/{catalog}.json", refresh)
            set_ids = sorted({str(row.get("id")) for row in set_index.get("sets", []) if row.get("id")})
        set_meta = {str(s.get("id")): s for s in set_index.get("sets", []) if isinstance(s, dict)}
        if len(set_ids) != catalogs[catalog].get("setCount"):
            raise ValueError(f"Set index mismatch for {catalog}: got {len(set_ids)} expected {catalogs[catalog].get('setCount')}")
        print(f"[{catalog}] fetching {len(set_ids)} physical set records", flush=True)
        def get_set(set_id):
            cache_key = "sets/" + set_id
            quoted = urllib.parse.quote(set_id, safe="/")
            return set_id, cached_json(cache_key, f"sets/{quoted}.json", refresh)
        full_sets = {}
        with futures.ThreadPoolExecutor(max_workers=workers) as pool:
            for i, (set_id, data) in enumerate(pool.map(get_set, set_ids), 1):
                if not isinstance(data, dict) or not isinstance(data.get("cards"), list):
                    raise ValueError(f"Invalid set schema for {set_id}")
                full_sets[set_id] = data
                if i % 100 == 0:
                    print(f"[{catalog}] detailed {i}/{len(set_ids)} sets", flush=True)
        # Full set files are authoritative; every compact index card must resolve once.
        full_by_key = {}
        for set_id, data in full_sets.items():
            meta = {**set_meta.get(set_id, {}), **data}
            detail_path = f"/catalogue/details/{langfile}/{hashlib.sha256(set_id.encode()).hexdigest()[:20]}.json"
            for card in data["cards"]:
                if str(card.get("language", "")).lower() != target_language:
                    continue
                key = (set_id, str(card.get("id", "")))
                if not key[1] or key in full_by_key:
                    raise ValueError(f"Missing or duplicate CardCorpus card pointer: {key}")
                full_by_key[key] = (card, meta, detail_path)
        if len(full_by_key) != len(summaries):
            raise ValueError(f"Card count mismatch in {catalog}: cards index {len(summaries)} vs set files {len(full_by_key)}")
        records = []
        for summary in summaries:
            key = (str(summary.get("set", "")), str(summary.get("id", "")))
            if key not in full_by_key:
                raise ValueError(f"Compact card has no set-file record: {key}")
            card, meta, detail_path = full_by_key[key]
            normalized = normalize_card(card, meta, pictures, detail_path)
            records.append(normalized)
        if len({r["id"] for r in records}) != len(records):
            raise ValueError(f"Duplicate stable CardCorpus IDs in {catalog}")
        all_records[langfile] = records
        print(f"[{catalog}] normalized {len(records)} cards, {sum(bool(r['imageId']) for r in records)} with images", flush=True)

    # Native English names already appear on all language catalogs. A species number
    # alias supplements any name missing from a translation without fuzzy artwork joins.
    for lang, records in all_records.items():
        for card in records:
            native = card.get("englishName")
            options = set(card.get("englishNames", []))
            if native:
                options.add(native)
            card["englishNames"] = sorted(options, key=lambda x: (len(x), x.casefold()))
            card["englishName"] = native or (card["englishNames"][0] if card["englishNames"] else None)

    # Manual records are correction inputs only. Never carry unlicensed third-party
    # image URLs forward, and never create duplicate cards that CardCorpus now covers.
    alias_by_old_id = {}
    for records in all_records.values():
        apply_manual_metadata(records, alias_by_old_id)
    all_cards = [card for records in all_records.values() for card in records]
    classify_exclusivity(all_cards)
    old_id_map = {}
    manual = read_json(ROOT / "data" / "manual-printings.json", []) or []
    for old in manual:
        target = alias_by_old_id.get(old.get("id"))
        if target:
            old_id_map[old["id"]] = target["id"]
    current_ids = {card["id"] for card in all_cards}
    prior_id_map = read_json(OUT / "id-migration.json", {}) or {}
    prior_unresolved = set(read_json(OUT / "id-migration-unresolved.json", []) or [])
    old_id_map.update({old_id: new_id for old_id, new_id in prior_id_map.items() if new_id in current_ids})
    prior_unresolved.update(old_id for old_id, new_id in prior_id_map.items() if new_id not in current_ids)

    generated_at = datetime.now(timezone.utc).isoformat()
    temp_dir = pathlib.Path(tempfile.mkdtemp(prefix="catalogue-stage-", dir=OUT.parent))
    backup = OUT.with_name(f"catalogue-previous-{os.getpid()}")
    try:
        manifest = {
            "source": "CardCorpus API v1", "sourceLicense": "CardCorpus dataset metadata CC BY 4.0",
            "imageTerms": "Images are hosted remote AVIF assets; image copyright remains with respective owners. Not mirrored.",
            "catalogueVersion": None, "generatedAt": generated_at, "languages": {},
            "relationshipCoverage": {},
        }
        for lang, records in all_records.items():
            records.sort(key=lambda c: (c["setName"].casefold(), c["collectorNumber"].casefold(), c["id"]))
            lang_dir = temp_dir / "details" / lang
            lang_dir.mkdir(parents=True, exist_ok=True)
            details_by_file = {}
            detail_hashes = {}
            for card in records:
                details_by_file.setdefault(card["detailFile"], []).append(card)
            for relative, cards in details_by_file.items():
                encoded = json.dumps(cards, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                if len(encoded) > 24 * 1024 * 1024:
                    raise RuntimeError(f"CardCorpus detail partition exceeds Workers Static Assets limit: {relative}")
                (temp_dir / relative.removeprefix("/catalogue/")).write_bytes(encoded)
                detail_hashes[cards[0]["setId"]] = hashlib.sha256(encoded).hexdigest()
            # Initial browse data excludes physical variant detail and repeated provenance;
            # shards keep each Cloudflare Workers Static Asset comfortably below 25 MiB.
            index_fields = ("id", "lang", "name", "englishName", "englishNames", "collectorNumber",
                            "collectorIdentifiers", "setId", "setName", "series", "releaseDate", "rarity",
                            "imageId", "artworkGroupId", "exclusivity", "defaultVariantCollectionId")
            index_records = [{key: card.get(key) for key in index_fields} for card in records]
            chunk_files = []
            for offset in range(0, len(index_records), 3500):
                chunk = index_records[offset:offset + 3500]
                index_bytes = json.dumps(chunk, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                if len(index_bytes) > 24 * 1024 * 1024:
                    raise RuntimeError(f"CardCorpus search shard exceeds Cloudflare Workers Static Assets limit: {lang} ({len(index_bytes)} bytes)")
                filename = f"{lang}-{offset // 3500:03d}.json"
                (temp_dir / filename).write_bytes(index_bytes)
                chunk_files.append({"file": f"/catalogue/{filename}", "count": len(chunk), "bytes": len(index_bytes), "sha256": hashlib.sha256(index_bytes).hexdigest()})
            index_bytes = json.dumps(index_records, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            rarity_counts = {}
            for card in records:
                bucket = rarity_counts.setdefault(card.get("rarity") or "Unknown", {"cards": 0, "imageRecords": 0})
                bucket["cards"] += 1
                bucket["imageRecords"] += bool(card.get("imageId"))
            detail_files = {}
            for card in records:
                detail_files[card["setId"]] = card["detailFile"]
            manifest["languages"][lang] = {
                "file": chunk_files[0]["file"], "files": [part["file"] for part in chunk_files],
                "indexShards": chunk_files, "count": len(records),
                "imageRecords": sum(bool(c.get("imageId")) for c in records),
                "imageCoverage": round(sum(bool(c.get("imageId")) for c in records) * 100 / len(records), 2),
                "sha256": hashlib.sha256(index_bytes).hexdigest(), "bytes": len(index_bytes),
                "detailFiles": detail_files, "detailFileHashes": detail_hashes,
                "sets": len({card["setId"] for card in records}),
                "variantCount": sum(len(card.get("variants") or []) for card in records),
                "rarityCoverage": rarity_counts,
            }
        search_fields = ("id", "lang", "name", "englishName", "englishNames", "collectorNumber",
                         "collectorIdentifiers", "setId", "setName", "series", "releaseDate", "rarity",
                         "imageId", "artworkGroupId", "exclusivity", "defaultVariantCollectionId")
        search_records = [[card.get(key) for key in search_fields]
                          for card in sorted(all_cards, key=lambda c: (c["setName"].casefold(), c["collectorNumber"].casefold(), c["id"]))]
        search_chunks = []
        for offset in range(0, len(search_records), 7000):
            chunk = search_records[offset:offset + 7000]
            encoded = json.dumps(chunk, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            filename = f"search-{offset // 7000:03d}.json"
            (temp_dir / filename).write_bytes(encoded)
            search_chunks.append({"file": f"/catalogue/{filename}", "count": len(chunk), "bytes": len(encoded),
                                  "sha256": hashlib.sha256(encoded).hexdigest()})
        manifest["searchIndex"] = {"format": "cardcorpus-array-v1", "fields": list(search_fields),
                                    "files": search_chunks, "count": len(search_records),
                                    "bytes": sum(part["bytes"] for part in search_chunks)}
        paintings = {}
        for card in all_cards:
            gid = card.get("artworkGroupId")
            if gid:
                paintings.setdefault(gid, []).append(card)
        cross = [group for group in paintings.values() if len({c["lang"] for c in group}) > 1]
        manifest["relationshipCoverage"] = {
            "verifiedArtworkGroups": len(paintings), "crossLanguageArtworkGroups": len(cross),
            "cardsInCrossLanguageArtworkGroups": sum(len(group) for group in cross),
            "verifiedLanguageExclusiveCards": sum(c.get("exclusivity") in {"EN Exclusive", "JP Exclusive", "CN Exclusive"} for c in all_cards),
            "exclusiveArtworkGroups": len({c.get("artworkGroupId") for c in all_cards if c.get("exclusivity") in {"EN Exclusive", "JP Exclusive", "CN Exclusive"}}),
            "exclusiveClassificationLimitation": "Exclusivity means the artwork appears in only one supported EN, JP or CN language category in the current CardCorpus catalogue; it is not a worldwide guarantee.",
            "artworkRelationshipSource": "CardCorpus native painting pointers (CC BY 4.0)",
        }
        legacy_ids = set(prior_id_map) | prior_unresolved | set(old_id_map)
        unresolved_ids = sorted(prior_unresolved | (legacy_ids - set(old_id_map)))
        manifest["ownershipIdMigration"] = {
            "mappedLegacyIds": len(old_id_map), "unmappedLegacyIds": len(unresolved_ids),
            "mappingFile": "/catalogue/id-migration.json",
            "unresolvedFile": "/catalogue/id-migration-unresolved.json",
            "note": "Unresolved IDs are retained in D1; no collection rows are deleted by catalogue sync.",
        }
        mapping_bytes = json.dumps(old_id_map, separators=(",", ":")).encode("utf-8")
        unresolved_bytes = json.dumps(unresolved_ids, separators=(",", ":")).encode("utf-8")
        all_hashes = "".join(manifest["languages"][l]["sha256"] for l in LANGS)
        all_hashes += "".join(part["sha256"] for part in manifest["searchIndex"]["files"])
        all_hashes += "".join(manifest["languages"][l]["detailFileHashes"][set_id]
                               for l in LANGS for set_id in sorted(manifest["languages"][l]["detailFileHashes"]))
        version_material = all_hashes + hashlib.sha256(mapping_bytes).hexdigest() + hashlib.sha256(unresolved_bytes).hexdigest() + str(pictures.get("sized", ""))
        manifest["catalogueVersion"] = hashlib.sha256(version_material.encode()).hexdigest()[:16]
        manifest["pictureUrlTemplate"] = pictures["sized"]
        (temp_dir / "id-migration.json").write_bytes(mapping_bytes)
        (temp_dir / "id-migration-unresolved.json").write_bytes(unresolved_bytes)
        (temp_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        # Validate complete output before swapping; previous catalogue remains intact on failure.
        for lang in LANGS:
            reread = [card for part in manifest["languages"][lang]["files"] for card in json.loads((temp_dir / pathlib.PurePosixPath(part).name).read_text(encoding="utf-8"))]
            expected = len(all_records[lang])
            if len(reread) != expected or len({x["id"] for x in reread}) != len(reread):
                raise RuntimeError(f"Generated validation failed for {lang}: {len(reread)} records, expected {expected}")
        for part in manifest["searchIndex"]["files"]:
            path = temp_dir / pathlib.PurePosixPath(part["file"]).name
            data = path.read_bytes()
            if len(data) != part["bytes"] or len(json.loads(data)) != part["count"] or len(data) > 24 * 1024 * 1024:
                raise RuntimeError(f"Generated search index validation failed: {part['file']}")
        had_catalogue = OUT.exists()
        if had_catalogue:
            OUT.replace(backup)
        try:
            temp_dir.replace(OUT)
        except Exception:
            if had_catalogue and backup.exists() and not OUT.exists():
                backup.replace(OUT)
            raise
        if backup.exists():
            shutil.rmtree(backup, ignore_errors=True)
        print(json.dumps(manifest, ensure_ascii=True, indent=2))
    except Exception:
        if backup.exists() and not OUT.exists():
            backup.replace(OUT)
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="Redownload all CardCorpus sources")
    parser.add_argument("--workers", type=int, default=32)
    args = parser.parse_args()
    build_catalogue(args.refresh, max(1, min(96, args.workers)))


if __name__ == "__main__":
    main()
