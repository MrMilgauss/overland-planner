import { describe, expect, it } from 'vitest';

import { noPavedRoadSentences, type NoPavedRoadItem } from './noPavedRoad';

/** The words of a plan that fails because unpaved roads are avoided (D594), exactly as the owner approved them.
 * Driving port: noPavedRoadSentences over what the run stored. Observable: the sentences, in order.
 * Test Budget: 3 behaviors (how many stops; the line of one stop in each shape; what the rider does next) x 2 = 6;
 * 5 used. */
const place = (name: string, surface: NoPavedRoadItem['surface']): NoPavedRoadItem => ({
  name,
  type: 'poi',
  surface,
});

describe('noPavedRoadSentences (D594)', () => {
  it('says how many stops have no paved road and what to do', () => {
    const lines = noPavedRoadSentences([
      place('Colle dell_Assietta', { direction: 'to_it', unpaved_m: 9200 }),
      place('Alpe X', { direction: 'to_it', unpaved_m: 1400 }),
      place('Colle Y', { direction: 'to_it', unpaved_m: 300 }),
    ]);

    expect(lines[0]).toBe('Unpaved roads are avoided, and 3 stops have no paved road.');
    expect(lines.at(-1)).toBe('Plan again with unpaved roads allowed, or exclude these stops.');
  });

  it('says "1 stop has no paved road" for one place', () => {
    const lines = noPavedRoadSentences([
      place('Colle dell_Assietta', { direction: 'to_it', unpaved_m: 9200 }),
    ]);

    expect(lines[0]).toBe('Unpaved roads are avoided, and 1 stop has no paved road.');
    expect(lines[1]).toBe('Colle dell_Assietta: the road to it has 9.2 km unpaved.');
  });

  it('names the metres the map leaves unread and the kind of road they are', () => {
    const [, one, two] = noPavedRoadSentences([
      place('Alpe X', {
        direction: 'to_it',
        unpaved_m: 1400,
        by_kind_m: 1100,
        kinds: ['unread_track'],
      }),
      place('Alpe Z', {
        direction: 'to_it',
        unpaved_m: 1400,
        by_kind_m: 1100,
        kinds: ['unread_track', 'unread_service'],
      }),
    ]);

    expect(one).toBe(
      'Alpe X: the road to it has 1.4 km unpaved. The map does not record the surface of 1.1 km of that; it is a track, so it counts as unpaved.',
    );
    expect(two).toBe(
      'Alpe Z: the road to it has 1.4 km unpaved. The map does not record the surface of 1.1 km of that; they are a track and a service road, so they count as unpaved.',
    );
  });

  it('names a trail that can be reached and not left by the road away from its end', () => {
    const lines = noPavedRoadSentences([
      {
        name: 'Trail Y',
        type: 'track',
        surface: { direction: 'away_from_its_end', unpaved_m: 600 },
      },
    ]);

    expect(lines[1]).toBe('Trail Y (trail): the road away from its end has 0.6 km unpaved.');
  });

  it('says that a road nobody could read was not checked, and keeps the other places words', () => {
    const lines = noPavedRoadSentences(
      [place('Alpe X', { direction: 'to_it', unpaved_m: null })],
      ["'Rifugio' cannot be connected to any other stop."],
    );

    expect(lines[1]).toBe('Alpe X: the surface of the road to it could not be checked.');
    expect(lines[2]).toBe("'Rifugio' cannot be connected to any other stop.");
  });
});
