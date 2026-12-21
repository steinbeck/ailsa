"""Tests for HOSEStatsGenerator."""

from __future__ import annotations

import math
import statistics

import pytest

from ailsa.database import DatabaseManager
from ailsa.database.models import CompoundRecord, HOSEStatsRecord, ShiftRecord
from ailsa.prediction import (
    HOSEStatsGenerator,
    ResumableHOSEStatsGenerator,
    WelfordAccumulator,
)
from ailsa.prediction.hose import HOSEGEN_AVAILABLE
from tests.conftest import requires_hosegen


@pytest.fixture
def temp_db(tmp_path):
    """Create a temporary database with test compounds."""
    db_path = tmp_path / "test.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()

        # Insert test compound: ethanol (CC O)
        # C1: CH3 at ~18 ppm (index 0)
        # C2: CH2 at ~58 ppm (index 1)
        ethanol = CompoundRecord(
            name="Ethanol",
            smiles="CCO",
            formula="C2H6O",
            source="test",
            carbon_count=2,
        )
        ethanol_shifts = [
            ShiftRecord(atom_index=0, shift_ppm=18.0, hydrogen_count=3),  # CH3
            ShiftRecord(atom_index=1, shift_ppm=58.0, hydrogen_count=2),  # CH2
        ]
        db.insert_compound(ethanol, ethanol_shifts)

        # Insert second compound: methanol (CO)
        # C1: CH3 at ~50 ppm (index 0)
        methanol = CompoundRecord(
            name="Methanol",
            smiles="CO",
            formula="CH4O",
            source="test",
            carbon_count=1,
        )
        methanol_shifts = [
            ShiftRecord(atom_index=0, shift_ppm=50.0, hydrogen_count=3),  # CH3
        ]
        db.insert_compound(methanol, methanol_shifts)

        # Insert compound without shifts (should be skipped)
        no_shifts = CompoundRecord(
            name="Empty",
            smiles="C",  # Methane
            formula="CH4",
            source="test",
            carbon_count=1,
        )
        db.insert_compound(no_shifts, [])

    yield db_path


