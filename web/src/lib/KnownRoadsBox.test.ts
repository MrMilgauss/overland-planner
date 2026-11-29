// The box "Roads the planner remembers" on the Road map screen (D356, D363): the total in its sub line, one row per trip
// with its count and a bin that asks "Forget?" in place, "Forget all" confirmed in place, what a forget removed, and the
// planner's refusal while a plan is being made. The fetch stub stands in for the planner (GET and DELETE
// /api/known-roads, DELETE /api/projects/{id}/known-roads).
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); the counts are property-tested on the server (15-03),
// one example per rule of the box here.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import KnownRoadsBox from './KnownRoadsBox.svelte';

const ALPI = { project_id: 'p1', name: 'Alpi Occidentali giugno 2027', roads: 4_110 };
const VALLE = { project_id: 'p2', name: 'Valle di Susa weekend', roads: 12 };
const REFUSED = 'A plan is being made. Forget the roads when it has finished.';

type Answer = { status: number; body: unknown };

/** `lists` are the answers to GET /api/known-roads in turn ('fail': a 500); a forget may be a pending promise. */
function planner(lists: unknown[], forgets: Record<string, Answer | Promise<Answer>> = {}) {
  const calls: string[] = [];
  let read = 0;
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      const key = `${init?.method ?? 'GET'} ${url}`;
      calls.push(key);
      if (key === 'GET /api/known-roads') {
        const body = lists[Math.min(read, lists.length - 1)];
        read += 1;
        if (body === 'fail') return new Response('{}', { status: 500 });
        return new Response(JSON.stringify(body));
      }
      const answer = (await forgets[key]) ?? {
        status: 404,
        body: { code: 'not_found', message: key },
      };
      return new Response(JSON.stringify(answer.body), { status: answer.status });
    }),
  );
  return calls;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function box(): Promise<HTMLElement> {
  const found = await screen.findByRole('region', { name: 'Roads the planner remembers' });
  await screen.findAllByRole('listitem');
  return found;
}

const rowOf = (name: string): HTMLElement =>
  screen.getAllByRole('listitem').find((li) => li.textContent?.includes(name)) as HTMLElement;

