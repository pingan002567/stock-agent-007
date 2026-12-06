from __future__ import annotations

import json
import sqlite3
from threading import RLock
from typing import Any, Dict, Iterable, List, Optional

from backend.schemas import (
    AgentTask,
    AuthorityLevel,
    AuditLog,
    BacktestRun,
    CopilotRunLog,
    CopilotMessage,
    CopilotSession,
    DecisionJournalEntry,
    HoldingPosition,
    MonitorRule,
    MonitorStatus,
    now_iso,
    PaperOrder,
    PaperPortfolioSnapshot,
    PreTradeReview,
    ProviderCallLog,
    Report,
    RuntimeMetricSnapshot,
    ReviewInboxState,
    ReportQualityCheck,
    ReportTemplate,
    RebalanceDraft,
    RiskPolicy,
    StockDaily,
    StockFinancial,
    StockMaster,
    StockQuote,
    StrategySpec,
    ToolExecution,
    WatchlistItem,
    EventContext,
    model_to_dict,
    now_iso,
)
from backend.persistence.repo_base import _json, _loads

class CopilotRepoMixin:
    def save_task(self, task: AgentTask) -> AgentTask:
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO agent_task(task_id, payload, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET payload=excluded.payload
                """,
                (task.task_id, _json(task), task.created_at),
            )
            self.conn.commit()
        return task

    def save_provider_call_log(self, log: ProviderCallLog) -> ProviderCallLog:
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO provider_call_log(
                  call_id, capability, market, symbol, provider, fallback_provider,
                  status, degraded_reason, duration_ms, created_at, payload
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    log.call_id,
                    log.capability,
                    log.market,
                    log.symbol,
                    log.provider,
                    log.fallback_provider,
                    log.status,
                    log.degraded_reason,
                    log.duration_ms,
                    log.created_at,
                    _json(log.payload),
                ),
            )
            self.conn.commit()
        return log

    def list_provider_call_logs(
        self, *, limit: int = 100, capability: str | None = None
    ) -> List[ProviderCallLog]:
        query = "SELECT * FROM provider_call_log"
        params: list[Any] = []
        if capability:
            query += " WHERE capability = ?"
            params.append(capability)
        query += " ORDER BY created_at DESC, call_id DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            rows = self.conn.execute(query, tuple(params)).fetchall()
        return [
            ProviderCallLog(
                call_id=row["call_id"],
                capability=row["capability"],
                market=row["market"],
                symbol=row["symbol"],
                provider=row["provider"],
                fallback_provider=row["fallback_provider"],
                status=row["status"],
                degraded_reason=row["degraded_reason"],
                duration_ms=row["duration_ms"],
                created_at=row["created_at"],
                payload=_loads(row["payload"]),
            )
            for row in rows
        ]

    def cleanup_provider_call_logs(self, *, keep_days: int = 7) -> int:
        import datetime as _dt
        cutoff = (_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=keep_days)).isoformat()
        with self._lock:
            cur = self.conn.execute("DELETE FROM provider_call_log WHERE created_at < ?", (cutoff,))
            return cur.rowcount

    def save_copilot_run_log(self, log: CopilotRunLog) -> CopilotRunLog:
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO copilot_run_log(
                  run_id, session_id, task_id, mode, active_client, model_name, status,
                  error_category, runtime_error, tool_call_count, usage_input_tokens,
                  usage_output_tokens, cost, latency_ms, started_at,
                  created_at, updated_at, payload
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                  session_id=excluded.session_id,
                  task_id=excluded.task_id,
                  mode=excluded.mode,
                  active_client=excluded.active_client,
                  model_name=excluded.model_name,
                  status=excluded.status,
                  error_category=excluded.error_category,
                  runtime_error=excluded.runtime_error,
                  tool_call_count=excluded.tool_call_count,
                  usage_input_tokens=excluded.usage_input_tokens,
                  usage_output_tokens=excluded.usage_output_tokens,
                  cost=excluded.cost,
                  latency_ms=excluded.latency_ms,
                  started_at=excluded.started_at,
                  created_at=excluded.created_at,
                  updated_at=excluded.updated_at,
                  payload=excluded.payload
                """,
                (
                    log.run_id,
                    log.session_id,
                    log.task_id,
                    log.mode,
                    log.active_client,
                    log.model_name,
                    log.status,
                    log.error_category,
                    log.runtime_error,
                    log.tool_call_count,
                    log.usage_input_tokens,
                    log.usage_output_tokens,
                    log.cost,
                    log.latency_ms,
                    log.started_at,
                    log.created_at,
                    log.updated_at,
                    _json(log.payload),
                ),
            )
            self.conn.commit()
        return log

    def list_copilot_run_logs(
        self, *, limit: int = 100, status: str | None = None
    ) -> List[CopilotRunLog]:
        query = "SELECT * FROM copilot_run_log"
        params: list[Any] = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY updated_at DESC, run_id DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            rows = self.conn.execute(query, tuple(params)).fetchall()
        return [
            CopilotRunLog(
                run_id=row["run_id"],
                session_id=row["session_id"],
                task_id=row["task_id"],
                mode=row["mode"],
                active_client=row["active_client"],
                model_name=row["model_name"],
                status=row["status"],
                error_category=row["error_category"],
                runtime_error=row["runtime_error"],
                tool_call_count=row["tool_call_count"],
                usage_input_tokens=row["usage_input_tokens"],
                usage_output_tokens=row["usage_output_tokens"],
                cost=row["cost"],
                latency_ms=row["latency_ms"],
                started_at=row["started_at"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                payload=_loads(row["payload"]),
            )
            for row in rows
        ]

    def get_copilot_run_log(self, run_id: str) -> Optional[CopilotRunLog]:
        rows = self.list_copilot_run_logs(limit=1)
        row = next((item for item in rows if item.run_id == run_id), None)
        if row is not None:
            return row
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM copilot_run_log WHERE run_id = ?", (run_id,)
            ).fetchone()
        if row is None:
            return None
        return CopilotRunLog(
            run_id=row["run_id"],
            session_id=row["session_id"],
            task_id=row["task_id"],
            mode=row["mode"],
            active_client=row["active_client"],
            model_name=row["model_name"],
            status=row["status"],
            error_category=row["error_category"],
            runtime_error=row["runtime_error"],
            tool_call_count=row["tool_call_count"],
            usage_input_tokens=row["usage_input_tokens"],
            usage_output_tokens=row["usage_output_tokens"],
            cost=row["cost"],
            latency_ms=row["latency_ms"],
            started_at=row["started_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            payload=_loads(row["payload"]),
        )

    def save_runtime_metric_snapshot(
        self, snapshot: RuntimeMetricSnapshot
    ) -> RuntimeMetricSnapshot:
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO runtime_metric_snapshot(snapshot_id, created_at, payload)
                VALUES (?, ?, ?)
                """,
                (snapshot.snapshot_id, snapshot.created_at, _json(snapshot.payload)),
            )
            self.conn.commit()
        return snapshot

    def list_runtime_metric_snapshots(
        self, *, limit: int = 50
    ) -> List[RuntimeMetricSnapshot]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM runtime_metric_snapshot ORDER BY created_at DESC, snapshot_id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            RuntimeMetricSnapshot(
                snapshot_id=row["snapshot_id"],
                created_at=row["created_at"],
                payload=_loads(row["payload"]),
            )
            for row in rows
        ]

    def list_tasks(self) -> List[AgentTask]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT payload FROM agent_task ORDER BY created_at DESC"
            ).fetchall()
        return [AgentTask(**_loads(row["payload"])) for row in rows]

    def get_task(self, task_id: str) -> Optional[AgentTask]:
        with self._lock:
            row = self.conn.execute(
                "SELECT payload FROM agent_task WHERE task_id = ?", (task_id,)
            ).fetchone()
        return AgentTask(**_loads(row["payload"])) if row else None

    def get_task_by_run_id(self, run_id: str) -> Optional[AgentTask]:
        with self._lock:
            row = self.conn.execute(
                "SELECT payload FROM agent_task WHERE json_extract(payload, '$.run_id') = ? ORDER BY created_at DESC LIMIT 1",
                (run_id,),
            ).fetchone()
        return AgentTask(**_loads(row["payload"])) if row else None

    def save_copilot_session(self, session: CopilotSession) -> CopilotSession:
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO copilot_session(
                  session_id, title, status, current_page, anchor_symbol, authority_level,
                  default_model, created_at, updated_at, last_message_at,
                  origin, task_id, run_status, has_user_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                  title=excluded.title,
                  status=excluded.status,
                  current_page=excluded.current_page,
                  anchor_symbol=excluded.anchor_symbol,
                  authority_level=excluded.authority_level,
                  default_model=excluded.default_model,
                  created_at=excluded.created_at,
                  updated_at=excluded.updated_at,
                  last_message_at=excluded.last_message_at,
                  origin=excluded.origin,
                  task_id=excluded.task_id,
                  run_status=excluded.run_status,
                  has_user_message=excluded.has_user_message
                """,
                (
                    session.session_id,
                    session.title,
                    session.status,
                    session.current_page,
                    session.anchor_symbol,
                    session.authority_level.value,
                    session.default_model,
                    session.created_at,
                    session.updated_at,
                    session.last_message_at,
                    session.origin,
                    session.task_id,
                    session.run_status,
                    1 if session.has_user_message else 0,
                ),
            )
            self.conn.commit()
        return session

    def list_copilot_sessions(self, limit: int | None = 50) -> List[CopilotSession]:
        # message_count 只数用户可见消息(user_message/final_answer),排除 system 行
        query = (
            "SELECT s.*, ("
            " SELECT COUNT(*) FROM copilot_message m"
            " WHERE m.session_id = s.session_id"
            " AND m.kind IN ('user_message', 'final_answer')"
            ") AS message_count"
            " FROM copilot_session s"
            " ORDER BY COALESCE(s.last_message_at, s.updated_at) DESC, s.created_at DESC"
        )
        params: list[Any] = []
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        with self._lock:
            rows = self.conn.execute(query, tuple(params)).fetchall()
        return [self._row_to_copilot_session(row) for row in rows]

    def set_session_run_status(self, session_id: str, run_status: str) -> None:
        """记录定时任务最近一次运行结果（列表状态点用）。"""
        with self._lock:
            self.conn.execute(
                "UPDATE copilot_session SET run_status = ? WHERE session_id = ?",
                (run_status, session_id),
            )
            self.conn.commit()

    def mark_session_user_message(self, session_id: str) -> None:
        """会话里出现用户消息 → 标记为"人参与过"，前端会把它移出任务区。"""
        with self._lock:
            self.conn.execute(
                "UPDATE copilot_session SET has_user_message = 1 WHERE session_id = ?",
                (session_id,),
            )
            self.conn.commit()

    def delete_copilot_session(self, session_id: str) -> None:
        with self._lock:
            self.conn.execute(
                "DELETE FROM copilot_message WHERE session_id = ?", (session_id,)
            )
            self.conn.execute(
                "DELETE FROM copilot_session WHERE session_id = ?", (session_id,)
            )
            self.conn.commit()

    def get_copilot_session(self, session_id: str) -> Optional[CopilotSession]:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM copilot_session WHERE session_id = ?", (session_id,)
            ).fetchone()
        return self._row_to_copilot_session(row) if row else None

    def save_copilot_message(self, message: CopilotMessage) -> CopilotMessage:
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO copilot_message(
                  message_id, session_id, role, kind, text, page, symbol,
                  run_id, task_id, client_message_id, created_at, payload
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(message_id) DO UPDATE SET
                  session_id=excluded.session_id,
                  role=excluded.role,
                  kind=excluded.kind,
                  text=excluded.text,
                  page=excluded.page,
                  symbol=excluded.symbol,
                  run_id=excluded.run_id,
                  task_id=excluded.task_id,
                  client_message_id=excluded.client_message_id,
                  created_at=excluded.created_at,
                  payload=excluded.payload
                """,
                (
                    message.message_id,
                    message.session_id,
                    message.role,
                    message.kind,
                    message.text,
                    message.page,
                    message.symbol,
                    message.run_id,
                    message.task_id,
                    message.client_message_id,
                    message.created_at,
                    _json(message.payload),
                ),
            )
            session = self.get_copilot_session(message.session_id)
            if session:
                updated = session.model_copy(
                    update={
                        "current_page": message.page or session.current_page,
                        "anchor_symbol": message.symbol or session.anchor_symbol,
                        "updated_at": message.created_at,
                        "last_message_at": message.created_at,
                    }
                )
                self.conn.execute(
                    """
                    UPDATE copilot_session
                    SET current_page = ?, anchor_symbol = ?, updated_at = ?, last_message_at = ?
                    WHERE session_id = ?
                    """,
                    (
                        updated.current_page,
                        updated.anchor_symbol,
                        updated.updated_at,
                        updated.last_message_at,
                        updated.session_id,
                    ),
                )
            self.conn.commit()
        return message

    def list_copilot_messages(
        self,
        *,
        session_id: str,
        run_id: str | None = None,
    ) -> List[CopilotMessage]:
        query = "SELECT * FROM copilot_message WHERE session_id = ?"
        params: list[Any] = [session_id]
        if run_id is not None:
            query += " AND run_id = ?"
            params.append(run_id)
        query += " ORDER BY created_at ASC, message_id ASC"
        with self._lock:
            rows = self.conn.execute(query, tuple(params)).fetchall()
        return [self._row_to_copilot_message(row) for row in rows]

    def list_copilot_messages_page(
        self,
        *,
        session_id: str,
        limit_turns: int,
        before_message_id: str | None = None,
    ) -> tuple[List[CopilotMessage], bool, str | None]:
        """Return an ascending message window covering the latest ``limit_turns`` user turns.

        ``before_message_id`` is the oldest user ``message_id`` from the previously
        loaded page; the next page loads turns strictly older than that cursor.
        Returns ``(items, has_more, next_before)``.
        """
        limit_turns = max(1, min(int(limit_turns), 200))
        all_messages = self.list_copilot_messages(session_id=session_id)
        if not all_messages:
            return [], False, None

        def _is_user_turn(msg: CopilotMessage) -> bool:
            return msg.role == "user" or msg.kind == "user_message"

        def _key(msg: CopilotMessage) -> tuple[str, str]:
            return (msg.created_at or "", msg.message_id)

        user_turns = [m for m in all_messages if _is_user_turn(m)]
        if not user_turns:
            if before_message_id:
                return [], False, None
            tail = all_messages[-limit_turns:]
            has_more = len(all_messages) > len(tail)
            next_before = tail[0].message_id if has_more and tail else None
            return tail, has_more, next_before

        if before_message_id:
            before_idx = next(
                (i for i, m in enumerate(user_turns) if m.message_id == before_message_id),
                None,
            )
            if before_idx is None:
                return [], False, None
            eligible = user_turns[:before_idx]
            end_exclusive = user_turns[before_idx]
        else:
            eligible = user_turns
            end_exclusive = None

        if not eligible:
            return [], False, None

        included = eligible[-limit_turns:]
        start_key = _key(included[0])
        end_key = _key(end_exclusive) if end_exclusive is not None else None
        run_ids = {m.run_id for m in included if m.run_id}

        items: list[CopilotMessage] = []
        seen: set[str] = set()
        for msg in all_messages:
            key = _key(msg)
            if end_key is not None and key >= end_key:
                continue
            in_window = key >= start_key
            in_run = bool(msg.run_id and msg.run_id in run_ids)
            if not (in_window or in_run):
                continue
            if msg.message_id in seen:
                continue
            seen.add(msg.message_id)
            items.append(msg)

        items.sort(key=_key)
        has_more = len(eligible) > len(included)
        next_before = included[0].message_id if has_more else None
        return items, has_more, next_before

    def get_copilot_user_message_by_run_id(
        self, run_id: str
    ) -> Optional[CopilotMessage]:
        with self._lock:
            row = self.conn.execute(
                """
                SELECT * FROM copilot_message
                WHERE run_id = ? AND role = 'user'
                ORDER BY created_at ASC, message_id ASC
                LIMIT 1
                """,
                (run_id,),
            ).fetchone()
        return self._row_to_copilot_message(row) if row else None

    def list_copilot_run_messages(self, run_id: str) -> List[CopilotMessage]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM copilot_message WHERE run_id = ? ORDER BY created_at ASC, message_id ASC",
                (run_id,),
            ).fetchall()
        return [self._row_to_copilot_message(row) for row in rows]

    def _row_to_copilot_session(self, row: sqlite3.Row) -> CopilotSession:
        return CopilotSession(
            session_id=row["session_id"],
            title=row["title"],
            status=row["status"],
            current_page=row["current_page"],
            anchor_symbol=row["anchor_symbol"],
            authority_level=AuthorityLevel(row["authority_level"]),
            default_model=row["default_model"] if "default_model" in row.keys() else None,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            last_message_at=row["last_message_at"],
            message_count=(row["message_count"] if "message_count" in row.keys() else 0),
            origin=(row["origin"] if "origin" in row.keys() and row["origin"] else "user"),
            task_id=(row["task_id"] if "task_id" in row.keys() else None),
            run_status=(row["run_status"] if "run_status" in row.keys() else None),
            has_user_message=bool(row["has_user_message"]) if "has_user_message" in row.keys() else False,
        )

    def _row_to_copilot_message(self, row: sqlite3.Row) -> CopilotMessage:
        return CopilotMessage(
            message_id=row["message_id"],
            session_id=row["session_id"],
            role=row["role"],
            kind=row["kind"],
            text=row["text"],
            page=row["page"],
            symbol=row["symbol"],
            run_id=row["run_id"],
            task_id=row["task_id"],
            client_message_id=row["client_message_id"],
            created_at=row["created_at"],
            payload=_loads(row["payload"]),
        )