@pytest.fixture
def db_manager(temp_db):
    """Get database manager for test database."""
    with DatabaseManager(temp_db) as db:
        yield db


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
class TestHOSEStatsGenerator:
    """Tests for HOSEStatsGenerator class."""

    def test_init(self, db_manager):
        """Test generator initialization."""
        generator = HOSEStatsGenerator(db_manager, max_radius=4)
        assert generator.max_radius == 4
        assert generator.compounds_processed == 0
        assert generator.compounds_failed == 0
        assert generator.shifts_processed == 0

    def test_generate_all(self, db_manager):
        """Test generating HOSE aggregates from all compounds."""
        generator = HOSEStatsGenerator(db_manager, max_radius=3)
        aggregates, hybridisations, _neighbours, _rings = generator.generate_all(progress=False)

        # Should have generated some aggregates
        assert len(aggregates) > 0

        # All keys should be (hose_code, radius) tuples
        for key in aggregates:
            assert isinstance(key, tuple)
            assert len(key) == 2
            hose_code, radius = key
            assert isinstance(hose_code, str)
            assert isinstance(radius, int)
            assert 1 <= radius <= 3

        # All values should be non-empty lists of floats
        for shifts in aggregates.values():
            assert isinstance(shifts, list)
            assert len(shifts) > 0
            for shift in shifts:
                assert isinstance(shift, float)

        # Hybridisations should have matching keys
        assert len(hybridisations) == len(aggregates)
        for key in aggregates:
            assert key in hybridisations
            hyb_counts = hybridisations[key]
            assert "sp3" in hyb_counts
            assert "sp2" in hyb_counts
            assert "sp1" in hyb_counts

        # Statistics tracking should be updated
        assert generator.compounds_processed == 2  # ethanol + methanol (empty skipped)
        assert generator.shifts_processed > 0

    def test_compute_stats(self, db_manager):
        """Test computing statistics from aggregates."""
        generator = HOSEStatsGenerator(db_manager)

        # Create mock aggregates
        aggregates = {
            ("C(C)(O)", 1): [18.0, 19.0, 17.0],  # 3 observations
            ("C(O)", 1): [50.0],  # 1 observation
        }

        stats = generator.compute_stats(aggregates)

        assert len(stats) == 2

        # Find the C(C)(O) stat
        c_c_o_stat = next(s for s in stats if s.hose_code == "C(C)(O)")
        assert c_c_o_stat.radius == 1
        assert c_c_o_stat.count == 3
        assert abs(c_c_o_stat.mean - 18.0) < 0.1  # mean of 18, 19, 17
        assert c_c_o_stat.std > 0  # should have non-zero std

        # Find the C(O) stat (single observation)
        c_o_stat = next(s for s in stats if s.hose_code == "C(O)")
        assert c_o_stat.radius == 1
        assert c_o_stat.count == 1
        assert c_o_stat.mean == 50.0
        assert c_o_stat.std == 0.0  # single observation = 0 std

    def test_compute_stats_empty_aggregates(self, db_manager):
        """Test that empty aggregates return empty stats."""
        generator = HOSEStatsGenerator(db_manager)
        stats = generator.compute_stats({})
        assert stats == []

    def test_compute_stats_skips_empty_lists(self, db_manager):
        """Test that aggregates with empty lists are skipped."""
        generator = HOSEStatsGenerator(db_manager)
        aggregates = {
            ("C(C)", 1): [25.0],
            ("C(O)", 1): [],  # empty - should be skipped
        }
        stats = generator.compute_stats(aggregates)
        assert len(stats) == 1
        assert stats[0].hose_code == "C(C)"

    def test_populate_database(self, db_manager):
        """Test full pipeline: generate and insert stats."""
        generator = HOSEStatsGenerator(db_manager, max_radius=2)
        count = generator.populate_database(progress=False, batch_size=100)

        # Should have inserted some stats
        assert count > 0

        # Verify stats are in database
        db_count = db_manager.get_hose_stats_count()
        assert db_count == count

    def test_populate_database_idempotent(self, db_manager):
        """Test that populate_database can be run multiple times."""
        generator = HOSEStatsGenerator(db_manager, max_radius=2)

        # Run twice
        count1 = generator.populate_database(progress=False)
        count2 = generator.populate_database(progress=False)

        # Should have same count (INSERT OR REPLACE)
        assert count1 == count2

        # Database should have same count as single run
        db_count = db_manager.get_hose_stats_count()
        assert db_count == count1

    def test_statistics_properties(self, db_manager):
        """Test that statistics properties are tracked correctly."""
        generator = HOSEStatsGenerator(db_manager, max_radius=2)
        generator.generate_all(progress=False)

        # Two compounds with shifts (ethanol + methanol)
        assert generator.compounds_processed == 2

        # No failed compounds in this test
        assert generator.compounds_failed == 0

        # 3 carbons total: 2 from ethanol + 1 from methanol
        # At radii 1 and 2, that's 3 * 2 = 6 shifts processed
        assert generator.shifts_processed >= 6


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
class TestHOSEStatsGeneratorEdgeCases:
    """Edge case tests for HOSEStatsGenerator."""

    def test_handles_invalid_smiles(self, tmp_path):
        """Test that invalid SMILES are handled gracefully."""
        db_path = tmp_path / "invalid.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Insert compound with invalid SMILES
            invalid = CompoundRecord(
                name="Invalid",
                smiles="not_valid_smiles",
                formula="C5H10",
                source="test",
                carbon_count=5,
            )
            invalid_shifts = [
                ShiftRecord(atom_index=0, shift_ppm=25.0),
            ]
            db.insert_compound(invalid, invalid_shifts)

            # Also insert a valid compound
            valid = CompoundRecord(
                name="Methanol",
                smiles="CO",
                formula="CH4O",
                source="test",
                carbon_count=1,
            )
            valid_shifts = [
                ShiftRecord(atom_index=0, shift_ppm=50.0, hydrogen_count=3),
            ]
            db.insert_compound(valid, valid_shifts)

        with DatabaseManager(db_path) as db:
            generator = HOSEStatsGenerator(db, max_radius=2)
            aggregates, _, _, _ = generator.generate_all(progress=False)

            # Should still have processed the valid compound
            assert generator.compounds_processed == 2  # Both attempted
            assert generator.compounds_failed == 1  # Invalid SMILES failed
            assert len(aggregates) > 0  # Valid compound generated stats

    def test_handles_invalid_atom_index(self, tmp_path):
        """Test that invalid atom indices are skipped gracefully."""
        db_path = tmp_path / "bad_index.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Insert compound with out-of-range atom index
            compound = CompoundRecord(
                name="Test",
                smiles="CO",  # Only 2 atoms (C=0, O=1)
                formula="CH4O",
                source="test",
                carbon_count=1,
            )
            shifts = [
                ShiftRecord(atom_index=0, shift_ppm=50.0),  # Valid
                ShiftRecord(atom_index=99, shift_ppm=100.0),  # Invalid index
            ]
            db.insert_compound(compound, shifts)

        with DatabaseManager(db_path) as db:
            generator = HOSEStatsGenerator(db, max_radius=2)
            # Should not raise exception
            aggregates, _, _, _ = generator.generate_all(progress=False)

            # Should have processed valid shift only
            assert len(aggregates) > 0
            assert generator.compounds_failed == 0  # Compound itself didn't fail

    def test_handles_none_atom_index(self, tmp_path):
        """Test that None atom indices are skipped."""
        db_path = tmp_path / "none_index.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            compound = CompoundRecord(
                name="Test",
                smiles="CO",
                formula="CH4O",
                source="test",
                carbon_count=1,
            )
            shifts = [
                ShiftRecord(atom_index=None, shift_ppm=50.0),  # None index
            ]
            db.insert_compound(compound, shifts)

        with DatabaseManager(db_path) as db:
            generator = HOSEStatsGenerator(db, max_radius=2)
            aggregates, _, _, _ = generator.generate_all(progress=False)

            # Should process compound but skip the shift with None index
            assert generator.compounds_processed == 1
            # No valid shifts to process
            assert generator.shifts_processed == 0


