from pathlib import Path
from nettrain import diagrams


def test_render_inline_uses_cache(mmdc_stub, tmp_path, monkeypatch):
    from nettrain import config as _cfg
    monkeypatch.setattr(_cfg, "paths", lambda: type(_cfg.paths())(
        repo_root=tmp_path, state_dir=tmp_path,
        db_path=tmp_path/"db.sqlite",
        conversations_dir=tmp_path/"conv",
        render_cache_dir=tmp_path/"cache",
        settings_path=tmp_path/"s.toml",
        content_dir=tmp_path/"content",
        assets_dir=tmp_path/"assets",
        sounds_dir=tmp_path/"assets/sounds",
        diagrams_dir=tmp_path/"assets/diagrams",
        vendor_dir=tmp_path/"vendor",
        devtalk_dir=tmp_path/"devtalk",
        scripts_dir=tmp_path/"scripts",
    ))
    p1 = diagrams.render_inline("flowchart LR\nA-->B")
    p2 = diagrams.render_inline("flowchart LR\nA-->B")
    assert p1 == p2
    assert p1.exists()
