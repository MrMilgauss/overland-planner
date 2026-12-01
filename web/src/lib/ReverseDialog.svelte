<script lang="ts">
  // The reverse dialog (D395, D401, owner sketch D402): the only control that changes which way a trail is driven. It
  // says it in one sentence ("{name} will be driven FROM the {side} end ({height} m) TO ... Your route will be out of
  // date."; the compass side alone when an end has no height; a loop its new turning), with a small drawing and the
  // Today and After reversing boxes, and that the file added stays as it was. Cancel calls nothing; Reverse asks the
  // details dialog, which does the call and shows a refusal here (`problem`).
  import Modal from './Modal.svelte';
  import { directionText, reversedOrientation, willBeDrivenText } from './itemText';
  import type { ItemDetails } from './api';

  let {
    item,
    problem = '',
    onreverse,
    oncancel,
  }: {
    item: ItemDetails;
    problem?: string;
    onreverse: () => Promise<void>;
    oncancel: () => void;
  } = $props();

  let busy = $state(false);

  const orientation = $derived(item.orientation);
  const after = $derived(orientation === null ? null : reversedOrientation(orientation));
  const today = $derived(directionText(orientation, item));
  const afterText = $derived(
    after === null
      ? directionText(null, { entry: item.exit, exit: item.entry })
      : directionText(after, item),
  );

  // The drawing: each end placed by its compass side on a small box; the arrow goes the way it will be driven.
  const AT: Record<string, [number, number]> = {
    north: [110, 12],
    'north-east': [196, 16],
    east: [204, 46],
    'south-east': [196, 76],
    south: [110, 80],
    'south-west': [24, 76],
    west: [16, 46],
    'north-west': [24, 16],
  };
  const line = $derived.by(() => {
    if (after === null || after.turning !== null) return null;
    const [x1, y1] = AT[after.entry_side] ?? AT.west;
    const [x2, y2] = AT[after.exit_side] ?? AT.east;
    return `M${x1} ${y1} Q110 46 ${x2} ${y2}`;
  });

  async function reverse(): Promise<void> {
    if (busy) return;
    busy = true;
    try {
      await onreverse();
    } finally {
      busy = false;
    }
  }
</script>

<Modal title={`Reverse ${item.name}?`} onclose={oncancel}>
  <svg class="drawing" viewBox="0 0 220 92" aria-hidden="true" focusable="false">
    <defs>
      <marker
        id="reverse-arrow"
        viewBox="0 0 10 10"
        refX="8"
        refY="5"
        markerWidth="6"
        markerHeight="6"
        orient="auto-start-reverse"
      >
        <path d="M0 0L10 5L0 10z" fill="currentColor" />
      </marker>
    </defs>
    {#if line}
      <path
        d={line}
        fill="none"
        stroke="currentColor"
        stroke-width="3"
        marker-end="url(#reverse-arrow)"
      />
    {:else if after?.turning}
      <path
        d={after.turning === 'clockwise'
          ? 'M110 12 A34 34 0 1 1 76 46'
          : 'M110 12 A34 34 0 1 0 144 46'}
        fill="none"
        stroke="currentColor"
        stroke-width="3"
        marker-end="url(#reverse-arrow)"
      />
    {/if}
  </svg>
  <p class="sentence">{willBeDrivenText(item, orientation)}</p>
  <div class="boxes">
    <div class="box" role="group" aria-label="Today">
      <span class="label">Today</span>
      <span>{today}</span>
    </div>
    <div class="box after" role="group" aria-label="After reversing">
      <span class="label">After reversing</span>
      <span>{afterText}</span>
    </div>
  </div>
  <p class="note">The file you added stays as it was.</p>
  {#if problem}<p class="problem" role="alert">{problem}</p>{/if}
  <div class="buttons">
    <button type="button" onclick={oncancel}>Cancel</button>
    <button type="button" class="primary" disabled={busy} onclick={reverse}>Reverse</button>
  </div>
</Modal>

<style>
  .drawing {
    width: 100%;
    max-width: 14rem;
    height: auto;
    justify-self: center;
    color: var(--color-accent);
  }
  p {
    margin: 0;
  }
  .sentence {
    font-weight: 600;
  }
  .boxes {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr));
    gap: var(--space-2);
  }
  .box {
    display: grid;
    gap: var(--space-1);
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    background: var(--color-surface);
  }
  .box.after {
    border-color: var(--color-accent);
  }
  .label {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
    font-weight: 600;
  }
  .note {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .problem {
    padding: var(--space-2);
    border-radius: var(--radius-sm);
    background: var(--color-danger-bg);
    color: var(--color-danger-fg);
  }
  .buttons {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
  }
  .primary {
    background: var(--color-accent);
    color: var(--color-on-accent);
  }
</style>
