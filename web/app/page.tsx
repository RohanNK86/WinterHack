import Link from "next/link";
import Simulator from "@/components/Simulator";
import { Banner112 } from "@/components/ui";

const RULES = [
  {
    en: "Only something unusual raises an alarm",
    body: "A Winter Risk Budget drains only when he is off his usual route, overdue, or his phone goes quiet. Dusk, cold and fog make it drain faster. A normal walk never alerts.",
  },
  {
    en: "Privacy is written down as rules",
    body: "Nobody sees where Papa is while he is home. During an alert, each person sees the map only once the ladder reaches them. Every view is recorded.",
  },
  {
    en: "“Found” is proven by GPS",
    body: "“Haan, theek hoon” on a call never closes an alert. Only his phone's GPS, confirmed home twice 60 s apart, does.",
  },
  {
    en: "Repeated questions become a pattern for his doctor",
    body: "Saathi answers from the family's Memory Book, the same calm answer every time, and times each question against sunset.",
  },
];

export default function Landing() {
  return (
    <div>
      <header className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4">
        <span className="text-2xl font-bold text-saffron">Raasta</span>
        <nav className="flex gap-4 text-sm">
          <Link href="/saathi/" className="underline">
            Saathi (Papa&apos;s phone)
          </Link>
          <Link href="/login/" className="underline">
            Family login
          </Link>
        </nav>
      </header>

      <main className="mx-auto max-w-5xl space-y-10 px-4 pb-16">
        <section className="pt-6">
          <h1 className="max-w-3xl text-4xl font-bold leading-tight sm:text-5xl">
            Papa walks every winter evening. Raasta helps him get home before dark.
          </h1>
          <p className="mt-2 text-xl text-muted" lang="hi">
            Raasta: sardiyon ki shaam, ghar tak ka saathi.
          </p>
          <p className="mt-4 max-w-3xl text-lg">
            For a parent with early dementia: the phone in his pocket is the brain, a ₹1,500 Bluetooth-calling watch is what he notices, and AWS
            enforces the safety rules in code.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="text-2xl font-bold">Walk Papa: try it, no login</h2>
          <p className="max-w-3xl text-muted">
            Replay a recorded walk around our campus, one GPS point per second (30× speed). Watch the budget, the wrist nudge, the call and the
            family ladder.
          </p>
          <Simulator />
        </section>

        <section className="grid gap-4 sm:grid-cols-2">
          {RULES.map((r) => (
            <div key={r.en} className="card">
              <h3 className="text-lg font-semibold">{r.en}</h3>
              <p className="mt-1 text-muted">{r.body}</p>
            </div>
          ))}
        </section>

        <Banner112 compact />
        <p className="text-sm text-muted">
          Not a medical device or an emergency service. If Papa leaves his phone at home, Raasta thinks he is home. Location history older than 7
          days is deleted. Papa agreed to this at setup.
        </p>
      </main>
    </div>
  );
}
