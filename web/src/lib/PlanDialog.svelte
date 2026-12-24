<script lang="ts">
  // The dialog that asks what to plan for (card t-1224). A press on "Plan the route" opens it with the goal the trip
  // holds already chosen; "Start planning" hands that goal to the page, which keeps it with the trip and starts the
  // plan. A refusal of the planner is shown here, verbatim, and the dialog stays open with the choice as it was.
  // Cancel, the ✕ and the Escape key (Modal's) write nothing at all, and they wait while a plan is starting, so
  // a refusal of the planner always reaches the reader.
  import { untrack } from 'svelte';
  import Modal from './Modal.svelte';
  import { failureText, type Objective } from './api';

  let {
    objective,
    onstart,
    onclose,
  }: {
    /** The goal the trip holds: the one already chosen when the dialog opens. */
    objective: Objective;
    /** Keeps the chosen goal with the trip and starts the plan; it rejects with the planner's refusal. */
    onstart: (goal: Objective) => Promise<void>;
    onclose: () => void;
  } = $props();

  const GOALS: [Objective, string][] = [
    ['distance', 'Shortest distance'],
    ['time', 'Shortest time'],
  ];

  // The goal the trip held when the dialog opened; the dialog is unmounted when it closes, so a choice
  // that was left behind never comes back.
  let chosen = $state<Objective>(untrack(() => objective));
  let starting = $state(false); // the press is under way: a second one starts no second plan
  let problem = $state('');

  // The dialog is left only when no plan is starting: a press that closed it mid-flight would take the planner's
  // refusal with it, and the reader would be left with no message and no plan.
  function leave(): void {
    if (!starting) onclose();
  }

  async function start(): Promise<void> {
    if (starting) return;
    starting = true;
    problem = '';
    try {
      await onstart(chosen);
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
    {#each GOALS as [value, label] (value)}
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
  label {
    display: flex;
    gap: var(--space-2);
    align-items: center;
    min-height: 2.75rem;
    padding: 0 var(--space-2);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
  }
  input {
    width: 1.25rem;
    height: 1.25rem;
  }
  .actions {
    display: grid;
    gap: var(--space-2);
  }
  .actions button {
    min-height: 2.75rem;
  }
</style>
