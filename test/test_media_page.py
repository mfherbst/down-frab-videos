"""Exercise directory parsing without contacting a media server."""

import unittest
from unittest.mock import patch

from down_frab_videos import InvalidMediaPageError, get_format_list, media_url_builder


PREFIX = "https://media.example.invalid"


@patch("down_frab_videos.requests.get")
class MediaPageTest(unittest.TestCase):
    def test_formats_ignore_anchors_without_href(self, get):
        get.return_value.content = b'<a name="top"></a><a href="h264-hd/">HD</a>'
        self.assertEqual(get_format_list(PREFIX), ["h264-hd"])

    def test_media_ignore_anchors_without_href(self, get):
        get.return_value.content = (
            b'<a name="top"></a><a href="38c3-1-eng-Title_hd.mp4">Talk</a>'
        )
        media = media_url_builder(PREFIX, "h264-hd", raise_on_error=True)
        self.assertEqual(media.get_url(1), PREFIX + "/h264-hd/38c3-1-eng-Title_hd.mp4")

    def test_chinese_language_codes(self, get):
        get.return_value.content = (
            b'<a href="38c3-1-chi-eng-Title_hd.mp4">Chinese and English</a>'
            b'<a href="38c3-2-zh-Title_hd.mp4">Chinese</a>'
            b'<a href="38c3-3-zhn-Title_hd.mp4">Nong Zhuang</a>'
        )
        media = media_url_builder(PREFIX, "h264-hd")
        self.assertEqual(media.get_languages(1), {"zho", "eng"})
        self.assertEqual(media.get_languages(2), {"zho"})
        self.assertEqual(media.get_languages(3), {"zhn"})

    def test_empty_language_code_obeys_raise_on_error(self, get):
        get.return_value.content = (
            b'<a href="38c3-1-eng--Title_hd.mp4">Malformed</a>'
            b'<a href="38c3-2-deu-Title_hd.mp4">Valid</a>'
        )
        with self.assertRaises(InvalidMediaPageError):
            media_url_builder(PREFIX, "h264-hd", raise_on_error=True)

        media = media_url_builder(PREFIX, "h264-hd")
        self.assertNotIn(1, media.cached)
        self.assertEqual(media.get_languages(2), {"deu"})
