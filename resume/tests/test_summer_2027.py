"""Scope and rendering checks for the reusable Summer 2027 application materials."""

import re
import shutil
import subprocess
import sys

import pytest

from scripts import build_cover_letter
from scripts.build_resume import DATA_DIR, apply_profile, build_resume, load_yaml


PROFILE = "software_engineering_verification"


@pytest.fixture
def resume_sources():
    return load_yaml(DATA_DIR / "base_resume.yaml"), load_yaml(DATA_DIR / "role_profiles.yaml")


def test_summer_profile_prioritizes_project_evidence(resume_sources):
    data, profiles = resume_sources
    result = apply_profile(data, profiles[PROFILE])
    assert "UC Davis Biomedical Engineering M.S. student" in result["summary_text"]
    assert "Summer 2027" in result["summary_text"]
    assert result["header_badge"]["badge_icon"] == "ucd_python_badge.png"
    assert not result["certifications"]
    assert [project["id"] for project in result["projects"]] == [
        "neuroview", "hosaka_terminal", "talkbox", "neural_data_verification", "intan",
    ]
    projects = {
        entry["id"]: " ".join(bullet["text"] for bullet in entry["bullets"])
        for entry in result["projects"]
    }
    assert "Clinical validation is planned" in projects["neuroview"]
    assert "seven records that took approximately 70 seconds before the fix" in projects["hosaka_terminal"]
    assert "content-based caching" in projects["hosaka_terminal"]
    assert "publishes independently of the test suite" in projects["talkbox"]
    assert "20 million samples from one channel (625 s at 32 kHz)" in projects["neural_data_verification"]
    assert "0.5 µV" in projects["neural_data_verification"]
    assert "exact agreement after whole-microvolt source rounding" in projects["neural_data_verification"]
    talkbox = result["evidence_records"]["talkbox-appliance-delivery"]
    assert talkbox["sources"][0]["path"] == ".github/workflows/images.yml"
    assert "legacy app/.github/workflows/deploy.yml" in talkbox["limitations"]

    for key in ("neuroengineering", "catalystneuro", "default"):
        other = apply_profile(data, profiles[key])
        other_ids = {entry["id"] for entry in other["projects"]}
        assert not other_ids.intersection(projects.keys() - {"intan"})


@pytest.mark.parametrize(("variant", "first", "second"), [
    ("software_engineering", "Talkbox", "Hosaka"),
    ("verification_test", "SpikeInterface", "Talkbox"),
    ("neurotechnology", "Open Ephys", "SpikeInterface"),
])
def test_canonical_letter_variants(monkeypatch, tmp_path, variant, first, second):
    monkeypatch.setattr(build_cover_letter, "ROOT", tmp_path)
    monkeypatch.setattr(build_cover_letter, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", [
        "build_cover_letter.py", "--variant", variant, "--company", "Example Lab",
        "--role", "Engineer Intern", "--md-only", "--output", "letter",
    ])
    build_cover_letter.main()
    letter = (tmp_path / "letter.md").read_text()
    assert "Engineer Intern position at Example Lab for Summer 2027" in letter
    assert "[specific team, product, or engineering problem]" in letter
    assert letter.index(first) < letter.index(second)
    assert "Sincerely," in letter
    assert '<img src="icons/ucd_python_badge.png"' in letter
    assert 'width="80"' in letter
    assert (tmp_path / "icons" / "ucd_python_badge.png").is_file()


def test_letter_profile_defaults_with_custom_focus_and_project(monkeypatch, tmp_path):
    monkeypatch.setattr(build_cover_letter, "ROOT", tmp_path)
    monkeypatch.setattr(build_cover_letter, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", [
        "build_cover_letter.py", "--profile", PROFILE, "--company", "Example Lab",
        "--role", "Engineer Intern", "--company-focus", "your acquisition software",
        "--project", "neuroview", "--md-only", "--output", "targeted",
    ])
    build_cover_letter.main()
    letter = (tmp_path / "targeted.md").read_text()
    assert "I am interested in your acquisition software." in letter
    assert "Open Ephys" in letter
    assert "Talkbox" not in letter


@pytest.mark.skipif(
    not all(shutil.which(command) for command in ("pandoc", "latexmk", "lualatex", "pdfinfo", "pdftotext")),
    reason="PDF integration check requires Pandoc, LuaLaTeX, and Poppler.",
)
def test_summer_cv_renders_as_two_selectable_pages(tmp_path, resume_sources):
    data, profiles = resume_sources
    folder = build_resume(data, profiles[PROFILE], "summer_cv", output_dir=tmp_path)
    pdf = folder / "summer_cv.pdf"
    metadata = subprocess.check_output(["pdfinfo", str(pdf)], text=True)
    assert re.search(r"^Pages:\s+2$", metadata, re.MULTILINE)
    links = subprocess.check_output(["pdfinfo", "-url", str(pdf)], text=True)
    assert data["application_header_badge"]["credly_url"] in links
    text = subprocess.check_output(["pdftotext", "-raw", str(pdf), "-"], text=True)
    first, second = text.split("\f")[:2]
    assert "Software Engineering | Verification & Testing" in first
    assert "NeuroView" in first and "Hosaka" in first
    assert second.strip().startswith("Talkbox")
    assert "Neural Data Formats and Integrity" in second
    assert "Neural Acquisition and Experimental Synchronization" in second
    assert "Education" in second
