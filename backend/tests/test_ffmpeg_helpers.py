import subprocess
from pathlib import Path
from backend.ffmpeg_utils import (
    burn_subtitles,
    concat_videos,
    crop_vertical_916,
    get_media_duration,
    has_audio_stream,
    image_ken_burns,
    merge_scene_av,
    mix_music_ducked,
)
from backend.mock_engine import make_gradient_image, make_mock_clip, make_mock_speech


def test_mock_clip_duration(tmp_path):
    c = tmp_path / "a.mp4"
    make_mock_clip(c, duration=7.0)
    dur = get_media_duration(c)
    assert 6.5 <= dur <= 7.5


def test_merge_scene_av(tmp_path):
    v = make_mock_clip(tmp_path / "v.mp4", duration=6.0)
    a = make_mock_speech(tmp_path / "a.mp3", duration=9.0)
    out = tmp_path / "merged.mp4"
    merge_scene_av(v, Path(tmp_path / "a.mp3"), out)
    assert out.exists()
    assert get_media_duration(out) >= 8.5


def test_merge_scene_av_ambience(tmp_path):
    """Clip soundtrack (MiniMax H3 style) is kept under narration when asked."""
    clip = tmp_path / "with_audio.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "testsrc=duration=4:size=320x240:rate=24",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
            "-shortest", "-c:v", "libx264", "-preset", "veryfast",
            "-c:a", "aac", str(clip),
        ],
        check=True, capture_output=True,
    )
    assert has_audio_stream(clip)
    speech = tmp_path / "s.mp3"
    make_mock_speech(speech, duration=4.0)
    out = tmp_path / "amb.mp4"
    merge_scene_av(clip, speech, out, ambience=True)
    assert out.exists()
    assert has_audio_stream(out)
    assert 3.5 <= get_media_duration(out) <= 5.0


def test_merge_scene_av_ambience_silent_clip(tmp_path):
    """A silent clip with ambience=True still merges (falls back to narration)."""
    silent = make_mock_clip(tmp_path / "silent.mp4", duration=4.0)
    speech = tmp_path / "s2.mp3"
    make_mock_speech(speech, duration=4.0)
    out = tmp_path / "silent_merged.mp4"
    merge_scene_av(silent, speech, out, ambience=True)
    assert out.exists()
    assert has_audio_stream(out)


def test_concat(tmp_path):
    c1 = make_mock_clip(tmp_path / "c1.mp4", duration=4.0)
    c2 = make_mock_clip(tmp_path / "c2.mp4", duration=4.0)
    out = tmp_path / "cat.mp4"
    concat_videos([c1, c2], out)
    assert 7.5 <= get_media_duration(out) <= 8.5


def test_crop_vertical(tmp_path):
    c = make_mock_clip(tmp_path / "v.mp4", duration=3.0)
    out = tmp_path / "vert.mp4"
    crop_vertical_916(c, out)
    assert out.exists()
    assert get_media_duration(out) > 0


def test_ken_burns(tmp_path):
    img = make_gradient_image(tmp_path / "i.png")
    out = tmp_path / "kb.mp4"
    image_ken_burns(img, out, duration=4.0)
    assert 3.5 <= get_media_duration(out) <= 4.5