describe('KnownRoadsBox', () => {
  it('reads the total in its sub line and one row per trip, counts with en-GB thousands', async () => {
    planner([{ roads: 4_116, trips: [ALPI, VALLE] }]);
    render(KnownRoadsBox);

    const found = await box();
    expect(within(found).getByRole('heading')).toHaveTextContent('Roads the planner remembers');
    expect(found).toHaveTextContent(
      '4,116 roads between stops, kept so that planning again is quick. Forget them if a route looks wrong after the roads changed.',
    );
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    expect(rowOf(ALPI.name)).toHaveTextContent('4,110 roads');
    expect(rowOf(VALLE.name)).toHaveTextContent('12 roads');
  });

  it("forgets a trip's roads after Forget? is answered yes, and reads the rows again", async () => {
    const calls = planner(
      [
        { roads: 4_116, trips: [ALPI, VALLE] },
        { roads: 6, trips: [{ ...VALLE, roads: 6 }] },
      ],
      {
        'DELETE /api/projects/p1/known-roads': { status: 200, body: { forgotten: 4_110 } },
      },
    );
    render(KnownRoadsBox);
    await box();

    await fireEvent.click(screen.getByRole('button', { name: `Forget the roads of ${ALPI.name}` }));
    expect(rowOf(ALPI.name)).toHaveTextContent('Forget?');
    expect(calls).not.toContain('DELETE /api/projects/p1/known-roads');
    await fireEvent.click(
      screen.getByRole('button', { name: `Yes, forget the roads of ${ALPI.name}` }),
    );

    expect(await screen.findByRole('status')).toHaveTextContent(
      `Forgot 4,110 roads of ${ALPI.name}`,
    );
    expect(screen.getAllByRole('listitem')).toHaveLength(1);
    expect(rowOf(VALLE.name)).toHaveTextContent('6 roads');
  });

  it('keeps the roads when Keep them is pressed', async () => {
    const calls = planner([{ roads: 4_116, trips: [ALPI, VALLE] }]);
    render(KnownRoadsBox);
    await box();

    await fireEvent.click(screen.getByRole('button', { name: `Forget the roads of ${ALPI.name}` }));
    await fireEvent.click(within(rowOf(ALPI.name)).getByRole('button', { name: 'Keep them' }));

    expect(rowOf(ALPI.name)).toHaveTextContent('4,110 roads');
    expect(
      screen.getByRole('button', { name: `Forget the roads of ${ALPI.name}` }),
    ).toBeInTheDocument();
    expect(calls.filter((call) => call.startsWith('DELETE'))).toEqual([]);
  });

  it('forgets every road once Forget all is confirmed in place', async () => {
    planner(
      [
        { roads: 4_116, trips: [ALPI, VALLE] },
        { roads: 0, trips: [] },
      ],
      {
        'DELETE /api/known-roads': { status: 200, body: { forgotten: 4_116 } },
      },
    );
    render(KnownRoadsBox);
    await box();

    const all = screen.getByRole('button', { name: 'Forget all' });
    expect(all).toHaveClass('danger');
    await fireEvent.click(all);
    expect(screen.getByText('Forget all 4,116 roads?')).toBeInTheDocument();
    await fireEvent.click(screen.getByRole('button', { name: 'Yes' }));

    expect(await screen.findByRole('status')).toHaveTextContent('Forgot every road');
    expect(screen.queryAllByRole('listitem')).toHaveLength(0);
  });

  it('shows the refusal while a plan is being made and keeps the rows', async () => {
    planner([{ roads: 4_116, trips: [ALPI, VALLE] }], {
      'DELETE /api/known-roads': {
        status: 409,
        body: { code: 'plan_job_active', message: REFUSED },
      },
    });
    render(KnownRoadsBox);
    await box();

    await fireEvent.click(screen.getByRole('button', { name: 'Forget all' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Yes' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(REFUSED);
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
  });

  it('says one road, not one roads, in the sub line, the row, Forget all and what went', async () => {
    const ONE = { project_id: 'p3', name: 'Colle del Nivolet', roads: 1 };
    planner(
      [
        { roads: 1, trips: [ONE] },
        { roads: 0, trips: [] },
      ],
      {
        'DELETE /api/projects/p3/known-roads': { status: 200, body: { forgotten: 1 } },
      },
    );
    render(KnownRoadsBox);
    const found = await box();

    expect(found).toHaveTextContent('1 road between stops, kept so that planning again is quick.');
    expect(within(rowOf(ONE.name)).getByText('1 road')).toBeInTheDocument();
    await fireEvent.click(screen.getByRole('button', { name: 'Forget all' }));
    expect(screen.getByText('Forget 1 road?')).toBeInTheDocument();
    await fireEvent.click(screen.getByRole('button', { name: 'No' }));
    await fireEvent.click(screen.getByRole('button', { name: `Forget the roads of ${ONE.name}` }));
    await fireEvent.click(
      screen.getByRole('button', { name: `Yes, forget the roads of ${ONE.name}` }),
    );
    expect(await screen.findByRole('status')).toHaveTextContent(`Forgot 1 road of ${ONE.name}`);
  });

  it('holds every control still while a forget is on its way', async () => {
    let answer: (a: Answer) => void = () => {};
    const pending = new Promise<Answer>((resolve) => (answer = resolve));
    planner(
      [
        { roads: 4_116, trips: [ALPI, VALLE] },
        { roads: 12, trips: [VALLE] },
      ],
      {
        'DELETE /api/projects/p1/known-roads': pending,
      },
    );
    render(KnownRoadsBox);
    const found = await box();

    await fireEvent.click(screen.getByRole('button', { name: `Forget the roads of ${ALPI.name}` }));
    await fireEvent.click(
      screen.getByRole('button', { name: `Yes, forget the roads of ${ALPI.name}` }),
    );

    const buttons = within(found).getAllByRole('button');
    expect(buttons.map((b) => b.getAttribute('aria-label') ?? b.textContent)).toEqual([
      `Yes, forget the roads of ${ALPI.name}`,
      'Keep them',
      `Forget the roads of ${VALLE.name}`,
      'Forget all',
    ]);
    for (const b of buttons) expect(b).toBeDisabled();
    answer({ status: 200, body: { forgotten: 4_104 } });
    expect(await screen.findByRole('status')).toHaveTextContent('Forgot 4,104 roads');
    for (const b of within(found).getAllByRole('button')) expect(b).toBeEnabled();
  });

  it('shows no old rows when the rows cannot be read again after a forget', async () => {
    planner([{ roads: 4_116, trips: [ALPI, VALLE] }, 'fail'], {
      'DELETE /api/projects/p1/known-roads': { status: 200, body: { forgotten: 4_104 } },
    });
    render(KnownRoadsBox);
    const found = await box();

    await fireEvent.click(screen.getByRole('button', { name: `Forget the roads of ${ALPI.name}` }));
    await fireEvent.click(
      screen.getByRole('button', { name: `Yes, forget the roads of ${ALPI.name}` }),
    );

    expect(await screen.findByRole('status')).toHaveTextContent(
      `Forgot 4,104 roads of ${ALPI.name}`,
    );
    expect(found).toHaveTextContent('The planner could not say which roads it remembers.');
    expect(screen.queryAllByRole('listitem')).toHaveLength(0);
    expect(within(found).queryByRole('button')).not.toBeInTheDocument();
  });

  it('offers no Forget all when nothing is remembered', async () => {
    planner([{ roads: 0, trips: [] }]);
    render(KnownRoadsBox);

    const found = await screen.findByRole('region', { name: 'Roads the planner remembers' });
    expect(await within(found).findByText(/^0 roads between stops/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Forget all' })).not.toBeInTheDocument();
  });
});
