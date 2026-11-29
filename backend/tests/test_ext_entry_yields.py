"""THE EXTENSION ENTRY YIELDS (config.EXT_ENTRY_YIELDS, 2026-11-29, cam4
driveway): an origin witnessed only on a line's GATE_EXTENSION_MARGIN
extension yields to a later inward crossing of another leg's DRAWN line
before any exit - a vehicle cannot enter the box twice without leaving.
An origin on a drawn line never yields."""
import backend.config as cfg
from backend.services.entry_gates import classify_pair

FPS = 10.0
GATES = {
    1: ((200.0, 320.0), (200.0, 500.0), (1.0, 0.0)),    # S side, drawn y 320-500
    2: ((800.0, 100.0), (800.0, 500.0), (-1.0, 0.0)),   # N side (exit)
    3: ((300.0, 300.0), (500.0, 300.0), (0.0, 1.0)),    # driveway, above the box
}
HALF_W = 15.0


def _track(pts, step=10.0):
    out, f = [], 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(2, int(max(abs(x1 - x0), abs(y1 - y0)) / step))
        for i in range(n):
            out.append((f, x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n)); f += 1
    out.append((f, *pts[-1]))
    return out


def _run(pts):
    c = _track(pts)
    return classify_pair([(f, x - HALF_W, y) for f, x, y in c],
                         [(f, x + HALF_W, y) for f, x, y in c], GATES, FPS)


# parking lot -> along the driveway lane above S's drawn top (on its extension)
# -> down over the driveway line -> out over N
DRIVEWAY = [(100.0, 290.0), (400.0, 290.0), (400.0, 400.0), (850.0, 400.0)]
# a real S entry on the drawn line, later wobbling out and back over the driveway line
SB_LIKE = [(100.0, 400.0), (400.0, 400.0), (400.0, 280.0), (450.0, 280.0),
           (450.0, 400.0), (850.0, 400.0)]


def test_default_on_and_off_keeps_the_extension_origin(monkeypatch):
    assert cfg.EXT_ENTRY_YIELDS is True          # shipped 2026-11-29 (arm ey2)
    monkeypatch.setattr(cfg, "EXT_ENTRY_YIELDS", False)
    o, d, *_rest, tag = _run(DRIVEWAY)
    assert (o, d, tag) == (1, 2, "full")


def test_extension_origin_yields_to_the_drawn_entry(monkeypatch):
    monkeypatch.setattr(cfg, "EXT_ENTRY_YIELDS", True)
    o, d, fo, fd, *_rest, tag = _run(DRIVEWAY)
    assert (o, d, tag) == (3, 2, "full") and fo < fd


def test_yielded_origin_keeps_the_extension_moment(monkeypatch):
    monkeypatch.setattr(cfg, "EXT_ENTRY_YIELDS", False)
    _o, _d, fo_off, *_r = _run(DRIVEWAY)
    monkeypatch.setattr(cfg, "EXT_ENTRY_YIELDS", True)
    o, _d, fo_on, _fd, op, *_r = _run(DRIVEWAY)
    assert o == 3 and fo_on == fo_off and abs(op[0] - 400.0) < 20


def test_drawn_origin_never_yields(monkeypatch):
    monkeypatch.setattr(cfg, "EXT_ENTRY_YIELDS", True)
    o, *_rest = _run(SB_LIKE)
    assert o == 1
