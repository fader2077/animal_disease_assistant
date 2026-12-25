from ingest import load_chunks, split_text

LICENCES = """藥品「甲藥」(英文名稱: DRUG A),許可證字號為動物藥入字第00001號。
藥品「甲藥」的適應症為:豬：
治療肺炎。
藥品「乙藥」,許可證字號為動物藥製字第00002號。
藥品「乙藥」的主要成分包含:AMOXICILLIN
"""


def test_each_licence_is_one_chunk():
    first, second = split_text(LICENCES)
    assert "治療肺炎" in first and "乙藥" not in first
    assert "AMOXICILLIN" in second and "甲藥" not in second


def test_text_before_the_first_licence_is_kept():
    assert split_text("說明文字\n" + LICENCES)[0] == "說明文字"


def test_other_text_is_split_by_size():
    chunks = split_text("這是一般文件的句子。" * 100)
    assert len(chunks) > 1
    assert max(map(len, chunks)) <= 256


def test_repeated_chunks_are_loaded_once(tmp_path):
    (tmp_path / "a.txt").write_text(LICENCES, encoding="utf-8")
    (tmp_path / "b.txt").write_text(LICENCES, encoding="utf-8")
    assert len(load_chunks(str(tmp_path))) == 2


def test_text_after_a_licence_does_not_make_a_huge_chunk():
    assert max(map(len, split_text(LICENCES + "很長的說明文字。" * 1000))) <= 256


def test_byte_order_marks_and_unreadable_files(tmp_path):
    (tmp_path / "a.txt").write_text(LICENCES, encoding="utf-8-sig")
    (tmp_path / "b.txt").write_bytes("繁體中文".encode("big5"))
    first, second = load_chunks(str(tmp_path))
    assert first.page_content.startswith("藥品「甲藥」") and "治療肺炎" in first.page_content
