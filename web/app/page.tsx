import Link from "next/link";
import Simulator from "@/components/Simulator";
import Icon, { Brand, type IconName } from "@/components/Icon";
import WalkStory from "@/components/WalkStory";
import WatchDemo from "@/components/WatchDemo";
import { Banner112 } from "@/components/ui";

const FEATURES: {
  icon: IconName;
  title: string;
  body: string;
  note: string;
}[] = [
  {
    icon: "walk",
    title: "His routine. His freedom.",
    body: "An ordinary walk stays ordinary. Raasta steps in when he strays from his route, is overdue, or his phone goes quiet.",
    note: "Quiet by default",
  },
  {
    icon: "shield",
    title: "Care without hovering.",
    body: "His location stays private at home and on a normal walk. During an alert, the map opens only for the people being asked to help.",
    note: "Privacy built in",
  },
  {
    icon: "heart",
    title: "A familiar voice nearby.",
    body: "A gentle nudge. A call on his wrist. Then family, a neighbour, and a guard, one step at a time, until someone is with him.",
    note: "People before panic",
  },
];

export default function Landing() {
  return (
    <div className="landing">
      <header className="landing-header">
        <Link href="/" aria-label="Raasta home">
          <Brand />
        </Link>
        <nav aria-label="Main navigation">
          <a href="#how-it-works" className="landing-nav-link">
            How it works
          </a>
          <Link href="/saathi/" className="landing-nav-link">
            Meet Saathi
          </Link>
          <a href="#on-his-wrist" className="landing-nav-link">
            Try the watch
          </a>
          <Link href="/saathi/" className="landing-mobile-saathi">
            Saathi <Icon name="mic" size={15} />
          </Link>
          <Link href="/login/" className="btn btn-pine">
            Family space <Icon name="arrow" size={16} />
          </Link>
        </nav>
      </header>
      <main>
        <section className="hero page-width">
          <div className="hero-copy">
            <span className="eyebrow">
              <span className="tiny-sun" /> Made for winter evenings
            </span>
            <h1>
              A little freedom.
              <br />A way back <em>home.</em>
            </h1>
            <p className="hero-description">
              For the ones who showed us the way.
              <br />A thoughtful walking companion for a parent with early
              dementia, and a little peace of mind for the family.
            </p>
            <div className="hero-actions">
              <a href="#try-raasta" className="btn btn-primary">
                Take a walk with Papa <Icon name="arrow" size={18} />
              </a>
              <Link href="/saathi/" className="hero-secondary">
                Meet his companion <Icon name="chevron" size={15} />
              </Link>
            </div>
            <p className="hero-hindi" lang="hi">
              Sardiyon ki shaam, ghar tak ka saathi.
            </p>
            <div className="hero-reassurance">
              <span>
                <Icon name="shield" size={15} /> Private by default
              </span>
              <span>
                <Icon name="heart" size={15} /> Family at the heart
              </span>
            </div>
          </div>
          <div className="hero-visual">
            <div className="hero-note">
              <Icon name="leaf" size={17} />
              <span>
                Some independence.
                <br />
                <strong>A lot of love.</strong>
              </span>
            </div>
            <WalkStory />
            <span className="hero-visual-footnote">
              The familiar walk. The people he trusts.
            </span>
          </div>
        </section>
        <div className="principle-strip">
          <div className="page-width">
            <span>
              More ordinary evenings.
              <br />
              <strong>Less worrying from afar.</strong>
            </span>
            <p>
              A phone in his pocket. A call on his wrist.
              <br />A circle of care, only when he needs it.
            </p>
            <span className="strip-symbol">
              <Icon name="sun" size={36} />
            </span>
          </div>
        </div>
        <section id="how-it-works" className="page-width features-section">
          <div className="section-heading">
            <div>
              <span className="eyebrow">Thoughtful by design</span>
              <h2>
                A helping hand.
                <br />
                Never a watchful eye.
              </h2>
            </div>
            <p>
              Growing older should still leave room for the small things that
              make a day his own.
            </p>
          </div>
          <div className="feature-grid">
            {FEATURES.map((f, i) => (
              <article className="feature-card" key={f.title}>
                <div className="feature-top">
                  <span className="icon-tile">
                    <Icon name={f.icon} size={25} />
                  </span>
                  <span className="feature-number">0{i + 1}</span>
                </div>
                <h3>{f.title}</h3>
                <p>{f.body}</p>
                {f.icon === "heart" ? (
                  <a href="#on-his-wrist" className="feature-note">
                    Try answering on his watch <Icon name="arrow" size={14} />
                  </a>
                ) : (
                  <span className="feature-note">
                    {f.note}
                    <Icon name="check" size={14} />
                  </span>
                )}
              </article>
            ))}
          </div>
        </section>
        <WatchDemo />
        <section id="try-raasta" className="demo-section">
          <div className="page-width">
            <div className="section-heading">
              <div>
                <span className="eyebrow">A walk tells the story</span>
                <h2>Come along with Papa.</h2>
                <p>
                  Try an ordinary evening, then a wrong turn at dusk.
                  <br />
                  See when Raasta stays quiet, and when it reaches out.
                </p>
              </div>
              <span className="demo-tag">
                <span className="status-dot" /> Interactive demo · no login
              </span>
            </div>
            <Simulator />
          </div>
        </section>
        <section className="page-width companion-section">
          <div className="companion-art" aria-hidden="true">
            <span className="companion-orbit orbit-one" />
            <span className="companion-orbit orbit-two" />
            <div className="companion-core">
              <Icon name="mic" size={42} />
            </div>
            <span className="voice-bar bar-one" />
            <span className="voice-bar bar-two" />
            <span className="voice-bar bar-three" />
            <span className="companion-word">
              saathi<span>.</span>
            </span>
          </div>
          <div>
            <span className="eyebrow">A familiar kind of company</span>
            <h2>
              Some questions need
              <br />
              the same kind answer.
            </h2>
            <p>
              “Priya kab aayegi?” Saathi answers from the family’s Memory Book,
              as patiently as the first time. Repeated questions become a
              pattern you can share with his doctor.
            </p>
            <Link href="/saathi/" className="btn btn-pine">
              Say hello to Saathi <Icon name="arrow" size={17} />
            </Link>
          </div>
        </section>
        <section className="page-width safety-section">
          <Banner112 compact />
          <p>
            Raasta is not a medical device or an emergency service.
            GPS-confirmed home entry closes an alert after a 60-second check; a
            family admin can also close it with an audited reason once someone
            is with Papa. If his phone stays home, Raasta thinks he is home.
          </p>
        </section>
        <section className="page-width together-section">
          <span className="together-icon">
            <Icon name="heart" size={28} />
          </span>
          <div>
            <span className="eyebrow">A little closer, even from afar</span>
            <h2>Care feels better, together.</h2>
            <p>A familiar voice, the people he trusts, and a way home.</p>
          </div>
          <Link href="/login/" className="btn btn-pine">
            Enter your family space <Icon name="arrow" size={17} />
          </Link>
        </section>
      </main>
      <footer className="landing-footer page-width">
        <Link href="/" aria-label="Raasta home">
          <Brand compact />
        </Link>
        <span>Made with care, for the way home.</span>
        <Link href="/measure/">
          Measure your walking loop <Icon name="arrow" size={14} />
        </Link>
      </footer>
    </div>
  );
}
