import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import api from "../api/client.js";
import {
  CommunityMembersModal,
  InviteMembersModal,
  ShareCommunityModal,
} from "./CommunityDialogs.jsx";

vi.mock("../api/client.js", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}));

describe("community management dialogs", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(cleanup);

  it("searches invite candidates and reflects sent and existing invitation states", async () => {
    api.get.mockResolvedValue({
      data: [
        { id: 2, username: "maria", display_name: "Maria", bio: "Loves gardening", status: "available", invitation_id: null },
        { id: 3, username: "member", display_name: "Member", bio: "", status: "member", invitation_id: null },
        { id: 4, username: "pending", display_name: "Pending Person", bio: "", status: "pending", invitation_id: 8 },
      ],
    });
    api.post.mockResolvedValue({ data: { id: 12 } });
    api.delete.mockResolvedValue({ status: 204 });

    render(<InviteMembersModal community={{ id: 1, name: "Gardeners" }} onClose={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Search by username or display name"), { target: { value: "ma" } });

    expect(await screen.findByText("Maria")).toBeInTheDocument();
    expect(screen.getByText("Already a member")).toBeInTheDocument();
    expect(screen.getByText("Pending invitation")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Invite" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Invitation sent to @maria.");
    expect(api.post).toHaveBeenCalledWith("/communities/1/invitations/", { invitee_id: 2 });
    expect(screen.getAllByText("Pending invitation")).toHaveLength(2);

    fireEvent.click(within(screen.getByText("@pending").closest("article")).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith("/communities/invitations/8/"));
  });

  it("loads and paginates members and calls the owner role endpoint", async () => {
    api.get
      .mockResolvedValueOnce({
        data: {
          results: [{ user_id: 2, username: "member", display_name: "Member", bio: "", role: "member", joined_at: "2026-01-01T00:00:00Z" }],
          count: 21,
          next: "next-page",
          previous: null,
        },
      })
      .mockResolvedValueOnce({
        data: { results: [], count: 21, next: null, previous: "previous-page" },
      });
    api.patch.mockResolvedValue({ data: { role: "moderator" } });

    render(
      <CommunityMembersModal
        community={{ id: 7, name: "Readers", is_owner: true, is_moderator: false }}
        onClose={vi.fn()}
      />,
    );

    expect(await screen.findByText("@member")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Promote" }));
    await waitFor(() => {
      expect(api.patch).toHaveBeenCalledWith("/communities/7/members/2/", { role: "moderator" });
    });
    fireEvent.click(screen.getByRole("button", { name: "Next members" }));
    await waitFor(() => {
      expect(api.get).toHaveBeenLastCalledWith("/communities/7/members/", { params: { q: "", page: 2 } });
    });
  });

  it("creates and copies a public community link", async () => {
    api.post.mockResolvedValue({
      data: {
        url: "http://localhost:5173/communities?community=readers",
        expires_at: null,
        revocable: false,
      },
    });
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });

    render(<ShareCommunityModal community={{ id: 9, name: "Readers", visibility: "public" }} onClose={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Create public community link" }));

    expect(await screen.findByLabelText("Community invitation link")).toHaveValue(
      "http://localhost:5173/communities?community=readers",
    );
    expect(screen.getByText("Public links do not expire.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Copy community link" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Community link copied.");
    expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
      "http://localhost:5173/communities?community=readers",
    );
    expect(screen.getByRole("link", { name: "Share on WhatsApp" })).toHaveAttribute("target", "_blank");
  });
});
