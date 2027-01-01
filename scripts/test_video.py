import unittest
from video import command


class Options(unittest.TestCase):
    def test_quality(self):
        url = 'https://youtu.be/example1234'
        args = command(dict(video_url=url, desired_quality="720p"))
        self.assertEqual(args[-2:], ["--", url])
        self.assertIn("bv*[height<=720]+ba/b[height<=720]/bv[height<=720]", args)
        self.assertIn('--no-playlist', args)

    def test_options(self):
        args = command(dict(video_url="https://youtube.com/playlist?list=abc",
                            video_quality="1080 (Full HD)", trim_start="1:00",
                            playlist_items="1,2", embed_metadata=True))
        self.assertIn("*1:00-inf", args)
        self.assertIn("--embed-metadata", args)
        self.assertIn("--yes-playlist", args)

    def test_invalid(self):
        for link in ("http://localhost/", "https://unrelated.example/", "https://user@youtube.com/"):
            with self.assertRaises(ValueError):
                command({"video_url": link})
