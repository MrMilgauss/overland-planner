// The step bar of the Road map screen (slice 12d, D559): the five phases in order, the current one marked; after a
// rebuild that was not applied the last step says "Not applied" in place of "Done".
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); one example per phase.
import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it } from 'vitest';
import RoadMapStepBar from './RoadMapStepBar.svelte';
import type { RoadMapPhase } from './roadMapView';

afterEach(cleanup);

describe('RoadMapStepBar', () => {
  it.each<[RoadMapPhase, string, string]>([
    ['map', 'Your map', 'Done'],
    ['choose', 'Choose changes', 'Done'],
    ['review', 'Review', 'Done'],
    ['applying', 'Applying', 'Done'],
    ['done', 'Done', 'Done'],
    ['failed', 'Not applied', 'Not applied'],
  ])('on %s marks "%s" and ends with "%s"', (phase, current, last) => {
    render(RoadMapStepBar, { props: { phase } });

    const bar = screen.getByRole('navigation', { name: 'Road map steps' });
    const steps = within(bar).getAllByRole('listitem');
    expect(steps.map((step) => step.textContent?.trim())).toEqual([
      'Your map',
      'Choose changes',
      'Review',
      'Applying',
      last,
    ]);
    const marked = steps.filter((step) => step.getAttribute('aria-current') === 'step');
    expect(marked).toHaveLength(1);
    expect(marked[0]).toHaveTextContent(current);
  });
});
