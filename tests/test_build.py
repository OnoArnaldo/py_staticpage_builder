import shutil
from pathlib import Path
from collections.abc import Generator

import pytest

from staticpage.build import Build
from .ext_sample import HelloExtension

ROOT = Path(__file__).parent

WEB = ROOT / "data" / "web"
PAGES = WEB / "pages"
DATA = WEB / "data"
TEMPLATES = WEB / "templates"
STATIC = WEB / "static"
SASS = WEB / "sass"
SASS_BIN = ROOT / "libs" / "sass"

OUT = ROOT / "data" / "_sites"


def add_dirty_to_output():
    OUT.mkdir(exist_ok=True)
    (OUT / "has_to_be_deleted.txt").touch()


def clean_dir():
    shutil.rmtree(OUT, ignore_errors=True)


def test_parse_selected_static_files(tmp_path):
    assets = tmp_path / "assets"
    (assets / "js").mkdir(parents=True)
    script = assets / "js" / "config.js"
    script.write_text("""const name = {{ data('about').name | tojson }};""")
    (assets / "other.txt").write_text("{{ untouched }}")
    (assets / "image.png").write_bytes(b"\xff\x00")
    output = tmp_path / "out"

    Build(
        sites_dir=PAGES,
        data_dir=DATA,
        templates_dir=TEMPLATES,
        static_dir=assets,
        sass_dir=SASS,
        output_dir=output,
        sass_bin=SASS_BIN,
        parse_static=["js/*.js"],
    ).build_static()

    static = output / "static"
    assert (static / "js/config.js").read_text() == 'const name = "My Name";'
    assert "My Name" in (static / "js/config.min.js").read_text()
    assert (static / "other.txt").read_text() == "{{ untouched }}"
    assert (static / "image.png").read_bytes() == b"\xff\x00"
    assert "{{" in script.read_text()


def test_static_files_are_copied_by_default(build, tmp_path):
    build.static_dir = tmp_path
    (tmp_path / "raw.txt").write_text("{{ untouched }}")
    build.build_static()
    assert (OUT / "static/raw.txt").read_text() == "{{ untouched }}"


@pytest.fixture
def build() -> Generator[Build, None, None]:
    add_dirty_to_output()
    OUT.mkdir(exist_ok=True)
    yield Build(
        sites_dir=PAGES,
        data_dir=DATA,
        templates_dir=TEMPLATES,
        static_dir=STATIC,
        sass_dir=SASS,
        output_dir=OUT,
        sass_bin=SASS_BIN,
        skip_parsing=["*.xml"],
        parse_keep_extension=["404.html"],
    )
    clean_dir()


def test_build(build):
    (
        build.register_filters(in_hash=lambda x: f"##{x}##")
        .register_globals(home="https://the-home")
        .register_extensions(HelloExtension)
        .build(clean=True)
    )

    assert not (OUT / "has_to_be_deleted.txt").exists()
    assert (OUT / "index.html").read_text() == (
        "<start> BODY ##abc## https://the-home "
        "<h1>The name</h1> "
        "<hello mark=!! name=Arnaldo>This is the hello block.</hello> "
        "<a href=/something/ok>OK</a> "
        "<end>"
    )
    assert (OUT / "blog" / "day-abc" / "index.html").read_text() == (
        "START The Title <ul><li>line 1</li><li>line 2</li></ul> END"
    )
    assert (OUT / "sitemap.xml").read_text() == ("Do not change this!")
    assert (OUT / "404.html").read_text() == ("<start> Parse and keep extension <end>")

    assert (
        (OUT / "static" / "css" / "home.css").read_text()
        == "body {\n  background-color: aqua;\n}\n\n/*# sourceMappingURL=home.css.map */\n"
    )
    assert (
        (OUT / "static" / "css" / "home.min.css").read_text()
        == "body{background-color:aqua}/*# sourceMappingURL=home.min.css.map */\n"
    )

    assert (
        OUT / "static" / "js" / "site.js"
    ).read_text() == "console.info('OK');\n\nconsole.warn('NOK');"
    assert (
        OUT / "static" / "js" / "site.min.js"
    ).read_text() == "console.info('OK'); console.warn('NOK');"
