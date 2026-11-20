import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Brand } from './shared/ui/Brand'
import './landing.css'

const GITHUB = 'https://github.com/responsibleIT/rethread'

/** rethreadapp.nl: what Rethread is, who made it, and the box to join a session. */
export function Landing() {
  const [code, setCode] = useState('')
  const navigate = useNavigate()

  return (
    <div className="landing">
      <header className="landing-top">
        <span className="landing-name">Rethread</span>
        <Brand />
      </header>

      <section className="hero">
        <div className="hero-text">
          <p className="eyebrow">A provocatype on autonomy in online discussions</p>
          <h1>What if software spoke up before you hit send?</h1>
          <p className="lead">
            Rethread is a live discussion on your own phone, in which an AI mediator may comment on
            a message before it is posted. It does not propose a solution. It lets you experience
            being mediated, so you can question it.
          </p>
        </div>

        <form
          className="join"
          onSubmit={(e) => {
            e.preventDefault()
            if (code.trim()) navigate(`/join/${code.trim().toUpperCase()}`)
          }}
        >
          <label htmlFor="code">In a session? Enter the code on the screen</label>
          <div className="join-row">
            <input
              id="code"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="e.g. VVJNRC"
              autoCapitalize="characters"
              autoComplete="off"
              spellCheck={false}
            />
            <button className="primary" type="submit">
              Join
            </button>
          </div>
        </form>
      </section>

      <section className="block">
        <h2>A provocatype, not a product</h2>
        <p>
          Rethread is a <em>provocatype</em>: a prototype built to provoke questions rather than to
          answer them. It is not a proposal for how platforms should moderate, and it is not a
          finished tool. Most moderation acts after a message is posted, from the top down. Rethread
          puts an AI mediator at the moment of writing instead, so people can feel what that does
          to them, and then talk about it.
        </p>
      </section>

      <section className="block">
        <h2>The questions it raises</h2>
        <ul className="questions">
          <li>How much of what you say online is really your own choice, and how much is shaped by the system?</li>
          <li>When software suggests your words, who wrote the message you send?</li>
          <li>How much intervention is acceptable, and does that differ from person to person?</li>
          <li>Who should set the rules of a public discussion: the platform, the participants, or someone else?</li>
        </ul>
      </section>

      <section className="block">
        <h2>The team</h2>
        <div className="people">
          <figure className="person">
            <img src="/about/marcio.jpg" alt="Marcio Fückner" width={112} height={112} />
            <figcaption>
              <strong>Dr Marcio Fückner</strong>
              <span>Senior Lecturer &amp; Researcher</span>
            </figcaption>
          </figure>
          <figure className="person">
            <img src="/about/redouan.jpg" alt="Redouan Assakali" width={112} height={112} />
            <figcaption>
              <strong>Redouan Assakali</strong>
              <span>Alumnus, Master of Applied AI</span>
            </figcaption>
          </figure>
          <figure className="person">
            <img src="/about/merel.jpg" alt="Merel Noorman" width={112} height={112} />
            <figcaption>
              <strong>Dr Merel Noorman</strong>
              <span>Associate Professor</span>
            </figcaption>
          </figure>
        </div>
        <p className="credit">
          Rethread is inspired by Redouan Assakali&rsquo;s master&rsquo;s thesis,{' '}
          <em>
            Simulating Online Escalation and Moderation: An Agent-Based Framework for Comparing
            Preventive Mediation and Hard Moderation
          </em>{' '}
          (Amsterdam University of Applied Sciences, 2026). His work studies mediation in
          simulation, with AI agents in the role of users. Rethread puts similar questions to real
          people.
        </p>
        <p>
          A demonstrator of the Responsible AI Lab at the Amsterdam University of Applied Sciences
          (HvA), with the AI, Media &amp; Democracy Lab.
        </p>
      </section>

      <section className="block">
        <h2>Open source</h2>
        <p>
          Rethread is open source under the MIT licence. Explore it, run it in your own workshop,
          or build on it: <a href={GITHUB}>github.com/responsibleIT/rethread</a>.
        </p>
      </section>

      <footer className="landing-foot">
        <Brand size="large" />
        <p className="muted">
          Running a session? <Link to="/console">Open the console</Link>
        </p>
      </footer>
    </div>
  )
}
