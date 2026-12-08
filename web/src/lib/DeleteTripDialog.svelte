<script lang="ts">
  // Delete a trip (D526, D528, D540, D543): what goes, with the counts read when the dialog opens ("Counting…"
  // meanwhile, no numbers when a read fails, so the trip can still be deleted), what stays, Cancel first. A refusal is
  // the planner's sentence in red here, and the dialog stays open.
  import Modal from './Modal.svelte';
  import { deleteProject, failureText, listItems, listPlanRuns } from './api';

  let {
    project,
    onclose,
    ondeleted,
  }: {
    project: { id: string; name: string };
    onclose: () => void;
    ondeleted: () => void;
  } = $props();

  type Count = number | null | undefined; // undefined: still reading; null: the read failed
  let places = $state<Count>(undefined);
  let trails = $state<Count>(undefined);
  let plans = $state<Count>(undefined);
  let refusal = $state('');
  let busy = $state(false);

  // svelte-ignore state_referenced_locally
  const id = project.id;
  listItems(id).then(
    (items) => {
      places = items.filter((item) => item.type === 'poi').length;
      trails = items.filter((item) => item.type === 'track').length;
    },
    () => {
      places = null;
      trails = null;
    },
  );
  listPlanRuns(id).then(
    (runs) => (plans = runs.length),
    () => (plans = null),
  );

  const counting = $derived(places === undefined || plans === undefined);
  const counted = (n: number, one: string, many: string): string => `${n} ${n === 1 ? one : many}`;
  const what = $derived(
    `This deletes the trip for good: its ${
      typeof places === 'number' && typeof trails === 'number'
        ? `${counted(places, 'place', 'places')} and ${counted(trails, 'trail', 'trails')}`
        : 'places and trails'
    }, its ${typeof plans === 'number' ? counted(plans, 'plan', 'plans') : 'plans'} with their History and stints.`,
  );

  async function remove(): Promise<void> {
    refusal = '';
    busy = true;
    try {
      await deleteProject(id);
      ondeleted();
    } catch (error) {
      refusal = failureText(error);
    } finally {
      busy = false;
    }
  }
</script>

<Modal title={`Delete "${project.name}"?`} {onclose}>
  {#if counting}
    <p aria-busy="true">Counting…</p>
  {:else}
    <p>{what}</p>
  {/if}
  <p>Roads the planner already knows stay: other trips use them too.</p>
  <p><strong>This cannot be undone.</strong></p>
  {#if refusal}
    <p role="alert">{refusal}</p>
  {/if}
  <div class="actions">
    <button type="button" data-autofocus onclick={onclose}>Cancel</button>
    <button type="button" class="danger" disabled={busy} onclick={remove}>Delete trip</button>
  </div>
</Modal>

<style>
  p {
    margin: 0;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: var(--space-2);
  }
</style>
