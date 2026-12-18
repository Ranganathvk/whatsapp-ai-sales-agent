from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from typing import Any

from engine.workspace.errors import WorkspaceError
from engine.workspace.types import AssistantState, Role, WorkspaceErrorCode


@dataclass(frozen=True)
class BusinessView:
    id: str
    name: str
    timezone: str | None
    assistant_state: AssistantState
    monthly_reply_cap: int | None
    fallback_language: str | None
    has_ready_knowledge: bool
    owner_test_passed: bool
    extra_escalation_topics: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "timezone": self.timezone,
            "assistant_state": self.assistant_state.value,
            "monthly_reply_cap": self.monthly_reply_cap,
            "fallback_language": self.fallback_language,
            "has_ready_knowledge": self.has_ready_knowledge,
            "owner_test_passed": self.owner_test_passed,
            "extra_escalation_topics": self.extra_escalation_topics,
        }


class WorkspaceService:
  """S1 workspace core: business, membership, read model, tenant isolation."""

  def __init__(self, conn: sqlite3.Connection) -> None:
      self._conn = conn

  def create_business(self, *, actor_user_id: str, name: str, timezone: str | None = None) -> BusinessView:
      if not name.strip():
          raise WorkspaceError(WorkspaceErrorCode.VALIDATION, "name is required")
      business_id = str(uuid.uuid4())
      try:
          self._conn.execute("BEGIN")
          self._conn.execute(
              """
              INSERT INTO business (
                  id, name, timezone, assistant_state,
                  has_ready_knowledge, owner_test_passed
              ) VALUES (?, ?, ?, 'off', 0, 0)
              """,
              (business_id, name.strip(), timezone),
          )
          self._conn.execute(
              "INSERT INTO membership (business_id, user_id, role) VALUES (?, ?, ?)",
              (business_id, actor_user_id, Role.OWNER.value),
          )
          self._conn.commit()
      except Exception:
          self._conn.rollback()
          raise
      return self.get_business(business_id=business_id, actor_user_id=actor_user_id)

  def add_member(
      self,
      *,
      actor_user_id: str,
      business_id: str,
      member_user_id: str,
      role: Role,
  ) -> None:
      self._require_owner(actor_user_id, business_id)
      if role == Role.OWNER:
          raise WorkspaceError(WorkspaceErrorCode.VALIDATION, "cannot add a second owner")
      existing = self._membership(business_id, member_user_id)
      if existing is not None:
          raise WorkspaceError(WorkspaceErrorCode.CONFLICT, "user already has membership")
      self._conn.execute(
          "INSERT INTO membership (business_id, user_id, role) VALUES (?, ?, ?)",
          (business_id, member_user_id, role.value),
      )
      self._conn.commit()

  def get_business(self, *, business_id: str, actor_user_id: str) -> BusinessView:
      membership = self._membership(business_id, actor_user_id)
      if membership is None:
          raise WorkspaceError(WorkspaceErrorCode.NOT_FOUND, "business not found")
      row = self._conn.execute("SELECT * FROM business WHERE id = ?", (business_id,)).fetchone()
      if row is None:
          raise WorkspaceError(WorkspaceErrorCode.NOT_FOUND, "business not found")
      topics = [
          r["topic"]
          for r in self._conn.execute(
              "SELECT topic FROM extra_escalation_rule WHERE business_id = ? AND active = 1",
              (business_id,),
          )
      ]
      return BusinessView(
          id=row["id"],
          name=row["name"],
          timezone=row["timezone"],
          assistant_state=AssistantState(row["assistant_state"]),
          monthly_reply_cap=row["monthly_reply_cap"],
          fallback_language=row["fallback_language"],
          has_ready_knowledge=bool(row["has_ready_knowledge"]),
          owner_test_passed=bool(row["owner_test_passed"]),
          extra_escalation_topics=topics,
      )

  def assert_mutation_allowed(self, *, actor_user_id: str, business_id: str) -> None:
      """AC-002 / AC-008: only owner may mutate workspace settings."""
      membership = self._membership(business_id, actor_user_id)
      if membership is None:
          raise WorkspaceError(WorkspaceErrorCode.NOT_FOUND, "business not found")
      if membership != Role.OWNER.value:
          raise WorkspaceError(WorkspaceErrorCode.FORBIDDEN, "owner role required")

  def _require_owner(self, actor_user_id: str, business_id: str) -> None:
      self.assert_mutation_allowed(actor_user_id=actor_user_id, business_id=business_id)

  def _membership(self, business_id: str, user_id: str) -> str | None:
      row = self._conn.execute(
          "SELECT role FROM membership WHERE business_id = ? AND user_id = ?",
          (business_id, user_id),
      ).fetchone()
      return None if row is None else row["role"]