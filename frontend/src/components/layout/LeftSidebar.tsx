import { useEffect, useMemo, useState } from "react";
import { useCopilotChat } from "@/hooks/useCopilotChat";
import type { CopilotSession } from "@/api/client";
import { ResizeHandle } from "@/components/ui/ResizeHandle";
import { displaySessionTitle } from "@/lib/sessionTitle";
import { formatConnectionLabel, isRemoteMode, loadConnection } from "@/lib/connection";
import { useAppActions } from "@/hooks/useAppActions";

/** 三栏布局左栏：品牌 + 会话列表 + 底部工作区/设置（Cursor 式沉底）。 */

/** 会话活跃时间:与后端排序键一致(last_message_at ?? created_at),
 * 分组与显示若用 created_at 会和排序两把尺子,产出重复组头 */
function activityTime(s: CopilotSession): string {
  return s.last_message_at ?? s.created_at;
}

function groupLabel(dateStr: string): "今天" | "本周" | "更早" {
  const d = new Date(dateStr);
  const now = new Date();
  if (d.toDateString() === now.toDateString()) return "今天";
  if (now.getTime() - d.getTime() < 7 * 86400000) return "本周";
  return "更早";
}

function sessTime(s: CopilotSession): string {
  const d = new Date(activityTime(s));
  const now = new Date();
  return d.toDateString() === now.toDateString()
    ? `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`
    : `${String(d.getMonth() + 1).padStart(2, "0")}/${String(d.getDate()).padStart(2, "0")}`;
}

/** 任务会话标题形如「盘前报告 11-18」：去掉尾部日期，得到任务名 */
function taskName(title: string): string {
  return title.replace(/\s+\d{4}-\d{2}-\d{2}$/, "").replace(/\s+\d{1,2}-\d{1,2}$/, "").trim() || title;
}

function statusClass(runStatus?: string | null): string {
  if (runStatus === "completed") return "ok";
  if (runStatus === "failed") return "warn";
  if (runStatus === "running") return "busy";
  return "idle";
}