class TestWelfordAccumulator:
    """Tests for WelfordAccumulator class."""

    def test_empty_accumulator(self):
        """Test empty accumulator has correct initial values."""
        acc = WelfordAccumulator()
        assert acc.count == 0
        assert acc.mean == 0.0
        assert acc.m2 == 0.0
        assert acc.std == 0.0
        assert acc.variance == 0.0

    def test_single_value(self):
        """Test accumulator with single value."""
        acc = WelfordAccumulator()
        acc.update(10.0)
        assert acc.count == 1
        assert acc.mean == 10.0
        assert acc.std == 0.0  # Single value has no variance

    def test_two_values(self):
        """Test accumulator with two values."""
        acc = WelfordAccumulator()
        acc.update(10.0)
        acc.update(20.0)
        assert acc.count == 2
        assert acc.mean == 15.0
        # Population std for [10, 20] = sqrt(((10-15)^2 + (20-15)^2) / 2) = sqrt(25) = 5
        assert abs(acc.std - 5.0) < 0.001

    def test_matches_statistics_module(self):
        """Test that accumulator matches Python statistics module."""
        values = [12.5, 18.3, 25.7, 14.2, 19.8, 22.1, 16.9]

        acc = WelfordAccumulator()
        for v in values:
            acc.update(v)

        # Compare with statistics module (pstdev for population std)
        expected_mean = statistics.mean(values)
        expected_std = statistics.pstdev(values)

        assert abs(acc.mean - expected_mean) < 0.0001
        assert abs(acc.std - expected_std) < 0.0001

    def test_merge_empty_accumulators(self):
        """Test merging empty accumulators."""
        acc1 = WelfordAccumulator()
        acc2 = WelfordAccumulator()
        merged = acc1.merge(acc2)
        assert merged.count == 0
        assert merged.mean == 0.0

    def test_merge_with_empty(self):
        """Test merging accumulator with empty one."""
        acc1 = WelfordAccumulator()
        acc1.update(10.0)
        acc1.update(20.0)

        acc2 = WelfordAccumulator()

        merged1 = acc1.merge(acc2)
        assert merged1.count == 2
        assert merged1.mean == 15.0

        merged2 = acc2.merge(acc1)
        assert merged2.count == 2
        assert merged2.mean == 15.0

    def test_merge_two_accumulators(self):
        """Test merging two non-empty accumulators."""
        # First accumulator: [10, 20]
        acc1 = WelfordAccumulator()
        acc1.update(10.0)
        acc1.update(20.0)

        # Second accumulator: [30, 40]
        acc2 = WelfordAccumulator()
        acc2.update(30.0)
        acc2.update(40.0)

        merged = acc1.merge(acc2)

        # Combined: [10, 20, 30, 40]
        all_values = [10.0, 20.0, 30.0, 40.0]
        expected_mean = statistics.mean(all_values)
        expected_std = statistics.pstdev(all_values)

        assert merged.count == 4
        assert abs(merged.mean - expected_mean) < 0.0001
        assert abs(merged.std - expected_std) < 0.0001

    def test_merge_unequal_sizes(self):
        """Test merging accumulators with different sizes."""
        # First accumulator: [10, 20, 30]
        acc1 = WelfordAccumulator()
        for v in [10.0, 20.0, 30.0]:
            acc1.update(v)

        # Second accumulator: [40, 50]
        acc2 = WelfordAccumulator()
        for v in [40.0, 50.0]:
            acc2.update(v)

        merged = acc1.merge(acc2)

        all_values = [10.0, 20.0, 30.0, 40.0, 50.0]
        expected_mean = statistics.mean(all_values)
        expected_std = statistics.pstdev(all_values)

        assert merged.count == 5
        assert abs(merged.mean - expected_mean) < 0.0001
        assert abs(merged.std - expected_std) < 0.0001

    def test_to_tuple(self):
        """Test export to tuple format."""
        acc = WelfordAccumulator()
        acc.update(10.0)
        acc.update(20.0)

        t = acc.to_tuple()
        assert len(t) == 14
        count, mean, m2, sp3_count, sp2_count, sp1_count = t[:6]
        assert count == 2
        assert mean == 15.0
        assert m2 > 0  # Should have some m2 value
        assert sp3_count == 0  # No hybridisation tracking with plain update
        assert sp2_count == 0
        assert sp1_count == 0
        # Neighbour counts should all be 0 with plain update
        assert all(t[i] == 0 for i in range(6, 11))


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
class TestResumableHOSEStatsGenerator:
    """Tests for ResumableHOSEStatsGenerator class."""

    @pytest.fixture
    def resumable_db(self, tmp_path):
        """Create a database with test compounds for resumable tests."""
        db_path = tmp_path / "resumable.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Insert multiple compounds
            compounds = [
                ("Ethanol", "CCO", "C2H6O", [
                    (0, 18.0, 3),
                    (1, 58.0, 2),
                ]),
                ("Methanol", "CO", "CH4O", [
                    (0, 50.0, 3),
                ]),
                ("Propanol", "CCCO", "C3H8O", [
                    (0, 10.0, 3),
                    (1, 23.0, 2),
                    (2, 64.0, 2),
                ]),
                ("Butanol", "CCCCO", "C4H10O", [
                    (0, 14.0, 3),
                    (1, 19.0, 2),
                    (2, 35.0, 2),
                    (3, 62.0, 2),
                ]),
            ]

            for name, smiles, formula, shifts_data in compounds:
                compound = CompoundRecord(
                    name=name,
                    smiles=smiles,
                    formula=formula,
                    source="test",
                    carbon_count=len(shifts_data),
                )
                shifts = [
                    ShiftRecord(atom_index=idx, shift_ppm=ppm, hydrogen_count=h)
                    for idx, ppm, h in shifts_data
                ]
                db.insert_compound(compound, shifts)

        return db_path

    def test_init(self, resumable_db):
        """Test generator initialization."""
        with DatabaseManager(resumable_db) as db:
            generator = ResumableHOSEStatsGenerator(db, max_radius=3)
            assert generator.max_radius == 3
            assert generator.compounds_processed == 0
            assert generator.compounds_failed == 0
            assert generator.shifts_processed == 0

    def test_run_fresh(self, resumable_db):
        """Test fresh run completes successfully."""
        with DatabaseManager(resumable_db) as db:
            generator = ResumableHOSEStatsGenerator(db, max_radius=2)
            result = generator.run(chunk_size=10, fresh=True)

            assert result.compounds_processed == 4
            assert result.compounds_failed == 0
            assert result.shifts_processed > 0
            assert result.total_stats > 0

    def test_checkpoint_saved(self, resumable_db):
        """Test that checkpoint is saved during processing."""
        with DatabaseManager(resumable_db) as db:
            generator = ResumableHOSEStatsGenerator(db, max_radius=2)
            # Use tiny chunk size to force multiple chunks
            result = generator.run(chunk_size=1, fresh=True)

            # Checkpoint should be cleared on successful completion
            assert db.get_checkpoint("hose_stats_last_compound_id") is None

    def test_resume_from_checkpoint(self, resumable_db):
        """Test that resume continues from checkpoint."""
        # First, simulate interrupted run by manually setting checkpoint
        with DatabaseManager(resumable_db) as db:
            # Get first compound ID
            cursor = db.connection.cursor()
            cursor.execute("SELECT MIN(id) FROM compounds")
            first_id = cursor.fetchone()[0]

            # Set checkpoint as if we processed only the first compound
            db.set_checkpoint("hose_stats_last_compound_id", str(first_id))
            db.set_checkpoint("hose_stats_compounds_processed", "1")
            db.set_checkpoint("hose_stats_compounds_failed", "0")
            db.set_checkpoint("hose_stats_shifts_processed", "10")

            generator = ResumableHOSEStatsGenerator(db, max_radius=2)
            result = generator.run(chunk_size=10, resume=True)

            # Should have processed remaining compounds (3 more)
            assert result.compounds_processed == 4  # 1 from checkpoint + 3 new

    def test_fresh_clears_existing(self, resumable_db):
        """Test that fresh start clears existing stats."""
        with DatabaseManager(resumable_db) as db:
            # First run
            generator1 = ResumableHOSEStatsGenerator(db, max_radius=2)
            result1 = generator1.run(chunk_size=10, fresh=True)
            first_count = result1.total_stats

            # Second run with fresh should get same count
            generator2 = ResumableHOSEStatsGenerator(db, max_radius=2)
            result2 = generator2.run(chunk_size=10, fresh=True)

            assert result2.total_stats == first_count

    def test_incremental_merge_correct(self, resumable_db):
        """Test that incremental merge produces correct statistics."""
        with DatabaseManager(resumable_db) as db:
            # Run with tiny chunk size to force multiple merges
            generator = ResumableHOSEStatsGenerator(db, max_radius=2)
            result_chunked = generator.run(chunk_size=1, fresh=True)
            chunked_count = db.get_hose_stats_count()

            # Clear and run with large chunk (no merging)
            db.clear_hose_stats()
            generator2 = ResumableHOSEStatsGenerator(db, max_radius=2)
            result_single = generator2.run(chunk_size=100, fresh=True)
            single_count = db.get_hose_stats_count()

            # Should have same number of stats
            assert chunked_count == single_count
            # And same totals
            assert result_chunked.shifts_processed == result_single.shifts_processed

    def test_handles_invalid_smiles(self, tmp_path):
        """Test that invalid SMILES are handled gracefully in resumable mode."""
        db_path = tmp_path / "invalid_resumable.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Insert compound with invalid SMILES
            invalid = CompoundRecord(
                name="Invalid",
                smiles="not_valid_smiles",
                formula="C5H10",
                source="test",
                carbon_count=5,
            )
            db.insert_compound(invalid, [ShiftRecord(atom_index=0, shift_ppm=25.0)])

            # Also insert a valid compound
            valid = CompoundRecord(
                name="Methanol",
                smiles="CO",
                formula="CH4O",
                source="test",
                carbon_count=1,
            )
            db.insert_compound(valid, [ShiftRecord(atom_index=0, shift_ppm=50.0, hydrogen_count=3)])

        with DatabaseManager(db_path) as db:
            generator = ResumableHOSEStatsGenerator(db, max_radius=2)
            result = generator.run(chunk_size=10, fresh=True)

            assert result.compounds_processed == 2
            assert result.compounds_failed == 1
            assert result.total_stats > 0


