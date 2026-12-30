import type { Metadata } from "next";
import "./globals.css";
import { AppProviders } from "@/lib/auth-context";

export const metadata: Metadata = {
  title: "NexLead AI — Sales Intelligence & Automation Platform",
  description:
    "NexLead AI: AI-powered CRM, explainable lead scoring, Sales Copilot, RAG Knowledge Base, and predictive analytics.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" data-theme="light" data-palette="indigo" suppressHydrationWarning>
      <body className="min-h-screen font-sans">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
