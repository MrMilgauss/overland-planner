<script lang="ts">
  import HealthBanner from './HealthBanner.svelte';
  import K2Banner from './K2Banner.svelte';
  import CopyTripDialog from './CopyTripDialog.svelte';
  import DeleteTripDialog from './DeleteTripDialog.svelte';
  import { createProject, listProjects, PlannerError, type Project } from './api';

  let projects = $state(listProjects());
  let copying = $state<Project | null>(null);
  let deleting = $state<Project | null>(null);
  let name = $state('');
  let createError = $state('');

  function describe(error: unknown, fallback: string): string {
    return error instanceof PlannerError ? error.message : fallback;
  }

  function openTrip(project: Project): void {
    window.location.hash = `#/projects/${encodeURIComponent(project.id)}`;
  }

  async function create(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    createError = '';
    try {
      openTrip(await createProject(name));
    } catch (error) {
      createError = describe(error, 'Could not create the project.');
    }
  }

  function deleted(): void {
    deleting = null;
    projects = listProjects();
  }
</script>

<HealthBanner />
<K2Banner />
<h1>Projects</h1>
<form onsubmit={create}>
  <label for="project-name">Project name</label>
  <input id="project-name" bind:value={name} autocomplete="off" />
  <button type="submit">New project</button>
</form>
{#if createError}
  <p role="alert">{createError}</p>
{/if}
{#await projects}
  <p aria-busy="true">Loading projects…</p>
{:then list}
  {#if list.length === 0}
    <p>No projects yet.</p>
  {:else}
    <ul>
      {#each list as project (project.id)}
        <li>
          <a href={`#/projects/${encodeURIComponent(project.id)}`}>{project.name}</a>
          <button
            type="button"
            class="icon"
            aria-label={`Copy ${project.name}`}
            title="Copy trip"
            onclick={() => (copying = project)}
          >
            <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
              <path
                d="M9 9h11v11H9zM5 15H4V4h11v1"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
          <button
            type="button"
            class="icon"
            aria-label={`Delete ${project.name}`}
            title="Delete trip"
            onclick={() => (deleting = project)}
          >
            <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
              <path
                d="M4 7h16M10 11v6M14 11v6M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2l1-12M9 7V4h6v3"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
        </li>
      {/each}
    </ul>
  {/if}
{:catch error}
  <p role="alert">{describe(error, 'Could not load projects.')}</p>
{/await}
{#if copying}
  <CopyTripDialog project={copying} onclose={() => (copying = null)} oncopied={openTrip} />
{/if}
{#if deleting}
  <DeleteTripDialog project={deleting} onclose={() => (deleting = null)} ondeleted={deleted} />
{/if}

<style>
  form {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
  }
  label {
    flex-basis: 100%;
  }
  input {
    flex: 1 1 12rem;
  }
  ul {
    padding: 0;
    list-style: none;
  }
  li {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    border-bottom: 1px solid var(--color-border);
  }
  li a {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    min-height: var(--target-min);
  }
  .icon {
    flex: none;
    display: grid;
    place-items: center;
    width: var(--target-min);
    height: var(--target-min);
    padding: 0;
    border-color: transparent;
    background: transparent;
    color: var(--color-text-muted);
  }
</style>