class TestDatabaseCheckpointMethods:
    """Tests for database checkpoint methods."""

    def test_set_and_get_checkpoint(self, tmp_path):
        """Test setting and getting checkpoint values."""
        db_path = tmp_path / "checkpoint.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            db.set_checkpoint("test_key", "test_value")
            assert db.get_checkpoint("test_key") == "test_value"

    def test_get_nonexistent_checkpoint(self, tmp_path):
        """Test getting nonexistent checkpoint returns None."""
        db_path = tmp_path / "checkpoint.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()
            assert db.get_checkpoint("nonexistent") is None

    def test_clear_checkpoint(self, tmp_path):
        """Test clearing checkpoint."""
        db_path = tmp_path / "checkpoint.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            db.set_checkpoint("test_key", "test_value")
            assert db.clear_checkpoint("test_key") is True
            assert db.get_checkpoint("test_key") is None

    def test_clear_nonexistent_checkpoint(self, tmp_path):
        """Test clearing nonexistent checkpoint returns False."""
        db_path = tmp_path / "checkpoint.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()
            assert db.clear_checkpoint("nonexistent") is False

    def test_checkpoint_update(self, tmp_path):
        """Test that checkpoint can be updated."""
        db_path = tmp_path / "checkpoint.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            db.set_checkpoint("counter", "1")
            assert db.get_checkpoint("counter") == "1"

            db.set_checkpoint("counter", "2")
            assert db.get_checkpoint("counter") == "2"


