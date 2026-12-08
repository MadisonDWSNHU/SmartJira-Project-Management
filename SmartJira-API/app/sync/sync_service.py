"""Normalize mock Jira issues and persist project state."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any
from collections import defaultdict
from datetime import date, timedelta

from app.database.grabbers import (
    delete_missing_task_mappings,
    get_task_mappings,
    reconcile_task_predecessors,
    record_task_blocked,
    record_task_completion,
    update_project_progress_and_history,
    update_previous_task_progress,
    update_task_mapping_metadata,
    upsert_task_mapping,
)
from app.sync.helpers import (
    latest_completed_status_date,
    latest_status_transition,
    normalize_jira_issue,
    normalize_to_string,
    planned_finish,
)
from app.schemas.sync import SyncResult

LOG = logging.getLogger(__name__)
INACTIVE_STATUSES = {"not doing", "cancelled", "canceled"}
COMPLETED_STATUSES = {"completed", "done", "closed", "deployed"}
BLOCKED_STATUSES = {"blocked"}
class SyncError(Exception):
    """The sync could not finish."""


class SyncHierarchyError(SyncError):
    """The Jira parent hierarchy is invalid or cyclic."""


class _SyncService:
    """Normalize mock Jira issues and persist project state."""

    def __init__(self, project_id, database_connection, fields):
        self.project_id = project_id
        self.db = database_connection
        self.fields = fields

    def jira_snapshot(self, issue: dict[str, Any]) -> dict[str, Any]:
        """Return only normalized Jira data managed by this sync"""
        normalized = self.normalize_jira_issue(issue)
        return normalized

    def normalize_jira_issue(self, issue: dict[str, Any]) -> dict[str, Any]:
        """Normalize one Jira response for database storage"""
        return normalize_jira_issue(issue, self.fields)

    def serialize_json(self, value: Any) -> str:
        """Serialize JSON data for hashing"""
        return json.dumps(value, sort_keys=True,
                          separators=(',', ':'), default=str)

    def jira_snapshot_checksum(self, snapshot: dict[str, Any]) -> str:
        """Return the SHA-256 checksum for a normalized Jira snapshot"""
        return hashlib.sha256(self.serialize_json(
            snapshot).encode('utf-8')).hexdigest()

    def jira_checksum(self, issue: dict[str, Any]) -> str:
        """Return the checksum for the normalized data managed by this sync."""
        return self.jira_snapshot_checksum(self.jira_snapshot(issue))

    @staticmethod
    def _snapshot_dict(value: Any) -> dict[str, Any] | None:
        """Return a stored snapshot as a dictionary"""
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError:
                return None
            return parsed if isinstance(parsed, dict) else None
        return None

    def snapshot_changes(
        self,
        previous_snapshot: Any,
        current_snapshot: dict[str, Any],
    ) -> dict[str, dict[str, Any]]:
        """Return normalized Jira fields changed since the previous snapshot."""
        previous = self._snapshot_dict(previous_snapshot) or {}
        changes = {}
        for field in sorted(set(previous) | set(current_snapshot)):
            before = previous.get(field)
            after = current_snapshot.get(field)
            if before != after:
                changes[field] = {'from': before, 'to': after}
        return changes

    def sync(self, issues, project_name):
        """Persist one complete project snapshot in the caller's transaction."""
        if not issues:
            raise SyncError("The mock Jira project has no issues. Stored tasks were preserved.")
        self.validate_hierarchy(issues)

        normalized = {str(issue["id"]): self.normalize_jira_issue(issue) for issue in issues}
        completion_dates = {
            str(issue["id"]): latest_completed_status_date(issue)
            for issue in issues
        }
        actual_schedules = {
            issue_id: {field: issue[field] for field in ("actual_start", "actual_end", "actual_duration")}
            for issue_id, issue in normalized.items()
        }
        tasks = list(normalized.values())
        self.rollup_actual_schedule(tasks, completion_dates, actual_schedules)
        planned_fields = {
            "start_field": "planned_start",
            "end_field": "planned_end",
            "duration_field": "planned_duration",
        }
        self.rollup_schedule(tasks, **planned_fields)
        self.rollup_planned_predecessors(tasks)
        self.rollup_schedule(tasks, **planned_fields)

        existing = get_task_mappings(self.db, self.project_id)
        deleted = sum(str(task["jira_issue_id"]) not in normalized for task in existing)
        updated = self.store_jira_issues(
            self.db, issues, project_name, existing, normalized
        )
        delete_missing_task_mappings(self.db, self.project_id, set(normalized))
        mappings = get_task_mappings(self.db, self.project_id)
        self.sync_task_predecessors(self.db, issues, mappings)

        progress_by_issue = self.effective_progress_by_issue(mappings)
        issue_ids = set(progress_by_issue)
        root_progress = [
            progress_by_issue[str(task["jira_issue_id"])]
            for task in mappings
            if str(task["parent_issue_id"]) not in issue_ids
            and progress_by_issue[str(task["jira_issue_id"])] is not None
        ]
        durations = [
            float(task["actual_duration"].removesuffix("d"))
            for task in mappings
            if not task["has_children"] and task["actual_duration"]
        ]
        update_project_progress_and_history(
            self.db, self.project_id, project_name,
            sum(root_progress) / len(root_progress) if root_progress else 0,
            self.project_id,
            f"{sum(durations) / len(durations):.2f}d" if durations else None,
        )
        return SyncResult(
            updated_tasks=updated, skipped_tasks=len(issues) - updated,
            deleted_tasks=deleted,
        )


    def store_jira_issues(  # pylint: disable=too-many-locals
            self, database_connection,
            issues: list[dict[str, Any]],
            project_name: str,
            existing_mappings: list[dict[str, Any]] | None = None,
            normalized_by_issue_id: dict[str, dict[str, Any]] | None = None,
    ) -> int:
        """Store the current Jira state in the task mapping table."""

        if existing_mappings is None:
            existing_mappings = get_task_mappings(
                database_connection, self.project_id
            )

        mappings_by_issue_id = {
            str(row['jira_issue_id']): row
            for row in existing_mappings
        }
        previous_progress = self.effective_progress_by_issue(
            existing_mappings
        )
        update_previous_task_progress(
            database_connection,
            self.project_id,
            previous_progress,
        )

        updated = 0
        for issue in issues:
            normalized = (
                normalized_by_issue_id[str(issue["id"])]
                if normalized_by_issue_id is not None
                else self.normalize_jira_issue(issue)
            )
            normalized = dict(normalized)

            existing_task = mappings_by_issue_id.get(normalized["id"])

            planned_start = normalized.get("planned_start")
            planned_end = normalized.get("planned_end")
            normalized["baseline_start"] = (
                (existing_task or {}).get("baseline_start")
                or normalized.get("baseline_start")
                or (planned_start if planned_start and planned_end else None)
            )
            normalized["baseline_end"] = (
                (existing_task or {}).get("baseline_end")
                or normalized.get("baseline_end")
                or (planned_end if planned_start and planned_end else None)
            )

            # Compare the previous and incoming statuses.
            previous_status = (
                (existing_task["status"] or "").strip().lower()
                if existing_task else ""
            )
            current_status = (
                normalized["status"] or ""
            ).strip().lower()

            for statuses, record_event in (
                (COMPLETED_STATUSES, record_task_completion),
                (BLOCKED_STATUSES, record_task_blocked),
            ):
                if current_status not in statuses or previous_status in statuses:
                    continue
                occurred_at = latest_status_transition(issue, statuses)
                if existing_task is not None or occurred_at is not None:
                    record_event(
                        database_connection, self.project_id, project_name,
                        normalized["id"], occurred_at,
                    )

            snapshot = normalized

            checksum = self.jira_snapshot_checksum(snapshot)

            previous_checksum = (
                existing_task.get('checksum') if existing_task else None
            )
            changed = (
                existing_task is None
                or previous_checksum is None
                or str(previous_checksum) != checksum
            )

            previous_raw = self._snapshot_dict(
                existing_task.get('raw_json') if existing_task else None,
            ) or {}
            raw_changed = previous_raw != issue
            needs_mapping_update = (
                existing_task is None
                or existing_task.get('issue_key') != issue.get('key')
            )
            if (
                not changed
                and not raw_changed
                and not needs_mapping_update
            ):
                continue

            changes = self.snapshot_changes(
                existing_task.get('jira_snapshot') if existing_task else None,
                snapshot,
            )
            LOG.info(
                'Jira task %s changed; updating database fields: %s',
                normalized['id'],
                ', '.join(changes) or 'checksum/raw payload',
            )
            if upsert_task_mapping(
                database_connection,
                self.project_id,
                {
                    "normalized": normalized,
                    "snapshot": snapshot,
                    "raw_issue": issue,
                    "checksum": checksum,
                    "previous_percentage_complete": previous_progress.get(
                        normalized["id"]
                    ),
                },
            ) is None:
                raise SyncError(
                    f"Could not save Jira issue {normalized['id']} for "
                    f"project {self.project_id}."
                )

            updated += 1

        parents = {
            str(item['id']): (item.get('fields', {}).get(
            'parent') or {}).get('id') for item in issues
        }

        statuses = {
            str(item['id']): (item.get('fields', {}).get(
            'status') or {}).get('name') for item in issues
        }

        for issue in issues:

            issue_id = str(issue['id'])

            depth = 0

            inactive_parent = False

            parent_id = parents.get(issue_id)

            while parent_id and str(parent_id) in parents:
                depth += 1

                inactive_parent = inactive_parent or self.is_inactive(
                    statuses.get(str(parent_id))
                )
                parent_id = parents[str(parent_id)]

            has_children = any(
                str(parent_id) == issue_id
                for parent_id in parents.values()
                if parent_id
            )

            update_task_mapping_metadata(
                database_connection,
                self.project_id,
                issue_id,
                {
                    "has_children": has_children,
                    "parent_depth": depth,
                    "has_not_doing_parent": inactive_parent,
                },
            )
        return updated

    def effective_progress_by_issue(
        self,
        mappings: list[dict[str, Any]],
    ) -> dict[str, float | None]:
        """Return the progress previously shown for each mapped issue."""
        mappings_by_issue = {
            str(mapping["jira_issue_id"]): mapping
            for mapping in mappings
        }
        states: dict[str, str | None] = {}
        progress: dict[str, float | None] = {}

        def effective_state(issue_id: str, seen: set[str]) -> str | None:
            if issue_id in states:
                return states[issue_id]
            if issue_id in seen:
                raise SyncHierarchyError("Cycle in Jira parent hierarchy")

            mapping = mappings_by_issue.get(issue_id)
            if mapping is None:
                return None
            seen.add(issue_id)
            parent_id = mapping.get("parent_issue_id")
            parent_state = (
                effective_state(str(parent_id), seen)
                if parent_id
                else None
            )
            status = normalize_to_string(mapping.get("status"))
            if (
                parent_state == "inactive"
                or mapping.get("has_not_doing_parent")
                or self.is_inactive(status)
            ):
                state = "inactive"
            elif parent_state == "completed" or self.is_completed(status):
                state = "completed"
            else:
                state = None
            seen.remove(issue_id)
            states[issue_id] = state
            return state

        for issue_id, mapping in mappings_by_issue.items():
            state = effective_state(issue_id, set())
            if state == "inactive":
                progress[issue_id] = None
            elif state == "completed":
                progress[issue_id] = 1.0
            else:
                status = normalize_to_string(mapping.get("status"))
                if status in {"not started", "to do", "open"}:
                    progress[issue_id] = 0.0
                else:
                    value = mapping.get("percentage_complete")
                    try:
                        progress[issue_id] = (
                            None if value is None else float(value)
                        )
                    except (TypeError, ValueError):
                        progress[issue_id] = None

        children_by_parent: dict[str, list[str]] = {}
        for issue_id, mapping in mappings_by_issue.items():
            parent_id = mapping.get("parent_issue_id")
            if parent_id:
                children_by_parent.setdefault(str(parent_id), []).append(
                    issue_id
                )

        rolled_up: dict[str, float | None] = {}

        def rolled_progress(issue_id: str) -> float | None:
            if issue_id in rolled_up:
                return rolled_up[issue_id]
            child_progress = [
                rolled_progress(child_id)
                for child_id in children_by_parent.get(issue_id, [])
            ]
            child_progress = [
                value for value in child_progress if value is not None
            ]
            if child_progress:
                value = sum(child_progress) / len(child_progress)
            else:
                value = progress[issue_id]
            rolled_up[issue_id] = value
            return value

        return {
            issue_id: rolled_progress(issue_id)
            for issue_id in mappings_by_issue
        }


    def sync_task_predecessors(
        self,
        database_connection,
        issues: list[dict[str, Any]],
        mappings: list[dict[str, Any]]
    ) -> None:
        """Reconcile Jira predecessor links after task mappings exist."""
        mapping_by_issue_id = {
            str(row['jira_issue_id']): row
            for row in mappings
            if row.get('id') is not None
        }

        desired_by_task_id: dict[int, set[int]] = {}

        for issue in issues:
            issue_id = str(issue.get('id'))
            task_mapping = mapping_by_issue_id.get(issue_id)

            if task_mapping is None:
                continue

            task_mapping_id = int(task_mapping['id'])
            desired_predecessor_ids = set()

            for predecessor_issue_id in self.normalize_jira_issue(
                    issue).get('issuelinks', []):
                predecessor_mapping = mapping_by_issue_id.get(
                    str(predecessor_issue_id))

                if predecessor_mapping is None:
                    continue

                predecessor_mapping_id = int(predecessor_mapping['id'])

                if predecessor_mapping_id != task_mapping_id:
                    desired_predecessor_ids.add(predecessor_mapping_id)

            desired_by_task_id[task_mapping_id] = desired_predecessor_ids

        reconcile_task_predecessors(database_connection, desired_by_task_id)

    def is_inactive(self, status):
        """Return whether a status removes scheduling from a task."""
        return normalize_to_string(status) in INACTIVE_STATUSES


    def is_completed(self, status):
        """Return whether a status represents completed work."""
        return normalize_to_string(status) in COMPLETED_STATUSES


    @staticmethod
    def rollup_schedule(
        normalized_issues: list[dict[str, Any]],
        *,
        start_field: str,
        end_field: str,
        duration_field: str,
    ) -> None:
        """Roll a schedule up from descendant tasks to their parents."""
        issues_by_id = {str(issue["id"]): issue for issue in normalized_issues}
        children_by_parent: dict[str, list[str]] = defaultdict(list)
        for issue in normalized_issues:
            parent_id = str((issue.get("parent") or {}).get("id") or "")
            if parent_id in issues_by_id:
                children_by_parent[parent_id].append(str(issue["id"]))

        visiting: set[str] = set()
        resolved: set[str] = set()

        def resolve(issue_id: str) -> None:
            if issue_id in visiting:
                raise SyncHierarchyError(
                    f"Cycle detected in Jira hierarchy at {issue_id}"
                )
            if issue_id in resolved:
                return
            visiting.add(issue_id)
            issue = issues_by_id[issue_id]
            child_ids = children_by_parent.get(issue_id, [])
            for child_id in child_ids:
                resolve(child_id)

            if child_ids:
                starts = [
                    date.fromisoformat(issues_by_id[child_id][start_field])
                    for child_id in child_ids
                    if issues_by_id[child_id].get(start_field)
                ]
                ends = [
                    date.fromisoformat(issues_by_id[child_id][end_field])
                    for child_id in child_ids
                    if issues_by_id[child_id].get(end_field)
                ]
                start = min(starts) if starts else None
                end = max(ends) if len(ends) == len(child_ids) else None
                issue[start_field] = start.isoformat() if start else None
                issue[end_field] = end.isoformat() if end else None
                if start and end and end >= start:
                    if duration_field == "planned_duration":
                        working_days = sum(
                            (start + timedelta(days=offset)).weekday() < 5
                            for offset in range((end - start).days + 1)
                        )
                        duration = max(working_days, 1)
                    else:
                        duration = max((end - start).days, 1)
                else:
                    duration = None
                issue[duration_field] = (
                    f"{duration}d" if duration is not None else None
                )

            visiting.remove(issue_id)
            resolved.add(issue_id)

        for issue_id in issues_by_id:
            resolve(issue_id)

    @staticmethod
    def rollup_planned_predecessors(
        normalized_issues: list[dict[str, Any]],
    ) -> None:
        """Resolve planned hierarchy and predecessor constraints together."""
        issues_by_id = {str(issue["id"]): issue for issue in normalized_issues}
        children_by_parent: dict[str, list[str]] = defaultdict(list)
        for issue in normalized_issues:
            parent_id = str((issue.get("parent") or {}).get("id") or "")
            if parent_id in issues_by_id:
                children_by_parent[parent_id].append(str(issue["id"]))

        def predecessor_ids(issue: dict[str, Any]) -> list[str]:
            return [
                str(link)
                for link in (issue.get("issuelinks") or [])
                if str(link) in issues_by_id
            ]

        def shift_descendants(issue_id: str, delta: timedelta) -> None:
            for child_id in children_by_parent.get(issue_id, []):
                child = issues_by_id[child_id]
                for field in ("planned_start", "planned_end"):
                    value = child.get(field)
                    if value:
                        child[field] = (
                            date.fromisoformat(value) + delta
                        ).isoformat()
                shift_descendants(child_id, delta)

        for _ in range(len(issues_by_id) + 1):
            before = tuple(
                (
                    issue["id"],
                    issue.get("planned_start"),
                    issue.get("planned_end"),
                )
                for issue in normalized_issues
            )
            changed = False
            for issue in normalized_issues:
                starts = [
                    date.fromisoformat(issues_by_id[pred_id]["planned_end"])
                    for pred_id in predecessor_ids(issue)
                    if pred_id in issues_by_id
                    and issues_by_id[pred_id].get("planned_end")
                ]
                if not starts or not issue.get("planned_start"):
                    continue
                required_start = planned_finish(
                    max(starts) + timedelta(days=1), 1
                )
                current_start = date.fromisoformat(issue["planned_start"])
                if required_start <= current_start:
                    continue
                duration = int(str(issue.get("planned_duration") or "1").rstrip("d"))
                issue["planned_start"] = required_start.isoformat()
                issue["planned_end"] = planned_finish(
                    required_start, duration
                ).isoformat()
                changed = True

            # A predecessor can delay a parent after its children have already
            # been rolled up. Carry that constraint into the whole subtree so
            # the next rollup preserves it and downstream successors see it.
            for parent_id, child_ids in children_by_parent.items():
                parent_start = issues_by_id[parent_id].get("planned_start")
                if not parent_start:
                    continue
                child_starts = [
                    date.fromisoformat(issues_by_id[child_id]["planned_start"])
                    for child_id in child_ids
                    if issues_by_id[child_id].get("planned_start")
                ]
                if not child_starts:
                    continue
                delta = date.fromisoformat(parent_start) - min(child_starts)
                if delta > timedelta(0):
                    shift_descendants(parent_id, delta)
                    changed = True

            _SyncService.rollup_schedule(
                normalized_issues,
                start_field="planned_start",
                end_field="planned_end",
                duration_field="planned_duration",
            )
            after = tuple(
                (
                    issue["id"],
                    issue.get("planned_start"),
                    issue.get("planned_end"),
                )
                for issue in normalized_issues
            )
            if not changed and before == after:
                break

    @staticmethod
    def rollup_actual_schedule(
        normalized_issues: list[dict[str, Any]],
        completion_dates_by_issue_id: dict[str, str | None] | None = None,
        actual_schedule_by_issue_id: dict[str, dict[str, str | None]] | None = None,
    ) -> None:
        """Roll descendant actual dates up to Jira parent issues."""

        completion_dates_by_issue_id = completion_dates_by_issue_id or {}
        actual_schedule_by_issue_id = actual_schedule_by_issue_id or {}

        issues_by_id = {
            issue["id"]: issue
            for issue in normalized_issues
        }

        children_by_parent: dict[str, list[str]] = defaultdict(list)

        for issue in normalized_issues:
            parent = issue.get("parent") or {}
            parent_id = parent.get("id")

            if parent_id and parent_id in issues_by_id:
                children_by_parent[parent_id].append(issue["id"])

        inactive_ids: set[str] = set()

        def has_inactive_ancestor(issue_id: str, seen: set[str]) -> bool:
            if issue_id in inactive_ids:
                return True
            if issue_id in seen:
                raise SyncHierarchyError(
                    f"Cycle detected in Jira hierarchy at {issue_id}"
                )

            issue = issues_by_id[issue_id]
            status = normalize_to_string(issue.get("status"))
            if status in INACTIVE_STATUSES:
                inactive_ids.add(issue_id)
                return True

            parent_id = str(
                (issue.get("parent") or {}).get("id") or ""
            )
            if parent_id and parent_id in issues_by_id:
                seen.add(issue_id)
                inherited = has_inactive_ancestor(parent_id, seen)
                seen.remove(issue_id)
                if inherited:
                    inactive_ids.add(issue_id)
                return inherited
            return False

        for issue_id in issues_by_id:
            has_inactive_ancestor(issue_id, set())

        def inherited_completion_date(
            issue_id: str,
            seen: set[str],
        ) -> str | None:
            if issue_id in seen:
                raise SyncHierarchyError(
                    f"Cycle detected in Jira hierarchy at {issue_id}"
                )

            issue = issues_by_id[issue_id]
            parent_id = str(
                (issue.get("parent") or {}).get("id") or ""
            )
            if not parent_id or parent_id not in issues_by_id:
                return None

            parent = issues_by_id[parent_id]
            if self_is_completed(parent.get("status")):
                return completion_dates_by_issue_id.get(parent_id)

            seen.add(issue_id)
            result = inherited_completion_date(parent_id, seen)
            seen.remove(issue_id)
            return result

        def inherited_parent_schedule(
            issue_id: str,
            seen: set[str],
        ) -> dict[str, str | None] | None:
            if issue_id in seen:
                raise SyncHierarchyError(
                    f"Cycle detected in Jira hierarchy at {issue_id}"
                )

            issue = issues_by_id[issue_id]
            parent_id = str(
                (issue.get("parent") or {}).get("id") or ""
            )
            if not parent_id or parent_id not in issues_by_id:
                return None

            parent = issues_by_id[parent_id]
            if self_is_completed(parent.get("status")):
                return actual_schedule_by_issue_id.get(parent_id, {})

            seen.add(issue_id)
            result = inherited_parent_schedule(parent_id, seen)
            seen.remove(issue_id)
            return result

        def self_is_completed(status: Any) -> bool:
            return normalize_to_string(status) in COMPLETED_STATUSES

        resolved: dict[str, dict[str, str | None]] = {}
        visiting: set[str] = set()

        def resolve(issue_id: str) -> dict[str, str | None]:
            if issue_id in resolved:
                return resolved[issue_id]

            if issue_id in visiting:
                raise SyncHierarchyError(
                    f"Cycle detected in Jira hierarchy at {issue_id}"
                )

            visiting.add(issue_id)

            issue = issues_by_id[issue_id]
            if issue_id in inactive_ids:
                result = {
                    "actual_start": None,
                    "actual_end": None,
                    "actual_duration": None,
                }
                visiting.remove(issue_id)
                resolved[issue_id] = result
                return result

            child_ids = [
                child_id for child_id in children_by_parent.get(issue_id, [])
                if child_id not in inactive_ids
            ]

            # Leaf task: retain dates derived from its own changelog.
            if not child_ids:
                result = {
                    "actual_start": issue.get("actual_start"),
                    "actual_end": issue.get("actual_end"),
                    "actual_duration": issue.get("actual_duration"),
                }

                if not self_is_completed(issue.get("status")):
                    parent_schedule = inherited_parent_schedule(issue_id, set())
                    inherited_end = inherited_completion_date(issue_id, set())
                    if parent_schedule:
                        # A child can retain an actual date from an earlier
                        # Jira work cycle even though its current displayed
                        # completion is inherited from the parent. Once the
                        # parent completes, use the parent's current cycle
                        # dates instead of preserving that stale child date.
                        if parent_schedule.get("actual_start"):
                            result["actual_start"] = parent_schedule.get(
                                "actual_start"
                            )
                        if parent_schedule.get("actual_end") or inherited_end:
                            result["actual_end"] = (
                                parent_schedule.get("actual_end")
                                or inherited_end
                            )
                    elif not result["actual_end"] and inherited_end:
                        result["actual_end"] = inherited_end

                    if result["actual_start"] and result["actual_end"]:
                        start = date.fromisoformat(result["actual_start"])
                        end = date.fromisoformat(result["actual_end"])
                        if end >= start:
                            result["actual_duration"] = (
                                    f"{max((end - start).days, 1)}d"
                            )

            else:
                child_results = [
                    resolve(child_id)
                    for child_id in child_ids
                ]

                starts = [
                    date.fromisoformat(child["actual_start"])
                    for child in child_results
                    if child.get("actual_start")
                ]

                ends = [
                    date.fromisoformat(child["actual_end"])
                    for child in child_results
                    if child.get("actual_end")
                ]

                # Parent start is the earliest child start.
                actual_start = min(starts) if starts else None

                # Parent end is the latest child end, but only after
                # every child has an actual end.
                all_children_finished = (
                    bool(child_results)
                    and len(ends) == len(child_results)
                )

                actual_end = max(ends) if all_children_finished else None

                # Parent duration spans from the earliest child start
                # through the latest child end.
                actual_duration = None

                if actual_start and actual_end:
                    actual_duration = (
                        f"{max((actual_end - actual_start).days, 1)}d"
                    )

                result = {
                    "actual_start": (
                        actual_start.isoformat()
                        if actual_start
                        else None
                    ),
                    "actual_end": (
                        actual_end.isoformat()
                        if actual_end
                        else None
                    ),
                    "actual_duration": actual_duration,
                }

            visiting.remove(issue_id)
            resolved[issue_id] = result
            return result

        for issue_id in issues_by_id:
            rolled_up = resolve(issue_id)
            issues_by_id[issue_id].update(rolled_up)

        _SyncService.rollup_schedule(
            normalized_issues,
            start_field="actual_start",
            end_field="actual_end",
            duration_field="actual_duration",
        )


    def validate_hierarchy(self, issues):
        """Reject cycles in the Jira parent hierarchy before writes."""

        parents = {str(issue['id']): str((issue.get('fields', {}).get(
            'parent') or {}).get('id') or '') for issue in issues}

        for issue_id in parents:
            seen = set()
            current = issue_id

            while current in parents:

                if current in seen:

                    raise SyncHierarchyError(
                        f'Jira parent cycle containing {current}'
                    )
                seen.add(current)
                current = parents[current]


