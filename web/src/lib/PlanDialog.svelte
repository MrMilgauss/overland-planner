<script lang="ts">
  // The dialog that asks what to plan for (card t-1224). A press on "Plan the route" opens it with the goal the trip
  // holds already chosen; "Start planning" hands that goal to the page, which keeps it with the trip and starts the
  // plan. A refusal of the planner is shown here, verbatim, and the dialog stays open with the choice as it was.
  // Cancel, the ✕ and the Escape key (Modal's) write nothing at all, and they wait while a plan is starting, so
  // a refusal of the planner always reaches the reader.
  import { untrack } from 'svelte';
  import Modal from './Modal.svelte';
  import { failureText, type CornerSurface, type Objective } from './api';
  import { OBJECTIVES } from './objectives';

  // What the dialog asks and what it answers when the trip cannot be planned yet; the reason is in the words the
  // trip page uses for a missing Start, which is the other anchor of the same family.
  const QUESTION = 'What should the planner plan for?';
  const NEEDS_AN_END = 'Set an End: press E on a place.';
  // What the planner reads as an extra-time limit (K13, D6): whole percent from 0 to 200, 50 when the trip never said.
  const LOWEST_PCT = 0;
  const HIGHEST_PCT = 200;
  const DEFAULT_EXTRA_PCT = 50;
  // The surface question, asked for Most corners alone (D58). Paved only is what a trip that never answered shows,
  // and the answers say what the planner does, never what it can promise about a road.
  const SURFACE_QUESTION = 'May the planner use unpaved roads?';
  const SURFACES: ReadonlyArray<[CornerSurface, string, string]> = [
    ['paved_only', 'Paved only', 'Paved roads wherever the planner finds one.'],
    ['unpaved_allowed', 'Unpaved allowed', 'Gravel and dirt roads may be used.'],
  ];

  let {
    objective,
    cornerExtraPct = DEFAULT_EXTRA_PCT,
    cornerSurface = 'paved_only',
    hasEnd = true,
    onstart,
    onclose,
  }: {
    /** The goal the trip holds: the one already chosen when the dialog opens. */
    objective: Objective;
    /** The extra driving time the trip allows Most corners, as whole percent: the answer already in the box. */
    cornerExtraPct?: number;
    /** Whether the trip lets Most corners use unpaved roads: the answer already chosen. */
    cornerSurface?: CornerSurface;
    /** Whether the trip has an End. Without one no plan can be made, so the dialog says so and starts nothing. */
    hasEnd?: boolean;
    /** Keeps the chosen goal and, with Most corners, its extra time, then starts the plan; it rejects with the
     * planner's refusal. */
    onstart: (goal: Objective, cornerExtraPct: number, surface: CornerSurface) => Promise<void>;
    onclose: () => void;
  } = $props();

  // The goal the trip held when the dialog opened; the dialog is unmounted when it closes, so a choice
  // that was left behind never comes back.
  let chosen = $state<Objective>(untrack(() => objective));
  let extra = $state<number>(untrack(() => cornerExtraPct));
  let surface = $state<CornerSurface>(untrack(() => cornerSurface));
  let starting = $state(false); // the press is under way: a second one starts no second plan
  let problem = $state('');

  // The extra time is a whole number of percent from 0 to 200, as the planner reads it; anything else is refused
  // here, so the reader is told before a plan is asked for instead of reading the planner's refusal.
  const extraIsWhole = $derived(
    Number.isInteger(extra) && extra >= LOWEST_PCT && extra <= HIGHEST_PCT,
  );
  const asksExtra = $derived(chosen === 'corners');
  const uid = $props.id(); // the question introduces the goals and the reason describes the blocked button

  // The dialog is left only when no plan is starting: a press that closed it mid-flight would take the planner's
  // refusal with it, and the reader would be left with no message and no plan.
  function leave(): void {
    if (!starting) onclose();
  }

  async function start(): Promise<void> {
    if (starting || !hasEnd) return;
    if (asksExtra && !extraIsWhole) {
      problem = `Give the extra driving time as a whole number of percent, from ${LOWEST_PCT} to ${HIGHEST_PCT}.`;
      return;
    }
    starting = true;
    problem = '';
    try {
      await onstart(chosen, extra, surface);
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
  <p id={`${uid}-question`} class="question">{QUESTION}</p>
  <div class="goals" role="radiogroup" aria-labelledby={`${uid}-question`}>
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
  {#if asksExtra}
    <div class="extra" role="radiogroup" aria-labelledby={`${uid}-surface`}>
      <p id={`${uid}-surface`} class="question">{SURFACE_QUESTION}</p>
      {#each SURFACES as [value, label, says] (value)}
        <label class="surface">
          <input type="radio" name="plan-surface" {value} aria-label={label} bind:group={surface} />
          <span>{label}<small>{says}</small></span>
        </label>
      {/each}
    </div>
  {/if}
  {#if !hasEnd}
    <p id={`${uid}-blocked`} class="blocked">{NEEDS_AN_END}</p>
  {/if}
  <div class="actions">
    <button
      type="button"
      class="primary"
      disabled={starting || !hasEnd}
      aria-describedby={hasEnd ? undefined : `${uid}-blocked`}
      onclick={start}
    >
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
  .question {
    margin: 0;
  }
  .blocked {
    margin: 0;
    color: var(--color-text-muted);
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
  .surface {
    display: flex;
    gap: var(--space-2);
    align-items: center;
    min-height: 2.75rem;
    padding: 0 var(--space-2);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
  }
  .surface input {
    width: 1.25rem;
    height: 1.25rem;
  }
  .surface small {
    display: block;
    color: var(--color-text-muted);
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
