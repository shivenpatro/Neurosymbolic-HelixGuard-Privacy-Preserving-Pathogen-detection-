"""Functional test battery for the running HelixGuard local service (v2 release).

Start the service first:  python -B src/helixguard/application/server.py --port 4173
Run:                      python tools/demo/frontend_v2_test.py [--base http://127.0.0.1:4173]

Uses development genomes only (never the spent sealed holdout). Writes data/reports/v2/frontend_test_report.json.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import random
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def call(base, method, path, body=None, ctype="application/json", raw=None, timeout=600):
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode("utf-8"))
    req = urllib.request.Request(base + path, data=data, method=method)
    if data is not None and ctype:
        req.add_header("Content-Type", ctype)
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read()
            return resp.status, payload, time.time() - started, dict(resp.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), time.time() - started, dict(exc.headers)
    except Exception as exc:  # connection problems
        return 0, str(exc).encode(), time.time() - started, {}


def as_json(payload):
    try:
        return json.loads(payload.decode("utf-8"))
    except Exception:
        return None


def request_body(record_id, fasta, **over):
    body = {"schema_version": "helixguard-analysis-request-v1", "record_id": record_id, "domain": "bacteria",
            "molecule_type": "DNA", "host_context": "human", "fasta_text": fasta}
    body.update(over)
    return body


def load_genomes():
    rows = list(csv.DictReader((ROOT / "data/manifests/v2/bacterial_v2_roles.csv").open(encoding="utf-8")))
    rng = random.Random(20261112)
    picks = []
    for role in ("calibration_seen", "selection"):
        for label in ("Pathogenic", "No Pathogenic"):
            pool = [r for r in rows if r["role"] == role and r["label"] == label
                    and (ROOT / r["local_path"]).exists()]
            rng.shuffle(pool)
            seen_genus = set()
            for r in pool:
                if r["genus"] in seen_genus:
                    continue
                seen_genus.add(r["genus"])
                picks.append(r)
                if len(seen_genus) == (2 if role == "calibration_seen" else 1):
                    break
    return picks


def read_fasta(path):
    with gzip.open(ROOT / path, "rt", encoding="utf-8") as handle:
        return handle.read()


def summarize(report):
    if not isinstance(report, dict):
        return None
    out = {k: report.get(k) for k in ("verdict", "disposition", "requires_review")}
    for key in ("confidence", "familiarity", "model", "input_guard", "uncertainty"):
        value = report.get(key)
        out[key] = value if not isinstance(value, dict) else {k: v for k, v in value.items()
                                                                if not isinstance(v, (list, dict)) or len(str(v)) < 120}
    out["ckks"] = {k: v for k, v in (report.get("ckks") or {}).items() if not isinstance(v, (list, dict))}
    out["pda_status"] = (report.get("pda") or {}).get("status")
    out["evidence_status"] = (report.get("evidence") or {}).get("status")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:4173")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    results, passed, failed = [], 0, 0

    def record(name, ok, detail):
        nonlocal passed, failed
        passed += bool(ok)
        failed += (not ok)
        results.append({"test": name, "pass": bool(ok), **detail})
        print(("PASS " if ok else "FAIL ") + name, json.dumps(detail, default=str)[:400], flush=True)

    # --- static pages and read-only API ---
    for path, needle in (("/", b"HelixGuard"), ("/app.js", b"v2"), ("/styles.css", b"{")):
        st, body, t, hdr = call(base, "GET", path)
        record(f"static {path}", st == 200 and needle in body, {"status": st, "bytes": len(body)})
    st, body, t, hdr = call(base, "GET", "/api/health")
    record("api health", st == 200 and (as_json(body) or {}).get("status"), {"status": st, "body": as_json(body)})
    record("security headers present", "no-store" in (hdr.get("Cache-Control", "")),
           {"headers": {k: v for k, v in hdr.items() if k in ("Cache-Control", "Referrer-Policy", "Content-Security-Policy")}})
    for path in ("/api/project-status", "/api/capstone-results", "/api/privacy-status", "/api/project-limitations"):
        st, body, t, _ = call(base, "GET", path)
        record(f"api {path}", st == 200 and as_json(body) is not None, {"status": st})

    # --- real genomes through v2 ---
    first_id = None
    for row in load_genomes():
        fasta = read_fasta(row["local_path"])
        st, body, t, _ = call(base, "POST", "/api/v2/analyses", request_body(row["accession"], fasta))
        rep = as_json(body)
        ok = st == 200 and isinstance(rep, dict) and rep.get("verdict") in (
            "PATHOGEN_CAPACITY_LIKELY", "PATHOGEN_CAPACITY_UNLIKELY", "PATHOGEN_CAPACITY_UNCERTAIN")
        record(f"v2 genome {row['accession']} ({row['genus']}, label={row['label']}, role={row['role']})", ok,
               {"status": st, "seconds": round(t, 1), "summary": summarize(rep)})
        if ok and first_id is None:
            first_id = rep["analysis_id"]
    if first_id:
        for suffix, needle in (("report.json", b"analysis_id"), ("report.md", b"#")):
            st, body, t, _ = call(base, "GET", f"/api/v2/analyses/{first_id}/{suffix}")
            record(f"download {suffix}", st == 200 and needle in body, {"status": st, "bytes": len(body)})

    # --- inputs that must be refused or flagged ---
    small = ">tiny\n" + "ACGT" * 250 + "\n"
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", request_body("tiny", small))
    rep = as_json(body)
    record("too small (1 kb) -> no result", st == 200 and rep and rep.get("disposition") == "INPUT_NOT_SUPPORTED_NO_RESULT",
           {"status": st, "summary": summarize(rep)})
    rng = random.Random(1)
    big = ">big\n" + "".join(rng.choice("ACGT") for _ in range(14_000_000)) + "\n"
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", request_body("huge", big))
    rep = as_json(body)
    record("too large (14 Mb) -> no result", st == 200 and rep and rep.get("disposition") == "INPUT_NOT_SUPPORTED_NO_RESULT",
           {"status": st, "seconds": round(t, 1), "summary": summarize(rep)})
    del big
    protein = ">prot\n" + "MKTAYIAKQRQISFVKSHFSRQ" * 40000 + "\n"
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", request_body("protein", protein))
    record("protein FASTA refused or no result", st in (200, 422) and (st == 422 or (as_json(body) or {}).get("disposition")
           == "INPUT_NOT_SUPPORTED_NO_RESULT"), {"status": st, "body": (as_json(body) or {}).get("message") or summarize(as_json(body))})
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", request_body("virus", small, domain="virus"))
    rep = as_json(body)
    record("virus domain disabled by scope", st in (200, 422) and (st == 422 or "DISABLED" in json.dumps(rep)),
           {"status": st, "disposition": (rep or {}).get("disposition"), "message": (rep or {}).get("message")})
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", request_body("empty", ""))
    record("empty fasta -> 422", st == 422, {"status": st, "message": (as_json(body) or {}).get("message")})
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", request_body("notfasta", "this is not a fasta file at all"))
    record("non-FASTA text refused", st in (200, 422), {"status": st, "message": (as_json(body) or {}).get("message"),
                                                      "disposition": (as_json(body) or {}).get("disposition")})
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", {"schema_version": "helixguard-analysis-request-v1"})
    record("missing fields -> 422", st == 422, {"status": st})
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", request_body("extra", small, surprise="x"))
    record("unknown field -> 422", st == 422, {"status": st})
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", raw=b"{not json", ctype="application/json")
    record("malformed JSON -> 422", st == 422, {"status": st})
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", raw=b"{}", ctype="text/plain")
    record("wrong content type -> 415", st == 415, {"status": st})
    st, body, t, _ = call(base, "PUT", "/api/v2/analyses", raw=b"{}")
    record("PUT rejected -> 405", st == 405, {"status": st})
    st, body, t, _ = call(base, "POST", "/api/v3/analyses", request_body("x", small))
    record("unknown POST route -> 405", st == 405, {"status": st})
    for path in ("/../../etc/passwd", "/%2e%2e/%2e%2e/configs/capstone_training_v2.json", "/api/v2/analyses/..%2f..%2fx/report.json",
                 "/nope"):
        st, body, t, _ = call(base, "GET", path)
        record(f"path probe {path} not served", st in (400, 403, 404) and b"capstone" not in body[:400].lower(),
               {"status": st})

    # --- concurrency: one analysis at a time ---
    rows = load_genomes()
    fasta = read_fasta(rows[0]["local_path"])
    holder = {}
    worker = threading.Thread(target=lambda: holder.update(
        r=call(base, "POST", "/api/v2/analyses", request_body("concurrent-a", fasta))))
    worker.start()
    time.sleep(2.5)
    st, body, t, _ = call(base, "POST", "/api/v2/analyses", request_body("concurrent-b", small))
    record("second simultaneous request -> 429 busy", st == 429, {"status": st, "message": (as_json(body) or {}).get("message")})
    worker.join()
    record("first request still completes", holder["r"][0] == 200, {"status": holder["r"][0]})

    # --- v1 endpoint still works on one genome ---
    st, body, t, _ = call(base, "POST", "/api/v1/analyses", request_body(rows[0]["accession"], fasta,
                                                                          accession=rows[0]["accession"]))
    rep = as_json(body)
    record("v1 endpoint on same genome", st == 200 and isinstance(rep, dict) and "disposition" in rep,
           {"status": st, "seconds": round(t, 1), "disposition": (rep or {}).get("disposition"),
            "probability": ((rep or {}).get("model") or {}).get("raw_probability")})

    out = {"base": base, "passed": passed, "failed": failed, "results": results,
           "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    path = ROOT / "data/reports/v2/frontend_test_report.json"
    path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"\nDONE passed={passed} failed={failed} -> {path}", flush=True)


if __name__ == "__main__":
    main()
