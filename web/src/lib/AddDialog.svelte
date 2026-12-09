<script lang="ts">
  // The one Add control of Build the trip (D283, D375): the Add button opens a small dialog over the page. Marco picks
  // one of three ways ("Search for a place", "Enter coordinates", "Add a GPX file"), fills that one step and presses
  // Add: for a place the dialog closes and the item is in the trip (with or without a near-place warning, D402); for
  // GPX files it ends on the result step (ImportResult, D399): what each file brought, Done its only button, so nothing
  // can be added twice. Cancel, Close (×) and Escape leave at any step and add nothing; Back returns to the three ways. A refusal of the planner stays in the dialog in its own words. Nothing of
  // it is left on the page once it is closed. The page does the calls (`onupload`, `onplace`); each rejects on a refusal.
  import { tick } from 'svelte';
  import { failureText, type ImportOutcome, type NewPlace } from './api';
  import CoordinatesForm from './CoordinatesForm.svelte';
  import ImportResult, { resultTitle } from './ImportResult.svelte';
  import PlaceSearchForm from './PlaceSearchForm.svelte';

  let {
    onupload,
    onplace,
    placeSearch = false,
    disabled = false,
  }: {
    onupload: (files: File[]) => Promise<ImportOutcome>;
    onplace: (place: NewPlace) => Promise<unknown>;
    /** The map settings offer place search; without it "Search for a place" is shown greyed with the reason. */
    placeSearch?: boolean;
    disabled?: boolean;
  } = $props();

  type Step = 'choose' | 'search' | 'coordinates' | 'gpx' | 'result';
  const TITLES: Record<Exclude<Step, 'result'>, string> = {
    choose: 'Add to your trip',
    search: 'Search for a place',
    coordinates: 'Enter coordinates',
    gpx: 'Add a GPX file',
  };

  let step = $state<Step | undefined>(); // undefined: the dialog is closed
  let opener = $state<HTMLButtonElement | undefined>();
  let box = $state<HTMLDivElement | undefined>();
  let files = $state<File[]>([]);
  let problem = $state('');
  let busy = $state(false);
  let outcome = $state<{ imported: ImportOutcome; files: number } | undefined>();
  const title = $derived(
    step === 'result' && outcome
      ? resultTitle(outcome.imported, outcome.files)
      : TITLES[(step ?? 'choose') as Exclude<Step, 'result'>],
  );

  async function go(next: Step): Promise<void> {
    step = next;
    problem = '';
    files = [];
    await tick();
    box?.querySelector<HTMLElement>('.body input, .body button:not([disabled])')?.focus();
  }

  function close(): void {
    if (busy) return; // an add in flight is not left half done
    step = undefined;
    problem = '';
    files = [];
    outcome = undefined;
    opener?.focus();
  }

  /** The item is in the trip: the dialog goes. A refusal rejects and the step shows it. */
  async function done(action: () => Promise<unknown>): Promise<void> {
    await action();
    step = undefined;
    opener?.focus();
  }

  async function upload(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (busy || files.length === 0) return;
    busy = true;
    problem = '';
    try {
      outcome = { imported: await onupload(files), files: files.length };
      busy = false;
      await go('result');
    } catch (error) {
      problem = failureText(error);
    } finally {
      busy = false;
    }
  }

  // Tab stays inside the dialog while it is open.
  function keydown(event: KeyboardEvent): void {
    if (step === undefined) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      close();
      return;
    }
    if (event.key !== 'Tab' || !box) return;
    const stops = [
      ...box.querySelectorAll<HTMLElement>('button:not([disabled]), input:not([disabled])'),
    ];
    if (stops.length === 0) return;
    const [first, last] = [stops[0], stops[stops.length - 1]];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }
</script>

<svelte:window onkeydown={keydown} />

<button
  type="button"
  class="opener"
  bind:this={opener}
  aria-haspopup="dialog"
  {disabled}
  onclick={() => go('choose')}
>
  Add
</button>

{#if step}
  <div class="backdrop">
    <div
      class="dialog"
      role="dialog"
      aria-modal="true"
      aria-labelledby="add-dialog-title"
      bind:this={box}
    >
      <header>
        {#if step !== 'choose' && step !== 'result'}
          <button type="button" class="back" onclick={() => go('choose')} disabled={busy}>
            Back
          </button>
        {/if}
        <h2 id="add-dialog-title">{title}</h2>
        <button type="button" class="x" aria-label="Close" onclick={close} disabled={busy}>
          ×
        </button>
      </header>

      <div class="body">
        {#if step === 'choose'}
          <ul class="ways">
            <li>
              <button type="button" disabled={!placeSearch} onclick={() => go('search')}>
                <span class="way">Search for a place</span>
                <span class="hint">
                  {placeSearch ? 'By its name' : 'Place search is off in the map settings'}
                </span>
              </button>
            </li>
            <li>
              <button type="button" onclick={() => go('coordinates')}>
                <span class="way">Enter coordinates</span>
                <span class="hint">Latitude and longitude</span>
              </button>
            </li>
            <li>
              <button type="button" onclick={() => go('gpx')}>
                <span class="way">Add a GPX file</span>
                <span class="hint">One or more trails</span>
              </button>
            </li>
          </ul>
          <div class="buttons">
            <button type="button" onclick={close}>Cancel</button>
          </div>
        {:else if step === 'search'}
          <PlaceSearchForm add={(place) => done(() => onplace(place))} {close} />
        {:else if step === 'coordinates'}
          <CoordinatesForm add={(place) => done(() => onplace(place))} {close} />
        {:else if step === 'result' && outcome}
          <ImportResult outcome={outcome.imported} ondone={close} />
        {:else}
          <form aria-label="Add a GPX file" onsubmit={upload}>
            <label>
              GPX files
              <input
                type="file"
                accept=".gpx,application/gpx+xml"
                multiple
                onchange={(event) => {
                  files = Array.from((event.currentTarget as HTMLInputElement).files ?? []);
                  problem = '';
                }}
              />
            </label>
            {#if problem}
              <p role="alert">{problem}</p>
            {/if}
            <div class="buttons">
              <button type="submit" disabled={busy || files.length === 0}>
                {files.length > 1 ? `Add ${files.length} files` : 'Add'}
              </button>
              <button type="button" onclick={close} disabled={busy}>Cancel</button>
            </div>
          </form>
        {/if}
      </div>
    </div>
  </div>
{/if}

<style>
  .opener {
    margin-left: auto;
  }
  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 20;
    display: grid;
    place-items: center;
    padding: var(--space-4);
    background: rgb(0 0 0 / 0.45);
  }
  .dialog {
    box-sizing: border-box;
    width: min(26rem, 100%);
    max-height: calc(100dvh - 2 * var(--space-4));
    overflow-y: auto;
    display: grid;
    gap: var(--space-3);
    padding: var(--space-4);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-bg);
    color: var(--color-text);
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.35);
  }
  header {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  h2 {
    flex: 1;
    margin: 0;
    font-size: var(--text-lg);
  }
  .x {
    min-width: 2.75rem;
    font-size: var(--text-xl);
    line-height: 1;
  }
  .ways {
    display: grid;
    gap: var(--space-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .ways button {
    display: grid;
    width: 100%;
    text-align: left;
    gap: 2px;
  }
  .way {
    font-weight: 600;
  }
  .hint {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
  .body,
  form {
    display: grid;
    gap: var(--space-3);
  }
  label {
    display: grid;
    gap: var(--space-1);
  }
  p {
    margin: 0;
  }
</style>
