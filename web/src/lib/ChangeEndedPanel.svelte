<script lang="ts">
  // Done and Not applied (slice 12d, D559, D563, D564): how the last change ended, until Marco acts on it. Done says the
  // road map is updated with the regions now served, their size, the new map date and how long the change took, and
  // "See road map". Not applied says the planner's reason word for word, that the current map is untouched, the change
  // kept, and "Try again", "Edit changes", "Discard changes". Closing is the planner's (so every device agrees); the
  // panel only calls back, and says a refusal in the planner's words.
  import {
    failureText,
    type LastRoadMapChange,
    type RoadMapChange,
    type ServedRoadMap,
  } from './api';
  import { mapDateText, resultOf, reviewLines, sizeText, tookText } from './roadMapView';

  let {
    change,
    served,
    lastChange,
    seeMap,
    tryAgain,
    edit,
    discard,
  }: {
    change: RoadMapChange;
    served: ServedRoadMap['served'];
    lastChange: LastRoadMapChange | null;
    seeMap: () => Promise<void>;
    tryAgain: () => Promise<void>;
    edit: () => void;
    discard: () => Promise<void>;
  } = $props();

  let refusal = $state('');
  let busy = $state(false);

  const done = $derived(change.state === 'done');
  const reason = $derived(resultOf(change)?.text ?? '');
  const lines = $derived(reviewLines(change, {}));
  const took = $derived(lastChange ? tookText(lastChange) : '');

  async function act(action: () => Promise<void>): Promise<void> {
    refusal = '';
    busy = true;
    try {
      await action();
    } catch (error) {
      refusal = failureText(error);
    } finally {
      busy = false;
    }
  }

  const where = (name: string, parent: string | null, bytes: number | null): string =>
    [name, parent, sizeText(bytes)].filter((part) => part !== null && part !== '').join(', ');
</script>

<section aria-label="Rebuild result" class={done ? 'done' : 'failed'}>
  {#if done}
    <h2>Road map updated</h2>
    <p>
      {served.regions.length}
      {served.regions.length === 1 ? 'region' : 'regions'} · {sizeText(served.total_bytes)}
    </p>
    <ul aria-label="Loaded regions">
      {#each served.regions as region (region.key)}
        <li>{where(region.name, region.parent_name, region.bytes)}</li>
      {/each}
    </ul>
    {#if served.map_date}
      <p>Map data: {mapDateText(served.map_date)}</p>
    {/if}
    {#if took}
      <p class="muted">The rebuild {took}</p>
    {/if}
    <div class="actions">
      <button type="button" class="primary" disabled={busy} onclick={() => act(seeMap)}>
        See road map
      </button>
    </div>
  {:else}
    <h2>Changes not applied</h2>
    <p role="alert">{reason}</p>
    <p>Your current map is untouched</p>
    {#if lines.length > 0}
      <ul aria-label="The change kept">
        {#each lines as line (line)}
          <li>{line}</li>
        {/each}
      </ul>
    {:else}
      <p>Fresh map data for the same regions</p>
    {/if}
    <div class="actions">
      <button type="button" class="primary" disabled={busy} onclick={() => act(tryAgain)}>
        Try again
      </button>
      {#if lines.length > 0}
        <button type="button" disabled={busy} onclick={edit}>Edit changes</button>
      {/if}
      <button type="button" disabled={busy} onclick={() => act(discard)}>Discard changes</button>
    </div>
  {/if}
  {#if refusal}
    <p role="alert">{refusal}</p>
  {/if}
</section>

<style>
  section {
    margin: var(--space-4) 0;
    padding: var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }
  section.failed {
    border-color: var(--color-warning-fg);
  }
  h2 {
    margin: 0 0 var(--space-2);
  }
  p {
    margin: var(--space-2) 0;
  }
  ul {
    display: grid;
    gap: var(--space-2);
    margin: var(--space-2) 0;
    padding: 0;
    list-style: none;
    overflow-wrap: anywhere;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }
  .muted {
    color: var(--color-text-muted);
  }
</style>
