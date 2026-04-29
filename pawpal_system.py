"""
PawPal+ — Core Logic Layer  (pawpal_system.py)

UML Class Diagram:

classDiagram
    class Task {
        +title: str
        +due_time: str
        +duration_minutes: int
        +priority: str
        +category: str
        +frequency: str
        +due_date: date
        +completed: bool
        +priority_score() int
        +mark_complete() Task
    }
    class Pet {
        +name: str
        +species: str
        +tasks: list[Task]
        +add_task(task) None
        +remove_task(task_index) None
        +update_task(task_index, updated_task) None
        +mark_task_complete(task_index) Task
    }
    class Owner {
        +name: str
        +available_minutes: int
        +prefers_morning: bool
        +pets: list[Pet]
        +add_pet(pet) None
        +get_pet(pet_name) Pet
        +get_all_tasks() list[tuple[Pet, Task]]
    }
    class ScheduledTask {
        +pet_name: str
        +task: Task
        +start_time: str
        +end_time: str
        +reason: str
    }
    class DailyPlan {
        +owner: Owner
        +scheduled_tasks: list[ScheduledTask]
        +skipped_tasks: list[str]
        +conflicts: list[str]
        +total_minutes() int
    }
    class Scheduler {
        +sort_by_time(pet_tasks) list[tuple[Pet, Task]]
        +filter_tasks(pet_tasks, pet_name, completed) list[tuple[Pet, Task]]
        +detect_conflicts(pet_tasks) list[str]
        +build_daily_plan(owner, target_date) DailyPlan
        -_build_reason(task, pet, owner) str
    }
    Owner --> Pet
    Pet --> Task
    DailyPlan --> Owner
    DailyPlan --> ScheduledTask
    ScheduledTask --> Task
    Scheduler ..> Owner
    Scheduler ..> Pet
    Scheduler ..> Task
    Scheduler ..> DailyPlan
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

# ── Constants ──────────────────────────────────────────────────────────────────

PRIORITY_ORDER: Dict[str, int] = {"High": 1, "Medium": 2, "Low": 3}

TIME_SLOTS: List[str] = ["Morning", "Afternoon", "Evening"]

TIME_RANGES: Dict[str, str] = {
    "Morning":   "6:00 AM – 12:00 PM",
    "Afternoon": "12:00 PM – 6:00 PM",
    "Evening":   "6:00 PM – 10:00 PM",
}

CATEGORY_ICONS: Dict[str, str] = {
    "Walk":       "🚶",
    "Feeding":    "🍖",
    "Meds":       "💊",
    "Enrichment": "🎾",
    "Grooming":   "✂️",
    "Other":      "📌",
}

# Maps each 24-h hour to its named slot
_SLOT_FOR_HOUR: Dict[int, str] = {
    **{h: "Morning"   for h in range(6,  12)},
    **{h: "Afternoon" for h in range(12, 18)},
    **{h: "Evening"   for h in range(18, 22)},
}


# ── Data Classes ───────────────────────────────────────────────────────────────

@dataclass
class Task:
    """A single pet care activity."""

    title: str
    duration_minutes: int            # how long the task takes
    priority: str                    # "High", "Medium", or "Low"
    category: str                    # key in CATEGORY_ICONS
    due_time: str = ""               # "HH:MM" (24-h clock); "" means flexible
    frequency: str = "Once"          # "Once", "Daily", or "Weekly"
    due_date: date = field(default_factory=date.today)
    notes: str = ""                  # optional free-text note
    completed: bool = False

    def priority_score(self) -> int:
        """Return a numeric priority (1 = High, 2 = Medium, 3 = Low)."""
        return PRIORITY_ORDER[self.priority]

    def mark_complete(self) -> Optional[Task]:
        """
        Mark this task as done.

        Returns a new (incomplete) copy of the task for the next occurrence
        if frequency is Daily or Weekly; returns None for one-off tasks.
        """
        self.completed = True
        if self.frequency == "Daily":
            return Task(
                title=self.title,
                duration_minutes=self.duration_minutes,
                priority=self.priority,
                category=self.category,
                due_time=self.due_time,
                frequency=self.frequency,
                due_date=self.due_date + timedelta(days=1),
                notes=self.notes,
            )
        if self.frequency == "Weekly":
            return Task(
                title=self.title,
                duration_minutes=self.duration_minutes,
                priority=self.priority,
                category=self.category,
                due_time=self.due_time,
                frequency=self.frequency,
                due_date=self.due_date + timedelta(days=7),
                notes=self.notes,
            )
        return None


@dataclass
class Pet:
    """A pet with its own list of care tasks."""

    name: str
    species: str
    tasks: List[Task] = field(default_factory=list)

    def add_task(self, task: Task) -> None:
        """Append a task to this pet's list."""
        self.tasks.append(task)

    def remove_task(self, task_index: int) -> None:
        """Remove the task at the given index."""
        del self.tasks[task_index]

    def update_task(self, task_index: int, updated_task: Task) -> None:
        """Replace the task at the given index with a new Task object."""
        self.tasks[task_index] = updated_task

    def mark_task_complete(self, task_index: int) -> Optional[Task]:
        """
        Mark the task at task_index as done.

        Returns the next occurrence Task if it recurs, else None.
        """
        return self.tasks[task_index].mark_complete()


