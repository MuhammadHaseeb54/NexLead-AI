import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import {
  Badge,
  Button,
  EmptyState,
  Modal,
  StatCard,
} from "@/components/ui/primitives";
import { AppProviders } from "@/lib/auth-context";
import { apiRequest, setStoredToken } from "@/lib/api";
import LoginPage from "@/app/login/page";
import CreateLeadPage from "@/app/leads/new/page";
import { AppShell } from "@/components/layout/AppShell";

describe("Frontend UI Primitives", () => {
  it("renders StatCard, Badge, EmptyState, and Modal correctly", () => {
    const onClose = vi.fn();
    render(
      <div>
        <StatCard label="Hot Leads" value={20} subtext="39% readiness" icon={<span>icon</span>} />
        <Badge tone="hot">Hot</Badge>
        <EmptyState
          icon={<span>empty</span>}
          title="No Records"
          description="Upload CSV to start"
        />
        <Modal open={true} onClose={onClose} title="Confirm Action">
          <p>Modal Content</p>
        </Modal>
      </div>
    );

    expect(screen.getByText("Hot Leads")).toBeInTheDocument();
    expect(screen.getByText("20")).toBeInTheDocument();
    expect(screen.getByText("Hot")).toBeInTheDocument();
    expect(screen.getByText("No Records")).toBeInTheDocument();
    expect(screen.getByText("Confirm Action")).toBeInTheDocument();
    expect(screen.getByText("Modal Content")).toBeInTheDocument();
  });

  it("disables Button when loading is true", () => {
    render(<Button loading={true}>Submitting</Button>);
    expect(screen.getByRole("button", { name: /Submitting/i })).toBeDisabled();
  });
});

describe("API Client Integration & Error Handling", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("attaches Bearer JWT header and parses JSON responses", async () => {
    setStoredToken("test-jwt-token");
    const fetchSpy = vi.spyOn(global, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), { status: 200 })
    );

    const res = await apiRequest("/api/health");
    expect(res).toEqual({ ok: true });
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining("/api/health"),
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer test-jwt-token",
        }),
      })
    );
  });

  it("throws ApiError with backend detail on HTTP error", async () => {
    vi.spyOn(global, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Invalid credentials" }), { status: 400 })
    );
    await expect(apiRequest("/api/auth/login", { method: "POST" })).rejects.toThrow(
      "Invalid credentials"
    );
  });
});

describe("Authentication Form & Error State", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("shows API error message when login fails", async () => {
    vi.spyOn(global, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Invalid email or password" }), { status: 401 })
    );

    render(
      <AppProviders>
        <LoginPage />
      </AppProviders>
    );

    fireEvent.click(screen.getByRole("button", { name: /Sign In/i }));
    await waitFor(() => {
      expect(screen.getByText("Invalid email or password")).toBeInTheDocument();
    });
  });
});

describe("Navigation Shell & Create Lead Form Validation", () => {
  beforeEach(() => {
    localStorage.clear();
    setStoredToken("valid-token");
    vi.restoreAllMocks();
  });

  it("renders all 5 sidebar navigation groups when authenticated", async () => {
    vi.spyOn(global, "fetch").mockImplementation((url) => {
      const u = String(url);
      if (u.includes("/api/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: 1,
              full_name: "Admin User",
              email: "admin@salespro.ai",
              role: "admin",
              is_active: true,
              created_at: new Date().toISOString(),
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ unread_count: 0, items: [] }), { status: 200 })
      );
    });

    render(
      <AppProviders>
        <AppShell title="Test Dashboard">
          <div>Main Panel</div>
        </AppShell>
      </AppProviders>
    );

    await waitFor(() => {
      expect(screen.getByText("Main Panel")).toBeInTheDocument();
    });
    expect(screen.getByText("NexLead AI")).toBeInTheDocument();
    expect(screen.getByText("OVERVIEW")).toBeInTheDocument();
    expect(screen.getByText("SALES MANAGEMENT")).toBeInTheDocument();
    expect(screen.getByText("AI INTELLIGENCE")).toBeInTheDocument();
    expect(screen.getByText("INSIGHTS")).toBeInTheDocument();
    expect(screen.getByText("ADMINISTRATION")).toBeInTheDocument();
    expect(screen.getByText("AI Sales Copilot")).toBeInTheDocument();
    expect(screen.getByText("Sales Pipeline")).toBeInTheDocument();

    // Verify Color Mode Picker applies colorful palettes in Light Mode (default) and keeps palette in Dark Mode
    fireEvent.click(screen.getByLabelText("Color Mode Picker"));
    fireEvent.click(screen.getByText("Emerald Mint"));
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(document.documentElement.getAttribute("data-palette")).toBe("emerald");
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    fireEvent.click(screen.getByLabelText("Color Mode Picker"));
    fireEvent.click(screen.getByText("Sunset Amber"));
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(document.documentElement.getAttribute("data-palette")).toBe("sunset");
  });

  it("validates required full name and email on Create Lead form", async () => {
    vi.spyOn(global, "fetch").mockImplementation((url) => {
      const u = String(url);
      if (u.includes("/api/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: 1,
              full_name: "Admin User",
              email: "admin@salespro.ai",
              role: "admin",
              is_active: true,
              created_at: new Date().toISOString(),
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ unread_count: 0, items: [] }), { status: 200 })
      );
    });

    render(
      <AppProviders>
        <CreateLeadPage />
      </AppProviders>
    );

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Create & Score Lead/i })).toBeInTheDocument();
    });

    fireEvent.change(screen.getByPlaceholderText("john@carrier.com"), {
      target: { value: "not-an-email" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create & Score Lead/i }));

    await waitFor(() => {
      expect(screen.getByText("Full name is required")).toBeInTheDocument();
      expect(screen.getByText("Enter a valid email")).toBeInTheDocument();
    });
  });
});
