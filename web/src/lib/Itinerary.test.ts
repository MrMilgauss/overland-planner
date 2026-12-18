// The stops of a plan run as flat rows (FR-6.1, D286, D444): the stop's number as the map has it (S and E for the Start
// and the End) on a disc coloured as the trip's type tile, the name on one line (the full name in its title), an amber
// tag on a stop the planner asks to check (its `check`: the short tag, the whole sentence in its title, D460), and the figures; no detail line. Each step is a button that tells
// the page which stop is selected. The cumulative km and the entry and exit coordinates are in the step's title, not
// in view (D202 kept for the GPX); the totals are the route card's.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, steps 04-10 and 05-11); the itinerary and totals are
// property-tested at the domain level (steps 04-02, 05-05, 05-06, 05-07).
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Itinerary from './Itinerary.svelte';
import type { PlanStop } from './api';

afterEach(cleanup);

const casa: PlanStop = {
  name: 'Casa Marco, Torino',
  type: 'poi',
  leg_km: null,
  leg_s: null,
  cumulative_km: null,
  cumulative_s: null,
  track_km: null,
  offroad_s: null,
  entry: null,
  exit: null,
};
const assietta: PlanStop = {
  name: "Strada dell'Assietta",
  type: 'track',
  leg_km: 52.06,
  leg_s: 3_900,
  cumulative_km: 86.05,
  cumulative_s: 8_208,
  track_km: 33.99,
  offroad_s: 4_308,
  entry: { lat: 45.056, lon: 7.041 },
  exit: { lat: 44.958, lon: 6.879 },
};
const briancon: PlanStop = {
  ...casa,
  name: 'Briancon',
  leg_km: 12.25,
  leg_s: 90,
  cumulative_km: 98.3,
  cumulative_s: 8_298,
};
const home: PlanStop = {
  ...casa,
  leg_km: 108.4,
  leg_s: 7_200,
  cumulative_km: 206.7,
  cumulative_s: 15_498,
};
/** A stop stored before the per-stop columns existed (05-07): only its road leg. */
const oldStop: PlanStop = { ...casa, name: 'Briancon', leg_km: 12.25 };
const retrace: PlanStop = {
  name: "Retrace Strada dell'Assietta",
  type: 'retrace',
  leg_km: null,
  leg_s: null,
  cumulative_km: 120.04,
  cumulative_s: 12_516,
  track_km: 33.99,
  offroad_s: 4_308,
  entry: { lat: 44.958, lon: 6.879 },
  exit: { lat: 45.056, lon: 7.041 },
  confidence: 'unconfirmed',
  reason: 'retraces the trail backwards; check it is drivable in reverse',
  check: {
    tag: 'driven back',
    sentence: 'Drives the trail back the way it came. Check it can be driven in reverse.',
  },
};
const unconfirmedLeg: PlanStop = {
  ...briancon,
  leg_confidence: 'unconfirmed',
  leg_reason: 'entry is 1.2 km from the nearest road - check on the ground',
  check: {
    tag: 'closed road · 1.5 km',
    sentence:
      'Uses a road closed to traffic (no access, closed or restricted). Briancon is 1.5 km from the nearest road. The last part is a straight line.',
  },
};
const confirmedLeg: PlanStop = {
  ...briancon,
  leg_confidence: 'confirmed',
  leg_reason: null,
  check: null,
};

function steps(): HTMLElement[] {
  return within(screen.getByRole('list', { name: 'Itinerary' })).getAllByRole('button');
}

function rows(): string[] {
  return steps().map((step) => step.textContent ?? '');
}

/** A town the planner added as the last stop of a stint: Marco entered no such place himself. */
const potes = {
  ...casa,
  name: 'Potes',
  leg_km: 20,
  leg_s: 1_200,
  cumulative_km: 118.3,
  cumulative_s: 9_498,
  added_by_planner: true,
} as PlanStop;

