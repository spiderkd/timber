"use server";

import { headers } from "next/headers";
import { backendSessionToken } from "@/lib/auth-session";
import { auth } from "@/lib/auth";
import { authError } from "@/lib/auth-errors";
import * as api from "@/app/openapi-client/sdk.gen";
import type { EntryCreate, EntryUpdate, AttachmentCreate } from "@/app/openapi-client/types.gen";

async function options() {
  const token = await backendSessionToken();
  if (!token) throw new Error("Please sign in again.");
  return { baseURL: process.env.API_BASE_URL || "http://localhost:8000", headers: { Authorization: `Bearer ${token}` }, throwOnError: true as const };
}

async function run<T>(request: () => Promise<{ data: T }>) {
  try {
    return { ok: true as const, data: (await request()).data };
  } catch (error) {
    const failure = error as { response?: { status?: number; data?: { detail?: unknown } }; message?: string };
    const status = failure.response?.status;
    const detail = failure.response?.data?.detail;
    return { ok: false as const, status, message: status === 409 ? "This entry changed in another session. Download your draft, then reload the saved version." : status === 401 ? "Your session expired. Download your draft, then sign in again." : typeof detail === "string" ? detail : status === 422 ? "Check the title, links, and attachment fields." : "Could not reach the notebook. Your edits remain in this tab; retry or download your draft." };
  }
}

export async function loadWorlds() { return run(async () => api.listWorlds(await options())); }
export async function addWorld(name: string) { return run(async () => api.createWorld({ ...await options(), body: { name } })); }
export async function loadEntries(world: string) { return run(async () => api.listEntries({ ...await options(), path: { world_id: world } })); }
export async function addEntry(world: string, body: EntryCreate) { return run(async () => api.createEntry({ ...await options(), path: { world_id: world }, body })); }
export async function saveEntry(id: string, body: EntryUpdate) { return run(async () => api.updateEntry({ ...await options(), path: { entry_id: id }, body })); }
export async function loadContext(id: string) {
  return run(async () => {
    const config = await options();
    const [links, back, revisions, attachments] = await Promise.all([
      api.listLinks({ ...config, path: { entry_id: id } }), api.backlinks({ ...config, path: { entry_id: id } }),
      api.listRevisions({ ...config, path: { entry_id: id } }), api.listAttachments({ ...config, path: { entry_id: id } }),
    ]);
    return { data: { links: links.data, backlinks: back.data, revisions: revisions.data, attachments: attachments.data } };
  });
}
export async function restoreEntry(id: string, number: number, expected_revision: number) { return run(async () => api.restoreRevision({ ...await options(), path: { entry_id: id, number }, body: { expected_revision } })); }
export async function loadGoal() { return run(async () => api.getWritingGoal(await options())); }
export async function updateGoal(daily_goal: number) { return run(async () => api.setWritingGoal({ ...await options(), body: { daily_goal } })); }
export async function loadAccount() { return run(async () => api.currentUser(await options())); }
export async function updateAccountEmail(email: string) {
  try { await auth.api.changeEmail({ body: { newEmail: email.trim().toLowerCase(), callbackURL: "/dashboard" }, headers: await headers() }); return { ok: true as const, data: { email } }; }
  catch (error) { return { ok: false as const, message: authError(error, "Could not request this email change. Try again, or sign in again if your session expired.") }; }
}
export async function loadActivity(world: string, offset_minutes: number) { return run(async () => api.writingActivity({ ...await options(), path: { world_id: world }, query: { offset_minutes } })); }
export async function downloadWorld(world: string) { return run(async () => api.exportWorld({ ...await options(), path: { world_id: world } })); }
export async function attachImage(id: string, body: AttachmentCreate) { return run(async () => api.createAttachment({ ...await options(), path: { entry_id: id }, body })); }
export async function deleteImage(id: string, attachment: string) { return run(async () => api.removeAttachment({ ...await options(), path: { entry_id: id, attachment_id: attachment } })); }

export async function loadExplore(world: string) { return run(async () => api.exploreWorld({ ...await options(), path: { world_id: world } })); }
export async function loadMirror(world: string) { return run(async () => api.patternMirror({ ...await options(), path: { world_id: world } })); }
export async function retrievePassages(world: string, q: string) { return run(async () => api.retrieve({ ...await options(), path: { world_id: world }, query: { q } })); }
export async function answerNotebook(world: string, question: string) { return run(async () => api.answerNotebook({ ...await options(), path: { world_id: world }, body: { question } })); }
export async function loadProviders() { return run(async () => api.providerReadiness(await options())); }
export async function createRelationship(world: string, source_entry_id: string, target_entry_id: string, relationship_type: string) { return run(async () => api.addRelationship({ ...await options(), path: { world_id: world }, body: { source_entry_id, target_entry_id, relationship_type } })); }
export async function removeRelationship(world: string, relationship_id: string) { return run(async () => api.deleteRelationship({ ...await options(), path: { world_id: world, relationship_id } })); }
export async function createEvent(world: string, title: string, fictional_date: string, sort_order: number, description: string) { return run(async () => api.addEvent({ ...await options(), path: { world_id: world }, body: { title, fictional_date, sort_order, description } })); }
export async function removeEvent(world: string, event_id: string) { return run(async () => api.deleteEvent({ ...await options(), path: { world_id: world, event_id } })); }
export async function updateEvent(world: string, event_id: string, body: { title: string; fictional_date: string | null; sort_order: number; description: string | null; entry_id?: string | null }) { return run(async () => api.updateEvent({ ...await options(), path: { world_id: world, event_id }, body })); }
export async function analyzeEntry(entry_id: string) { return run(async () => api.analyzeEntry({ ...await options(), path: { entry_id } })); }
export async function reembedWorld(world: string) { return run(async () => api.reembedWorld({ ...await options(), path: { world_id: world } })); }
export async function loadWorkflows(world: string) { return run(async () => api.listWorkflows({ ...await options(), path: { world_id: world } })); }
export async function controlWorkflow(run_id: string, action: "retry" | "cancel") { return run(async () => api.controlWorkflow({ ...await options(), path: { run_id, action } })); }
export async function loadSuggestions(entry_id: string) { return run(async () => api.listSuggestions({ ...await options(), path: { entry_id } })); }
export async function acceptSuggestion(suggestion_id: string) { return run(async () => api.acceptSuggestion({ ...await options(), path: { suggestion_id } })); }
export async function loadResearch(world: string) { return run(async () => api.listResearch({ ...await options(), path: { world_id: world } })); }
export async function createResearch(world: string, entry_id: string | undefined, selected_passage: string, question: string, mode: "quick" | "deep" = "quick") { return run(async () => api.draftResearch({ ...await options(), path: { world_id: world }, body: { entry_id, selected_passage, question, mode } })); }
export async function approveResearch(brief_id: string, question: string) { return run(async () => api.approveResearch({ ...await options(), path: { brief_id }, body: { question, approved: true } })); }

export async function chatWorld(world: string, question: string, history: { role: "user" | "assistant"; content: string }[]) { return run(async () => api.chatWorld({ ...await options(), path: { world_id: world }, body: { question, history } })); }
export async function loadChatStatus(world: string) { return run(async () => api.worldChatStatus({ ...await options(), path: { world_id: world } })); }
export async function embedEntry(entry_id: string) { return run(async () => api.embedEntry({ ...await options(), path: { entry_id } })); }
