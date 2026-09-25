// Where to read more about a move. Shown only in the disagree panel, next to the name that
// panel already gives on demand (OVERVIEW rules 6 and 7), never on the card itself.

const WIKI = 'https://en.wikipedia.org/wiki/'

const PAGES: Record<string, string> = {
  'ad hominem': 'Ad_hominem',
  'tu quoque': 'Tu_quoque',
  'guilt by association': 'Association_fallacy',
  'poisoning the well': 'Poisoning_the_well',
  ridicule: 'Appeal_to_ridicule',
  'appeal to tradition': 'Appeal_to_tradition',
  'appeal to popularity': 'Argumentum_ad_populum',
  'false dilemma': 'False_dilemma',
  'hasty generalisation': 'Faulty_generalization',
  'hasty generalization': 'Faulty_generalization',
  'slippery slope': 'Slippery_slope',
  'false cause': 'Questionable_cause',
  'appeal to fear': 'Appeal_to_fear',
  'appeal to consequences': 'Appeal_to_consequences',
  'appeal to fear or consequences': 'Appeal_to_fear',
  'unsupported claim': 'Burden_of_proof_(philosophy)',
}

/** The model writes "false dilemma"; the pattern backend writes "false_dilemma". */
export function moveLink(move: string): string | null {
  const page = PAGES[move.trim().toLowerCase().replace(/_/g, ' ')]
  return page ? WIKI + page : null
}
