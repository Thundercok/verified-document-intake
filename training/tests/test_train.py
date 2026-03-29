import pytest

from kie.train import parse_args


def test_defaults_match_the_documented_setup():
    args = parse_args(["--output-dir", "out"])
    assert (args.data, args.key_mode, args.box_level) == ("joint", "o", "word")
    assert (args.max_length, args.stride) == (512, 128)


def test_stride_must_be_below_max_length():
    with pytest.raises(SystemExit):
        parse_args(["--output-dir", "out", "--max-length", "128", "--stride", "128"])
