import unittest
from harness.video_models import Capabilities, VideoRequest, plan, split_seconds

CAPS = Capabilities(name="m", durations=(5, 10), aspect_ratios=("16:9",), resolutions=("720p",),
                    last_frame=False, max_reference_images=2, max_prompt_chars=50)


class PlanTests(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(plan(VideoRequest("a cat", 5, "16:9", "720p"), CAPS).ok)

    def test_duration_rounded_up_with_note(self):
        p = plan(VideoRequest("a cat", 3, "16:9", "720p"), CAPS)
        self.assertTrue(p.ok and p.request.seconds == 5 and p.notes)

    def test_duration_too_long_blocks(self):
        self.assertFalse(plan(VideoRequest("a cat", 7, "16:9", "720p"), CAPS).ok)

    def test_unsupported_inputs_block(self):
        r = VideoRequest("a cat", 5, "9:16", "1080p", first_frame="a.png", last_frame="b.png", reference_video="https://x")
        self.assertEqual(len(plan(r, CAPS).problems), 4)

    def test_last_frame_needs_first(self):
        self.assertFalse(plan(VideoRequest("x", 5, "16:9", "720p", last_frame="b.png"), CAPS).ok)

    def test_negative_folded_and_audio_dropped(self):
        p = plan(VideoRequest("a cat", 5, "16:9", "720p", audio=True, negative=("dogs",), seed=3), CAPS)
        self.assertIn("Avoid: dogs", p.request.prompt)
        self.assertFalse(p.request.audio)
        self.assertEqual(len(p.notes), 2)

    def test_prompt_length(self):
        self.assertFalse(plan(VideoRequest("x" * 60, 5, "16:9", "720p"), CAPS).ok)

    def test_too_many_refs(self):
        self.assertFalse(plan(VideoRequest("x", 5, "16:9", "720p", reference_images=("1", "2", "3")), CAPS).ok)

    def test_split(self):
        self.assertEqual(split_seconds(25, CAPS), [10, 10, 5])
        self.assertEqual(split_seconds(3, CAPS), [5])


if __name__ == "__main__":
    unittest.main()