class TestDatabaseIncrementalUpsert:
    """Tests for incremental HOSE stats upsert."""

    def test_upsert_new_entries(self, tmp_path):
        """Test upserting new HOSE stats entries."""
        db_path = tmp_path / "upsert.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Insert new entries
            stats = [
                ("C(CC)", 1, 3, 25.0, 50.0),  # hose_code, radius, count, mean, m2
                ("C(C=O)", 1, 2, 170.0, 20.0),
            ]
            count = db.upsert_hose_stats_incremental(stats)

            assert count == 2
            assert db.get_hose_stats_count() == 2

    def test_upsert_merge_existing(self, tmp_path):
        """Test upserting merges with existing entries."""
        db_path = tmp_path / "upsert_merge.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # First batch: [10, 20] -> mean=15, m2=50
            stats1 = [
                ("C(CC)", 1, 2, 15.0, 50.0),
            ]
            db.upsert_hose_stats_incremental(stats1)

            # Second batch: [30, 40] -> mean=35, m2=50
            stats2 = [
                ("C(CC)", 1, 2, 35.0, 50.0),
            ]
            db.upsert_hose_stats_incremental(stats2)

            # Merged should have count=4, mean=25
            result = db.get_hose_stats("C(CC)", 1)
            assert result is not None
            assert result.count == 4
            assert abs(result.mean - 25.0) < 0.001

    def test_upsert_preserves_other_radii(self, tmp_path):
        """Test that upsert for one radius doesn't affect others."""
        db_path = tmp_path / "upsert_radii.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Insert at radius 1
            stats1 = [("C(CC)", 1, 2, 25.0, 50.0)]
            db.upsert_hose_stats_incremental(stats1)

            # Insert at radius 2
            stats2 = [("C(CC)", 2, 3, 26.0, 30.0)]
            db.upsert_hose_stats_incremental(stats2)

            # Both should exist
            r1 = db.get_hose_stats("C(CC)", 1)
            r2 = db.get_hose_stats("C(CC)", 2)

            assert r1 is not None
            assert r1.count == 2
            assert r2 is not None
            assert r2.count == 3


class TestIterCompoundsFrom:
    """Tests for iter_compounds_with_shifts_from method."""

    def test_iter_from_start(self, tmp_path):
        """Test iteration from the beginning."""
        db_path = tmp_path / "iter.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Insert some compounds
            for i in range(5):
                compound = CompoundRecord(
                    name=f"Compound{i}",
                    smiles=f"C{'C' * i}O",
                    formula=f"C{i+1}H{(i+1)*2+2}O",
                    source="test",
                )
                db.insert_compound(compound, [ShiftRecord(atom_index=0, shift_ppm=float(i * 10))])

            results = list(db.iter_compounds_with_shifts_from(start_id=0))
            assert len(results) == 5

    def test_iter_from_middle(self, tmp_path):
        """Test iteration from a specific ID."""
        db_path = tmp_path / "iter_mid.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Insert compounds
            ids = []
            for i in range(5):
                compound = CompoundRecord(
                    name=f"Compound{i}",
                    smiles=f"C{'C' * i}O",
                    formula=f"C{i+1}H{(i+1)*2+2}O",
                    source="test",
                )
                cid = db.insert_compound(compound, [ShiftRecord(atom_index=0, shift_ppm=float(i * 10))])
                ids.append(cid)

            # Start from middle
            results = list(db.iter_compounds_with_shifts_from(start_id=ids[2]))
            # Should get compounds after id[2]
            assert len(results) == 2  # ids[3] and ids[4]

    def test_get_max_compound_id(self, tmp_path):
        """Test getting maximum compound ID."""
        db_path = tmp_path / "max_id.db"
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Empty database
            assert db.get_max_compound_id() == 0

            # Insert compounds
            for i in range(3):
                compound = CompoundRecord(
                    name=f"Compound{i}",
                    smiles=f"C{'C' * i}O",
                    formula=f"C{i+1}H{(i+1)*2+2}O",
                    source="test",
                )
                db.insert_compound(compound, [])

            max_id = db.get_max_compound_id()
            assert max_id >= 3


