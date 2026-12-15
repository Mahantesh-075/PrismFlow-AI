import "./globals.css";
import Nav from "@/components/nav";
export const metadata = {
  title: "PrismFlow AI · Image studio",
  description: "Draft, refine and export images across multiple providers.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Nav />
        {children}
      </body>
    </html>
  );
}
