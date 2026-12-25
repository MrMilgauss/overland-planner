<script lang="ts">
  // The dialog that asks what to plan for (card t-1224). A press on "Plan the route" opens it with the goal the trip
  // holds already chosen; "Start planning" hands that goal to the page, which keeps it with the trip and starts the
  // plan. A refusal of the planner is shown here, verbatim, and the dialog stays open with the choice as it was.
  // Cancel, the ✕ and the Escape key (Modal's) write nothing at all, and they wait while a plan is starting, so
  // a refusal of the planner always reaches the reader.
  import { untrack } from 'svelte';
  import Modal from './Modal.svelte';
  import { failureText, type Objective } from './api';
  import { OBJECTIVES } from './objectives';

  // What the planner reads as an extra-time limit (K13, D6): whole percent from 0 to 200, 50 when the trip never said.
  const LOWEST_PCT = 0;
  const HIGHEST_PCT = 200;
  const DEFAULT_EXTRA_PCT = 50;

  let {
    objective,
    cornerExtraPct = DEFAULT_EXTRA_PCT,
    onstart,
    onclose,
  }: {
    /** The goal the trip holds: the one already chosen when the dialog opens. */
    objective: Objective;
    /** The extra driving time the trip allows Most corners, as whole percent: the answer already in the box. */
    cornerExtraPct?: number;
    /** Keeps the chosen goal and, with Most corners, its extra time, then starts the plan; it rejects with the
     * planner's refusal. */
    onstart: (goal: Objective, cornerExtraPct: number) => Promise<void>;
    onclose: () => void;
  } = $props();

  // The goal the trip held when the dialog opened; the dialog is unmounted when it closes, so a choice
  // that was left behind never comes back.
  let chosen = $state<Objective>(untrack(() => objective));
  let extra = $state<number>(untrack(() => cornerExtraPct));
  let starting = $state(false); // the press is under way: a second one starts no second plan
  let problem = $state('');

  // The extra time is a whole number of percent from 0 to 200, as the planner reads it; anything else is refused
  // here, so the reader is told before a plan is asked for instead of reading the planner's refusal.
  const extraIsWhole = $derived(
    Number.isInteger(extra) && extra >= LOWEST_PCT && extra <= HIGHEST_PCT,
  );
  const asksExtra = $derived(chosen === 'corners');

  // The dialog is left only when no plan is starting: a press that closed it mid-flight would take the planner's
  // refusal with it, and the reader would be left with no message and no plan.
  function leave(): void {
    if (!starting) onclose();
  }

  async function start(): Promise<void> {
    if (starting) return;
    if (asksExtra && !extraIsWhole) {
      problem = `Give the extra driving time as a whole number of percent, from ${LOWEST_PCT} to ${HIGHEST_PCT}.`;
      return;
    }
    starting = true;
    problem = '';
    try {
      await onstart(chosen, extra);
    } catch (error) {
      problem = failureText(error);
      starting = false;
    }
  }
</script>

<Modal title="Plan the route" onclose={leave}>
  {#if problem}
    <p role="alert">{problem}</p>
  {/if}
  <div class="goals" role="radiogroup" aria-label="Plan for">
    {#each OBJECTIVES as [value, label] (value)}
      <label>
        <input
          type="radio"
          name="plan-goal"
          {value}
          aria-label={label}
          data-autofocus={chosen === value ? true : undefined}
          bind:group={chosen}
        />
        <span>{label}</span>
      </label>
    {/each}
  </div>
  {#if asksExtra}
    <div class="extra">
      <label for="corner-extra">
        How much longer than the fastest route may the whole trip take?
      </label>
      <div class="percent">
        <input
          id="corner-extra"
          type="number"
          min={LOWEST_PCT}
          max={HIGHEST_PCT}
          step="1"
          inputmode="numeric"
          bind:value={extra}
        />
        <span>% more driving time</span>
      </div>
    </div>
  {/if}
  <div class="actions">
    <button type="button" class="primary" disabled={starting} onclick={start}>
      Start planning
    </button>
    <button type="button" onclick={leave}>Cancel</button>
  </div>
</Modal>

<style>
  /* One goal per row, each row a touch target of its own (D264: at least 44 px high on a phone). */
  .goals {
    display: grid;
    gap: var(--space-2);
  }
  .goals label {
    display: flex;
    gap: var(--space-2);
    align-items: center;
    min-height: 2.75rem;
    padding: 0 var(--space-2);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
  }
  .goals input {
    width: 1.25rem;
    height: 1.25rem;
  }
  .extra {
    display: grid;
    gap: var(--space-2);
  }
  .percent {
    display: flex;
    gap: var(--space-2);
    align-items: center;
  }
  .percent input {
    width: 5rem;
    min-height: 2.75rem;
  }
  .actions {
    display: grid;
    gap: var(--space-2);
  }
  .actions button {
    min-height: 2.75rem;
  }
</style>
