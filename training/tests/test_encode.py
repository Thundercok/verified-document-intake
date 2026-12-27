import pytest

from kie.encode import IGNORE_INDEX, NO_WORD, encode_documents, window_labels


def test_window_labels_label_each_word_once_on_its_first_sub_token():
    windows = [
        [None, 0, 0, 1, 2, None],
        [None, 1, 2, 2, 3, None],
    ]
    labels, words = window_labels(windows, [10, 11, 12, 13], 4)
    assert labels == [
        [IGNORE_INDEX, 10, IGNORE_INDEX, 11, 12, IGNORE_INDEX],
        [IGNORE_INDEX, IGNORE_INDEX, IGNORE_INDEX, IGNORE_INDEX, 13, IGNORE_INDEX],
    ]
    assert words == [
        [NO_WORD, 0, NO_WORD, 1, 2, NO_WORD],
        [NO_WORD, NO_WORD, NO_WORD, NO_WORD, 3, NO_WORD],
    ]


def test_window_labels_word_whose_first_sub_token_starts_the_next_window():
    labels, words = window_labels([[None, 0, 1, None], [None, 1, 1, 2, None]], [5, 6, 7], 3)
    assert labels[1] == [IGNORE_INDEX, IGNORE_INDEX, IGNORE_INDEX, 7, IGNORE_INDEX]
    assert sorted(w for window in words for w in window if w != NO_WORD) == [0, 1, 2]


def test_window_labels_without_labels_still_maps_words():
    labels, words = window_labels([[None, 0, 1, None]], None, 2)
    assert labels == [[IGNORE_INDEX] * 4]
    assert words == [[NO_WORD, 0, 1, NO_WORD]]


def test_window_labels_raises_when_a_word_is_never_reached():
    with pytest.raises(ValueError, match="1 of 3 words"):
        window_labels([[None, 0, 1, None]], [0, 0, 0], 3)


def _toy_processor():
    pytest.importorskip("transformers")
    from tokenizers import pre_tokenizers
    from transformers import LayoutLMv3ImageProcessor, LayoutLMv3Processor, LayoutLMv3TokenizerFast

    specials = ["<s>", "<pad>", "</s>", "<unk>", "<mask>"]
    vocab = {token: index for index, token in enumerate(specials + sorted(pre_tokenizers.ByteLevel.alphabet()))}
    tokenizer = LayoutLMv3TokenizerFast(vocab=vocab, merges=[])
    return LayoutLMv3Processor(image_processor=LayoutLMv3ImageProcessor(apply_ocr=False), tokenizer=tokenizer)


@pytest.mark.parametrize("stride", [0, 7, 16])
def test_long_document_is_split_and_every_word_labelled_once(stride):
    pytest.importorskip("PIL")
    from PIL import Image

    processor = _toy_processor()
    long_words = [f"w{i:03d}x" for i in range(60)]  # ~6 tokens each, far over 64
    long_boxes = [[i, 10, i + 5, 20] for i in range(60)]
    long_tags = [i % 5 for i in range(60)]
    short_words, short_boxes, short_tags = ["ab", "cd"], [[1, 1, 2, 2], [3, 3, 4, 4]], [1, 2]
    image = Image.new("RGB", (50, 50))

    out = encode_documents(
        processor, [image, image], [long_words, short_words], [long_boxes, short_boxes],
        [long_tags, short_tags], max_length=64, stride=stride,
    )

    long_windows = [i for i, d in enumerate(out["document_index"]) if d == 0]
    assert len(long_windows) > 1
    assert out["document_index"].count(1) == 1
    for document, words, boxes, tags in ((0, long_words, long_boxes, long_tags), (1, short_words, short_boxes, short_tags)):
        seen = []
        for index in (i for i, d in enumerate(out["document_index"]) if d == document):
            assert len(out["input_ids"][index]) == 64
            for label, word, box in zip(out["labels"][index], out["word_index"][index], out["bbox"][index]):
                if word == NO_WORD:
                    assert label == IGNORE_INDEX
                else:
                    seen.append(word)
                    assert label == tags[word]
                    assert box == boxes[word]
        assert seen == list(range(len(words)))
    assert len(out["pixel_values"]) == len(out["input_ids"])


def test_stride_must_be_smaller_than_max_length():
    with pytest.raises(ValueError, match="stride"):
        encode_documents(None, [], [], [], max_length=8, stride=8)


def test_stride_must_leave_room_for_the_special_tokens():
    # The real tokenizer panics (not raises) at max_length 64, stride 62: 64 - 2 special tokens = 62.
    processor = _toy_processor()
    from PIL import Image

    with pytest.raises(ValueError, match="special tokens"):
        encode_documents(processor, [], [], [], max_length=64, stride=62)
    out = encode_documents(
        processor, [Image.new("RGB", (32, 32))], [["a"] * 80], [[[0, 0, 1, 1]] * 80], [[0] * 80],
        max_length=64, stride=61,
    )
    assert len(out["input_ids"]) > 1