# ---------------------------------------------------------------------------
# shiftpred source (derived SDF) and status filter
# ---------------------------------------------------------------------------

# (smiles, carbon atom numbers (1-based), shifts, statuses); one low-support carbon
_SHIFTPRED_MOLS = [
    ("CCO", [1, 2], [18.0, 58.0], ["ok", "ok"]),
    ("CCCO", [1, 2, 3], [10.0, 23.0, 64.0], ["ok", "low support", "ok"]),
    ("CCCCO", [1, 2, 3, 4], [14.0, 19.0, 35.0, 62.0], ["ok", "ok", "ok", "ok"]),
]


@pytest.fixture
def derived_sdf(tmp_path):
    from rdkit import Chem

    path = tmp_path / "derived.sdf"
    writer = Chem.SDWriter(str(path))
    for i, (smiles, atoms, shifts, statuses) in enumerate(_SHIFTPRED_MOLS):
        mol = Chem.MolFromSmiles(smiles)
        mol.SetProp("_Name", f"TEST{i:04d}")
        mol.SetProp("COCONUT_ID", f"TEST{i:04d}")
        mol.SetProp("SHIFTPRED_ATOMS", ";".join(str(a) for a in atoms))
        mol.SetProp("SHIFTPRED_SHIFTS", ";".join(f"{s:.2f}" for s in shifts))
        mol.SetProp("SHIFTPRED_STATUS", ";".join(statuses))
        writer.write(mol)
    writer.close()
    return path


def _run_shiftpred(tmp_path, sdf, status_filter, name):
    from ailsa.prediction import SDFHOSEStatsGenerator

    db_path = tmp_path / f"{name}.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()
        gen = SDFHOSEStatsGenerator(
            db, sdf, max_radius=2, shift_source="shiftpred", status_filter=status_filter
        )
        result = gen.run(chunk_size=10, fresh=True)
        meta = dict(db.connection.execute("SELECT key, value FROM schema_meta").fetchall())
        weighted = db.connection.execute(
            "SELECT SUM(mean * count), SUM(count) FROM hose_stats WHERE radius = 1"
        ).fetchone()
    return result, meta, weighted


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
class TestSDFShiftpredSource:
    def test_all_vs_ok_variants(self, tmp_path, derived_sdf):
        res_all, meta_all, w_all = _run_shiftpred(tmp_path, derived_sdf, "all", "all")
        res_ok, meta_ok, w_ok = _run_shiftpred(tmp_path, derived_sdf, "ok", "ok")

        n_all = sum(len(m[1]) for m in _SHIFTPRED_MOLS)
        assert w_all[1] == n_all
        assert w_ok[1] == n_all - 1
        assert w_all[0] == pytest.approx(sum(s for m in _SHIFTPRED_MOLS for s in m[2]))
        assert w_ok[0] == pytest.approx(
            sum(s for m in _SHIFTPRED_MOLS for s in m[2]) - 23.0
        )
        assert res_all.shifts_processed > res_ok.shifts_processed

        assert meta_all["hose_stats_source"] == "shiftpred"
        assert meta_all["hose_stats_variant"] == "all"
        assert meta_ok["hose_stats_variant"] == "supported"
        assert meta_ok["hose_stats_built_utc"].endswith("Z")
        assert meta_ok["schema_version"] == meta_all["schema_version"]

    def test_cnmr_source_records_meta(self, derived_sdf, db_manager):
        from ailsa.prediction import SDFHOSEStatsGenerator

        gen = SDFHOSEStatsGenerator(db_manager, derived_sdf)
        gen._write_source_meta()
        meta = dict(db_manager.connection.execute("SELECT key, value FROM schema_meta"))
        assert meta["hose_stats_source"] == "cnmr"
        assert meta["hose_stats_variant"] == "all"


def test_status_filter_ok_requires_shiftpred(derived_sdf, db_manager):
    from ailsa.prediction import SDFHOSEStatsGenerator

    sdf = derived_sdf
    with pytest.raises(ValueError):
        SDFHOSEStatsGenerator(db_manager, sdf, shift_source="cnmr", status_filter="ok")
    with pytest.raises(ValueError):
        SDFHOSEStatsGenerator(db_manager, sdf, shift_source="bogus")
    with pytest.raises(ValueError):
        SDFHOSEStatsGenerator(db_manager, sdf, shift_source="shiftpred", status_filter="x")


