#!/usr/bin/env python3
"""Verify representative first-party CardCorpus image URL responses from the built catalogue."""
import argparse
import concurrent.futures
import json
import pathlib
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "public" / "catalogue"
LANGS = ("en", "ja", "zh-tw", "zh-cn")
PRIORITY = ("Illustration Rare", "Special Art Rare", "Special Illustration Rare", "Secret Rare", "Promo")
UA = "PokemonCollectionTracker/1.0 (+https://github.com/)"

def valid_image(url):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-63"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read(64)
            mime = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
            avif = len(body) >= 12 and body[4:12] in (b"ftypavif", b"ftypavis")
            return {"status": response.status, "contentType": mime, "validImage": mime == "image/avif" and avif}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "validImage": False}
    except (urllib.error.URLError, TimeoutError) as exc:
        return {"error": type(exc).__name__, "validImage": False}

def read_cards(manifest, lang):
    result=[]
    for item in manifest["languages"][lang]["indexShards"]:
        result.extend(json.loads((OUT / pathlib.Path(item["file"]).name).read_text(encoding="utf-8")))
    return result

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--samples",type=int,default=12); parser.add_argument("--output"); args=parser.parse_args()
    manifest=json.loads((OUT/"manifest.json").read_text(encoding="utf-8")); checks=[]
    for lang in LANGS:
        rows=[r for r in read_cards(manifest,lang) if r.get("imageId")]
        chosen={}
        if lang in ("ja","zh-tw","zh-cn"):
            for rarity in PRIORITY:
                row=next((r for r in rows if (r.get("rarity") or "").casefold()==rarity.casefold()),None)
                if row: chosen[row["id"]]=row
        rows.sort(key=lambda r:(r.get("releaseDate") or "",r["id"]),reverse=True)
        for row in rows:
            chosen.setdefault(row["id"],row)
            if len(chosen)>=max(args.samples,len(chosen)): break
        checks.extend((lang,row) for row in list(chosen.values())[:max(args.samples,len(chosen))])
    report={"catalogueVersion":manifest["catalogueVersion"],"imageTerms":manifest.get("imageTerms"),"samples":{l:[] for l in LANGS}}
    template=manifest["pictureUrlTemplate"]
    urls=[template.replace("{width}","240").replace("{id}",row["imageId"]) for _,row in checks]
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        results=list(pool.map(valid_image,urls))
    for (lang,row),result in zip(checks,results):
        url=template.replace("{width}","240").replace("{id}",row["imageId"])
        report["samples"][lang].append({"id":row["id"],"collectorNumber":row["collectorNumber"],"rarity":row.get("rarity"),"url":url,**result})
    for lang,items in report["samples"].items():
        good=sum(x["validImage"] for x in items);print(f"{lang}: {good}/{len(items)} sampled CardCorpus image URLs returned valid AVIF bytes")
    if args.output:
        path=pathlib.Path(args.output);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    else: print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
