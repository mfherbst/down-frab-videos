import argparse
import io
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import down_frab_videos as dfv


def builder(*languages, video_format="hd"):
    page = ''.join('<a href="conf-7-{}-Example.mp4">video</a>'.format(lang)
                   for lang in languages)
    with patch.object(dfv.requests, 'get') as get:
        get.return_value.content = page.encode()
        return dfv.media_url_builder("https://example.org", video_format, True)


class AudioLanguageTests(unittest.TestCase):
    def test_default_still_selects_most_tracks(self):
        media = builder("eng", "eng-deu", "fra")
        self.assertTrue(media.get_url(7).endswith("7-eng-deu-Example.mp4"))

    def test_exact_match_ignores_order_and_repeated_codes(self):
        media = builder("deu-eng-fra", "eng-deu", "eng")
        url = media.get_url(7, ["deu", "eng", "deu"])
        self.assertTrue(url.endswith("7-eng-deu-Example.mp4"))
        self.assertTrue(media.get_url(7, ["eng"]).endswith("7-eng-Example.mp4"))

    def test_prefers_fewest_extra_tracks(self):
        media = builder("fr-de-en", "en-de", "fr")
        self.assertTrue(media.get_url(7, ["eng"]).endswith("7-en-de-Example.mp4"))

    def test_languages_must_be_in_the_same_file(self):
        media = builder("eng", "deu")
        with self.assertRaises(dfv.InvalidLanguagesError):
            media.get_url(7, ["eng", "deu"])
        with self.assertRaises(dfv.UnknownTalkIdError):
            media.get_url(8, ["eng"])

    def test_repeated_cli_option(self):
        parser = argparse.ArgumentParser()
        dfv.add_args_to_parser(parser)
        args = parser.parse_args(["--language", "EN", "--language", "deu", "7"])
        self.assertEqual(args.language, ["eng", "deu"])
        self.assertEqual(args.ids, ["7"])

    def test_rejects_unknown_language_at_parse_time(self):
        parser = argparse.ArgumentParser()
        dfv.add_args_to_parser(parser)
        with patch("sys.stderr", new_callable=io.StringIO) as error:
            with self.assertRaises(SystemExit):
                parser.parse_args(["--language", "zz", "7"])
            self.assertIn("ISO 639", error.getvalue())

    def test_requests_fallback_reports_selected_file_status(self):
        url = builder("en", "en-de").get_url(7, ["eng"])
        with tempfile.TemporaryDirectory() as directory, patch("sys.stdout"):
            with patch.object(dfv.requests, "get") as get:
                manager = dfv.download_manager()
                for ok, status in [(True, 0), (False, 1)]:
                    get.return_value = SimpleNamespace(headers={}, content=b"", ok=ok)
                    result = manager.download(url, directory, method="requests")
                    self.assertEqual(result, status)

    @patch.object(dfv, "download_manager")
    def test_missing_track_does_not_block_other_formats(self, manager):
        manager.return_value.download.return_value = 0
        schedule = SimpleNamespace(lectures={7: {"id": 7, "slug": "test"}})
        formats = [builder("fr", video_format="sd"), builder("en")]
        with tempfile.TemporaryDirectory() as directory:
            downloader = dfv.lecture_downloader(schedule, formats, directory)
            with patch.object(downloader, "info_text", return_value=""):
                with self.assertRaisesRegex(dfv.InvalidLanguagesError, "sd.*eng"):
                    downloader.download(7, language=["eng"])
        downloads = manager.return_value.download.call_args_list
        self.assertEqual(len(downloads), 1)
        self.assertTrue(downloads[0][0][0].endswith("7-en-Example.mp4"))
