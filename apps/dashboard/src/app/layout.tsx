import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "eXpert | Your assistants",
  description: "Evidence-first customer support assistants for organizations.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
