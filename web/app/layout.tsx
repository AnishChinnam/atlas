import "./style.css";
export const metadata = {
  icons: { icon: "/atlas/atlas.svg" },
  title: "Atlas — Investigation workspace",
  description:
    "Explore service incidents and trace the evidence behind a decision.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script src="/atlas/appearance.js" />
        <script defer src="/atlas/relief.js" />
        <script defer src="/atlas/cover.js" />
        <link rel="stylesheet" href="/atlas/motion.css" />
        <script defer src="/atlas/motion.js" />
      </head>
      <body>{children}</body>
    </html>
  );
}