@dataclass
class Owner:
    """The pet owner — aggregates all pets and sets the daily time budget."""

    name: str
    available_minutes: int     # total care time available today
    prefers_morning: bool = False
    pets: List[Pet] = field(default_factory=list)

    def add_pet(self, pet: Pet) -> None:
        """Register a new pet."""
        self.pets.append(pet)

    def get_pet(self, pet_name: str) -> Optional[Pet]:
        """Return the first pet whose name matches, or None."""
        for pet in self.pets:
            if pet.name == pet_name:
                return pet
        return None

    def get_all_tasks(self) -> List[Tuple[Pet, Task]]:
        """Return every (pet, task) pair across all registered pets."""
        return [(pet, task) for pet in self.pets for task in pet.tasks]


@dataclass
class ScheduledTask:
    """A task that has been placed on the day's schedule."""

    pet_name: str
    task: Task
    start_time: str    # "HH:MM" if task has due_time, otherwise slot name
    end_time: str      # "HH:MM" computed from start + duration, or slot name
    reason: str


@dataclass
class DailyPlan:
    """The output produced by the Scheduler for a given day."""

    owner: Owner
    scheduled_tasks: List[ScheduledTask]
    skipped_tasks: List[str]    # human-readable skip reasons
    conflicts: List[str]        # human-readable conflict descriptions

    def total_minutes(self) -> int:
        """Return the total scheduled care time in minutes."""
        return sum(s.task.duration_minutes for s in self.scheduled_tasks)

    def reasoning_summary(self) -> str:
        """Return a markdown summary of every scheduling decision."""
        used = self.total_minutes()
        avail = self.owner.available_minutes
        lines = [f"**Time used:** {used} of {avail} minutes."]

        if self.conflicts:
            lines.append(f"\n**⚠️ {len(self.conflicts)} time conflict(s):**")
            for c in self.conflicts:
                lines.append(f"- {c}")

        if self.scheduled_tasks:
            n = len(self.scheduled_tasks)
            lines.append(f"\n**Scheduled ({n} task{'s' if n != 1 else ''}):**")
            for s in self.scheduled_tasks:
                lines.append(
                    f"- **{s.task.title}** ({s.task.duration_minutes} min, "
                    f"{s.task.priority}) → {s.start_time}: _{s.reason}_"
                )

        if self.skipped_tasks:
            n = len(self.skipped_tasks)
            lines.append(f"\n**Skipped ({n} task{'s' if n != 1 else ''}):**")
            for reason in self.skipped_tasks:
                lines.append(f"- {reason}")

        return "\n".join(lines)


# ── Scheduler ──────────────────────────────────────────────────────────────────