function dayLabel(s: CopilotSession): string {
  const d = new Date(activityTime(s));
  return `${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function LeftSidebar({
  onOpenSettings,
  onOpenWorkspace,
  variant = "desktop",
  onSessionPicked,
  onToggleCollapse,
}: {
  onOpenSettings: () => void;
  onOpenWorkspace: () => void;
  variant?: "desktop" | "drawer";
  onSessionPicked?: () => void;
  /** 桌面态：收起会话栏（左栏现在占满高度，折叠钮放在自身的 brand 行里） */
  onToggleCollapse?: () => void;
}) {
  const {
    sessions, currentSession, sessionActivity,
    switchSession, handleNewSession, handleRenameSession, handleDeleteSession,
  } = useCopilotChat();
  const { switchBackend } = useAppActions();
  const connLabel = formatConnectionLabel(loadConnection() ?? { mode: "local" });
  const remote = isRemoteMode();

  const [workspaceName, setWorkspaceName] = useState("工作区");
  useEffect(() => {
    let alive = true;
    const refresh = () => {
      import("@/api/client").then(({ apiGet }) =>
        apiGet<{ name: string }>("/api/workspace")
          .then((w) => { if (alive && w.name) setWorkspaceName(w.name); })
          .catch(() => { /* ignore */ }),
      );
    };
    refresh();
    window.addEventListener("workspace-changed", refresh);
    return () => { alive = false; window.removeEventListener("workspace-changed", refresh); };
  }, []);

  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [tab, setTab] = useState<"chat" | "tasks">("chat");
  const [openTask, setOpenTask] = useState<string | null>(null);

  // 定时任务产出 vs 人开的对话：任务会话被追问过(has_user_message)就算"对话"
  const chatSessions = useMemo(
    () => sessions.filter((s) => s.origin !== "task" || s.has_user_message),
    [sessions],
  );
  const taskGroups = useMemo(() => {
    const map = new Map<string, CopilotSession[]>();
    for (const s of sessions) {
      if (s.origin !== "task" || s.has_user_message) continue;
      const key = s.task_id || "unknown";
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(s);
    }
    return [...map.entries()]
      .map(([taskId, items]) => {
        const sorted = [...items].sort((a, b) => activityTime(b).localeCompare(activityTime(a)));
        return { taskId, name: taskName(sorted[0]?.title ?? ""), latest: sorted[0], history: sorted };
      })
      .sort((a, b) => activityTime(b.latest).localeCompare(activityTime(a.latest)));
  }, [sessions]);
  const taskAlert = taskGroups.some((g) => g.latest.run_status === "failed");

  const groups = useMemo(() => {
    const q = query.trim().toLowerCase();
    const source = q ? sessions : chatSessions;
    const filtered = q ? source.filter((s) => s.title.toLowerCase().includes(q)) : source;
    const out: { label: string; items: CopilotSession[] }[] = [];
    for (const s of filtered) {
      const label = groupLabel(activityTime(s));
      const g = out[out.length - 1];
      if (g && g.label === label) g.items.push(s);
      else out.push({ label, items: [s] });
    }
    return out;
  }, [sessions, chatSessions, query]);

  return (
    <aside className={`left-sidebar${variant === "drawer" ? " m-drawer-panel" : ""}`}>
      {variant === "desktop" ? (
        <ResizeHandle cssVar="--left-sidebar-w" storageKey="left-sidebar-w" min={200} max={480} edge="right" />
      ) : null}
      <div className="left-topbar" data-tauri-drag-region="deep">
        {onToggleCollapse && variant === "desktop" ? (
          <button
            type="button"
            className="brand-fold"
            title="收起会话栏"
            onClick={onToggleCollapse}
            data-tauri-drag-region="false"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
              <rect x="3" y="4" width="18" height="16" rx="2" /><line x1="9" y1="4" x2="9" y2="20" />
            </svg>
          </button>
        ) : null}
      </div>

      <div className="brand" data-tauri-drag-region="deep">
        <div className="brand-logo" aria-hidden>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <path d="M4 19V5M9 19v-6M14 19V9M19 19v-9" />
          </svg>
        </div>
        <div>
          <div className="brand-name">Stock Agent</div>
          <button type="button" className="brand-sub" title="切换后端" onClick={switchBackend} data-tauri-drag-region="false">
            {connLabel}
          </button>
        </div>
      </div>

      <div className="left-actions">
        <button className="new-chat" onClick={() => { void handleNewSession(); onSessionPicked?.(); }}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4"><path d="M12 5v14M5 12h14"/></svg>
          新建对话
        </button>
        <button
          className={`side-icon-btn${searchOpen ? " on" : ""}`}
          title="搜索会话"
          onClick={() => { setSearchOpen((v) => !v); setQuery(""); }}
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/></svg>
        </button>
      </div>
      {searchOpen && (
        <div className="sess-search">
          <input
            autoFocus
            placeholder="搜索会话标题…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Escape") { setSearchOpen(false); setQuery(""); } }}
          />
        </div>
      )}

      <div className="sess-tabs">
        <button
          type="button"
          className={`sess-tab${tab === "chat" ? " on" : ""}`}
          onClick={() => setTab("chat")}
        >
          对话 <span className="sess-tab-n">{chatSessions.length}</span>
        </button>
        <button
          type="button"
          className={`sess-tab${tab === "tasks" ? " on" : ""}${taskAlert ? " alert" : ""}`}
          onClick={() => setTab("tasks")}
        >
          自动任务 <span className="sess-tab-n">{taskGroups.length}</span>
          {taskAlert ? <span className="sess-tab-dot" aria-hidden /> : null}
        </button>
      </div>

      {tab === "tasks" && !query ? (
        <nav className="sessions">
          {taskGroups.length === 0 ? (
            <div className="sess-empty">
              <div>还没有定时任务产出</div>
              <div className="sess-empty-hint">在「任务」页创建后，报告会出现在这里</div>
            </div>
          ) : (
            taskGroups.map((g) => (
              <div key={g.taskId}>
                <div
                  className={`task-row${openTask === g.taskId ? " open" : ""}`}
                  onClick={() => setOpenTask(openTask === g.taskId ? null : g.taskId)}
                >
                  <span className="task-time">{sessTime(g.latest)}</span>
                  <span className="task-name">{g.name}</span>
                  <span className={`task-dot ${statusClass(g.latest.run_status)}`} />
                  <span className="task-chev">▸</span>
                </div>
                {openTask === g.taskId ? (
                  <div className="task-hist">
                    {g.history.slice(0, 12).map((h) => (
                      <div
                        key={h.session_id}
                        className="task-hist-line"
                        onClick={() => { switchSession(h.session_id); onSessionPicked?.(); }}
                      >
                        <span className="d">{dayLabel(h)}</span>
                        <span className={h.run_status === "failed" ? "warnx" : ""}>
                          {h.run_status === "failed" ? "失败" : h.run_status === "skipped" ? "已跳过" : "已生成"}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            ))
          )}
        </nav>
      ) : (
      <nav className="sessions">
        {groups.length === 0 && (
          <div className="sess-empty">
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
            </svg>
            <div>{query ? "没有匹配的会话" : "暂无对话"}</div>
            {!query && <div className="sess-empty-hint">点上方「新建对话」开始</div>}
          </div>
        )}
        {groups.map((g) => (
          <div key={g.label + g.items[0]?.session_id}>
            <div className="sess-group">{g.label}</div>
            {g.items.map((s) => {
              const activity = sessionActivity[s.session_id];
              const meta = activity?.summary
                ?? ((s.message_count ?? 0) > 0 ? `${s.message_count} 条消息` : "未开始");
              const liveKind = activity?.kind;
              return (
              <div key={s.session_id}>
                {renamingId === s.session_id ? (
                  <div className="session-rename">
                    <input
                      className="session-rename-input"
                      value={renameValue}
                      onChange={(e) => setRenameValue(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") { handleRenameSession(s.session_id, renameValue); setRenamingId(null); }
                        if (e.key === "Escape") setRenamingId(null);
                      }}
                      onBlur={() => { handleRenameSession(s.session_id, renameValue); setRenamingId(null); }}
                      autoFocus
                    />
                  </div>
                ) : (
                  <div
                    className={[
                      "sess",
                      s.session_id === currentSession?.session_id ? "active" : "",
                      liveKind ? `live live-${liveKind}` : "",
                    ].filter(Boolean).join(" ")}
                    onClick={() => { switchSession(s.session_id); onSessionPicked?.(); }}
                  >
                    {/* 标题行右侧挂 mono 时间（TeamClaw 卡片解剖）,hover 时让位给操作按钮 */}
                    <div className="sess-head">
                      <div className="sess-title">{displaySessionTitle(s.title)}</div>
                      <span className="sess-time">{sessTime(s)}</span>
                    </div>
                    <div className="sess-meta">
                      {liveKind && (
                        <span
                          className={`sess-live-dot${liveKind === "clarification" ? " wait" : ""}${liveKind === "error" ? " err" : ""}`}
                          aria-hidden
                        />
                      )}
                      <span className="sess-meta-text">{meta}</span>
                    </div>
                    <div className="sess-actions">
                      <button
                        className="session-action-btn" title="重命名"
                        onClick={(e) => { e.stopPropagation(); setRenamingId(s.session_id); setRenameValue(s.title); }}
                      >✎</button>
                      <button
                        className="session-action-btn danger" title="删除"
                        onClick={(e) => { e.stopPropagation(); setDeletingId(s.session_id); }}
                      >✕</button>
                    </div>
                  </div>
                )}
                {deletingId === s.session_id && (
                  <div className="session-delete-modal">
                    <div className="session-delete-content">
                      <div className="session-delete-icon">⚠️</div>
                      <div className="session-delete-title">删除会话</div>
                      <div className="session-delete-desc">
                        确定要删除会话「{s.title}」吗？此操作将删除该会话下的所有消息，且不可恢复。
                      </div>
                      <div className="session-delete-actions">
                        <button className="session-delete-cancel" onClick={() => setDeletingId(null)}>取消</button>
                        <button className="session-delete-confirm" onClick={() => { handleDeleteSession(s.session_id); setDeletingId(null); }}>确认删除</button>
                      </div>
                    </div>
                  </div>
                )}
              </div>
              );
            })}
          </div>
        ))}
      </nav>
      )}

      <div className="left-foot">
        <button
          className="left-foot-user"
          onClick={onOpenWorkspace}
          title={remote ? `远端工作区：${workspaceName}` : `工作区：${workspaceName}`}
          type="button"
        >
          <span className="left-foot-avatar" aria-hidden>{workspaceName.charAt(0).toUpperCase()}</span>
          <span className="left-foot-name">{workspaceName}</span>
        </button>
        <button className="left-foot-icon" onClick={onOpenSettings} title="系统设置" type="button">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <circle cx="12" cy="12" r="3"/>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l-.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
          </svg>
        </button>
      </div>
    </aside>
  );
}
