import type { Metadata } from "next";
import { AuthProvider } from "../auth/auth-provider";
import "./globals.css";

export const metadata: Metadata = {
  title: "eXpert | Your assistants",
  description: "Evidence-first customer support assistants for organizations.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body><AuthProvider>{children}</AuthProvider></body></html>;
}
