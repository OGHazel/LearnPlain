import "./globals.css";
import type { Metadata, Viewport } from "next";
import Header from "@/views/layout/Header";

export const metadata: Metadata = { title: "Spanisch lernen", description: "Lernapp A1–C1" };
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="de">
      <body>
        <Header />
        {children}
      </body>
    </html>
  );
}
