"""The transcription evaluation script (task A3.3), run end to end with a fake transcriber."""

import importlib.util
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.providers.base import ProviderError
from app.providers.stt import openai as stt

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "stt_eval.py"
HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"


@pytest.fixture(scope="module")
def ev():
    spec = importlib.util.spec_from_file_location("stt_eval", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["stt_eval"] = module  # dataclasses look their module up while the class is built
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("stt_eval", None)


@pytest.fixture
def audio_dir(tmp_path):
    for name, text in [
        ("gu_01.webm", HERO),
        ("gu-en_02_fan.wav", "Amit bhai e 1000 jama karavya"),
        ("hi_03.webm", "रमेश भाई ने 500 रुपये जमा किए"),
    ]:
        (tmp_path / name).write_bytes(b"audio")
        (tmp_path / name).with_suffix(".txt").write_text(text, encoding="utf-8")
    (tmp_path / "orphan.webm").write_bytes(b"audio")  # no .txt
    return tmp_path


def test_find_recordings(ev, audio_dir):
    recs, problems = ev.find_recordings(audio_dir)
    assert [(r.path.name, r.lang, r.noisy, r.chip) for r in recs] == [
        ("gu-en_02_fan.wav", "gu-en", True, "gu-IN"),
        ("gu_01.webm", "gu", False, "gu-IN"),
        ("hi_03.webm", "hi", False, "hi-IN"),
    ]
    assert any("orphan.webm" in p for p in problems)


def test_perfect_transcript_scores_full(ev, audio_dir):
    recs, _ = ev.find_recordings(audio_dir)
    hero = next(r for r in recs if r.path.name == "gu_01.webm")
    run = ev.score(ev.Run(hero, "m", "no language", text=hero.reference))
    assert (run.numbers, run.names, run.products, run.script_kept, run.draft_match) == ((2, 2), (1, 1), (1, 1), True, True)


def test_wrong_number_is_counted(ev, audio_dir):
    recs, _ = ev.find_recordings(audio_dir)
    hero = next(r for r in recs if r.path.name == "gu_01.webm")
    run = ev.score(ev.Run(hero, "m", "no language", text=HERO.replace("450", "540")))
    assert run.numbers == (1, 2) and not run.draft_match


def test_model_filter(ev):
    ids = ["gpt-4o-transcribe", "gpt-4o-transcribe-diarize", "gpt-live-transcribe", "whisper-1", "gpt-4o", "gpt-transcribe"]
    client = SimpleNamespace(models=SimpleNamespace(list=lambda: [SimpleNamespace(id=i) for i in ids]))
    assert ev.transcription_models(client) == ["gpt-4o-transcribe", "gpt-transcribe", "whisper-1"]


def test_full_run_writes_one_row_per_model_and_setting(ev, audio_dir, tmp_path, monkeypatch):
    """Done test shape: one row per model and setting, and a default model."""
    recs, _ = ev.find_recordings(audio_dir)
    by_name = {r.path.name: r.reference for r in recs}

    def fake_transcribe(audio, filename, hint, words, *, model, send_language):
        if model == "broken-model":
            raise ProviderError("provider_error", "BadRequestError")
        text = by_name[filename]
        return stt.Transcript(text=text if model == "good-model" else text.replace("0", "9"))

    monkeypatch.setattr(stt, "transcribe", fake_transcribe)
    summaries = ev.run_all(recs, ["good-model", "noisy-model", "broken-model"])
    best = max(summaries, key=ev.Summary.rank)
    assert best.model == "good-model"

    md = ev.report(recs, summaries, best)
    lines = md.splitlines()
    assert len([x for x in lines if x.startswith("| `")]) == 3 * 2  # results: one row per model and setting
    names = tuple(f"| {r.path.name} |" for r in recs)
    assert len([x for x in lines if x.startswith(names)]) == 3 * 2 * len(recs)  # each recording
    assert "Default model: **`good-model`**" in md

    config = tmp_path / "config.py"
    client = tmp_path / "openai.py"
    shutil.copy(ev.CONFIG, config)
    shutil.copy(ev.STT_CLIENT, client)
    monkeypatch.setattr(ev, "CONFIG", config)
    monkeypatch.setattr(ev, "STT_CLIENT", client)
    ev.set_default(best)
    assert 'DEFAULT_TRANSCRIPTION_MODEL = "good-model"  # chosen in docs/stt-eval.md (A3.3)' in config.read_text(encoding="utf-8")
    assert f"SEND_LANGUAGE = {best.setting == 'chip language'}" in client.read_text(encoding="utf-8")
