#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for pctx v0.6 knowledge metadata, sharing and history.

Run from the Seed repo:
    py -3 tools/pctx/test_pctx_v06.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PCTX = Path(__file__).with_name("pctx.py")


class PctxV06Tests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="pctx-v06-")
        self.hub = Path(self._tmp.name)
        (self.hub / "hub.yaml").write_text(
            "schemaVersion: 1\nname: TestHub\ndescription: test\n"
            "paths:\n  projects: projects\n  adapters: adapters\n  templates: templates\n  tools: tools\n  specs: specs\n"
            "defaults:\n  cardMaxChars: 2400\n",
            encoding="utf-8",
        )
        for pid in ("e187", "e184", "e127"):
            root = self.hub / "repos" / pid
            root.mkdir(parents=True, exist_ok=True)
            pdir = self.hub / "projects" / pid
            for sub in ("docs/project", "docs/process", "docs/inbox", "knowledge/entries",
                        "knowledge/inbox", "knowledge/stats"):
                (pdir / sub).mkdir(parents=True, exist_ok=True)
            man = {
                "schemaVersion": 1, "id": pid, "name": pid.upper(), "status": "active",
                "root": root.as_posix(), "docs": {"project": "docs/project", "process": "docs/process", "inbox": "docs/inbox"},
            }
            (pdir / "project.yaml").write_text(yaml.safe_dump(man, allow_unicode=True, sort_keys=False), encoding="utf-8")
            (pdir / "card.md").write_text(f"# {pid}\n\nTest project.\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def run_pctx(self, *args, expect=0):
        proc = subprocess.run(
            [sys.executable, str(PCTX), "--hub", str(self.hub), "--json", *args],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(proc.returncode, expect, msg=f"{args}\nstdout={proc.stdout}\nstderr={proc.stderr}")
        if not proc.stdout.strip():
            return None
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            self.fail(f"non-JSON output for {args}: {proc.stdout!r} ({exc})")

    def remember(self, project, title, body="Body.", topics="pump", visibility="shared", **extra):
        args = ["remember", project, "--title", title, "--kind", "procedure", "--body", body,
                "--source", "test:unit", "--topics", topics, "--visibility", visibility, "--allow-duplicate"]
        for key, value in extra.items():
            args += [f"--{key}", str(value)]
        return self.run_pctx(*args)

    def get(self, project, kid):
        return self.run_pctx("get", project, kid)

    def test_remember_fields_and_ai_review_history(self):
        r = self.remember("e187", "Pump startup procedure", topics="Pump, RF, pump")
        kid = r["id"]
        rec = self.get("e187", kid)
        self.assertEqual(rec["origin"], "e187")
        self.assertEqual(rec["topics"], ["pump", "rf"])
        self.assertEqual(rec["visibility"], "shared")
        self.assertEqual(rec["revision"], 1)
        hits = self.run_pctx("recall", "e187", "pump", "--include-shared")
        self.assertTrue(any(h["id"] == kid for h in hits))
        self.assertFalse(hits[0]["shared"])

        # AI changes a candidate: old version archived, revision bumps, no review flag yet.
        e = self.run_pctx("edit", "e187", kid, "--body", "Body v2", "--by", "ai", "--reason", "test revise")
        self.assertTrue(e["changed"])
        self.assertEqual(e["revision"], 2)
        self.assertFalse(e["needs_review"])
        self.assertIn("revision: 2", (self.hub / "projects" / "e187" / "knowledge" / "inbox" / f"{kid}.md").read_text(encoding="utf-8"))

        self.run_pctx("promote", "e187", kid)
        e3 = self.run_pctx("edit", "e187", kid, "--body", "Body v3", "--by", "ai", "--reason", "agent correction")
        self.assertEqual(e3["revision"], 3)
        self.assertTrue(e3["needs_review"])
        rec3 = self.get("e187", kid)
        self.assertTrue(rec3["needs_review"])
        self.assertEqual(rec3["status"], "verified")
        hist = list((self.hub / "projects" / "e187" / "knowledge" / "history" / kid).glob("*.md"))
        self.assertGreaterEqual(len(hist), 2)
        self.assertTrue(any("Body v2" in h.read_text(encoding="utf-8") for h in hist))
        rv = self.run_pctx("review", "e187", kid, "--note", "checked")
        self.assertFalse(rv["needs_review"])
        self.assertFalse(self.get("e187", kid)["needs_review"])

    def test_supersede_and_links(self):
        old = self.remember("e187", "Old pump rule")["id"]
        new = self.remember("e187", "New pump rule")["id"]
        s = self.run_pctx("supersede", "e187", old, "--by", new, "--reason", "replaced")
        self.assertTrue(s["ok"])
        self.assertEqual(self.get("e187", old)["status"], "superseded")
        self.assertEqual(self.get("e187", old)["related"], [])
        l = self.run_pctx("link", "e187", new, "--related", old, "--conflict", old, "--note", "need check")
        self.assertIn(old, l["related"])
        self.assertIn(old, l["conflict_with"])
        self.assertTrue(l["needs_review"])
        self.assertTrue(self.get("e187", new)["needs_review"])
        self.run_pctx("review", "e187", new)
        rec = self.get("e187", new)
        self.assertFalse(rec["needs_review"])
        self.assertEqual(rec["conflict_with"], [])

    def test_sharing_is_direct_and_nontransitive_with_local_priority(self):
        self.run_pctx("sharing", "--link", "e187", "e184")
        self.run_pctx("sharing", "--link", "e184", "e127")
        info = self.run_pctx("sharing", "--project", "e187")
        self.assertEqual(info["peers"], ["e184"])
        self.assertEqual(info["issues"], [])

        own = self.remember("e187", "Pump local rule")["id"]
        shared = self.remember("e184", "Pump peer rule")["id"]
        private = self.remember("e184", "Pump private rule", visibility="private")["id"]
        far = self.remember("e127", "Pump far rule")["id"]

        hits = self.run_pctx("recall", "e187", "pump", "--include-shared", "--limit", "20")
        ids = [h["id"] for h in hits]
        self.assertIn(own, ids)
        self.assertIn(shared, ids)
        self.assertNotIn(private, ids)
        self.assertNotIn(far, ids)
        self.assertEqual(ids[0], own, "local entries must outrank shared entries")
        by_id = {h["id"]: h for h in hits}
        self.assertEqual(by_id[own]["origin"], "e187")
        self.assertEqual(by_id[shared]["origin"], "e184")
        self.assertTrue(by_id[shared]["shared"])

        # Direct-only: e127 sees its own + e184 shared, not e187.
        far_hits = self.run_pctx("recall", "e127", "pump", "--include-shared", "--limit", "20")
        far_ids = [h["id"] for h in far_hits]
        self.assertIn(far, far_ids)
        self.assertIn(shared, far_ids)
        self.assertNotIn(own, far_ids)

        # Unknown peer is rejected; failed writes do not corrupt sharing.yaml.
        bad = self.run_pctx("sharing", "--link", "e187", "nope", expect=2)
        self.assertIsNone(bad)
        self.assertEqual(self.run_pctx("sharing", "--project", "e187")["peers"], ["e184"])

    def test_migrate_legacy_entry_backfills_fields(self):
        inbox = self.hub / "projects" / "e187" / "knowledge" / "inbox"
        legacy = inbox / "K-E187-0100.md"
        legacy_text = (
            "---\nid: K-E187-0100\ntitle: Legacy rule\nkind: pitfall\nstatus: candidate\n"
            "confidence: medium\ntriggers: [legacy]\nsource: [user]\ncreated: '2026-12-21'\nverified: ''\n---\n\n"
            "Legacy body stays unchanged.\n"
        )
        legacy.write_text(legacy_text, encoding="utf-8")
        dry = self.run_pctx("migrate-knowledge", "e187", "--dry-run")
        self.assertTrue(dry["dryRun"])
        self.assertIn("K-E187-0100", [x["id"] for x in dry["changed"]])
        self.assertNotIn("origin:", legacy.read_text(encoding="utf-8"))
        self.run_pctx("migrate-knowledge", "e187")
        fm = yaml.safe_load(legacy.read_text(encoding="utf-8").split("---")[1])
        self.assertEqual(fm["origin"], "e187")
        self.assertEqual(fm["visibility"], "shared")
        self.assertEqual(fm["topics"], [])
        self.assertEqual(fm["revision"], 1)
        self.assertIn("Legacy body stays unchanged.", legacy.read_text(encoding="utf-8"))
        hist = list((self.hub / "projects" / "e187" / "knowledge" / "history" / "K-E187-0100").glob("*.md"))
        self.assertEqual(len(hist), 1)
        validation = self.run_pctx("validate", "e187")
        codes = [i["code"] for i in validation["projects"][0]["issues"]]
        self.assertNotIn("knowledge.origin", codes)
        self.assertNotIn("knowledge.visibility", codes)
        self.assertNotIn("knowledge.topics", codes)


    def test_remember_verified_needs_review(self):
        r = self.run_pctx(
            "remember", "e187", "--title", "Pump vacuum topic index", "--kind", "index",
            "--status", "verified", "--confidence", "medium", "--triggers", "pump,vacuum",
            "--source", "test:unit", "--body", "Index body", "--topics", "pump",
            "--visibility", "shared", "--allow-duplicate", "--needs-review",
            "--review-note", "AI 整理生成的主题总纲",
        )
        kid = r["id"]
        self.assertTrue(r["needs_review"])
        path = self.hub / "projects" / "e187" / "knowledge" / "entries" / f"{kid}.md"
        self.assertTrue(path.exists())
        fm = yaml.safe_load(path.read_text(encoding="utf-8").split("---")[1])
        self.assertEqual(fm["status"], "verified")
        self.assertEqual(fm["kind"], "index")
        self.assertTrue(fm["needs_review"])
        self.assertEqual(fm["review_note"], "AI 整理生成的主题总纲")
        self.assertIn("knowledge.review-pending-create", self.run_pctx("capabilities")["features"])
        self.run_pctx(
            "remember", "e187", "--title", "Candidate cannot need review", "--kind", "procedure",
            "--status", "candidate", "--body", "x", "--needs-review", expect=2,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
