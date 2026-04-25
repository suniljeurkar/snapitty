from datetime import datetime
from .sanitize import sanitize_filename, sanitize_slug


def run_folder_name(jira_id: str, case_name: str = "") -> str:
    date = datetime.now().strftime("%Y-%m-%d_%H%M")
    jira = sanitize_slug(jira_id)
    if case_name:
        slug = sanitize_filename(case_name, max_len=40)
        return f"{date}_{jira}_{slug}"
    return f"{date}_{jira}"


def split_docx_name(jira_id: str, case_id: str, case_name: str) -> str:
    jira = sanitize_slug(jira_id)
    cid = sanitize_slug(case_id)
    slug = sanitize_filename(case_name, max_len=40)
    return f"{jira}_{cid}_{slug}.docx"


def combined_docx_name(jira_id: str, jira_name: str) -> str:
    jira = sanitize_slug(jira_id)
    slug = sanitize_filename(jira_name, max_len=50)
    return f"{jira}_{slug}.docx"


def release_docx_name(release: str, batch_name: str, date: str | None = None) -> str:
    date = date or datetime.now().strftime("%Y-%m-%d")
    rel = sanitize_slug(release)
    slug = sanitize_filename(batch_name, max_len=40)
    return f"{rel}_{slug}_{date}.docx"


def hybrid_zip_name(jira_id: str, date: str | None = None) -> str:
    date = date or datetime.now().strftime("%Y-%m-%d")
    jira = sanitize_slug(jira_id)
    return f"{jira}_Evidence_Pack_{date}.zip"


def image_name(step_number: int, step_title: str, extension: str = ".png") -> str:
    slug = sanitize_filename(step_title, max_len=50) if step_title else "untitled"
    ext = extension if extension.startswith(".") else f".{extension}"
    return f"{step_number:03d}_{slug}{ext}"


def thumbnail_name(step_number: int) -> str:
    return f"{step_number:03d}_thumb.jpg"
