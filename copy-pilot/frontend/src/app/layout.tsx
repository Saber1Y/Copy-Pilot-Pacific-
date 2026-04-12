import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "CopyPilot Pacifica",
  description:
    "Operator dashboard for ranking traders, simulating risk, and managing copy-trading guardrails on Pacifica.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full">{children}</body>
    </html>
  );
}
