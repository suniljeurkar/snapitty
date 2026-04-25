"""
Screenshot capture service.
Uses `mss` for cross-platform capture; image format is controlled by settings.
Thumbnail generation via Pillow.
"""
import logging
import os
import re
from pathlib import Path
from datetime import datetime

log = logging.getLogger(__name__)

THUMB_WIDTH = 320


def preferred_image_suffix() -> str:
    image_format, _, _ = _read_image_settings()
    return ".jpg" if image_format == "jpeg" else ".png"


def capture_full_screen(output_path: Path, monitor_index: int = 1) -> tuple[int, int]:
    """
    Capture the full screen and save as PNG.
    Returns (width, height) of the captured image.
    monitor_index=1 is the primary monitor in mss.
    """
    try:
        import mss
        from PIL import Image

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with mss.mss() as sct:
            monitors = sct.monitors
            if monitor_index >= len(monitors):
                monitor_index = 1
            monitor = monitors[monitor_index]
            sct_img = sct.grab(monitor)
            img = Image.frombytes("RGB", sct_img.size, sct_img.rgb)
            return _save_image(img, output_path)
    except Exception as exc:
        log.error("Screen capture failed: %s", exc)
        raise


def generate_thumbnail(source_path: Path, thumb_path: Path) -> None:
    try:
        from PIL import Image

        thumb_path.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(source_path) as img:
            ratio = THUMB_WIDTH / img.width
            height = int(img.height * ratio)
            thumb = img.resize((THUMB_WIDTH, height), Image.Resampling.LANCZOS)
            if thumb.mode not in ("RGB", "L"):
                thumb = thumb.convert("RGB")
            thumb.save(str(thumb_path), "JPEG", quality=75)
    except Exception as exc:
        log.warning("Thumbnail generation failed: %s", exc)


def crop_image(source_path: Path, thumb_path: Path, crop_rect: tuple[int, int, int, int]) -> tuple[int, int]:
    try:
        from PIL import Image

        with Image.open(source_path) as img:
            cropped = img.crop(crop_rect)
            width, height = _save_image(cropped.convert("RGB"), source_path, apply_max_resolution=False)
        generate_thumbnail(source_path, thumb_path)
        return width, height
    except Exception as exc:
        log.error("Image crop failed: %s", exc)
        raise


def save_processed_image(img, output_path: Path, apply_max_resolution: bool = False) -> tuple[int, int]:
    """Save an already-edited image using the app's configured image format."""
    return _save_image(img, output_path, apply_max_resolution=apply_max_resolution)


def _save_image(img, output_path: Path, apply_max_resolution: bool = True) -> tuple[int, int]:
    from PIL import Image

    image_format, image_quality, max_resolution = _read_image_settings()
    suffix = output_path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        image_format = "jpeg"
    elif suffix == ".png":
        image_format = "png"

    image = img.copy()
    if apply_max_resolution and max_resolution:
        image.thumbnail(max_resolution, Image.Resampling.LANCZOS)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if image_format == "jpeg":
        image.convert("RGB").save(
            str(output_path),
            format="JPEG",
            quality=image_quality,
            optimize=True,
            progressive=True,
        )
        return image.size

    image.save(str(output_path), format="PNG", optimize=True, compress_level=9)

    quantized_path = output_path.with_name(f"{output_path.stem}_q.png")
    try:
        if image.mode not in ("RGB", "L"):
            quantized_source = image.convert("RGB")
        else:
            quantized_source = image
        quantized = quantized_source.quantize(colors=256, method=Image.MEDIANCUT)
        quantized.save(str(quantized_path), format="PNG", optimize=True, compress_level=9)
        if quantized_path.stat().st_size < output_path.stat().st_size * 0.9:
            os.replace(quantized_path, output_path)
        else:
            quantized_path.unlink(missing_ok=True)
    except Exception as exc:
        log.debug("PNG quantization skipped: %s", exc)
        quantized_path.unlink(missing_ok=True)
    return image.size


def capture_active_window(output_path: Path, fallback_monitor: int = 1) -> tuple[int, int]:
    """
    Capture only the foreground/active application window.
    Uses platform helpers to get the window bounding rect, then grabs that
    region with mss.  Falls back to full-screen capture if the rect is
    unavailable (e.g. on Wayland or when xdotool is missing).
    Returns (width, height).
    """
    from ..utils.platform_compat import get_active_window_rect

    rect = get_active_window_rect()
    if rect is None:
        log.warning("Active window rect unavailable — falling back to full-screen capture")
        return capture_full_screen(output_path, fallback_monitor)

    left, top, right, bottom = rect
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0:
        log.warning("Active window has zero size — falling back to full-screen capture")
        return capture_full_screen(output_path, fallback_monitor)

    try:
        import mss
        from PIL import Image

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with mss.mss() as sct:
            region = {"left": left, "top": top, "width": width, "height": height}
            sct_img = sct.grab(region)
            img = Image.frombytes("RGB", sct_img.size, sct_img.rgb)
            return _save_image(img, output_path)
    except Exception as exc:
        log.error("Active window capture failed: %s", exc)
        raise


def recapture_image(
    output_path: Path,
    capture_mode: str = "full_screen",
    monitor_index: int = 1,
) -> tuple[int, int]:
    if capture_mode == "active_window":
        return capture_active_window(output_path, fallback_monitor=monitor_index)
    return capture_full_screen(output_path, monitor_index=monitor_index)


def capture_from_clipboard(output_path: Path) -> tuple[int, int]:
    """
    Read an image from the system clipboard and save it to output_path.
    Returns (width, height).  Raises ValueError if the clipboard has no image.
    """
    try:
        from PIL import ImageGrab, Image

        img = ImageGrab.grabclipboard()
        if img is None:
            raise ValueError("No image on clipboard")
        if not isinstance(img, Image.Image):
            raise ValueError("Clipboard content is not an image")
        return _save_image(img.convert("RGB"), output_path)
    except ValueError:
        raise
    except Exception as exc:
        log.error("Clipboard capture failed: %s", exc)
        raise


def capture_timestamp() -> str:
    return datetime.utcnow().isoformat()


def _read_image_settings() -> tuple[str, int, tuple[int, int] | None]:
    from ..storage import repositories as repo

    image_format = repo.get_setting("image_format", "png").strip().lower()
    if image_format not in {"png", "jpeg"}:
        image_format = "png"

    try:
        image_quality = int(repo.get_setting("image_quality", "82"))
    except (TypeError, ValueError):
        image_quality = 82
    image_quality = max(50, min(95, image_quality))

    max_resolution = _parse_resolution(repo.get_setting("image_max_resolution", "Original"))
    return image_format, image_quality, max_resolution


def _parse_resolution(value: str) -> tuple[int, int] | None:
    normalized = value.strip().lower().replace("×", "x").replace(" ", "")
    if not normalized or normalized == "original":
        return None
    match = re.fullmatch(r"(\d+)x(\d+)", normalized)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))