@requires_hosegen
def test_parse_cnmr_shifts_keeps_wrapped_entries(derived_sdf, db_manager):
    from ailsa.prediction import SDFHOSEStatsGenerator

    gen = SDFHOSEStatsGenerator(db_manager, derived_sdf)
    got = gen._parse_cnmr_shifts("17:3\n2|171.75;33:62\n|40.00;49:83|\n63.02;65:101|127.8\n0")
    assert [a for a, _ in got] == [31, 61, 82, 100]
    assert [s for _, s in got] == [171.75, 40.0, 63.02, 127.8]


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
def test_cli_shiftpred_status_filter(tmp_path, derived_sdf):
    import sqlite3

    from click.testing import CliRunner

    from ailsa.cli import cli

    db_path = tmp_path / "cli.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()
        db.connection.execute("UPDATE schema_meta SET value = '7' WHERE key = 'schema_version'")
        db.connection.commit()
    res = CliRunner().invoke(
        cli,
        ["database", "generate-hose-stats", "--sdf", str(derived_sdf), "--db", str(db_path),
         "--max-radius", "2", "--shift-source", "shiftpred", "--status-filter", "ok",
         "--fresh"],
    )
    assert res.exit_code == 0, res.output
    conn = sqlite3.connect(db_path)
    meta = dict(conn.execute("SELECT key, value FROM schema_meta").fetchall())
    conn.close()
    assert meta["schema_version"] == "7"
    assert meta["hose_stats_variant"] == "supported"

    bad = CliRunner().invoke(
        cli,
        ["database", "generate-hose-stats", "--db", str(db_path), "--status-filter", "ok"],
    )
    assert bad.exit_code != 0


# ---------------------------------------------------------------------------
# provenance guards of the SDF build: no gzip, no mixing, no empty stamp
# ---------------------------------------------------------------------------


def _meta(db):
    return dict(db.connection.execute("SELECT key, value FROM schema_meta").fetchall())


def _shiftpred_gen(db, sdf, status_filter="all"):
    from ailsa.prediction import SDFHOSEStatsGenerator

    return SDFHOSEStatsGenerator(
        db, sdf, max_radius=2, shift_source="shiftpred", status_filter=status_filter
    )


