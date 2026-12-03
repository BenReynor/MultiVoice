from avatar import mouth_level
import perfiles


def test_mouth_threshold_and_smoothing():
    value, opened = mouth_level(0.8, 0, 0.3, 0.5)
    assert opened and value == 0.4
    value, opened = mouth_level(0, value, 0.3, 0.5)
    assert not opened and value == 0.2
    assert mouth_level(0.2, 0, 0.3, 0)[1] is False
    assert mouth_level(0.9, 0, 0.3, 0)[1] is True


def test_avatar_persists_in_profile():
    cfg = {"profiles": {}}
    perfiles.guardar(cfg, "A", {"avatar": {"closed": "a.png", "open": "b.gif"}})
    assert perfiles.cargar(cfg, "A")["avatar"] == {"closed": "a.png", "open": "b.gif"}
    perfiles.renombrar(cfg, "A", "B")
    assert perfiles.cargar(cfg, "B")["avatar"]["open"] == "b.gif"
