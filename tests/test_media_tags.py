"""Technical tags have either a file-stream or a filename source."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from app.domain.media_tags import FILENAME, STREAM, MediaTag, technical_tags, video_bit_depth
from app.infrastructure.media_metadata import inspect_media

RELEASE_NAME = r"TV\Example.S03E02.1080p.10bit.AMZN.WEB-DL.DDP5.1.HEVC-Group.mkv"


class MediaTagTests(TestCase):
    def test_offline_filename_shows_only_inferred_technical_tags(self):
        self.assertEqual(technical_tags(RELEASE_NAME, {}), (
            MediaTag("HEVC", FILENAME), MediaTag("1080p", FILENAME),
            MediaTag("10-bit", FILENAME), MediaTag("5.1", FILENAME),
        ))
        self.assertEqual(technical_tags("Title.HEVC.4K.txt", {}), ())

    def test_verified_measurement_beats_incompatible_filename(self):
        fields = {"Video codec": "h264", "Dimensions": "1280 × 720", "Video field order": "progressive",
                  "Audio channels": 6}
        self.assertEqual(technical_tags(RELEASE_NAME, fields), (
            MediaTag("H.264", STREAM), MediaTag("720p", STREAM),
            MediaTag("10-bit", FILENAME), MediaTag("6 ch", STREAM),
        ))

    def test_dimensions_without_field_order_do_not_claim_progressive(self):
        self.assertEqual(technical_tags("Example.1080p.mkv", {"Dimensions": "1920 × 1080"}),
                         (MediaTag("1920×1080", STREAM),))

    def test_probe_skips_attached_art_and_uses_first_audio_stream(self):
        data = {"streams": [
            {"codec_type": "video", "codec_name": "mjpeg", "index": 0,
             "disposition": {"attached_pic": 1}},
            {"codec_type": "video", "codec_name": "hevc", "width": 1920, "height": 1080,
             "pix_fmt": "yuv420p10le", "field_order": "progressive"},
            {"codec_type": "audio", "codec_name": "eac3", "channels": 6,
             "channel_layout": "5.1(side)"},
            {"codec_type": "audio", "codec_name": "aac", "channels": 2,
             "channel_layout": "stereo"},
        ]}
        with patch("app.infrastructure.media_metadata.run_tool", return_value=json.dumps(data).encode()):
            fields, height, _ = inspect_media(Path("Test.mkv"), "ffprobe", None)
        self.assertEqual(height, 1080)
        self.assertEqual(technical_tags("Test.mkv", fields), (
            MediaTag("HEVC", STREAM), MediaTag("1080p", STREAM),
            MediaTag("10-bit", STREAM), MediaTag("5.1", STREAM),
        ))

    def test_depth_only_claims_known_formats_or_explicit_raw_value(self):
        self.assertEqual(video_bit_depth({"pix_fmt": "p010le"}), 10)
        self.assertEqual(video_bit_depth({"bits_per_raw_sample": "12", "pix_fmt": "yuv420p10le"}), 12)
        self.assertIsNone(video_bit_depth({"pix_fmt": "unrecognized_10le"}))

    def test_bad_layout_does_not_claim_surround_when_probe_disagrees(self):
        self.assertEqual(technical_tags(RELEASE_NAME, {"Audio layout": "5.1", "Audio channels": 2})[-1],
                         MediaTag("2 ch", STREAM))
