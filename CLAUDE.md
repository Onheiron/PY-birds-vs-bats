# Rules for Claude in this project

## Facts only, never guesses

- Say only what has been verified: in the code, in config.yml, in the docs or in a
  game watched frame by frame (tools/simulate.py, the bot, a trace of the game).
- Never explain a cause, a mechanic or a number from memory or by reasoning about it:
  look it up or measure it first. A bird's or a card's effect is in docs/birds.md,
  docs/cards.md and config.yml; check there before describing it.
- If something has not been verified, say plainly that it is not known yet and how it
  will be checked. Do not offer a likely explanation in its place.
- Before reporting, re-read every claim and drop any that has no source.

## Asking before doing

- No change to the game, its values or its rules without the owner's OK. Propose first,
  with the numbers.
- Proposals come with what each one does, not just a list of names.

## Releasing

- Every new feature goes behind a feature flag (docs/publishing.md, "Feature flags").
- Before any beta or release: list each flag's state per channel and the rollout plan
  (percent steps), and wait for the owner's OK.
- Betas and releases go out by the gradual rollout (Rollout workflow), never all at once.
- PyPI and itch.io get a release only at 100% of its rollout; flags are taken out of the code
  in a later version (docs/publishing.md, "The cycle of a release").

## Settled decisions (never reopen them)

- The sixth world has no boss. Never add one, never propose one, never ask about it.
- The grade of a bird does not raise its damage. Leave it as it is.