describe('Itinerary', () => {
  it('marks the stop the planner added and leaves every stop Marco entered himself unmarked', () => {
    render(Itinerary, { props: { stops: [casa, assietta, potes, home] } });

    const marked = steps().map((step) => (step.textContent ?? '').includes('added by the planner'));
    expect(marked, 'only the town the planner added says so').toEqual([false, false, true, false]);
    expect(steps()[2]).toHaveTextContent('Potes');
  });

  it('lists every stop in order as a step, numbered as the map numbers it, S and E for the ends', () => {
    render(Itinerary, { props: { stops: [casa, assietta, briancon, home] } });

    const [first, second, third, fourth, ...others] = rows();
    expect(others).toEqual([]);
    expect(first).toMatch(/^S\s*Casa Marco, Torino/);
    expect(second).toMatch(/^2\s*Strada dell'Assietta/);
    expect(third).toMatch(/^3\s*Briancon/);
    expect(fourth).toMatch(/^E\s*Casa Marco, Torino/);
  });

  it('draws each stop as one line: the name (full name in its title) with no type word and no detail line under it', () => {
    render(Itinerary, {
      props: { stops: [casa, assietta, { ...briancon, visit_s: 7_200 }, home] },
    });

    const [first, second, third] = steps();
    expect(second.querySelector('.name')).toHaveTextContent("Strada dell'Assietta");
    expect(second.querySelector('.name')).toHaveAttribute('title', "Strada dell'Assietta");
    for (const step of [first, second, third]) {
      const text = step.textContent ?? '';
      for (const word of ['Trail', 'Place', 'Road', 'off-road', 'km']) {
        expect(text).not.toContain(word);
      }
      // "visit" belongs to the figures line of a stop Marco stays at, never to a line under the name (D444).
      expect(step.querySelector('.main')?.textContent ?? '').not.toContain('visit');
    }
  });

  it("colours each stop's disc as the trip's type tile: a trail green, a place blue", () => {
    render(Itinerary, { props: { stops: [casa, assietta, retrace, home] } });

    const kinds = steps().map((step) => step.querySelector('.disc')?.getAttribute('data-kind'));
    expect(kinds).toEqual(['place', 'trail', 'trail', 'place']);
  });

  it('keeps the cumulative km and the entry and exit out of view, in the step title', () => {
    render(Itinerary, { props: { stops: [casa, assietta, briancon, home] } });

    const [first, second] = steps();
    expect(second.textContent).not.toContain('Cumulative');
    expect(second.textContent).not.toContain('->');
    expect(second).toHaveAttribute('title', expect.stringContaining('Cumulative 86.0 km, 2h17'));
    expect(second).toHaveAttribute(
      'title',
      expect.stringContaining('45.0560, 7.0410 -> 44.9580, 6.8790'),
    );
    expect(first.getAttribute('title') ?? '').not.toContain('->');
  });

  it("shows no totals: they are the route card's", () => {
    render(Itinerary, { props: { stops: [casa, assietta, briancon, home] } });

    expect(screen.queryByLabelText('Totals')).not.toBeInTheDocument();
  });

  it('still shows a run stored before the per-stop columns, with its names and no figures', () => {
    render(Itinerary, { props: { stops: [casa, oldStop, home] } });

    const [first, second] = rows();
    expect(first).toContain('Casa Marco, Torino');
    expect(second).toContain('Briancon');
    expect(document.querySelector('.figures')).toBeNull();
    expect(steps()[1].getAttribute('title') ?? '').not.toContain('Cumulative');
  });

  // bypass: no Hypothesis in the web stack; one case per kind of check (slice 06b, step 18-08).
  it("tags a stop with the planner's short reason, the whole sentence in its title, never 'Unconfirmed'; none without a check", () => {
    render(Itinerary, {
      props: { stops: [casa, retrace, unconfirmedLeg, confirmedLeg, briancon] },
    });

    const tags = steps().map((step) => step.querySelector('.tag'));
    expect(tags[0]).toBeNull();
    expect(tags[1]).toHaveTextContent(/^driven back$/);
    expect(tags[1]).toHaveAttribute(
      'title',
      'Drives the trail back the way it came. Check it can be driven in reverse.',
    );
    expect(tags[2]).toHaveTextContent(/^closed road · 1\.5 km$/);
    expect(tags[2]).toHaveAttribute('title', unconfirmedLeg.check?.sentence);
    expect(tags[3]).toBeNull();
    expect(tags[4]).toBeNull();
    expect(screen.queryByText('Unconfirmed')).toBeNull();
  });

  it('tells the page the stop number of the step pressed, and highlights the selected step only', async () => {
    const onselect = vi.fn();
    const { rerender } = render(Itinerary, {
      props: { stops: [casa, assietta, briancon], selected: undefined, onselect },
    });
    expect(steps().filter((step) => step.hasAttribute('aria-current'))).toEqual([]);

    await fireEvent.click(steps()[1]);
    expect(onselect).toHaveBeenCalledExactlyOnceWith(2);

    await rerender({ stops: [casa, assietta, briancon], selected: 2, onselect });
    expect(steps().map((step) => step.getAttribute('aria-current'))).toEqual([null, 'step', null]);
  });

  it("scrolls a step into view when the map selects it, and not when the step's own press did", async () => {
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    const props = { stops: [casa, assietta, briancon], onselect: vi.fn() };
    const { rerender } = render(Itinerary, { props: { ...props, selected: undefined } });

    await fireEvent.click(steps()[1]); // pressed here: the page gives the number back
    await rerender({ ...props, selected: 2 });
    expect(scrolled).not.toHaveBeenCalled();

    await rerender({ ...props, selected: 3 }); // picked on the map
    expect(scrolled).toHaveBeenCalledExactlyOnceWith({ block: 'nearest' });
    expect(scrolled.mock.contexts[0]).toBe(steps()[2]);
  });

  it('scrolls to a step the map selects again after the selected step was pressed once more', async () => {
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    const props = { stops: [casa, assietta, briancon], onselect: vi.fn() };
    const { rerender } = render(Itinerary, { props: { ...props, selected: 2 } });
    scrolled.mockClear();

    await fireEvent.click(steps()[1]); // already selected: the page gives nothing back
    await rerender({ ...props, selected: undefined }); // Show whole route on the map
    await rerender({ ...props, selected: 2 }); // the map picks that stop again

    expect(scrolled).toHaveBeenCalledExactlyOnceWith({ block: 'nearest' });
  });
  it('shows each stop but the Start its total in bold over the parts of its time, and no figures at all on a route stored before the per-stop seconds', () => {
    const start = { ...casa, cumulative_s: 0, visit_s: 0 };
    render(Itinerary, { props: { stops: [start, assietta, briancon, home] } });

    const blocks = steps().map((step) => step.querySelector('.figures'));
    expect(blocks[0]).toBeNull();
    expect(blocks[1]).toHaveTextContent(/^total 2h17\s*drive 1h05 · trail 1h12$/);
    expect(blocks[2]).toHaveTextContent(/^total 2h18\s*drive 0h02$/);
    expect(blocks[3]?.querySelector('.total')).toHaveTextContent('total 4h18');
    expect(blocks[3]?.querySelector('strong')).toHaveTextContent('total 4h18');
    cleanup();

    render(Itinerary, { props: { stops: [casa, oldStop, home] } });
    expect(document.querySelector('.figures')).toBeNull();
  });

  it('heads each stint with its name, stop count and total, totals restarting, the discs numbered as before', () => {
    const start = { ...casa, cumulative_s: 0, visit_s: 0 };
    render(Itinerary, {
      props: {
        stops: [start, assietta, briancon, home],
        stints: [
          { starts_at: 0, name: 'Alps run' },
          { starts_at: 2, name: null },
        ],
      },
    });

    const headings = screen.getAllByRole('heading');
    expect(headings.map((heading) => heading.getAttribute('aria-label'))).toEqual([
      'Alps run · 2 stops · stint total 2h17',
      'Stint 2 · 2 stops · stint total 2h01',
    ]);
    expect(
      [...headings[0].children].map((part) => part.textContent),
      'the name and stops on the left, the stint total on the right',
    ).toEqual(['Alps run · 2 stops', 'stint total 2h17']);
    expect(rows()[2]).toMatch(/^3\s*Briancon/);
    expect(steps()[3].querySelector('.total')).toHaveTextContent('total 2h01');
  });

  it('bands the stints alternately, each heading and its stops on one band, as banded rows in a table (D448)', () => {
    render(Itinerary, {
      props: {
        stops: [casa, assietta, briancon, home],
        stints: [
          { starts_at: 0, name: 'Alps run' },
          { starts_at: 1, name: null },
          { starts_at: 3, name: 'Home' },
        ],
      },
    });

    const bands = [...document.querySelectorAll<HTMLElement>('[data-band]')];
    expect(bands.map((band) => band.dataset.band)).toEqual(['a', 'b', 'a']);
    expect(bands.map((band) => within(band).getAllByRole('button').length)).toEqual([1, 2, 1]);
    expect(within(bands[1]).getByRole('heading')).toHaveTextContent('Stint 2 · 2 stops');
    expect(within(bands[1]).getByRole('list', { name: 'Stint 2' })).toBeInTheDocument();
  });

  it('shows no stint headings and no bands without stints', () => {
    render(Itinerary, { props: { stops: [casa, assietta, briancon, home] } });

    expect(screen.queryAllByRole('heading')).toEqual([]);
    expect(document.querySelector('[data-band]')).toBeNull();
  });
});
