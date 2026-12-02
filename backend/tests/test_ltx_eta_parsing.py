"""Regression tests for LTX 2.5 progress ETA parsing."""
from backend.clients.ltx25_cli import _parse_time_str, _format_seconds, RATE_RE, IT_RATE_RE, PROGRESS_RE


def test_parse_time_str_mm_ss():
    assert _parse_time_str("02:15") == 135.0
    assert _parse_time_str("14:10") == 850.0
    assert _parse_time_str("01:23:45") == 5025.0


def test_parse_time_str_strips_trailing_rate():
    assert _parse_time_str("00:00, 24.12s/it") == 0.0
    assert _parse_time_str("14:10, 212.51s/it") == 850.0


def test_parse_time_str_handles_none_and_junk():
    assert _parse_time_str(None) is None
    assert _parse_time_str("") is None
    assert _parse_time_str("?") is None


def test_format_seconds():
    assert _format_seconds(0) == "0s"
    assert _format_seconds(45) == "45s"
    assert _format_seconds(75) == "1m 15s"
    assert _format_seconds(3725) == "1h 2m"
    assert _format_seconds(None) == "…"
    assert _format_seconds("bad") == "…"


def test_tqdm_lines_are_parsed_without_exception():
    cases = [
        " 50%|█████     | 4/8 [14:11<14:10, 212.51s/it]",
        " 25%|███▌     | 2/8 [00:48<02:24, 24.12s/it]",
        " 100%|██████████| 8/8 [03:12<00:00, 24.12s/it]",
        " 100%|██████████| 8/8 [03:12, 24.12s/it]",
        " 12%|█▎       | 1/8 [03:32<?, ?s/it]",
        " 0%|          | 0/8 [00:00<?, ?s/it]",
        "INFO:ltx_pipelines.utils.blocks:Running denoising loop",
    ]
    for ln in cases:
        if m := PROGRESS_RE.search(ln):
            step = int(m.group(2))
            total_steps = int(m.group(3)) or 8
            eta_str = m.group(5)
            eta_s = _parse_time_str(eta_str)
            if eta_s is None:
                if mr := RATE_RE.search(ln):
                    eta_s = (total_steps - step) * float(mr.group(1))
                elif mr := IT_RATE_RE.search(ln):
                    eta_s = (total_steps - step) / max(float(mr.group(1)), 1e-6)
                else:
                    eta_s = (total_steps - step) * 200.0
            eta_s = max(0.0, float(eta_s))
            txt = f"denoising {step}/{total_steps} · ~{_format_seconds(eta_s)} left in this scene"
            assert isinstance(txt, str)
