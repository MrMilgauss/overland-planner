<script lang="ts">
  // Export GPX with stints (D524, D528, sketch: Export list): the Modal "Export GPX" with one flat row for the whole
  // trip, then one per stint, "<name> · N stops · km · time" from StintLayout (the figures of Your route, rounded at the
  // stint boundaries, D538), "N to check" in the warning colour when any, the stint bands of Your route (D448), the file
  // name from the planner's list small and muted under each row, and a Download button per row. One download at a
  // time; a refusal is a red line under its own row and saves no file (D537).
  import { onMount } from 'svelte';
  import Modal from './Modal.svelte';
  import {
    downloadGpx,
    failureText,
    listExportFiles,
    stintExportUrl,
    type ExportFiles,
    type PlanRunDetail,
    type Stint,
  } from './api';
  import { minutesText } from './duration';
  import { tenthsText } from './legKm';
  import { StintLayout, bandOf } from './stintLayout';
  import { stopsText } from './stintText';

  let {
    run,
    stints,
    wholeTrip,
    onclose,
  }: {
    run: PlanRunDetail;
    stints: Stint[];
    /** The whole-trip file's address. */
    wholeTrip: string;
    onclose: () => void;
  } = $props();

  interface Row {
    /** null for the whole trip, k from 1 for a stint. */
    stint: number | null;
    text: string;
    toCheck: number;
    band: 'a' | 'b' | undefined;
  }

  type Listed = ExportFiles['files'][number];

  const layout = $derived(new StintLayout(run.stops, stints));

  function figures(stops: number, minutes: number | null, tenths: number | null): string {
    const parts = [stopsText(stops)];
    if (tenths !== null) parts.push(tenthsText(tenths));
    if (minutes !== null) parts.push(minutesText(minutes));
    return parts.join(' · ');
  }

  const sum = (values: (number | null)[]): number | null =>
    values.some((value) => value === null)
      ? null
      : values.reduce<number>((total, value) => total + (value ?? 0), 0);

  const rows = $derived.by((): Row[] => {
    const groups = layout.groups;
    const whole: Row = {
      stint: null,
      text: `Whole trip · ${figures(
        run.stops.length,
        sum(groups.map((group) => group.total_min)),
        sum(groups.map((group) => group.total_tenths)),
      )}`,
      toCheck: 0,
      band: undefined,
    };
    return [
      whole,
      ...groups.map((group, index) => ({
        stint: group.number,
        text: `${group.name} · ${figures(group.stops, group.total_min, group.total_tenths)}`,
        toCheck: group.to_check,
        band: bandOf(index, groups.length),
      })),
    ];
  });

  let files = $state<Listed[]>([]);
  let listProblem = $state('');
  let busy = $state(false);
  let refusals = $state<Record<string, string>>({});

  const keyOf = (stint: number | null): string => (stint === null ? 'whole' : String(stint));
  const fileOf = (stint: number | null): Listed | undefined =>
    files.find((file) => file.stint === stint);

  onMount(() => {
    listExportFiles(run.id)
      .then((answer) => (files = answer.files))
      .catch((error: unknown) => (listProblem = failureText(error)));
  });

  async function download(stint: number | null): Promise<void> {
    if (busy) return;
    const file = fileOf(stint);
    const href = file?.href ?? (stint === null ? wholeTrip : stintExportUrl(run.id, stint));
    busy = true;
    refusals = { ...refusals, [keyOf(stint)]: '' };
    try {
      await downloadGpx(href, file?.file_name);
    } catch (error) {
      refusals = { ...refusals, [keyOf(stint)]: failureText(error) };
    } finally {
      busy = false;
    }
  }
</script>

<Modal title="Export GPX" {onclose}>
  {#if listProblem}
    <p class="problem">{listProblem}</p>
  {/if}
  <ul class="files">
    {#each rows as row (keyOf(row.stint))}
      {@const file = fileOf(row.stint)}
      {@const refusal = refusals[keyOf(row.stint)]}
      <li>
        <div class={row.stint === null ? 'entry' : 'entry band'} data-band={row.band}>
          <div class="line">
            <span class="what">
              <span class="text">{row.text}</span>
              {#if row.toCheck > 0}
                <span class="check">{row.toCheck} to check</span>
              {/if}
            </span>
            <button type="button" disabled={busy} onclick={() => download(row.stint)}>
              Download
            </button>
          </div>
          {#if file}
            <p class="file">{file.file_name}</p>
          {/if}
          {#if refusal}
            <p role="alert">{refusal}</p>
          {/if}
        </div>
      </li>
    {/each}
  </ul>
</Modal>

<style>
  .files {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    min-width: 0;
  }
  /* A flat row with a divider, as the itinerary's; a stint's row on its band (D448). */
  .entry {
    display: grid;
    gap: var(--space-1);
    min-width: 0;
    padding: var(--space-1) var(--space-2);
    border-bottom: 1px solid var(--color-border);
  }
  .band {
    border-bottom-color: var(--color-band-divider);
  }
  .band[data-band='a'] {
    background: var(--color-band-a);
  }
  .band[data-band='b'] {
    background: var(--color-band-b);
  }
  .line {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
    min-width: 0;
  }
  .what {
    display: flex;
    flex-wrap: wrap;
    gap: 0 var(--space-2);
    min-width: 0;
  }
  .text {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .check {
    color: var(--color-warning-fg);
    font-size: var(--text-sm);
    font-weight: 600;
    white-space: nowrap;
  }
  .line button {
    flex: none;
    min-height: 44px;
  }
  p {
    margin: 0;
  }
  .file {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
    overflow-wrap: anywhere;
  }
  .problem {
    color: var(--color-text-muted);
  }
</style>
