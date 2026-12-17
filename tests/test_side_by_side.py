"""PLM Uzmanı, Sayısal Tasarım Uzmanı and Süreç Uzmanı on the same computer at the same time. All three are built from
the same source, so everything one app could find of another must carry PLM Uzmanı's own name: the app folders
(settings, API keys, library, chats, log, WebView2 data, single-instance key and port), the Windows names (mutex, icon
window class, activation message), the environment variables, the organization settings file in a shared folder, and
the icon's place on the screen."""

import pytest
import yaml

from techrag import launcher as L
from techrag import org
from techrag.config import APP_NAME, ENV_PREFIX, app_dir, load_config
from techrag.launcher import Monitor, place

# What the other two apps use: Sayısal Tasarım Uzmanı as copied into this repository (0.15.7), Süreç Uzmanı as in its
# own repository (berkaytoptas12-commits/SU, 0.3.0).
OTHERS = {
    "Sayısal Tasarım Uzmanı": {
        "folders": ("SayisalTasarimUzmani", "TechRAG"),
        "internal_prefix": "TechRAG",
        "env_prefix": "TECHRAG_",
        "org_file": "kurum-ayarlari.yaml",
        "icon_anchor": {"h": "right", "dx": 16, "v": "bottom", "dy": 16},
    },
    "Süreç Uzmanı": {
        "folders": ("SurecUzmani",),
        "internal_prefix": "SurecUzmani",
        "env_prefix": "SURECUZMANI_",
        "org_file": "SurecUzmani.kurum-ayarlari.yaml",
        "icon_anchor": {"h": "right", "dx": 88, "v": "bottom", "dy": 16},
    },
}

FHD = Monitor("\\\\.\\DISPLAY1", (0, 0, 1920, 1080), (0, 0, 1920, 1040), 96, True)
HIDPI = Monitor("\\\\.\\DISPLAY1", (0, 0, 2880, 1620), (0, 0, 2880, 1560), 144, True)


def test_the_app_folder_is_its_own_never_the_other_apps_ones(tmp_path):
    assert app_dir(tmp_path).name == "PLMUzmani"
    assert app_dir(tmp_path, lower=True).name == "plmuzmani"
    for other in OTHERS.values():
        for folder in other["folders"]:
            (tmp_path / folder).mkdir()
            (tmp_path / folder.lower()).mkdir(exist_ok=True)
    assert app_dir(tmp_path).name == "PLMUzmani", "settings, keys and library are not shared with the other apps"
    assert app_dir(tmp_path, lower=True).name == "plmuzmani"


def test_internal_windows_names_differ_from_the_other_apps():
    names = [L.ACTIVATE_MESSAGE, L.Launcher.class_name("k"), f"{L.INTERNAL_PREFIX}.k"]   # last: the mutex name
    assert all(n.startswith(f"{APP_NAME}.") for n in names), names
    for other in OTHERS.values():
        assert not any(n.startswith(f"{other['internal_prefix']}.") for n in names)


@pytest.mark.parametrize("app", list(OTHERS))
def test_the_other_apps_environment_variables_are_not_read(app, monkeypatch, tmp_path):
    prefix = OTHERS[app]["env_prefix"]
    assert ENV_PREFIX == "PLMUZMANI_" != prefix
    other_config = tmp_path / "other.yaml"
    other_config.write_text(yaml.safe_dump({"llm": {"model": "other-config-model"}}), encoding="utf-8")
    monkeypatch.setenv(f"{prefix}CONFIG", str(other_config))
    monkeypatch.setenv(f"{prefix}LLM__MODEL", "other-model")
    monkeypatch.setenv(f"{prefix}RERANKER__MODEL", "other-reranker")
    cfg = load_config()
    assert cfg.llm.model not in ("other-model", "other-config-model") and cfg.reranker.model != "other-reranker"
    monkeypatch.setenv(f"{ENV_PREFIX}LLM__MODEL", "own-model")
    assert load_config().llm.model == "own-model", "the app's own variables still work"


@pytest.mark.parametrize("app", list(OTHERS))
def test_the_other_apps_organization_settings_variable_is_not_read(app, monkeypatch, tmp_path):
    other = OTHERS[app]
    share = tmp_path / "share"
    share.mkdir()
    (share / other["org_file"]).write_text(yaml.safe_dump({"llm": {"model": "other-model"}}), encoding="utf-8")
    monkeypatch.setenv(f"{other['env_prefix']}ORG_SETTINGS", str(share))   # e.g. given to every PC by group policy
    assert org.locate({}) == (None, "")
    monkeypatch.setenv(f"{ENV_PREFIX}ORG_SETTINGS", str(share))
    assert org.locate({}) == (share / "PLMUzmani.kurum-ayarlari.yaml", "env")


def test_one_shared_folder_holds_all_three_apps_organization_settings(tmp_path):
    """An admin may pick the same network folder for all the apps: each writes and reads only its own file."""
    from techrag.config import Config

    share = tmp_path / "share"
    share.mkdir()
    texts = {}
    for app, other in OTHERS.items():
        texts[other["org_file"]] = f"# {app} - kurum ayarları\nllm:\n  model: {other['env_prefix'].lower()}model\n"
        (share / other["org_file"]).write_text(texts[other["org_file"]], encoding="utf-8")
        assert org.ORG_FILE != other["org_file"]
    assert org.org_file(share).name == org.ORG_FILE
    cfg = Config()
    cfg.llm.model = "plm-model"
    out = org.save(share, cfg)
    assert out["file"] == str(share / org.ORG_FILE)
    for name, text in texts.items():
        assert (share / name).read_text(encoding="utf-8") == text, f"{name} is untouched"
    assert yaml.safe_load((share / org.ORG_FILE).read_text(encoding="utf-8"))["llm"]["model"] == "plm-model"
    loaded = str(org.load({"org": {"path": str(share)}}))
    assert "techrag_model" not in loaded and "surecuzmani_model" not in loaded


def test_the_icon_starts_next_to_the_other_apps_icons_never_on_them():
    for mon in (FHD, HIDPI):
        _, x, y, s = place(None, [mon])                       # where this app's icon starts
        spots = sorted((place(o["icon_anchor"], [mon])[1:] for o in OTHERS.values()), key=lambda p: p[0])
        nearest_x, nearest_y, nearest_s = spots[0]            # the leftmost of the others: Süreç Uzmanı's
        for ox, oy, os_ in spots:
            assert os_ == s and oy == y, "same row, same size"
            assert x + s < ox, "to the left of it, not overlapping"
        assert nearest_x - (x + s) == round(L.SIBLING_GAP_DIP * mon.scale)
        assert spots[1][0] - (nearest_x + nearest_s) == round(L.SIBLING_GAP_DIP * mon.scale), "the others as they are"
        assert mon.work[2] - (x + s) == round(L.DEFAULT_DX_DIP * mon.scale)
