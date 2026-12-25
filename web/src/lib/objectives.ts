// What a plan can be made for, in the words the owner reads. One owner of those words (card t-1224): the dialog that
// asks what to plan for offers them, and the line of a trip being planned names the one it was asked for. A goal the
// table does not name is a type error, so the words can never be missing.
import type { Objective } from './api';

const WORDS: Record<Objective, string> = {
  distance: 'Shortest distance',
  time: 'Shortest time',
  corners: 'Most corners',
};

/** The goals in the order they are offered, each with its words. */
export const OBJECTIVES = Object.entries(WORDS) as [Objective, string][];

/** The words of one goal. */
export function objectiveWords(objective: Objective): string {
  return WORDS[objective];
}
