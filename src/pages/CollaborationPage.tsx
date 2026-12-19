import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  CheckCircle2,
  CheckSquare,
  ListTodo,
  MessageSquare,
  Plus,
  Send,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

type CollabTab = "messages" | "tasks" | "approvals" | "notifications" | "activity";

function statusVariant(status: string): "success" | "warning" | "critical" | "default" {
  if (["completed", "approved"].includes(status)) return "success";
  if (["in_progress", "assigned", "pending", "under_review"].includes(status)) return "warning";
  if (["blocked", "rejected", "cancelled", "returned"].includes(status)) return "critical";
  return "default";
}

export function CollaborationPage({ initialTab = "messages" }: { initialTab?: CollabTab }) {
  const { session, activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const token = session?.access_token ?? "";
  const orgId = activeOrganization?.organization_id;

  const [tab, setTab] = useState<CollabTab>(initialTab);
  const [selectedConvId, setSelectedConvId] = useState<string | null>(null);
  const [draftMsg, setDraftMsg] = useState("");
  const [newConvTitle, setNewConvTitle] = useState("");
  const [newTaskTitle, setNewTaskTitle] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);

  const convsQ = useQuery({
    queryKey: ["collab-convs", orgId],
    queryFn: () => apiClient.listConversations(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const msgsQ = useQuery({
    queryKey: ["collab-msgs", selectedConvId, orgId],
    queryFn: () => apiClient.listMessages(token, selectedConvId!, orgId),
    enabled: Boolean(token && orgId && selectedConvId),
  });
  const tasksQ = useQuery({
    queryKey: ["collab-tasks", orgId],
    queryFn: () => apiClient.listTasks(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const approvalsQ = useQuery({
    queryKey: ["collab-approvals", orgId],
    queryFn: () => apiClient.listApprovals(token, orgId),
    enabled: Boolean(token && orgId),
  });
  const notifsQ = useQuery({
    queryKey: ["collab-notifs"],
    queryFn: () => apiClient.listNotifications(token),
    enabled: Boolean(token),
  });
  const activityQ = useQuery({
    queryKey: ["collab-activity", orgId],
    queryFn: () => apiClient.listActivity(token, orgId),
    enabled: Boolean(token && orgId),
  });

  const refresh = () => {
    for (const k of ["collab-convs", "collab-msgs", "collab-tasks", "collab-approvals", "collab-notifs", "collab-activity"]) {
      void queryClient.invalidateQueries({ queryKey: [k] });
    }
  };

  const createConvMut = useMutation({
    mutationFn: () => apiClient.createConversation(token, { title: newConvTitle.trim(), conversation_type: "transaction" }, orgId),
    onSuccess: (c) => { setSelectedConvId(c.id); setNewConvTitle(""); setFeedback({ type: "ok", msg: `Started "${c.title}".` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const sendMsgMut = useMutation({
    mutationFn: () => apiClient.sendMessage(token, selectedConvId!, draftMsg.trim(), orgId),
    onSuccess: () => { setDraftMsg(""); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const createTaskMut = useMutation({
    mutationFn: () => apiClient.createTask(token, { title: newTaskTitle.trim() }, orgId),
    onSuccess: (t) => { setNewTaskTitle(""); setFeedback({ type: "ok", msg: `Created ${t.task_reference}.` }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const completeTaskMut = useMutation({
    mutationFn: (id: string) => apiClient.updateTask(token, id, { status: "completed" }, orgId),
    onSuccess: () => { setFeedback({ type: "ok", msg: "Task marked completed." }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const approveMut = useMutation({
    mutationFn: (id: string) => apiClient.approveRequest(token, id, "Approved", orgId),
    onSuccess: () => { setFeedback({ type: "ok", msg: "Approval recorded." }); refresh(); },
    onError: (e: Error) => setFeedback({ type: "err", msg: e.message }),
  });

  const markAllReadMut = useMutation({
    mutationFn: () => apiClient.markAllNotificationsRead(token),
    onSuccess: () => { refresh(); },
  });

  const unread = (notifsQ.data ?? []).filter((n) => !n.is_read).length;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Collaboration, Tasks &amp; Approvals</h1>
        <p className="text-sm text-slate-500">
          Organization-aware B2B messaging, task tracking, separation-of-duties approval inbox, notifications, and unified activity timeline.
        </p>
      </div>

      {feedback && (
        <div
          className={`flex items-center justify-between rounded-xl border px-4 py-3 text-sm ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-red-200 bg-red-50 text-red-700"
          }`}
        >
          <span>{feedback.msg}</span>
          <button type="button" onClick={() => setFeedback(null)}><X className="h-4 w-4" /></button>
        </div>
      )}

      <div className="flex w-fit flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-1">
        {[
          { id: "messages", label: `Messages (${(convsQ.data ?? []).length})`, icon: MessageSquare },
          { id: "tasks", label: `Tasks (${(tasksQ.data ?? []).length})`, icon: ListTodo },
          { id: "approvals", label: `Approvals (${(approvalsQ.data ?? []).length})`, icon: CheckSquare },
          { id: "notifications", label: `Notifications (${unread})`, icon: Bell },
          { id: "activity", label: "Activity", icon: Activity },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id as CollabTab)}
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                tab === t.id ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-4 w-4" /> {t.label}
            </button>
          );
        })}
      </div>

      {tab === "messages" && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="border-slate-200">
            <CardContent className="space-y-3 p-4">
              <div className="flex gap-2">
                <input
                  value={newConvTitle}
                  onChange={(e) => setNewConvTitle(e.target.value)}
                  placeholder="New conversation title..."
                  className="flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-sm"
                />
                <Button size="sm" disabled={newConvTitle.trim().length < 2} onClick={() => createConvMut.mutate()}>
                  <Plus className="h-4 w-4" />
                </Button>
              </div>
              <div className="space-y-1.5">
                {(convsQ.data ?? []).length === 0 ? (
                  <p className="py-6 text-center text-xs text-slate-400">No conversations yet.</p>
                ) : (
                  (convsQ.data ?? []).map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => setSelectedConvId(c.id)}
                      className={`w-full rounded-lg border p-3 text-left text-sm transition-colors ${
                        selectedConvId === c.id ? "border-navy-900 bg-navy-900 text-white" : "border-slate-100 hover:bg-slate-50"
                      }`}
                    >
                      <div className="font-semibold">{c.title}</div>
                      <div className={`text-[11px] capitalize ${selectedConvId === c.id ? "text-slate-300" : "text-slate-400"}`}>
                        {c.conversation_type}
                      </div>
                    </button>
                  ))
                )}
              </div>
            </CardContent>
          </Card>

          <Card className="border-slate-200 lg:col-span-2">
            <CardContent className="flex h-[420px] flex-col p-4">
              {!selectedConvId ? (
                <div className="m-auto text-sm text-slate-400">Select or start a conversation to message.</div>
              ) : (
                <>
                  <div className="flex-1 space-y-2 overflow-y-auto pr-1">
                    {(msgsQ.data ?? []).map((m) => (
                      <div key={m.id} className="rounded-xl bg-[#F7F8FA] p-3 text-sm text-navy-900">
                        <div>{m.body}</div>
                        <div className="mt-1 text-[10px] text-slate-400">
                          {m.is_edited ? "Edited · " : ""}
                          {m.created_at ? new Date(m.created_at).toLocaleString() : ""}
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="mt-3 flex gap-2 border-t border-slate-100 pt-3">
                    <input
                      value={draftMsg}
                      onChange={(e) => setDraftMsg(e.target.value)}
                      onKeyDown={(e) => { if (e.key === "Enter" && draftMsg.trim()) sendMsgMut.mutate(); }}
                      placeholder="Write a message..."
                      className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm"
                    />
                    <Button disabled={!draftMsg.trim()} onClick={() => sendMsgMut.mutate()}>
                      <Send className="h-4 w-4" />
                    </Button>
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "tasks" && (
        <div className="space-y-3">
          <div className="flex gap-2">
            <input
              value={newTaskTitle}
              onChange={(e) => setNewTaskTitle(e.target.value)}
              placeholder="New task title..."
              className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm"
            />
            <Button disabled={newTaskTitle.trim().length < 2} onClick={() => createTaskMut.mutate()}>
              <Plus className="h-4 w-4" /> Add Task
            </Button>
          </div>
          {(tasksQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No tasks created yet.</CardContent></Card>
          ) : (
            (tasksQ.data ?? []).map((t) => (
              <Card key={t.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-navy-900">{t.task_reference}</span>
                      <span className="text-sm font-medium text-navy-900">{t.title}</span>
                      <Badge variant={statusVariant(t.status)} className="capitalize">{t.status.replace(/_/g, " ")}</Badge>
                      {t.is_overdue && <Badge variant="critical">Overdue</Badge>}
                    </div>
                  </div>
                  {t.status !== "completed" && (
                    <Button size="sm" variant="outline" onClick={() => completeTaskMut.mutate(t.id)}>
                      <CheckCircle2 className="h-3.5 w-3.5" /> Complete
                    </Button>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "approvals" && (
        <div className="space-y-3">
          {(approvalsQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No approval requests in inbox.</CardContent></Card>
          ) : (
            (approvalsQ.data ?? []).map((a) => (
              <Card key={a.id} className="border-slate-200">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-navy-900">{a.approval_reference}</span>
                      <span className="text-sm font-semibold text-navy-900">{a.title}</span>
                      <Badge variant={statusVariant(a.status)} className="capitalize">{a.status}</Badge>
                    </div>
                    <p className="text-xs text-slate-500">Step {a.current_step}/{a.total_steps} · Requires {a.required_role}</p>
                  </div>
                  {a.status === "pending" && (
                    <Button size="sm" onClick={() => approveMut.mutate(a.id)}>Approve</Button>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "notifications" && (
        <div className="space-y-3">
          <div className="flex justify-end">
            <Button size="sm" variant="outline" onClick={() => markAllReadMut.mutate()}>Mark All Read</Button>
          </div>
          {(notifsQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No notifications yet.</CardContent></Card>
          ) : (
            (notifsQ.data ?? []).map((n) => (
              <Card key={n.id} className={`border-slate-200 ${n.is_read ? "opacity-70" : ""}`}>
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-navy-900">{n.title}</span>
                    {!n.is_read && <Badge variant="success">New</Badge>}
                  </div>
                  <p className="mt-0.5 text-xs text-slate-600">{n.message}</p>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "activity" && (
        <div className="space-y-2">
          {(activityQ.data ?? []).length === 0 ? (
            <Card><CardContent className="p-8 text-center text-sm text-slate-500">No activity recorded yet.</CardContent></Card>
          ) : (
            (activityQ.data ?? []).map((ev) => (
              <div key={ev.id} className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-3.5 text-xs">
                <div>
                  <span className="font-mono font-semibold text-navy-900">{ev.event_type}</span>
                  <span className="ml-2 text-slate-600">{ev.description}</span>
                </div>
                <span className="text-slate-400">{ev.created_at ? new Date(ev.created_at).toLocaleString() : ""}</span>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
