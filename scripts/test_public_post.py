from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock
from public_post import media_urls, public_post, save


class PublicPosts(TestCase):
    def test_links(self):
        self.assertEqual(public_post("https://t.me/s/News/45?single"), "News/45")
        for link in ["https://t.me/c/23/4", "https://example.org/group/34", "https://t.me/+invite"]:
            with self.assertRaises(ValueError):
                public_post(link)

    def test_multiple_attachments(self):
        html = """<div data-post="abc/9">
        <video src="https://cdn2.telesco.pe/file/video"></video>
        <a class="tgme_widget_message_photo_wrap" style="background:url('https://cdn4.telesco.pe/file/photo')"></a>
        </div>"""
        self.assertEqual(len(media_urls(html, "ABC/9")), 2)

    def test_no_attachment_for_avatar_and_link_preview(self):
        html = """<div data-post="abc/4">
        <img src="https://cdn1.telesco.pe/avatar.jpg">
        <a class="tgme_widget_message_link_preview" style="background:url(https://cdn2.telesco.pe/cover.jpg)"></a>
        </div>"""
        with self.assertRaisesRegex(ValueError, "No public attachment"):
            media_urls(html, "abc/4")

    def test_missing_or_foreign(self):
        for html in ["", '<div data-post="abc/9"><video src="https://example.org/v"></video></div>']:
            with self.assertRaises(ValueError):
                media_urls(html, "abc/9")

    def test_stream_cleanup(self):
        with TemporaryDirectory() as td:
            dest = Path(td) / "out"
            session = MagicMock()
            response = session.get.return_value.__enter__.return_value
            response.status_code = 200
            response.headers = {"Content-Type": "image/jpeg"}
            response.iter_content.return_value = []
            with self.assertRaises(ValueError):
                save(session, "https://example.org", dest)
            self.assertFalse(dest.with_suffix(".part").exists())
            response.iter_content.return_value = [b"one", b"two"]
            save(session, "https://example.org", dest)
            self.assertEqual(dest.with_suffix(".jpg").read_bytes(), b"onetwo")
