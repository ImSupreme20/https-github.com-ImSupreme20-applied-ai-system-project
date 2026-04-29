"""
PawPal+ — Core Scheduling Logic

=== UML Class Diagram ===

 ┌───────────────────┐         ┌──────────────────────┐
 │       Owner       │         │         Pet           │
 ├───────────────────┤         ├──────────────────────┤
 │ name: str         │         │ name: str             │
 │ available_minutes │         │ species: str          │
 │   : int           │         │ age: int              │
 └────────┬──────────┘         │ special_needs: str    │
          │                    └──────────┬────────────┘
          │                               │
          └──────────────┬────────────────┘
                         │  composes
                ┌────────▼────────┐  1..*  ┌─────────────────┐
                │    Scheduler    ├────────►│    PetTask      │
                ├─────────────────┤         ├─────────────────┤
                │ owner: Owner    │         │ name: str       │
                │ pet: Pet        │         │ duration: int   │
                │ tasks: list     │         │ priority: str   │
                ├─────────────────┤         │ category: str   │
                │ generate_plan() │         │ preferred_time  │
                │ _assign_slot()  │         │ notes: str      │
                └────────┬────────┘         └─────────────────┘
                         │  produces
                ┌────────▼──────────┐
                │    DailyPlan      │
                ├───────────────────┤
                │ scheduled: list   │◄── List[ScheduledTask]
                │ skipped: list     │◄── List[(PetTask, str)]
                │ total_minutes     │
                │ available_minutes │
                ├───────────────────┤
                │ reasoning_        │
                │   summary() → str │
                └───────────────────┘

Scheduling Algorithm (greedy priority-first):
  1. Sort tasks: High → Medium → Low; ties broken by duration (shorter first).
  2. Greedily include tasks until available_minutes is exhausted.
  3. Assign each task to its preferred_time slot; "Anytime" goes to the slot
     with the least accumulated time so the day stays balanced.
"""

from dataclasses import dataclass
from typing import List, Tuple

PRIORITY_ORDER = {"High": 1, "Medium": 2, "Low": 3}
TIME_SLOTS = ["Morning", "Afternoon", "Evening"]
TIME_RANGES = {
    "Morning": "6:00 AM – 12:00 PM",
    "Afternoon": "12:00 PM – 6:00 PM",
    "Evening": "6:00 PM – 10:00 PM",
}
CATEGORY_ICONS = {
    "Walk": "🚶",
    "Feeding": "🍖",
    "Meds": "💊",
    "Enrichment": "🎾",
    "Grooming": "✂️",
    "Other": "📌",
}


@dataclass
class PetTask:
    name: str
    duration: int        # minutes
    priority: str        # "High", "Medium", or "Low"
    category: str        # key in CATEGORY_ICONS
    preferred_time: str = "Anytime"  # "Morning", "Afternoon", "Evening", or "Anytime"
    notes: str = ""


@dataclass
class Pet:
    name: str
    species: str
    age: int             # years
    special_needs: str = ""


@dataclass
class Owner:
    name: str
    available_minutes: int  # per day


@dataclass
class ScheduledTask:
    task: PetTask
    assigned_time: str   # "Morning", "Afternoon", or "Evening"
    reason: str          # human-readable explanation


@dataclass
class DailyPlan:
    scheduled: List[ScheduledTask]
    skipped: List[Tuple]     # (PetTask, reason_str)
    total_minutes: int
    available_minutes: int

    def reasoning_summary(self) -> str:
        n_s, n_k = len(self.scheduled), len(self.skipped)
        lines = [
            f"**Time used:** {self.total_minutes} of {self.available_minutes} minutes available.",
        ]
        if self.scheduled:
            lines.append(f"\n**Scheduled ({n_s} task{'s' if n_s != 1 else ''}):**")
            for st in self.scheduled:
                lines.append(
                    f"- **{st.task.name}** ({st.task.duration} min, {st.task.priority} priority)"
                    f" → {st.assigned_time}: _{st.reason}_"
                )
        if self.skipped:
            lines.append(f"\n**Skipped ({n_k} task{'s' if n_k != 1 else ''}):**")
            for task, reason in self.skipped:
                lines.append(f"- **{task.name}** ({task.priority}): _{reason}_")
        return "\n".join(lines)


class Scheduler:
    """Greedy priority-first daily care scheduler."""

    def __init__(self, owner: Owner, pet: Pet, tasks: List[PetTask]):
        self.owner = owner
        self.pet = pet
        self.tasks = tasks

    def generate_plan(self) -> DailyPlan:
        if not self.tasks:
            return DailyPlan([], [], 0, self.owner.available_minutes)

        # Sort by priority, then by duration ascending (shorter high-pri tasks first)
        sorted_tasks = sorted(
            self.tasks,
            key=lambda t: (PRIORITY_ORDER[t.priority], t.duration),
        )

        scheduled: List[ScheduledTask] = []
        skipped: List[Tuple] = []
        remaining = self.owner.available_minutes
        slot_used = {s: 0 for s in TIME_SLOTS}

        for task in sorted_tasks:
            if task.duration > remaining:
                skipped.append((
                    task,
                    f"Not enough time remaining ({remaining} min left, needs {task.duration} min)",
                ))
                continue

            assigned = self._assign_slot(task, slot_used)
            slot_used[assigned] += task.duration
            remaining -= task.duration

            if task.priority == "High":
                reason = "High priority — scheduled first to ensure it happens every day"
            elif task.priority == "Medium":
                reason = "Medium priority — fits within the remaining available time"
            else:
                reason = "Low priority — time still available after higher-priority tasks"

            scheduled.append(ScheduledTask(task=task, assigned_time=assigned, reason=reason))

        return DailyPlan(
            scheduled=scheduled,
            skipped=skipped,
            total_minutes=self.owner.available_minutes - remaining,
            available_minutes=self.owner.available_minutes,
        )

    def _assign_slot(self, task: PetTask, slot_used: dict) -> str:
        if task.preferred_time in TIME_SLOTS:
            return task.preferred_time
        # "Anytime": balance the day by picking the slot with the least time used so far
        return min(TIME_SLOTS, key=lambda s: slot_used[s])