def test_gzipped_sdf_is_refused(tmp_path, derived_sdf):
    import gzip

    from click.testing import CliRunner

    from ailsa.cli import cli
    from ailsa.prediction.stats_generator import HOSEStatsBuildError

    gz = tmp_path / "derived.sdf.gz"
    gz.write_bytes(gzip.compress(derived_sdf.read_bytes()))
    with DatabaseManager(tmp_path / "gz.db") as db:
        db.create_tables()
        with pytest.raises(HOSEStatsBuildError, match="gzip"):
            _shiftpred_gen(db, gz)
    res = CliRunner().invoke(
        cli,
        ["database", "generate-hose-stats", "--sdf", str(gz), "--db", str(tmp_path / "c.db"),
         "--shift-source", "shiftpred", "--fresh"],
    )
    assert res.exit_code == 2
    assert "gzip" in res.output
    assert not (tmp_path / "c.db").exists()


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
def test_unreadable_sdf_changes_nothing(tmp_path, derived_sdf):
    import gzip

    from ailsa.prediction.stats_generator import HOSEStatsBuildError

    # gzip bytes under an .sdf name: SDMolSupplier reads zero molecules without an error.
    # mtime=0 keeps the bytes fixed: with the current time in the gzip header, about one minute
    # in 250 gave header bytes that RDKit counted as one record (seen 2026-12-21).
    empty = tmp_path / "renamed.sdf"
    empty.write_bytes(gzip.compress(derived_sdf.read_bytes(), mtime=0))
    with DatabaseManager(tmp_path / "e.db") as db:
        db.create_tables()
        _shiftpred_gen(db, derived_sdf).run(chunk_size=10, fresh=True)
        rows, meta = db.get_hose_stats_count(), _meta(db)
        with pytest.raises(HOSEStatsBuildError, match="no molecules read"):
            _shiftpred_gen(db, empty).run(chunk_size=10, fresh=True)
        assert db.get_hose_stats_count() == rows > 0
        assert _meta(db) == meta


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
def test_no_fresh_refuses_rows_of_another_build(tmp_path, derived_sdf):
    from ailsa.prediction.stats_generator import HOSEStatsBuildError

    with DatabaseManager(tmp_path / "m.db") as db:
        db.create_tables()
        _shiftpred_gen(db, derived_sdf).run(chunk_size=10, fresh=True)
        db.connection.execute(
            "UPDATE schema_meta SET value = 'cnmr' WHERE key = 'hose_stats_source'"
        )
        db.connection.commit()
        rows, meta = db.get_hose_stats_count(), _meta(db)
        for resume in (True, False):
            with pytest.raises(HOSEStatsBuildError, match="--fresh"):
                _shiftpred_gen(db, derived_sdf).run(chunk_size=10, resume=resume)
        assert db.get_hose_stats_count() == rows
        assert _meta(db) == meta  # still says what it was built from


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
def test_checkpoint_records_variant_and_refuses_another(tmp_path, derived_sdf, monkeypatch):
    from ailsa.prediction import SDFHOSEStatsGenerator
    from ailsa.prediction.stats_generator import HOSEStatsBuildError

    with DatabaseManager(tmp_path / "ref.db") as ref:
        ref.create_tables()
        _shiftpred_gen(ref, derived_sdf).run(chunk_size=10, fresh=True)
        expected = ref.connection.execute(
            "SELECT hose_code, radius, count, mean FROM hose_stats ORDER BY hose_code, radius"
        ).fetchall()

    real_upsert = SDFHOSEStatsGenerator._upsert_chunk_stats
    calls = {"n": 0}

    def interrupted(self, acc):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt
        return real_upsert(self, acc)

    with DatabaseManager(tmp_path / "cp.db") as db:
        db.create_tables()
        monkeypatch.setattr(SDFHOSEStatsGenerator, "_upsert_chunk_stats", interrupted)
        with pytest.raises(KeyboardInterrupt):
            _shiftpred_gen(db, derived_sdf).run(chunk_size=1, fresh=True)
        monkeypatch.setattr(SDFHOSEStatsGenerator, "_upsert_chunk_stats", real_upsert)
        assert db.get_checkpoint("sdf_hose_stats_status_filter") == "all"
        assert db.get_checkpoint("sdf_hose_stats_shift_source") == "shiftpred"

        with pytest.raises(HOSEStatsBuildError, match="status_filter"):
            _shiftpred_gen(db, derived_sdf, status_filter="ok").run(chunk_size=1)
        with pytest.raises(HOSEStatsBuildError, match="shift_source"):
            SDFHOSEStatsGenerator(db, derived_sdf, max_radius=2).run(chunk_size=1)
        assert "hose_stats_source" not in _meta(db)  # interrupted build: no stamp yet

        _shiftpred_gen(db, derived_sdf).run(chunk_size=1)  # same build resumes
        got = db.connection.execute(
            "SELECT hose_code, radius, count, mean FROM hose_stats ORDER BY hose_code, radius"
        ).fetchall()
        assert [g[:3] for g in got] == [e[:3] for e in expected]
        assert [g[3] for g in got] == pytest.approx([e[3] for e in expected])
        assert _meta(db)["hose_stats_variant"] == "all"
        assert db.get_checkpoint("sdf_hose_stats_status_filter") is None


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
def test_no_usable_shifts_writes_no_provenance(tmp_path, derived_sdf):
    from rdkit import Chem

    from ailsa.prediction.stats_generator import HOSEStatsBuildError

    plain = tmp_path / "plain.sdf"  # molecules without any SHIFTPRED_* property
    writer = Chem.SDWriter(str(plain))
    for smiles in ("CCO", "CCCO"):
        writer.write(Chem.MolFromSmiles(smiles))
    writer.close()
    with DatabaseManager(tmp_path / "p.db") as db:
        db.create_tables()
        _shiftpred_gen(db, derived_sdf).run(chunk_size=10, fresh=True)
        assert _meta(db)["hose_stats_source"] == "shiftpred"
        with pytest.raises(HOSEStatsBuildError, match="provenance not written"):
            _shiftpred_gen(db, plain).run(chunk_size=10, fresh=True)
        meta = _meta(db)
        assert db.get_hose_stats_count() == 0
        assert not any(k in meta for k in ("hose_stats_source", "hose_stats_variant"))


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
def test_checkpoint_without_identity_names_the_way_out(tmp_path, derived_sdf):
    from ailsa.prediction.stats_generator import HOSEStatsBuildError

    with DatabaseManager(tmp_path / "legacy.db") as db:
        db.create_tables()
        _shiftpred_gen(db, derived_sdf).run(chunk_size=10, fresh=True)
        # a checkpoint as an older version wrote it: progress only, no build identity
        db.set_checkpoint("sdf_hose_stats_mol_index", "1")
        with pytest.raises(HOSEStatsBuildError, match="version .*that started it"):
            _shiftpred_gen(db, derived_sdf).run(chunk_size=10)


def test_cli_shiftpred_build_never_on_the_live_or_a_linked_db(
    tmp_path, derived_sdf, monkeypatch
):
    import os

    from click.testing import CliRunner

    from ailsa.cli import cli
    from ailsa.database.finder import DatabaseFinder

    live = tmp_path / "live.db"
    with DatabaseManager(live) as db:
        db.create_tables()
    monkeypatch.setattr(DatabaseFinder, "find_derep_database", staticmethod(lambda: live))
    base = ["database", "generate-hose-stats", "--sdf", str(derived_sdf),
            "--shift-source", "shiftpred", "--fresh"]

    res = CliRunner().invoke(cli, base)  # no --db: would default to the live file
    assert res.exit_code == 2 and "explicit --db" in res.output
    res = CliRunner().invoke(cli, base + ["--db", str(live)])
    assert res.exit_code == 2 and "live reference database" in res.output
    live_alias = tmp_path / "live-alias.db"  # another name of the live file
    os.link(live, live_alias)
    res = CliRunner().invoke(cli, base + ["--db", str(live_alias)])
    assert res.exit_code == 2 and "live reference database" in res.output

    baseline = tmp_path / "baseline.db"
    with DatabaseManager(baseline) as db:
        db.create_tables()
    linked = tmp_path / "linked.db"  # a "copy" that shares the baseline's inode
    os.link(baseline, linked)
    res = CliRunner().invoke(cli, base + ["--db", str(linked)])
    assert res.exit_code == 2 and "hard links" in res.output
