import Link from "next/link";
import { ArrowRight, BookOpen } from "lucide-react";

export default function Home() {
  return <main className="welcome-page">
    <div className="welcome-mark"><BookOpen size={23} /></div>
    <h1>Worldbuilding Notebook</h1>
    <p>Write daily, connect the pieces, and return to a world that remembers.</p>
    <div className="welcome-actions"><Link href="/login">Sign in <ArrowRight size={16} /></Link><Link href="/demo" className="secondary">Open sample world</Link></div>
  </main>;
}
