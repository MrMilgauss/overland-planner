<script lang="ts" module>
  /** The icons of the trip grid (D357): inline SVG, no icon library. */
  export const ICON_NAMES = [
    'trail',
    'place',
    'in',
    'out',
    'lock',
    'bin',
    'yes',
    'keep',
    'outside',
    'unreached',
    'warning',
    'settings',
  ] as const;
  export type IconName = (typeof ICON_NAMES)[number];
</script>

<script lang="ts">
  // Drawn in currentColor at 16 px (20 px for the in/out circle); always aria-hidden: the button or the tag around
  // the icon carries the accessible name.
  let { name }: { name: IconName } = $props();

  const size = $derived(name === 'in' || name === 'out' ? 20 : 16);
</script>

<svg
  class="icon"
  data-icon={name}
  viewBox="0 0 24 24"
  width={size}
  height={size}
  fill="none"
  stroke="currentColor"
  stroke-width="2"
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
  focusable="false"
>
  {#if name === 'trail'}
    <path d="M4 20c3-2 3-6 7-7s5-5 9-9" /><circle cx="4" cy="20" r="1.5" /><circle
      cx="20"
      cy="4"
      r="1.5"
    />
  {:else if name === 'place'}
    <path d="M12 21s-6-5.5-6-11a6 6 0 0 1 12 0c0 5.5-6 11-6 11z" /><circle cx="12" cy="10" r="2" />
  {:else if name === 'in'}
    <circle cx="12" cy="12" r="10" fill="currentColor" fill-opacity="0.15" /><path
      d="M7.5 12.5l3 3 6-6.5"
    />
  {:else if name === 'out'}
    <circle cx="12" cy="12" r="10" stroke-dasharray="3 3" />
  {:else if name === 'lock'}
    <rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" />
  {:else if name === 'bin'}
    <path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" />
  {:else if name === 'yes'}
    <path d="M5 12.5l4.5 4.5L19 7" />
  {:else if name === 'keep'}
    <path d="M6 6l12 12M18 6L6 18" />
  {:else if name === 'outside'}
    <path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14M3 3l18 18" />
  {:else if name === 'warning'}
    <circle cx="12" cy="12" r="9" fill="currentColor" fill-opacity="0.2" /><path
      d="M12 7v6M12 16.5h.01"
    />
  {:else if name === 'settings'}
    <path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0" /><circle cx="16" cy="6" r="2" /><circle
      cx="10"
      cy="12"
      r="2"
    /><circle cx="18" cy="18" r="2" />
  {:else}
    <path d="M12 3L2 20h20L12 3zM12 10v4M12 17h.01" />
  {/if}
</svg>

<style>
  .icon {
    flex: none;
    display: block;
  }
</style>
