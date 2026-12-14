<script lang="ts">
  // Applying (slice 12d, D559, D562): a change planned or being built. When it started and should be ready (or when it is
  // planned for), what is applied, the four steps each with the time it ended, the current step's progress (the
  // download's bytes with a bar, the build's minutes left), the screen locked, and Cancel, which keeps the current map
  // (D565, D570): a running rebuild is asked to stop (202, being stopped); during the switch it is too late (D573), and a
  // Cancel the planner refuses with too_late_to_stop says the same. Every figure is the planner's answer; only the
  // minutes left are counted from the clock (12c rule).
  import { PlannerError, failureText, type RoadMapChange } from './api';
  import { downloadPercent, downloadText } from './roadMapDraft';
  import {
    applyingSteps,
    plannedText,
    remainingText,
    reviewLines,
    sizeText,
    startedLine,
    type RebuildStep,
  } from './roadMapView';

  let {
    change,
    downloadBytes,
    backAt,
    now,
    piOffset,
    cancel,
  }: {
    change: RoadMapChange;
    /** The download Review gave for this change, while this page knows it. */
    downloadBytes: number | null;
    backAt: string | null;
    now: number;
    piOffset: number;
    cancel: () => Promise<'stopping' | 'ended'>;
  } = $props();

  const TOO_LATE = 'Too late to cancel: the new map is ready in a moment.';
  // Never promises the stop: one that reaches the Pi just as the new map is switched in comes too late (D573).
  const STOPPING =
    'Stopping the rebuild... If the new map is already being switched in, it will finish.';

  let stopping = $state(false);
  let refusedTooLate = $state(false);
  let refusal = $state('');

  const running = $derived(change.state === 'running');
  const steps = $derived(applyingSteps(change));
  const tooLate = $derived(refusedTooLate || (running && change.step === 'switching'));
  const lines = $derived(reviewLines(change, {}));
  const download = $derived(change.download ?? null);
  const percent = $derived(
    downloadPercent(download?.done_bytes ?? null, download?.total_bytes ?? null),
  );

  function label(step: RebuildStep): string {
    if (step === 'checking') return 'Check room on the Pi';
    if (step === 'building') return 'Build the new map, planning paused';
    if (step === 'switching') return 'Switch to the new map';
    const bytes = download?.total_bytes ?? change.download_bytes ?? downloadBytes;
    return bytes === null ? 'Download the map data' : `Download ${sizeText(bytes)}`;
  }

  async function pressCancel(): Promise<void> {
    refusal = '';
    try {
      if ((await cancel()) === 'stopping') stopping = true;
    } catch (error) {
      if (error instanceof PlannerError && error.code === 'too_late_to_stop') refusedTooLate = true;
      else refusal = failureText(error);
    }
  }
</script>

<section aria-label="Applying">
  <h2>{running ? 'Applying your changes' : 'Changes planned'}</h2>
  {#if running}
    <p>
      {change.started_at
        ? startedLine(change.started_at, change.ready_about ?? null)
        : 'The rebuild has started'}
    </p>
  {:else}
    <p>{plannedText(change.start_at, piOffset)}</p>
  {/if}
  {#if lines.length > 0}
    <ul aria-label="What is applied">
      {#each lines as line (line)}
        <li>{line}</li>
      {/each}
    </ul>
  {:else}
    <p>Fresh map data for the same regions</p>
  {/if}
  <p class="muted">You can close this page; the Pi carries on</p>

  <ol aria-label="Rebuild steps">
    {#each steps as { step, mark, done } (step)}
      <li class={mark} aria-current={mark === 'current' ? 'step' : undefined}>
        <span>{label(step)}</span>
        {#if done}<span class="muted">{done}</span>{/if}
        {#if mark === 'current' && step === 'downloading'}
          <span class="progress">
            <span>{downloadText(download?.done_bytes ?? null, download?.total_bytes ?? null)}</span>
            {#if percent !== null}
              <span
                class="bar"
                role="progressbar"
                aria-label="Download"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={percent}
                style:--done={`${percent}%`}
              ></span>
            {/if}
          </span>
        {:else if mark === 'current' && step === 'building'}
          <span class="progress">{remainingText(step, backAt, now)}</span>
        {/if}
      </li>
    {/each}
  </ol>

  <p>Region changes are locked until this finishes.</p>
  {#if tooLate}
    <p role="status">{TOO_LATE}</p>
  {:else if stopping}
    <p role="status">{STOPPING}</p>
  {:else}
    <div class="cancel">
      <button type="button" onclick={pressCancel}>Cancel</button>
      <span class="muted">Cancelling keeps your current map</span>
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
  h2 {
    margin: 0 0 var(--space-2);
  }
  p {
    margin: var(--space-2) 0;
  }
  ul,
  ol {
    display: grid;
    gap: var(--space-2);
    margin: var(--space-2) 0;
    padding: 0;
    list-style: none;
  }
  ol li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    color: var(--color-text-muted);
  }
  ol li::before {
    content: '\25CB';
  }
  ol li.done::before {
    content: '\2713';
    color: var(--color-success-fg);
  }
  ol li.current {
    color: var(--color-text);
    font-weight: 600;
  }
  ol li.current::before {
    content: '\25CF';
    color: var(--color-info-fg);
  }
  .progress {
    display: flex;
    flex: 1 1 100%;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    font-weight: 400;
  }
  .bar {
    flex: 1 1 8rem;
    height: 0.5rem;
    border-radius: var(--radius-md);
    background: linear-gradient(
      to right,
      var(--color-info-fg) var(--done),
      var(--color-border) var(--done)
    );
  }
  .cancel {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
  .muted {
    color: var(--color-text-muted);
  }
</style>
