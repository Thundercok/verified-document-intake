import pytest

from kie.train import parse_args


def test_defaults_match_the_documented_setup():
    args = parse_args(["--output-dir", "out"])
    assert (args.data, args.key_mode, args.box_level) == ("joint", "o", "word")
    assert (args.max_length, args.stride) == (512, 128)


def test_stride_must_be_below_max_length():
    with pytest.raises(SystemExit):
        parse_args(["--output-dir", "out", "--max-length", "128", "--stride", "128"])


@pytest.mark.parametrize("max_length, stride", [("130", None), ("129", None), ("64", "62"), ("2", "0")])
def test_stride_must_leave_room_for_the_special_tokens(max_length, stride, capsys):
    # --max-length 130 with the default stride 128 passed here and then made the tokenizer panic
    # (pyo3 PanicException) in the first encoding step, after FUNSD and CORD were downloaded.
    flags = ["--output-dir", "out", "--max-length", max_length] + (["--stride", stride] if stride else [])
    with pytest.raises(SystemExit):
        parse_args(flags)
    assert "special tokens" in capsys.readouterr().err or max_length == "2"


def test_a_stride_that_fits_is_accepted():
    args = parse_args(["--output-dir", "out", "--max-length", "131"])
    assert (args.max_length, args.stride) == (131, 128)


@pytest.mark.parametrize("flags", [
    ["--batch-size", "0"],
    ["--grad-accum", "0"],
    ["--max-train-docs", "0"],
    ["--max-eval-docs", "-3"],
    ["--epochs", "0"],
    ["--epochs", "nan"],
    ["--learning-rate", "0"],
    ["--learning-rate", "-1e-5"],
])
def test_settings_that_would_fail_late_are_rejected_up_front(flags, capsys):
    # These used to pass parse_args and fail only after the datasets were
    # downloaded and encoded (an empty training split, a zero batch size).
    with pytest.raises(SystemExit):
        parse_args(["--output-dir", "out", *flags])
    assert flags[0] in capsys.readouterr().err


def test_max_steps_makes_epochs_irrelevant():
    args = parse_args(["--output-dir", "out", "--max-steps", "4", "--epochs", "0"])
    assert args.max_steps == 4


def test_help_shows_defaults_and_explains_cord_options(capsys):
    with pytest.raises(SystemExit):
        parse_args(["--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "(default: 512)" in text and "(default: o)" in text
    assert "key words" in text and "union box of each line" in text


def test_missing_torch_stops_before_any_download(monkeypatch):
    import importlib.util

    from kie import train

    real_find_spec = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec",
                        lambda name, *rest: None if name in ("torch", "accelerate") else real_find_spec(name, *rest))

    def no_download(args):
        raise AssertionError("datasets were loaded before the missing packages were reported")

    monkeypatch.setattr(train, "load_splits", no_download)
    with pytest.raises(SystemExit) as stop:
        train.main(["--output-dir", "out"])
    assert "torch, accelerate" in str(stop.value) and "Nothing was downloaded" in str(stop.value)


def test_layoutlmv3_base_takes_512_tokens():
    from kie.train import position_limit

    # microsoft/layoutlmv3-base config: max_position_embeddings 514, pad_token_id 1
    assert position_limit(514, 1) == 512
    assert position_limit(512, None) == 512


def test_max_length_beyond_the_model_stops_before_any_download():
    from kie.train import check_max_length

    check_max_length(512, 514, 1, "microsoft/layoutlmv3-base")
    with pytest.raises(SystemExit) as stop:
        check_max_length(1024, 514, 1, "microsoft/layoutlmv3-base")
    assert "--max-length 1024" in str(stop.value) and "512 tokens" in str(stop.value)
