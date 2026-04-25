from pathlib import Path

from PIL import Image

from src.services.capture_service import preferred_image_suffix, save_processed_image
from src.storage import repositories as repo
from src.storage.db import init_db, set_db_path


def _init_temp_app(tmp_path: Path) -> None:
    set_db_path(tmp_path / "data" / "snapitty.db")
    init_db()


def test_jpeg_capture_settings_control_suffix_quality_and_resolution(tmp_path):
    _init_temp_app(tmp_path)
    repo.set_setting("image_format", "jpeg")
    repo.set_setting("image_quality", "70")
    repo.set_setting("image_max_resolution", "1280x720")

    assert preferred_image_suffix() == ".jpg"

    output = tmp_path / "capture.jpg"
    width, height = save_processed_image(
        Image.new("RGB", (2000, 1000), (60, 120, 200)),
        output,
        apply_max_resolution=True,
    )

    assert (width, height) == (1280, 640)
    with Image.open(output) as saved:
        assert saved.format == "JPEG"
        assert saved.size == (1280, 640)


def test_png_suffix_overrides_format_setting_for_existing_png_path(tmp_path):
    _init_temp_app(tmp_path)
    repo.set_setting("image_format", "jpeg")
    repo.set_setting("image_quality", "70")
    repo.set_setting("image_max_resolution", "Original")

    output = tmp_path / "annotated.png"
    width, height = save_processed_image(
        Image.new("RGB", (640, 360), (60, 120, 200)),
        output,
    )

    assert (width, height) == (640, 360)
    with Image.open(output) as saved:
        assert saved.format == "PNG"
        assert saved.size == (640, 360)