class Scheduler:
    """
    Smart pet care scheduler.

    All public methods accept a ``pet_tasks`` list of (Pet, Task) tuples so
    the caller controls which tasks are considered — making each method useful
    standalone as well as inside ``build_daily_plan``.
    """

    # ── Sorting ────────────────────────────────────────────────────────────────

    def sort_by_time(
        self, pet_tasks: List[Tuple[Pet, Task]]
    ) -> List[Tuple[Pet, Task]]:
        """
        Return pet_tasks sorted chronologically by task.due_time (HH:MM).
        Tasks without a set time are placed at the end.
        """
        return sorted(
            pet_tasks,
            key=lambda pt: pt[1].due_time if pt[1].due_time else "99:99",
        )

    # ── Filtering ──────────────────────────────────────────────────────────────

    def filter_tasks(
        self,
        pet_tasks: List[Tuple[Pet, Task]],
        pet_name: Optional[str] = None,
        completed: Optional[bool] = None,
    ) -> List[Tuple[Pet, Task]]:
        """
        Filter a pet_tasks list by pet name and/or completion status.

        Parameters
        ----------
        pet_name    Keep only tasks belonging to this pet.
        completed   True → only done; False → only pending; None → no filter.
        """
        result = pet_tasks
        if pet_name is not None:
            result = [(p, t) for p, t in result if p.name == pet_name]
        if completed is not None:
            result = [(p, t) for p, t in result if t.completed == completed]
        return result

    # ── Conflict detection ─────────────────────────────────────────────────────

    def detect_conflicts(
        self, pet_tasks: List[Tuple[Pet, Task]]
    ) -> List[str]:
        """
        Return a list of human-readable strings describing tasks that share
        the same HH:MM due_time. Tasks without a due_time are ignored.
        """
        timed = [(p, t) for p, t in pet_tasks if t.due_time]
        conflicts: List[str] = []
        seen: Dict[str, Tuple[Pet, Task]] = {}
        for p, t in timed:
            if t.due_time in seen:
                other_p, other_t = seen[t.due_time]
                conflicts.append(
                    f"'{t.title}' ({p.name}) and '{other_t.title}' "
                    f"({other_p.name}) are both scheduled at {t.due_time}"
                )
            else:
                seen[t.due_time] = (p, t)
        return conflicts

    # ── Plan generation ────────────────────────────────────────────────────────

    def build_daily_plan(self, owner: Owner, target_date: date) -> DailyPlan:
        """
        Build a priority-first daily care plan for the given date.

        Algorithm
        ---------
        1. Collect all non-completed tasks due on or before target_date.
        2. Detect time conflicts in the full task list.
        3. Sort tasks by priority_score() then duration_minutes (shorter first).
        4. Greedily include tasks until available_minutes is exhausted.
        5. Assign each task to a time slot derived from due_time, owner
           preference (prefers_morning), or least-loaded slot (Anytime).
        """
        all_pet_tasks = [
            (p, t) for p, t in owner.get_all_tasks()
            if not t.completed and t.due_date <= target_date
        ]

        conflicts = self.detect_conflicts(all_pet_tasks)

        sorted_pet_tasks = sorted(
            all_pet_tasks,
            key=lambda pt: (pt[1].priority_score(), pt[1].duration_minutes),
        )

        scheduled: List[ScheduledTask] = []
        skipped: List[str] = []
        remaining = owner.available_minutes
        slot_used: Dict[str, int] = {s: 0 for s in TIME_SLOTS}

        for pet, task in sorted_pet_tasks:
            if task.duration_minutes > remaining:
                skipped.append(
                    f"'{task.title}' ({pet.name}): not enough time "
                    f"({remaining} min left, needs {task.duration_minutes} min)"
                )
                continue

            slot = self._get_slot(task, slot_used, owner)
            slot_used[slot] += task.duration_minutes
            remaining -= task.duration_minutes

            start_time, end_time = self._compute_times(task, slot)
            reason = self._build_reason(task, pet, owner)

            scheduled.append(ScheduledTask(
                pet_name=pet.name,
                task=task,
                start_time=start_time,
                end_time=end_time,
                reason=reason,
            ))

        return DailyPlan(
            owner=owner,
            scheduled_tasks=scheduled,
            skipped_tasks=skipped,
            conflicts=conflicts,
        )

    # ── Private helpers ────────────────────────────────────────────────────────

    def _build_reason(self, task: Task, pet: Pet, owner: Owner) -> str:
        """Return a human-readable explanation for why this task was scheduled."""
        if task.priority == "High":
            return (
                f"High priority for {pet.name} — "
                "scheduled first to ensure it happens every day"
            )
        if task.priority == "Medium":
            return (
                f"Medium priority for {pet.name} — "
                "fits within the remaining available time"
            )
        return (
            f"Low priority for {pet.name} — "
            "time still available after higher-priority tasks"
        )

    def _get_slot(
        self, task: Task, slot_used: Dict[str, int], owner: Owner
    ) -> str:
        """Determine which time slot to place the task in."""
        # 1. Derive slot from HH:MM due_time if present
        if task.due_time:
            try:
                hour = int(task.due_time.split(":")[0])
                if hour in _SLOT_FOR_HOUR:
                    return _SLOT_FOR_HOUR[hour]
            except (ValueError, IndexError):
                pass
        # 2. If owner prefers morning, place unscheduled tasks there first
        if owner.prefers_morning and slot_used["Morning"] == min(slot_used.values()):
            return "Morning"
        # 3. Least-loaded slot (balances the day)
        return min(TIME_SLOTS, key=lambda s: slot_used[s])

    def _compute_times(self, task: Task, slot: str) -> Tuple[str, str]:
        """Return (start_time, end_time) strings for the scheduled task."""
        if task.due_time:
            h, m = map(int, task.due_time.split(":"))
            total = h * 60 + m + task.duration_minutes
            return task.due_time, f"{total // 60:02d}:{total % 60:02d}"
        return slot, slot
