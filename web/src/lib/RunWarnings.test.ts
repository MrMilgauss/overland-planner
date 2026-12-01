// The Warnings section of Your route (D394, owner sketch D402): closed, an amber count beside its title, one line
// "{name}: {text}" per warning of the run's report; absent when the report has none or predates them (null).
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); one example per state.
import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it } from 'vitest';
import RunWarnings from './RunWarnings.svelte';

afterEach(cleanup);

describe('RunWarnings', () => {
  it('lists each warning as "{name}: {text}" under a closed Warnings section with its count', () => {
    render(RunWarnings, {
      warnings: [
        {
          item_id: 'a',
          name: 'Colle della Lombarda',
          text: 'jump of 14.8 km between points 214 and 215',
        },
        {
          item_id: 'b',
          name: 'Briancon centro',
          text: "Possible duplicate of 'Briancon' (30 m away)",
        },
      ],
    });
    const section = screen.getByRole('group', { name: 'Warnings' });
    expect(section).not.toHaveAttribute('open');
    expect(within(section).getByLabelText('2 warnings')).toHaveTextContent('2');
    expect(
      within(section)
        .getAllByRole('listitem', { hidden: true })
        .map((li) => li.textContent),
    ).toEqual([
      'Colle della Lombarda: jump of 14.8 km between points 214 and 215',
      "Briancon centro: Possible duplicate of 'Briancon' (30 m away)",
    ]);
  });

  it.each([[null], [undefined], [[]]])('shows no section when the warnings are %j', (warnings) => {
    render(RunWarnings, { warnings });
    expect(screen.queryByRole('group', { name: 'Warnings' })).toBeNull();
  });
});
