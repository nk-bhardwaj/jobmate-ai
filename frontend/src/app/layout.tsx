
import type { Metadata } from "next";
import { PT_Sans, PT_Mono, STIX_Two_Text } from "next/font/google";
import { AuthProvider } from "../lib/auth/context";
import "./globals.css";

const editorial = STIX_Two_Text({
  variable: "--font-editorial",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

const interfaceFont = PT_Sans({
  variable: "--font-interface",
  subsets: ["latin"],
  weight: ["400", "700"],
});

const mono = PT_Mono({
  variable: "--font-mono",
  subsets: ["latin"],
  weight: ["400"],
});

export const metadata: Metadata = {
  title: {
    default: "Northline | Job Intelligence",
    template: "%s | Northline",
  },
  description:
    "An AI-powered job intelligence and career research platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${editorial.variable} ${interfaceFont.variable} ${mono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
