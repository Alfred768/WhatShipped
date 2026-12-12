// MIT · rudrodip/gitday bc0a4c6034dc1b597737b8b77c3bc79a25958197, TypeScript signature removed.
// See whatshipped/upstream/gitday.LICENSE
export function getCommitType(subject) {
  if (subject.match(/^feat/)) return { type: 'feature', emoji: '✨' };
  if (subject.match(/^fix/)) return { type: 'fix', emoji: '🐛' };
  if (subject.match(/^refactor/)) return { type: 'refactor', emoji: '♻️' };
  if (subject.match(/^docs/)) return { type: 'docs', emoji: '📚' };
  return { type: 'other', emoji: '🔧' };
}
