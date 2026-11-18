"""Tests for models/stream.py: building, mixing and splitting streams, and their properties."""

import numpy as np
import pytest

from models.sizes import SizeGrid, size_at
from models.stream import ParticleType, Stream, mix

GRID = SizeGrid((1000.0, 500.0, 250.0, 125.0))
PASSING = [100.0, 70.0, 40.0, 15.0]
TYPES = (ParticleType("quartz", 2.65), ParticleType("chalcopyrite", 5.0, {"Cu_pct": 34.63}))


def two_type_stream() -> Stream:
    """A two-type stream with a different type mix in each size class."""
    mix_table = [[0.9, 0.1], [0.7, 0.3], [0.5, 0.5], [0.2, 0.8]]
    return Stream.from_types(GRID, TYPES, [0.3, 0.3, 0.25, 0.15], mix_table, 250.0, 55.0)


def assert_conserved(parts: tuple[Stream, ...], whole: Stream) -> None:
    """Solids by size and type, and water, of the parts add up to the whole within 1e-12."""
    np.testing.assert_allclose(sum(p.solids for p in parts), whole.solids, rtol=0, atol=1e-12)
    assert sum(p.water_tph for p in parts) == pytest.approx(whole.water_tph, abs=1e-12)


def test_water_from_percent_solids_king_fig_10_7() -> None:
    stream = Stream.from_passing(GRID, PASSING, 418.0, 66.9, 2.65)
    assert stream.water_tph == pytest.approx(206.8, abs=0.05)
    assert stream.percent_solids == pytest.approx(66.9)


def test_one_type_stream_properties() -> None:
    stream = Stream.from_passing(GRID, PASSING, 100.0, 60.0, 2.65)
    assert stream.solids_tph == pytest.approx(100.0)
    np.testing.assert_allclose(stream.class_tph, [30.0, 30.0, 25.0, 15.0])
    np.testing.assert_allclose(stream.passing, PASSING)
    assert stream.mean_density_t_m3 == pytest.approx(2.65)
    assert stream.pulp_density_t_m3 == pytest.approx(1.0 / (0.6 / 2.65 + 0.4))
    assert stream.volume_flow_m3_h == pytest.approx(100.0 / 2.65 + 200.0 / 3.0)
    assert stream.d50 == pytest.approx(size_at(GRID.meshes, PASSING, 0.5))
    assert stream.d80 == pytest.approx(size_at(GRID.meshes, PASSING, 0.8))


def test_mean_density_and_assay_of_equal_masses() -> None:
    stream = Stream.from_types(GRID, TYPES, [0.3, 0.3, 0.25, 0.15], [0.5, 0.5], 100.0, 50.0)
    assert stream.mean_density_t_m3 == pytest.approx(3.464, abs=5e-4)
    assert stream.assay("Cu_pct") == pytest.approx(34.63 / 2)
    assert stream.assay("ash_pct") == 0.0


def test_mix_and_split_conserve_mass() -> None:
    feed = two_type_stream()
    vector = [0.95, 0.6, 0.3, 0.05]
    matrix = [[0.9, 0.8], [0.5, 0.4], [0.2, 0.7], [0.0, 1.0]]
    for c in (0.3, vector, matrix):
        first, second = feed.split(c, water_to_first=0.25)
        assert_conserved((first, second), feed)
        assert_conserved((mix([first, second]),), feed)
    first, _ = feed.split(vector, 0.0)
    np.testing.assert_allclose(first.solids, feed.solids * np.array(vector)[:, None])


def test_mix_adds_streams() -> None:
    a, b = two_type_stream(), two_type_stream().scaled(0.5)
    assert_conserved((a, b), mix([a, b]))
    assert mix([a, b]).solids_tph == pytest.approx(375.0)


def test_mix_needs_same_grid_and_types() -> None:
    a = Stream.from_passing(GRID, PASSING, 100.0, 60.0, 2.65)
    other_grid = Stream.from_passing(SizeGrid((2000.0, 500.0, 250.0, 125.0)), PASSING, 100.0, 60.0, 2.65)
    other_type = Stream.from_passing(GRID, PASSING, 100.0, 60.0, 2.65, name="coal")
    with pytest.raises(ValueError):
        mix([a, other_grid])
    with pytest.raises(ValueError):
        mix([a, other_type])
    with pytest.raises(ValueError):
        mix([])


@pytest.mark.parametrize("c", [1.5, -0.1, [0.5, 0.5], [[0.5, 0.5, 0.5]] * 4])
def test_split_rejects_bad_fractions(c: object) -> None:
    with pytest.raises(ValueError):
        two_type_stream().split(c, 0.5)


def test_scaled_and_with_percent_solids() -> None:
    stream = Stream.from_passing(GRID, PASSING, 100.0, 60.0, 2.65)
    double = stream.scaled(2.0)
    assert double.solids_tph == pytest.approx(200.0) and double.percent_solids == pytest.approx(60.0)
    diluted = stream.with_percent_solids(40.0)
    assert diluted.percent_solids == pytest.approx(40.0)
    np.testing.assert_array_equal(diluted.solids, stream.solids)
    with pytest.raises(ValueError):
        stream.with_percent_solids(70.0)


def test_bad_inputs_raise() -> None:
    with pytest.raises(ValueError):
        Stream.from_passing(GRID, PASSING, 100.0, 0.0, 2.65)
    with pytest.raises(ValueError):
        Stream.from_passing(GRID, PASSING[:3], 100.0, 60.0, 2.65)
    with pytest.raises(ValueError):
        ParticleType("ore", -1.0)
    with pytest.raises(ValueError):
        Stream.from_types(GRID, TYPES, [0.3, 0.3, 0.25, 0.15], [0.5, 0.6], 100.0, 50.0)
    with pytest.raises(ValueError):
        Stream(GRID, TYPES, np.full((4, 2), -1.0), 0.0)


def test_solids_cannot_be_changed() -> None:
    stream = two_type_stream()
    with pytest.raises(ValueError):
        stream.solids[0, 0] = 1.0


def test_empty_stream_has_no_distribution() -> None:
    empty, _ = two_type_stream().split(0.0, 0.0)
    assert empty.solids_tph == 0.0
    with pytest.raises(ValueError):
        _ = empty.d80
    by_size, _ = empty.to_table()
    assert by_size["Passing (%)"].isna().all()


def test_to_table() -> None:
    by_size, by_type = two_type_stream().to_table()
    assert list(by_size.columns) == ["Mesh (um)", "Solids (t/h)", "Retained (%)", "Passing (%)"]
    assert by_size["Solids (t/h)"].sum() == pytest.approx(250.0)
    assert by_size["Retained (%)"].sum() == pytest.approx(100.0)
    assert by_size["Passing (%)"].iloc[0] == pytest.approx(100.0)
    assert list(by_type["Type"]) == ["quartz", "chalcopyrite"]
    assert by_type["Share (%)"].sum() == pytest.approx(100.0)
    assert np.isnan(by_type["Cu_pct"].iloc[0]) and by_type["Cu_pct"].iloc[1] == 34.63
