import "./style.css";
export const metadata = {
  title: "Atlas — Investigation workspace",
  description:
    "Explore service incidents and trace the evidence behind a decision.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
