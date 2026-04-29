"""
PawPal+ — Pytest test suite for scheduling logic.

Run with:  pytest tests/ -v  (from project root)
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from pawpal_logic import Owner, Pet, PetTask, Scheduler, DailyPlan, TIME_SLOTS


# ── Helpers ────────────────────────────────────────────────────────────────────

def owner(minutes=120):
    return Owner(name="Alex", available_minutes=minutes)


def pet():
    return Pet(name="Buddy", species="Dog", age=3)


def task(name="Walk", duration=30, priority="High", category="Walk",
         preferred_time="Anytime", notes=""):
    return PetTask(
        name=name, duration=duration, priority=priority,
        category=category, preferred_time=preferred_time, notes=notes,
    )


def schedule(tasks, minutes=120):
    return Scheduler(owner(minutes), pet(), tasks).generate_plan()


# ══════════════════════════════════════════════════════════════════════════════
# Basic behavior
# ══════════════════════════════════════════════════════════════════════════════

class TestBasics:
    def test_empty_task_list_returns_empty_plan(self):
        plan = schedule([])
        assert plan.scheduled == []
        assert plan.skipped == []
        assert plan.total_minutes == 0

    def test_single_task_is_scheduled(self):
        plan = schedule([task("Walk", duration=20)])
        assert len(plan.scheduled) == 1
        assert plan.scheduled[0].task.name == "Walk"

    def test_total_minutes_equals_sum_of_scheduled_durations(self):
        tasks = [task(f"T{i}", duration=10, priority="High") for i in range(5)]
        plan = schedule(tasks, minutes=60)
        durations = sum(s.task.duration for s in plan.scheduled)
        assert plan.total_minutes == durations

    def test_total_minutes_never_exceeds_available(self):
        tasks = [task(f"T{i}", duration=15, priority="Medium") for i in range(20)]
        plan = schedule(tasks, minutes=60)
        assert plan.total_minutes <= 60

    def test_available_minutes_stored_correctly(self):
        plan = schedule([task()], minutes=90)
        assert plan.available_minutes == 90


# ══════════════════════════════════════════════════════════════════════════════
# Priority ordering
# ══════════════════════════════════════════════════════════════════════════════

class TestPriority:
    def test_high_beats_low_when_only_one_fits(self):
        tasks = [
            task("LowTask",  duration=50, priority="Low"),
            task("HighTask", duration=50, priority="High"),
        ]
        plan = schedule(tasks, minutes=60)
        scheduled_names = [s.task.name for s in plan.scheduled]
        assert "HighTask" in scheduled_names
        assert "LowTask" not in scheduled_names

    def test_high_beats_medium_when_only_one_fits(self):
        tasks = [
            task("MedTask",  duration=60, priority="Medium"),
            task("HighTask", duration=60, priority="High"),
        ]
        plan = schedule(tasks, minutes=60)
        scheduled_names = [s.task.name for s in plan.scheduled]
        assert "HighTask" in scheduled_names
        assert "MedTask" not in scheduled_names

    def test_medium_beats_low_when_only_one_fits(self):
        tasks = [
            task("LowTask", duration=60, priority="Low"),
            task("MedTask", duration=60, priority="Medium"),
        ]
        plan = schedule(tasks, minutes=60)
        scheduled_names = [s.task.name for s in plan.scheduled]
        assert "MedTask" in scheduled_names
        assert "LowTask" not in scheduled_names

    def test_all_high_priority_scheduled_when_time_allows(self):
        tasks = [
            task("H1", duration=10, priority="High"),
            task("H2", duration=10, priority="High"),
            task("L1", duration=10, priority="Low"),
        ]
        plan = schedule(tasks, minutes=30)
        scheduled_names = [s.task.name for s in plan.scheduled]
        assert "H1" in scheduled_names
        assert "H2" in scheduled_names

    def test_shorter_high_priority_scheduled_before_longer_high_priority(self):
        tasks = [
            task("Long",  duration=40, priority="High"),
            task("Short", duration=10, priority="High"),
        ]
        plan = schedule(tasks, minutes=120)
        # Both fit — shorter should appear first in the scheduled list
        assert plan.scheduled[0].task.name == "Short"

    def test_low_priority_scheduled_when_time_remains(self):
        tasks = [
            task("High", duration=20, priority="High"),
            task("Low",  duration=20, priority="Low"),
        ]
        plan = schedule(tasks, minutes=60)
        scheduled_names = [s.task.name for s in plan.scheduled]
        assert "Low" in scheduled_names


# ══════════════════════════════════════════════════════════════════════════════
# Time slot assignment
# ══════════════════════════════════════════════════════════════════════════════

class TestTimeSlots:
    def test_morning_preference_respected(self):
        plan = schedule([task("MorningWalk", preferred_time="Morning")])
        assert plan.scheduled[0].assigned_time == "Morning"

    def test_afternoon_preference_respected(self):
        plan = schedule([task("AfternoonPlay", preferred_time="Afternoon")])
        assert plan.scheduled[0].assigned_time == "Afternoon"

    def test_evening_preference_respected(self):
        plan = schedule([task("EveningWalk", preferred_time="Evening")])
        assert plan.scheduled[0].assigned_time == "Evening"

    def test_anytime_assigns_to_valid_slot(self):
        plan = schedule([task("AnyTask", preferred_time="Anytime")])
        assert plan.scheduled[0].assigned_time in TIME_SLOTS

    def test_multiple_preferred_slots_respected(self):
        tasks = [
            task("T1", preferred_time="Morning",   duration=10),
            task("T2", preferred_time="Afternoon",  duration=10),
            task("T3", preferred_time="Evening",    duration=10),
        ]
        plan = schedule(tasks, minutes=120)
        slot_map = {s.task.name: s.assigned_time for s in plan.scheduled}
        assert slot_map["T1"] == "Morning"
        assert slot_map["T2"] == "Afternoon"
        assert slot_map["T3"] == "Evening"


# ══════════════════════════════════════════════════════════════════════════════
# Skipping behavior
# ══════════════════════════════════════════════════════════════════════════════

class TestSkipping:
    def test_task_skipped_when_exceeds_remaining_time(self):
        plan = schedule([task("BigTask", duration=100, priority="Low")], minutes=30)
        assert len(plan.skipped) == 1
        assert plan.skipped[0][0].name == "BigTask"

    def test_skip_reason_mentions_time(self):
        plan = schedule([task("BigTask", duration=100, priority="Low")], minutes=30)
        _, reason = plan.skipped[0]
        assert "min" in reason.lower()

    def test_zero_available_minutes_skips_everything(self):
        tasks = [task("T", duration=5, priority="High")]
        plan = schedule(tasks, minutes=0)
        assert len(plan.scheduled) == 0
        assert len(plan.skipped) == 1

    def test_scheduled_plus_skipped_equals_all_tasks(self):
        tasks = [task(f"T{i}", duration=25, priority="Medium") for i in range(6)]
        plan = schedule(tasks, minutes=60)
        assert len(plan.scheduled) + len(plan.skipped) == len(tasks)

    def test_high_priority_not_skipped_when_low_priority_fills_time(self):
        # Low tasks added first — scheduler must still prioritise High
        tasks = [
            task("Low1", duration=30, priority="Low"),
            task("Low2", duration=30, priority="Low"),
            task("High", duration=30, priority="High"),
        ]
        plan = schedule(tasks, minutes=60)
        scheduled_names = [s.task.name for s in plan.scheduled]
        assert "High" in scheduled_names


# ══════════════════════════════════════════════════════════════════════════════
# DailyPlan.reasoning_summary
# ══════════════════════════════════════════════════════════════════════════════

class TestReasoningSummary:
    def test_summary_contains_scheduled_task_name(self):
        plan = schedule([task("Walk", duration=20)])
        assert "Walk" in plan.reasoning_summary()

    def test_summary_contains_skipped_task_name(self):
        plan = schedule([task("BigTask", duration=200, priority="Low")], minutes=30)
        assert "BigTask" in plan.reasoning_summary()

    def test_summary_mentions_time_used(self):
        plan = schedule([task("Walk", duration=20)])
        summary = plan.reasoning_summary()
        assert "20" in summary

    def test_summary_empty_plan(self):
        plan = schedule([])
        summary = plan.reasoning_summary()
        assert "0" in summary
