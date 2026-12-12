"""Tests for turning pasted paths into real files (ro/paths.py)."""
import pytest

from ro.paths import PathError, resolve_user_path


@pytest.fixture
def resume(tmp_path):
    f = tmp_path / "My Resume.docx"
    f.write_bytes(b"x")
    return f


@pytest.mark.parametrize("fmt", ['"{p}"', "'{p}'", "  {p}  ", "file://{p}"])
def test_accepts_quoted_padded_and_file_url_paths(resume, fmt):
    raw = fmt.format(p=str(resume)).replace("file://" + str(resume), "file://" + str(resume).replace(" ", "%20"))
    assert resolve_user_path(raw) == resume.resolve()


def test_accepts_shell_escaped_spaces(resume):
    assert resolve_user_path(str(resume).replace(" ", "\\ ")) == resume.resolve()


def test_expands_home(monkeypatch, resume):
    monkeypatch.setenv("HOME", str(resume.parent))
    assert resolve_user_path("~/My Resume.docx") == resume.resolve()


@pytest.mark.parametrize("raw,msg", [("", "enter a path"), ("   ", "enter a path")])
def test_rejects_blank(raw, msg):
    with pytest.raises(PathError, match=msg):
        resolve_user_path(raw)


def test_rejects_missing_folder_and_unsupported(tmp_path):
    with pytest.raises(PathError, match="Nothing found"):
        resolve_user_path(str(tmp_path / "nope.docx"))
    with pytest.raises(PathError, match="folder"):
        resolve_user_path(str(tmp_path))
    bad = tmp_path / "resume.png"
    bad.write_bytes(b"x")
    with pytest.raises(PathError, match="Unsupported"):
        resolve_user_path(str(bad))


def test_want_dir(tmp_path):
    assert resolve_user_path(str(tmp_path), want_dir=True) == tmp_path.resolve()
