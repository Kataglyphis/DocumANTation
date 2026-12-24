"""The cut-out of a person, on a drawn one whose true outline is known."""

from __future__ import annotations

from pathlib import Path

import pytest

from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.talk import Talk

np = pytest.importorskip("numpy", reason="needs the extra 'film'")
cv2 = pytest.importorskip("cv2", reason="needs the extra 'film'")

from md2pdfLib.film import person  # noqa: E402

WIDE, HIGH = 640, 360


def _true(shift: int = 0) -> np.ndarray:
    """1 where the drawn person is: a head on shoulders that leave the frame at the bottom."""
    mask = np.zeros((HIGH, WIDE), np.uint8)
    cv2.ellipse(mask, (320 + shift, 150), (52, 70), 0, 0, 360, 1, -1)
    cv2.ellipse(mask, (320 + shift, 370), (150, 150), 0, 180, 360, 1, -1)
    return mask


def _frame(shift: int = 0, *, seed: int = 1, dark: bool = False) -> np.ndarray:
    """The person in plain red cloth before a blurred room, with a camera's noise."""
    chance = np.random.default_rng(3)
    spots = chance.uniform(0, 255, (HIGH, WIDE, 3)).astype(np.float32)
    room = cv2.GaussianBlur(spots, (0, 0), 40)
    room = np.zeros_like(room) if dark else cv2.normalize(room, None, 60, 150, cv2.NORM_MINMAX)
    cloth = np.full((HIGH, WIDE, 3), (40, 30, 170), np.uint8)
    grain = cv2.GaussianBlur(chance.integers(0, 255, (HIGH, WIDE), np.uint8), (0, 0), 1.2)
    head = np.dstack([grain * 0.5 + 40, grain * 0.6 + 60, grain * 0.8 + 80]).astype(np.uint8)
    cloth[:210] = head[:210]
    alpha = cv2.GaussianBlur(_true(shift).astype(np.float32), (0, 0), 0.8)[..., None]
    # The room is blurred after the camera, so only the person has its noise.
    noise = np.random.default_rng(seed).normal(0, 2, cloth.shape)
    picture = (cloth + noise) * alpha + room * (1 - alpha)
    return np.clip(picture, 0, 255).astype(np.uint8)


def _overlap(found: np.ndarray, true: np.ndarray) -> float:
    return (found & true).sum() / (found | true).sum()


@pytest.mark.parametrize("dark", [False, True], ids=["blurred", "dark"])
@pytest.mark.parametrize("shift", [0, -90])
def test_the_person_is_found(shift: int, dark: bool) -> None:
    picture = _frame(shift, dark=dark)
    found = person.find_person(picture)
    assert _overlap(found > 0, _true(shift) > 0) > 0.95
    alpha = person.matte(picture, found)
    assert _overlap(alpha > 0.5, _true(shift) > 0) > 0.95
    assert ((alpha > 0.05) & (alpha < 0.95)).any()


def test_plain_cloth_is_not_taken_for_the_room(monkeypatch: pytest.MonkeyPatch) -> None:
    room = person._outside(_frame())
    # As if the smooth sleeve had been reached from the side of the frame.
    room[280:, 170:250] = True
    monkeypatch.setattr(person, "_outside", lambda picture: room)
    assert _overlap(person.find_person(_frame()) > 0, _true() > 0) > 0.95


def test_an_empty_room_is_no_person() -> None:
    with pytest.raises(ArtCraftError, match="no person stands out"):
        person.find_person(np.zeros((HIGH, WIDE, 3), np.uint8))


def test_neighbours_take_the_noise_away() -> None:
    frames = [(_frame(shift, seed=shift), _true(shift).astype(np.float32)) for shift in range(5)]
    clean = person._cleaned(frames, 2)
    inside = np.s_[290:340, 260:380]
    assert clean.shape == (HIGH, WIDE, 4)
    assert np.abs(clean[inside][..., :3].mean(axis=(0, 1)) - (40, 30, 170)).max() < 2
    assert (
        clean[inside][..., :3].std(axis=(0, 1)).mean()
        < 0.75 * frames[2][0][inside].std(axis=(0, 1)).mean()
    )


def test_the_edge_has_the_colour_of_the_person() -> None:
    picture, true = _frame(), _true()
    edge = cv2.morphologyEx(true, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
    edge[:240] = False
    red = person._spread(picture.astype(np.float32), true.astype(np.float32))[edge]
    assert np.abs(red - (40, 30, 170)).mean() < 0.5 * np.abs(picture[edge] - (40.0, 30, 170)).mean()


def test_the_work_is_shared() -> None:
    talk = Talk([(1, 3), (3, 4), (10, 11)], at=2)
    rows = person._pieces(talk, 4)
    frames = [frame for row in rows for frame in row]
    assert frames == sorted({*range(30, 120), *range(300, 331)})
    assert max(map(len, rows)) <= 31 and len(rows) >= 4
    assert all(row == list(range(row[0], row[-1] + 1)) for row in rows)


@pytest.fixture
def recording(tmp_path: Path) -> Path:
    """Twelve frames without loss, the person moving to the right."""
    path = tmp_path / "talk.avi"
    code = cv2.VideoWriter.fourcc(*"MJPG")
    film = cv2.VideoWriter(str(path), code, 30, (WIDE, HIGH))
    if not film.isOpened():
        pytest.skip("this OpenCV writes no film")
    for frame in range(12):
        film.write(_frame(frame * 4, seed=frame))
    film.release()
    return path


def test_only_what_is_shown_is_cut(recording: Path, tmp_path: Path) -> None:
    talk = Talk([(0, 2 / 30), (8 / 30, 11 / 30)])
    out = person.cut_person(recording, tmp_path / "out", talk, box=(100, 0, 600, HIGH), jobs=2)
    assert sorted(path.stem for path in out.iterdir()) == ["0000", "0001"] + [
        f"{frame:04d}" for frame in range(8, 12)
    ]
    for frame in (0, 9):
        cut = cv2.imread(str(out / f"{frame:04d}.webp"), cv2.IMREAD_UNCHANGED)
        assert cut.shape == (HIGH, 500, 4)
        assert _overlap(cut[..., 3] > 127, _true(frame * 4)[:, 100:600] > 0) > 0.93


def test_wrong_recordings_are_refused(recording: Path, tmp_path: Path) -> None:
    with pytest.raises(ArtCraftError, match="cannot read"):
        person.cut_person(tmp_path / "none.mp4", tmp_path / "out", Talk([(0, 1)]))
    with pytest.raises(ArtCraftError, match="over at frame"):
        person.cut_person(recording, tmp_path / "out", Talk([(0, 2)]), jobs=1)
