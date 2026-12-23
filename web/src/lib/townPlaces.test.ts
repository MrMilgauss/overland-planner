// The place of the trip a town the planner added became: the planner takes the town out by that place, and only the
// trip's list of places names it. One place carrying the town's name is the answer; none and two are each their own
// plain-words sentence, so the planner never takes the wrong night out of the trip.
import { describe, expect, it } from 'vitest';
import type { Item } from './api';
import { TownPlaces } from './townPlaces';

const place = (id: string, name: string, byPlanner: boolean): Item =>
  ({ id, name, type: 'poi', added_by_planner: byPlanner }) as Item;

const TRIP = [
  place('p1', 'Briancon', false),
  place('t1', 'Potes', true),
  place('p2', 'Via del Sale', false),
];

describe('TownPlaces', () => {
  it('names the place a town the planner added became', () => {
    expect(new TownPlaces(TRIP).idOf('Potes')).toBe('t1');
  });

  it('refuses a place Marco entered himself, naming the town and what to do', () => {
    expect(() => new TownPlaces(TRIP).idOf('Briancon')).toThrow(
      /Briancon is no longer a place of your trip/,
    );
  });

  it('refuses to choose between two places of one name, and says where to remove the one he means', () => {
    const twice = [...TRIP, place('t2', 'Potes', true)];

    expect(() => new TownPlaces(twice).idOf('Potes')).toThrow(
      /Your trip holds 2 places named Potes.*list of your trip/,
    );
  });
});
