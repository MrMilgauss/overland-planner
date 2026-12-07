<script lang="ts">
  // "Plan history" (D493, D495, D499, D503; sketch v1 section 3): every plan of the trip, newest first, from the run list
  // the panel already reads (no second read, no road map: D513 2). One fixed-height row per plan (rows never grow): its
  // name (planWhen); its km and time, "Route ready" for a route stored before its totals, or the sentences it stored of
  // its failure, cut with "…" and whole in the title; on the right only the marks that apply: "Couldn't plan" in red,
  // "N to check", "not fully optimised", "on show". A press opens that plan; the row on show only closes the dialog.
  import Modal from './Modal.svelte';
  import { durationText } from './duration';
  import { legKmText } from './legKm';
  import { storedFailureSentences } from './planState';
  import { planWhen } from './planWhen';
  import type { NotFullyOptimised, PlanRun } from './api';

  let {
    runs,
    shownId,
    onopen,
    onclose,
  }: {
    /** The trip's runs as the run list serves them (D499). */
    runs: PlanRun[];
    /** The plan on show in the panel, if any. */
    shownId: string | undefined;
    onopen: (runId: string) => void;
    onclose: () => void;
  } = $props();

  type Listed = PlanRun & { not_fully_optimised?: NotFullyOptimised | null };
  type Row = { id: string; when: string; sub: string; cut: boolean; marks: [string, string][] };

  function rowOf(run: Listed): Row {
    const failed = run.status === 'failed';
    const figures =
      run.total_km != null && run.total_s != null
        ? `${legKmText(run.total_km)} · ${durationText(run.total_s)}`
        : 'Route ready';
    const marks: [string, string][] = [];
    if (failed) marks.push(['fail', "Couldn't plan"]);
    if (run.to_check) marks.push(['pill', `${run.to_check} to check`]);
    if (run.not_fully_optimised) marks.push(['tag', 'not fully optimised']);
    if (run.id === shownId) marks.push(['pill', 'on show']);
    return {
      id: run.id,
      when: run.created_at ? planWhen(run.created_at) : '',
      sub: failed ? storedFailureSentences(run.failure).join(' ') : figures,
      cut: failed,
      marks,
    };
  }

  const rows = $derived([...runs].sort((a, b) => b.number - a.number).map(rowOf));

  function press(id: string): void {
    if (id === shownId) onclose();
    else onopen(id);
  }
</script>

<Modal title="Plan history" {onclose}>
  <ul>
    {#each rows as row (row.id)}
      <li>
        <button
          type="button"
          class="hrow"
          class:current={row.id === shownId}
          onclick={() => press(row.id)}
        >
          <span class="text">
            <span class="when">{row.when}</span>
            <span class="sub" class:cut={row.cut} title={row.cut ? row.sub : undefined}
              >{row.sub}</span
            >
          </span>
          <span class="marks">
            {#each row.marks as [kind, text] (text)}
              <span class="mark {kind}">{text}</span>
            {/each}
          </span>
        </button>
      </li>
    {/each}
  </ul>
</Modal>

<style>
  ul {
    display: grid;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  /* One fixed height per row: the text is cut, never wrapped (the owner: rows never grow). */
  .hrow {
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: var(--space-2);
    align-items: center;
    width: 100%;
    height: 3.25rem;
    padding: 0 var(--space-2);
    border: 0;
    border-bottom: 1px solid var(--color-border);
    border-radius: 0;
    background: transparent;
    color: var(--color-text);
    font: inherit;
    text-align: left;
  }
  .hrow:hover,
  .hrow.current {
    background: var(--color-surface);
  }
  .text {
    display: grid;
    min-width: 0;
  }
  .when {
    font-weight: 600;
  }
  .when,
  .sub {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .sub {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .marks {
    display: inline-flex;
    gap: var(--space-1);
  }
  .mark {
    padding: 0 var(--space-1);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    font-size: var(--text-sm);
    white-space: nowrap;
  }
  .mark.tag {
    border-color: var(--color-warning-fg);
    background: var(--color-warning-bg);
    color: var(--color-warning-fg);
    font-weight: 600;
  }
  .mark.fail {
    border-color: var(--color-danger-fg);
    background: var(--color-danger-bg);
    color: var(--color-danger-fg);
    font-weight: 600;
  }
</style>
