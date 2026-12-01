<script lang="ts">
  // The trip settings (D389, D409, owner sketch D402), opened from the trip's header: off-road speed, the loop distance
  // and the gap warning ("jump_threshold_km" to the planner), each with its one-line explanation. Save sends one PATCH
  // with only what changed (the loop distance and the gap warning leave the route up to date); a refusal is told under
  // the field it names and the dialog stays open; Cancel sends nothing.
  import Modal from './Modal.svelte';
  import { failureText, type Project, type TripSettings } from './api';

  let {
    project,
    loops,
    save,
    onclose,
  }: {
    project: Project;
    /** How many trails of the trip are loops now. */
    loops: number;
    /** Saves the change; rejects with the planner's refusal. */
    save: (change: TripSettings) => Promise<unknown>;
    onclose: () => void;
  } = $props();

  type Key = keyof TripSettings;
  const uid = $props.id();

  // Read once when the dialog opens: what Marco types is his until he saves or cancels.
  // svelte-ignore state_referenced_locally
  const start: Record<Key, number | undefined> = {
    offroad_speed_kmh: project.offroad_speed_kmh,
    loop_distance_m: project.loop_distance_m,
    jump_threshold_km: project.jump_threshold_km,
  };
  let typed = $state<Record<Key, string>>({
    offroad_speed_kmh: String(start.offroad_speed_kmh ?? ''),
    loop_distance_m: String(start.loop_distance_m ?? ''),
    jump_threshold_km: String(start.jump_threshold_km ?? ''),
  });
  let refusals = $state<Partial<Record<Key | 'other', string>>>({});
  let busy = $state(false);

  const loopsNow = $derived(
    loops === 1 ? '1 trail is a loop now.' : `${loops} trails are loops now.`,
  );
  const fields = $derived<[Key, string, string, string][]>([
    [
      'offroad_speed_kmh',
      'Off-road speed',
      'km/h',
      'Default 15 km/h. Sets the estimate of every trail.',
    ],
    [
      'loop_distance_m',
      'A trail is a loop when its ends are within',
      'm',
      `Default 200 m. ${loopsNow}`,
    ],
    [
      'jump_threshold_km',
      'Warn about a gap between points longer than',
      'km',
      'Default 5 km. Checked when a file is added.',
    ],
  ]);
  /** The planner's sentence names its setting first. */
  const OPENINGS: [string, Key][] = [
    ['Off-road speed', 'offroad_speed_kmh'],
    ['Loop distance', 'loop_distance_m'],
    ['Gap warning', 'jump_threshold_km'],
  ];

  async function submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (busy) return;
    const change: TripSettings = {};
    for (const [key] of fields) {
      const value = Number(typed[key].trim().replace(',', '.'));
      if (typed[key].trim() !== String(start[key] ?? '')) change[key] = value;
    }
    if (Object.keys(change).length === 0) return onclose();
    busy = true;
    refusals = {};
    try {
      await save(change);
      onclose();
    } catch (error) {
      const text = failureText(error);
      const key = OPENINGS.find(([opening]) => text.startsWith(opening))?.[1] ?? 'other';
      refusals = { [key]: text };
    }
    busy = false;
  }
</script>

<Modal title="Trip settings" {onclose}>
  <form onsubmit={submit} aria-label="Trip settings">
    {#each fields as [key, label, unit, hint] (key)}
      <div class="field">
        <label for={`${uid}-${key}`}>{label}</label>
        <span class="value">
          <input
            id={`${uid}-${key}`}
            type="text"
            inputmode="decimal"
            aria-describedby={`${uid}-${key}-hint`}
            aria-invalid={refusals[key] ? 'true' : undefined}
            aria-errormessage={refusals[key] ? `${uid}-${key}-refusal` : undefined}
            bind:value={typed[key]}
          />
          <span class="unit">{unit}</span>
        </span>
        <span class="hint" id={`${uid}-${key}-hint`}>{hint}</span>
        {#if refusals[key]}
          <span class="problem" id={`${uid}-${key}-refusal`} role="alert">{refusals[key]}</span>
        {/if}
      </div>
    {/each}
    {#if refusals.other}<p class="problem" role="alert">{refusals.other}</p>{/if}
    <div class="buttons">
      <button type="button" onclick={onclose}>Cancel</button>
      <button type="submit" class="primary" disabled={busy}>Save</button>
    </div>
  </form>
</Modal>

<style>
  form {
    display: grid;
    gap: var(--space-3);
  }
  .field {
    display: grid;
    gap: var(--space-1);
  }
  label {
    font-weight: 600;
  }
  .value {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  input {
    width: 6rem;
  }
  .unit,
  .hint {
    color: var(--color-text-muted);
    font-size: var(--text-sm);
  }
  p {
    margin: 0;
  }
  .problem {
    padding: var(--space-1) var(--space-2);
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
