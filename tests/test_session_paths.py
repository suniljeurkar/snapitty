from pathlib import Path

from src.services.session_service import _case_media_dirs, _unique_folder, _unique_path


def test_unique_folder_adds_suffix_when_default_exists(tmp_path):
    default = tmp_path / "2026-04-22_1200_QA-123"
    default.mkdir()

    assert _unique_folder(default) == tmp_path / "2026-04-22_1200_QA-123_02"


def test_case_media_dirs_include_case_specific_folder(tmp_path):
    images_dir, thumbs_dir = _case_media_dirs(tmp_path, "abcdef123456")

    assert images_dir == tmp_path / "images" / "case_abcdef12"
    assert thumbs_dir == tmp_path / "thumbs" / "case_abcdef12"


def test_unique_path_adds_suffix_when_file_exists(tmp_path):
    existing = tmp_path / "001_untitled.png"
    existing.write_text("placeholder")

    assert _unique_path(existing) == tmp_path / "001_untitled_02.png"
