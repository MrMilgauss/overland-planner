<script lang="ts">
  // Copy a trip (FR-1.1): the name of the copy, prefilled and selected so that typing replaces it, and what the copy
  // holds and leaves behind. A refusal is the planner's sentence in red here, and the dialog stays open.
  import { onMount } from 'svelte';
  import Modal from './Modal.svelte';
  import { copyProject, failureText, type Project } from './api';

  let {
    project,
    onclose,
    oncopied,
  }: {
    project: { id: string; name: string };
    onclose: () => void;
    oncopied: (copy: Project) => void;
  } = $props();

  const uid = $props.id();
  // svelte-ignore state_referenced_locally
  let name = $state(`${project.name} (copy)`);
  let refusal = $state('');
  let busy = $state(false);
  let field = $state<HTMLInputElement | undefined>();

  onMount(() => field?.select());

  async function copy(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (busy) return;
    refusal = '';
    busy = true;
    try {
      oncopied(await copyProject(project.id, name));
    } catch (error) {
      refusal = failureText(error);
    } finally {
      busy = false;
    }
  }
</script>

<Modal title={`Copy "${project.name}"`} {onclose}>
  <form onsubmit={copy}>
    <label for={`${uid}-name`}>Name of the copy</label>
    <input
      id={`${uid}-name`}
      data-autofocus
      autocomplete="off"
      bind:value={name}
      bind:this={field}
    />
    <p>
      The copy has the same places, trails, Start, End and settings. Plans and stints are not
      copied: plan the route again in the copy. "{project.name}" stays as it is.
    </p>
    {#if refusal}
      <p role="alert">{refusal}</p>
    {/if}
    <div class="actions">
      <button type="button" onclick={onclose}>Cancel</button>
      <button type="submit" class="primary" disabled={busy}>Copy trip</button>
    </div>
  </form>
</Modal>

<style>
  form {
    display: grid;
    gap: var(--space-3);
  }
  label {
    font-weight: 600;
  }
  p {
    margin: 0;
    overflow-wrap: anywhere;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: var(--space-2);
  }
  .primary {
    background: var(--color-accent);
    color: var(--color-on-accent);
  }
</style>
