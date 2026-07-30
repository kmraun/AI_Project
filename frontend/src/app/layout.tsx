// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
import type { Metadata } from "next";
import { Source_Serif_4 } from "next/font/google";
import Nav from "@/components/Nav";
import { RoleProvider } from "@/components/RoleContext";
import { ToastProvider } from "@/components/ToastContext";
import "./globals.css";

const sourceSerif = Source_Serif_4({
  variable: "--font-source-serif",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

export const metadata: Metadata = {
  title: "Credit Card Rewards Optimization Agent",
  description: "RAG + LangGraph agent for credit card reward optimization",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${sourceSerif.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col" suppressHydrationWarning>
        <RoleProvider>
          <ToastProvider>
            <Nav />
            <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-6">{children}</main>
          </ToastProvider>
        </RoleProvider>
      </body>
    </html>
  );
}
