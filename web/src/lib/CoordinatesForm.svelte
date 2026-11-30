<script lang="ts">
  // "Enter coordinates" of the Add dialog (D375): a name and the place's decimal degrees. Add hands them to `add`; the
  // dialog closes when the planner took the place, and a refusal (an empty name, a latitude of 91) stays here in the
  // planner's own words. Cancel adds nothing; it cannot be pressed while an add is in flight.
  import { failureText, type NewPlace } from './api';

  let { add, close }: { add: (place: NewPlace) => Promise<unknown>; close: () => void } = $props();

  let name = $state('');
  let latitude = $state('');
  let longitude = $state('');
  let problem = $state('');
  let busy = $state(false);

  // An empty box is not a number: the planner says what is missing.
  const degrees = (text: string): number => (text.trim() === '' ? Number.NaN : Number(text));

  async function submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (busy) return; // a second submit while one is in flight adds nothing
    busy = true;
    problem = '';
    try {
      await add({ name, lat: degrees(latitude), lon: degrees(longitude) });
    } catch (error) {
      problem = failureText(error);
    } finally {
      busy = false;
    }
  }
</script>

<form aria-label="Enter coordinates" onsubmit={submit}>
  <label>
    Name
    <!-- svelte-ignore a11y_autofocus -->
    <input bind:value={name} autocomplete="off" autofocus />
  </label>
  <label>
    Latitude
    <input bind:value={latitude} inputmode="decimal" placeholder="44.8990" autocomplete="off" />
  </label>
  <label>
    Longitude
    <input bind:value={longitude} inputmode="decimal" placeholder="6.6430" autocomplete="off" />
  </label>
  {#if problem}
    <p role="alert">{problem}</p>
  {/if}
  <span class="buttons">
    <button type="submit" disabled={busy}>Add</button>
    <button type="button" onclick={close} disabled={busy}>Cancel</button>
  </span>
</form>

<style>
  form {
    display: grid;
    gap: var(--space-3);
  }
  label {
    display: grid;
    gap: var(--space-1);
  }
  .buttons {
    display: flex;
    gap: var(--space-2);
  }
  p {
    margin: 0;
  }
</style>
