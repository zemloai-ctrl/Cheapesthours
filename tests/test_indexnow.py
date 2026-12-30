"""python3 -m unittest tests/test_indexnow.py"""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("indexnow", ROOT / ".github/scripts/indexnow.py")
indexnow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(indexnow)
S = indexnow.SITE


def xml(*paths):
    return "".join(f"<url><loc>{S}{p}</loc><lastmod>2026-01-01</lastmod></url>" for p in paths)


class IndexNow(unittest.TestCase):
    def test_added_changed_and_removed_pages(self):
        urls = indexnow.select(xml("/", "/old/", "/same/", "/changed/"), xml("/", "/new/", "/same/", "/changed/"),
                               ["changed/index.html", "sitemap.xml", "assets/a.css"], "")
        self.assertEqual(urls, [S + "/changed/", S + "/new/", S + "/old/"])

    def test_pages_outside_the_sitemap_are_not_sent(self):
        both = xml("/", "/a/")
        self.assertEqual(indexnow.select(both, both, ["result/index.html", ".github/index.html", "_worker.js"],
                                         "x [indexnow: /secret/ //evil.example/]"), [])

    def test_worker_pages_are_named_in_the_commit(self):
        both = xml("/", "/a/", "/b/")
        self.assertEqual(indexnow.select(both, both, ["_worker.js"], "Title\n\n[indexnow: /a/, /b/]"),
                         [S + "/a/", S + "/b/"])

    def test_key_file_matches(self):
        self.assertRegex(indexnow.KEY, r"^[0-9a-f]{32}$")
        self.assertEqual((ROOT / f"{indexnow.KEY}.txt").read_text(), indexnow.KEY)

    def test_every_sitemap_address_is_on_this_site(self):
        urls = indexnow.locations((ROOT / "sitemap.xml").read_text())
        self.assertTrue(urls and all(url.startswith(S + "/") for url in urls))

    def run_main(self, arguments, env, **patches):
        out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(out), \
                contextlib.chdir(ROOT), mock.patch.multiple(indexnow, **patches):
            indexnow.main(arguments)
        return out.getvalue()

    def test_nothing_is_sent_before_publication_is_confirmed(self):
        send = mock.Mock()
        env = {"BEFORE_SHA": "a" * 40, "AFTER_SHA": "b" * 40}
        for ok in (False, True):
            self.run_main([], env, changed_urls=lambda *_: [S + "/"], published=lambda _: ok, send=send)
            self.assertEqual(send.call_count, int(ok))

    def test_first_push_does_not_send_the_whole_site(self):
        send = mock.Mock()
        self.run_main([], {"BEFORE_SHA": "0" * 40, "AFTER_SHA": "b" * 40}, send=send)
        send.assert_not_called()

    def test_links_for_sending_by_hand(self):
        out = self.run_main(["--links", "/"], {}, send=mock.Mock(side_effect=AssertionError))
        self.assertEqual(out.strip(), f"https://api.indexnow.org/indexnow?url=https%3A%2F%2F{indexnow.HOST}%2F"
                                      f"&key={indexnow.KEY}")

    def test_network_failure_is_only_reported(self):
        out = self.run_main(["/"], {}, fetch=mock.Mock(side_effect=OSError("down")))
        self.assertIn("nothing sent", out)


if __name__ == "__main__":
    unittest.main()
