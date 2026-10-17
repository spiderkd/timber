import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import { WorldChat } from "@/app/dashboard/world-chat";
import { EntryEmbedding } from "@/app/dashboard/entry-embedding";
import type { EntryRead } from "@/app/openapi-client/types.gen";
import * as api from "@/app/dashboard/notebook-actions";

jest.mock("@/app/dashboard/notebook-actions", () => ({ loadChatStatus: jest.fn(), chatWorld: jest.fn(), loadWorkflows: jest.fn(), embedEntry: jest.fn() }));
const entry = { id: "entry-1", world_id: "world-1", title: "The lighthouse", status: "canon", revision_number: 1, is_archived: false } as EntryRead;
const status = { canon_entries: 1, embedded_entries: 1, ready_entry_ids: [entry.id], embeddings_configured: true, generation_configured: true };
const answer = { message: "Generated from canon", semantic_search: true, passages: [{ entry_id: entry.id, title: entry.title, revision_number: 1, passage: "The lighthouse watches the fog.", start: 0, end: 31 }], report: { claims: [{ heading: "The lighthouse", text: "It watches the fog.", evidence: [{ source: 1, quote: "lighthouse" }] }], uncertainty: "", writing_exercise: "" } };

beforeEach(() => {
  jest.clearAllMocks();
  HTMLElement.prototype.scrollIntoView = jest.fn();
  (api.loadChatStatus as jest.Mock).mockResolvedValue({ ok: true, data: status });
  (api.loadWorkflows as jest.Mock).mockResolvedValue({ ok: true, data: [] });
  (api.chatWorld as jest.Mock).mockResolvedValue({ ok: true, data: answer });
});

test("chat cites canon, carries follow-up context, opens sources and clears conversation", async () => {
  const navigate = jest.fn();
  render(<WorldChat worldId="world-1" worldName="Harbour" entries={[entry]} active navigate={navigate} />);
  await screen.findByText("1 of 1 canon entries ready");
  const input = screen.getByRole("textbox", { name: "Ask your world" });
  fireEvent.change(input, { target: { value: "What is the lighthouse?" } });
  fireEvent.click(screen.getByRole("button", { name: "Send message" }));
  await screen.findByText("It watches the fog.");
  expect(api.chatWorld).toHaveBeenNthCalledWith(1, "world-1", "What is the lighthouse?", []);
  fireEvent.change(input, { target: { value: "And the fog?" } });
  fireEvent.keyDown(input, { key: "Enter" });
  await waitFor(() => expect(api.chatWorld).toHaveBeenCalledTimes(2));
  expect((api.chatWorld as jest.Mock).mock.calls[1][2]).toEqual([{ role: "user", content: "What is the lighthouse?" }, { role: "assistant", content: "It watches the fog." }]);
  await waitFor(() => expect(screen.getAllByText("It watches the fog.")).toHaveLength(2));
  fireEvent.click(screen.getByRole("button", { name: entry.title }));
  expect(navigate).toHaveBeenCalledWith(entry.id);
  fireEvent.click(screen.getByRole("button", { name: "Clear conversation" }));
  expect(screen.queryByText("It watches the fog.")).not.toBeInTheDocument();
});

test("failed chat retains the question for retry", async () => {
  (api.chatWorld as jest.Mock).mockResolvedValue({ ok: false, message: "Provider unavailable" });
  render(<WorldChat worldId="world-1" worldName="Harbour" entries={[entry]} active navigate={jest.fn()} />);
  await screen.findByText("1 of 1 canon entries ready");
  const input = screen.getByRole("textbox", { name: "Ask your world" });
  fireEvent.change(input, { target: { value: "Tell me about the harbour" } });
  fireEvent.click(screen.getByRole("button", { name: "Send message" }));
  await screen.findByRole("alert");
  expect(input).toHaveValue("Tell me about the harbour");
  expect(screen.getByRole("button", { name: "Send message" })).toBeEnabled();
});

test("embedding saves the current entry before queuing its latest revision", async () => {
  const saved = { ...entry, revision_number: 2 };
  const save = jest.fn().mockResolvedValue(saved);
  (api.embedEntry as jest.Mock).mockResolvedValue({ ok: true, data: { status: "queued" } });
  render(<EntryEmbedding entry={entry} dirty save={save} />);
  fireEvent.click(screen.getByRole("button", { name: "Embed this" }));
  await waitFor(() => expect(api.embedEntry).toHaveBeenCalledWith(entry.id));
  expect(save).toHaveBeenCalledTimes(1);
  expect(save.mock.invocationCallOrder[0]).toBeLessThan((api.embedEntry as jest.Mock).mock.invocationCallOrder[0]);
});
